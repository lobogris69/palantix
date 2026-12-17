"""Subtítulos automáticos con la API REST de OpenSubtitles (api.opensubtitles.com/api/v1).

Necesita una clave de API gratuita (opensubtitles.com > Mi cuenta > API consumers).
Usuario y contraseña son opcionales: sin ellos hay pocas descargas al día; con ellos, más.
Solo librería estándar: se puede probar fuera de Kodi.
"""
from hashlib import sha256
import json
import os
import re
import urllib.error
import urllib.request
from urllib.parse import quote, urlencode, urlsplit, urlunsplit

from . import http
from .providers.stremio import Stremio, _url_http

API = "https://api.opensubtitles.com/api/v1"
AGENTE = "Palantix v0.3"


class SubError(Exception):
    pass


class OpenSubtitles:
    def __init__(self, api_key, usuario="", clave="", log=print):
        self.key, self.usuario, self.clave, self.log = (api_key or "").strip(), usuario, clave, log
        self.token, self.base = None, API

    def _pedir(self, metodo, ruta, params=None, cuerpo=None):
        if not self.key:
            raise SubError("Falta la clave de OpenSubtitles")
        url = self.base + ruta + (("?" + urlencode(params)) if params else "")
        cab = {"Api-Key": self.key, "User-Agent": AGENTE, "Accept": "application/json"}
        datos = None
        if cuerpo is not None:
            datos = json.dumps(cuerpo).encode()
            cab["Content-Type"] = "application/json"
        if self.token:
            cab["Authorization"] = "Bearer " + self.token
        req = urllib.request.Request(url, data=datos, headers=cab, method=metodo)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read().decode("utf-8")).get("message", "")
            except ValueError:
                msg = ""
            if e.code == 406 or "quota" in msg.lower() or "remaining" in msg.lower():
                raise SubError("Se acabaron las descargas de subtítulos de hoy")
            if e.code in (401, 403):
                raise SubError("OpenSubtitles rechaza la clave o el usuario")
            raise SubError("OpenSubtitles: %s" % (msg or e.code))

    def entrar(self):
        if self.token or not (self.usuario and self.clave):
            return
        r = self._pedir("POST", "/login", cuerpo={"username": self.usuario, "password": self.clave})
        self.token = r.get("token")
        if r.get("base_url"):  # las cuentas VIP usan otro servidor
            self.base = "https://%s/api/v1" % r["base_url"].replace("https://", "").rstrip("/")

    def buscar(self, tmdb_id, idiomas="es", temporada=0, episodio=0, forzados=False):
        """Lista de subtítulos, los mejores primero: [{file_id, idioma, nombre, descargas}]"""
        if temporada and episodio:
            params = {"parent_tmdb_id": tmdb_id, "season_number": temporada, "episode_number": episodio}
        else:
            params = {"tmdb_id": tmdb_id}
        params["languages"] = idiomas
        if forzados:
            params["foreign_parts_only"] = "include"
        r = self._pedir("GET", "/subtitles", params)
        salida = []
        for d in r.get("data", []):
            a = d.get("attributes", {})
            if forzados and a.get("foreign_parts_only") is not True:
                continue
            for f in a.get("files", []):
                salida.append({"file_id": f.get("file_id"), "idioma": a.get("language", ""),
                               "nombre": a.get("release") or f.get("file_name") or "",
                               "descargas": int(a.get("download_count") or 0),
                               "ia": bool(a.get("ai_translated") or a.get("machine_translated"))})
        # traducciones automáticas al final; luego por popularidad
        return sorted(salida, key=lambda s: (s["ia"], -s["descargas"]))

    def descargar(self, file_id, carpeta, nombre="sub"):
        self.entrar()
        r = self._pedir("POST", "/download", cuerpo={"file_id": file_id})
        enlace = r.get("link")
        if not enlace:
            raise SubError("OpenSubtitles no dio enlace de descarga")
        os.makedirs(carpeta, exist_ok=True)
        limpio = re.sub(r"[^\w.-]+", "_", nombre)[:60] or "sub"
        ruta = os.path.join(carpeta, "%s.%s.srt" % (limpio, file_id))
        req = urllib.request.Request(enlace, headers={"User-Agent": AGENTE})
        with urllib.request.urlopen(req, timeout=30) as resp, open(ruta, "wb") as f:
            f.write(resp.read())
        self.log("[Palantix] subtítulo descargado (%s restantes hoy)" % r.get("remaining", "?"))
        return ruta


def hace_falta(modo, idiomas_fuente, idioma_pref):
    """¿Buscar subtítulos? modo: 0 nunca, 1 si el audio no es el preferido, 2 siempre."""
    if modo == 2:
        return True
    if modo == 0:
        return False
    if idioma_pref in ("CAST", "LAT"):
        return not ({"CAST", "LAT", "ES"} & set(idiomas_fuente))
    return "VOSE" not in idiomas_fuente  # con preferencia VO/VOSE: subtítulos si no los trae ya


def es_forzado(pista):
    if pista.get("isforced") is True or pista.get("forced") is True:
        return True
    etiqueta = " ".join(str(pista.get(k) or "") for k in ("name", "label"))
    return bool(re.search(r"\b(forced|forzad[oa]s?|foreign parts only)\b", etiqueta, re.I))


def _idioma(codigo):
    codigo = str(codigo or "").strip().lower().replace("_", "-").split("-")[0]
    return {"spa": "es", "esp": "es", "eng": "en"}.get(codigo, codigo)


class SubtitulosStremio:
    """Manifiesto de subtítulos de Stremio, como el de SubDL configurado por el usuario."""

    def __init__(self, origen):
        self.cliente = Stremio(origen, 0)

    def buscar(self, imdb_id, idiomas, temporada=0, episodio=0, forzados=False):
        if not re.fullmatch(r"tt[0-9]+", imdb_id or ""):
            return []
        tipo = "series" if episodio else "movie"
        video = "%s:%d:%d" % (imdb_id, temporada, episodio) if episodio else imdb_id
        partes, manifiesto = self.cliente.leer_manifiesto()
        admite = any(
            r == "subtitles" or (isinstance(r, dict) and r.get("name") == "subtitles"
                                 and tipo in r.get("types", manifiesto.get("types", ())))
            for r in manifiesto["resources"]
        )
        if not admite:
            raise SubError("El manifiesto no ofrece subtítulos para este tipo")
        ruta = partes.path[:-len("manifest.json")] + "subtitles/%s/%s.json" % (tipo, quote(video, safe=":"))
        respuesta = http.get_json(urlunsplit(partes._replace(path=ruta)), timeout=6, https_only=True)
        pistas = respuesta.get("subtitles", []) if isinstance(respuesta, dict) else []
        aceptados = {_idioma(i) for i in idiomas.split(",")}
        return [s["url"] for s in pistas if isinstance(s, dict) and _idioma(s.get("lang")) in aceptados
                and _url_http(s.get("url"), ("https",)) and (not forzados or es_forzado(s))]

    @staticmethod
    def descargar(enlace, carpeta):
        sufijo = os.path.splitext(urlsplit(enlace).path)[1].lower()
        if sufijo not in (".srt", ".ass", ".ssa", ".vtt"):
            sufijo = ".srt"
        req = urllib.request.Request(enlace, headers={"User-Agent": AGENTE})
        with urllib.request.build_opener(http._RedireccionHTTPS()).open(req, timeout=8) as resp:
            datos = resp.read(2_000_001)
        if not datos or len(datos) > 2_000_000 or datos.startswith((b"PK\x03\x04", b"<")):
            raise SubError("El proveedor devolvió un archivo de subtítulo incompatible")
        os.makedirs(carpeta, exist_ok=True)
        ruta = os.path.join(carpeta, sha256(datos).hexdigest()[:24] + sufijo)
        with open(ruta, "wb") as f:
            f.write(datos)
        return ruta


def buscar_descarga(ajustes, datos, carpeta, buscar_imdb, forzados=False, log=print):
    """Prueba OpenSubtitles primero y después el manifiesto privado de respaldo."""
    clave = ajustes("os_apikey").strip()
    origen = ajustes("subdl_manifiesto").strip()
    temporada, episodio = datos.get("s", 0), datos.get("e", 0)
    idiomas = datos["idiomas"]
    if clave:
        cliente = OpenSubtitles(clave, ajustes("os_usuario"), ajustes("os_clave"), log=log)
        try:
            lista = cliente.buscar(datos["tmdb"], idiomas, temporada, episodio, forzados)
            if lista:
                return cliente.descargar(lista[0]["file_id"], carpeta, datos.get("titulo", "sub"))
        except (OSError, SubError, ValueError, TypeError, KeyError) as error:
            log("OpenSubtitles: " + type(error).__name__)
    if origen:
        try:
            imdb_id = datos.get("imdb") or buscar_imdb(datos["tmdb"], "tv" if episodio else "movie")
            respaldo = SubtitulosStremio(origen)
            enlaces = respaldo.buscar(imdb_id, idiomas, temporada, episodio, forzados)
            for enlace in enlaces[:2]:
                try:
                    return respaldo.descargar(enlace, carpeta)
                except (OSError, ValueError, SubError):
                    continue
        except (OSError, SubError, ValueError, TypeError, KeyError) as error:
            log("Subtítulos de respaldo: " + type(error).__name__)
    return None


def limpiar_cache(carpeta):
    try:
        rutas = (os.path.join(carpeta, f) for f in os.listdir(carpeta))
        for ruta in sorted(rutas, key=os.path.getmtime)[:-30]:
            os.remove(ruta)
    except OSError:
        pass
