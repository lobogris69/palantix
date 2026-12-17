"""Listas de Stremio (AIOMetadata, MDBList y Up Next) abiertas desde Kodi."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import quote, urlunsplit

from . import http
from .providers.stremio import Stremio, _url_http, normalizar_manifiesto

TIPOS = {"movie", "series"}
_ID = re.compile(r"(tt[0-9]+|tmdb:[0-9]+)(?::([0-9]+):([0-9]+))?")


def identificador(valor):
    if not isinstance(valor, str):
        return None
    if not valor or len(valor) > 80:
        return None
    m = _ID.fullmatch(valor)
    return (m[1], int(m[2] or 0), int(m[3] or 0)) if m else None


def texto(valor, largo=250):
    return " ".join(valor.replace("[", "(").replace("]", ")").split())[:largo] if isinstance(valor, str) else ""


def metadato(meta, tipo):
    if not isinstance(meta, dict) or meta.get("type", tipo) != tipo:
        return None
    comportamiento = meta.get("behaviorHints")
    siguiente = comportamiento.get("defaultVideoId") if isinstance(comportamiento, dict) else None
    identidad = identificador(meta.get("imdb_id")) or identificador(meta.get("id"))
    episodio = identificador(siguiente) or identificador(meta.get("id"))
    videos = meta.get("videos")
    if not episodio and isinstance(videos, list) and len(videos) == 1 and isinstance(videos[0], dict):
        episodio = identificador(videos[0].get("id"))
    if not identidad:
        identidad = episodio
    titulo = texto(meta.get("name"))
    if not identidad or not titulo:
        return None
    anio = str(meta.get("year") or meta.get("releaseInfo") or "")[:4]
    arte = {k: meta[k] for k in ("poster", "background") if _url_http(meta.get(k), ("https",))}
    temporada, capitulo = episodio[1:] if tipo == "series" and episodio else (0, 0)
    if capitulo:
        titulo = re.sub(r"\s+- S[0-9]+E[0-9]+$", "", titulo)
    return dict(id=identidad[0], temporada=temporada, episodio=capitulo, titulo=titulo,
                anio=anio if anio.isdigit() else "", texto=texto(meta.get("description"), 1500), arte=arte)


class CatalogosStremio:
    def __init__(self, origen):
        self.cliente = Stremio(origen, 0)

    def leer(self):
        _, manifiesto = self.cliente.leer_manifiesto()
        catalogos = manifiesto.get("catalogs", [])
        if not isinstance(catalogos, list):
            raise ValueError("Catálogos no válidos")
        validos = {}
        for d in catalogos:
            if not isinstance(d, dict) or d.get("type") not in TIPOS or not isinstance(d.get("id"), str):
                continue
            tipo, cid = d["type"], d["id"]
            extras = d.get("extra")
            extras = extras if isinstance(extras, list) else []
            nombre = texto(d.get("name"))
            if not 0 < len(cid) <= 200 or not nombre or any(
                x.get("isRequired") for x in extras if isinstance(x, dict)
            ):
                continue
            paginado = "skip" in (d.get("extraSupported") or ()) or any(
                x.get("name") == "skip" for x in extras if isinstance(x, dict)
            )
            validos.setdefault((tipo, cid), (nombre, paginado))
        return validos

    def pagina(self, tipo, cid, salto):
        nombre, paginado = self.leer()[(tipo, cid)]
        partes, _ = self.cliente.leer_manifiesto()
        sufijo = "/skip=%d" % salto if salto and paginado else ""
        ruta = partes.path[:-len("manifest.json")] + "catalog/%s/%s%s.json" % (tipo, quote(cid, safe=""), sufijo)
        respuesta = http.get_json(urlunsplit(partes._replace(path=ruta)), timeout=8, https_only=True)
        metas = respuesta.get("metas") if isinstance(respuesta, dict) else None
        if not isinstance(metas, list):
            raise ValueError("Catálogo no válido")
        unicos = {}
        for d in metas:
            ficha = metadato(d, tipo)
            if ficha:
                clave = ficha["id"], ficha["temporada"], ficha["episodio"]
                unicos.setdefault(clave, ficha)
        return nombre, list(unicos.values()), salto + len(metas) if metas and paginado else None


def seleccionar_filas(catalogos):
    """Una fila de Simkl y hasta dos listas de MDBList, en el orden configurado."""
    up_next = [k for k in catalogos if k == ("series", "simkl.upnext")]
    listas = [k for k in catalogos if k[1].startswith("mdblist.") and k[1] != "mdblist.upnext"]
    distintas = list(dict.fromkeys(k[1] for k in listas))
    primeras = [next(k for k in listas if k[1] == cid) for cid in distintas[:2]]
    return up_next + primeras


def _clave(origen):
    return sha256(normalizar_manifiesto(origen).encode()).hexdigest()


def leer_inicio(perfil, origen):
    if not origen:
        return {}, 0
    try:
        datos = json.loads((Path(perfil) / "inicio_stremio.json").read_text(encoding="utf-8"))
        if datos.get("clave") == _clave(origen) and isinstance(datos.get("filas"), dict):
            return datos["filas"], float(datos["fecha"])
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    return {}, 0


def vigente(perfil, origen):
    _, fecha = leer_inicio(perfil, origen)
    return time.time() - fecha < 900


def renovar_inicio(perfil, origen):
    cliente = CatalogosStremio(origen)
    seleccion = seleccionar_filas(cliente.leer())
    antiguas, _ = leer_inicio(perfil, origen)
    filas = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        peticiones = {k: pool.submit(cliente.pagina, *k, 0) for k in seleccion}
        for tipo, cid in seleccion:
            clave = tipo + "/" + cid
            try:
                nombre, tarjetas, _ = peticiones[tipo, cid].result()
                filas[clave] = {"tipo": tipo, "cid": cid, "nombre": nombre, "items": tarjetas[:20]}
            except (OSError, ValueError, KeyError, TypeError):
                if clave in antiguas:
                    filas[clave] = antiguas[clave]
    directorio = Path(perfil)
    directorio.mkdir(parents=True, exist_ok=True)
    temporal = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directorio, delete=False) as f:
            temporal = Path(f.name)
            json.dump({"clave": _clave(origen), "fecha": time.time(), "filas": filas}, f)
        temporal.replace(directorio / "inicio_stremio.json")
    finally:
        if temporal:
            temporal.unlink(missing_ok=True)
