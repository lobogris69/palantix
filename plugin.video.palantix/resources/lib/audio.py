"""Identifica pistas de audio con los metadatos que devuelve Kodi."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import time
import unicodedata

VIGENCIA = 30 * 86400

_LATINO = re.compile(r"\b(?:latino(?:america(?:no)?)?|latin american|latam|castellano latino)\b")
_CASTELLANO = re.compile(r"\b(?:castellano|castilian|espanol de espana|spanish (?:spain|european)|european spanish)\b")
_ESPANOL = re.compile(r"\b(?:espanol|spanish)\b")


def idioma(pista):
    codigo = (pista.get("language") or "").lower().replace("_", "-")
    nombre = unicodedata.normalize("NFKD", (pista.get("name") or "").lower())
    nombre = nombre.encode("ascii", "ignore").decode()
    if codigo in {"es-419", "es-mx"} or _LATINO.search(nombre):
        return "LAT"
    if codigo == "es-es" or _CASTELLANO.search(nombre):
        return "CAST"
    if codigo in {"es", "spa", "esp"} or codigo.startswith("es-") or _ESPANOL.search(nombre):
        return "ES"
    return ""


def pista_preferida(pistas, prioridad, actual):
    """Usa pistas explícitas antes que una pista española sin región identificada."""
    if len(pistas) < 2 or not prioridad or prioridad[0] not in {"LAT", "CAST"}:
        return None

    preferencias = [p for p in prioridad if p in {"LAT", "CAST"}]
    alternativas = [p for p in ("CAST", "LAT") if p not in preferencias]
    for preferido in preferencias + ["ES"] + alternativas:
        indices = [p["index"] for p in pistas if idioma(p) == preferido]
        if indices:
            return actual if actual in indices else indices[0]
    return None


def propiedades(xbmc):
    peticion = {"jsonrpc": "2.0", "id": 1, "method": "Player.GetProperties",
                "params": {"playerid": 1, "properties": [
                    "audiostreams", "currentaudiostream", "subtitles", "currentsubtitle", "subtitleenabled"]}}
    try:
        datos = json.loads(xbmc.executeJSONRPC(json.dumps(peticion))).get("result")
        return datos if isinstance(datos, dict) else {}
    except (RuntimeError, ValueError, TypeError, AttributeError):
        return {}


def comprobar_pistas(pistas):
    """Devuelve las variantes observadas o None si el idioma sigue sin determinarse."""
    if not pistas:
        return None
    variantes = {idioma(p) for p in pistas} - {""}
    if variantes:
        return sorted(variantes)
    if all((p.get("language") or "").lower() not in ("", "und", "unk", "unknown", "mul", "mis", "zxx") for p in pistas):
        return []
    return None


def clave_fuente(peli, fuente):
    """No guarda el enlace de reproducción, que puede contener credenciales."""
    campos = (peli.tipo, peli.tmdb_id or peli.imdb_id or peli.titulo, peli.temporada, peli.episodio,
              fuente.archivo, fuente.url)
    return sha256(json.dumps(campos, ensure_ascii=False).encode()).hexdigest()


def leer_comprobaciones(carpeta):
    ruta = Path(carpeta) / "audio_fuentes.sqlite"
    if not ruta.is_file():
        return {}
    try:
        with closing(sqlite3.connect(str(ruta), timeout=0.1)) as db:
            filas = db.execute("SELECT clave, idiomas FROM audio WHERE fecha >= ?", (time.time() - VIGENCIA,))
            return {clave: json.loads(idiomas) for clave, idiomas in filas}
    except (sqlite3.Error, ValueError):
        return {}


def guardar_comprobacion(carpeta, clave, variantes):
    ruta = Path(carpeta) / "audio_fuentes.sqlite"
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(str(ruta), timeout=0.2)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS audio (clave TEXT PRIMARY KEY, idiomas TEXT, fecha REAL)")
            ahora = time.time()
            db.execute("DELETE FROM audio WHERE fecha < ?", (ahora - VIGENCIA,))
            db.execute("INSERT OR REPLACE INTO audio VALUES (?, ?, ?)", (clave, json.dumps(variantes), ahora))
    except (OSError, sqlite3.Error):
        pass


def controles_video():
    import xbmc
    import xbmcgui

    dialogo = xbmcgui.Dialog()
    reproductor = xbmc.Player()
    if not reproductor.isPlayingVideo():
        dialogo.ok("Audio y subtítulos", "Kodi no está reproduciendo un vídeo.")
        return
    opcion = dialogo.select("Controles del vídeo", ["Pista de audio", "Subtítulos", "Volver al vídeo"])
    if opcion < 0:
        return
    if opcion == 2:
        xbmc.executebuiltin("ActivateWindow(fullscreenvideo)")
        return
    datos = propiedades(xbmc)
    modo_audio = opcion == 0
    campo, actual = ("audiostreams", "currentaudiostream") if modo_audio else ("subtitles", "currentsubtitle")
    pistas = datos.get(campo) or []
    if not pistas:
        dialogo.ok("Audio y subtítulos", "Kodi todavía no muestra pistas de " + ("audio." if modo_audio else "subtítulos."))
        return
    etiquetas = []
    nombres = {"CAST": "Castellano", "LAT": "Latino", "ES": "Español"}
    actual = (datos.get(actual) or {}).get("index")
    for pos, pista in enumerate(pistas, 1):
        lengua = nombres.get(idioma(pista)) or pista.get("language")
        texto = " · ".join(dict.fromkeys(filter(None, (lengua, pista.get("name"))))) or "Idioma sin indicar"
        etiquetas.append("%d. %s" % (pos, texto))
    elegida = next((i for i, p in enumerate(pistas) if p.get("index") == actual), 0)
    if not modo_audio:
        etiquetas.insert(0, "Desactivar subtítulos")
        elegida = elegida + 1 if datos.get("subtitleenabled") else 0
    n = dialogo.select("Pistas de audio" if modo_audio else "Subtítulos", etiquetas, preselect=elegida)
    if n < 0 or propiedades(xbmc).get(campo) != pistas:
        return
    if modo_audio:
        reproductor.setAudioStream(pistas[n]["index"])
    elif n == 0:
        reproductor.showSubtitles(False)
    else:
        reproductor.setSubtitleStream(pistas[n - 1]["index"])
        reproductor.showSubtitles(True)
    xbmc.executebuiltin("ActivateWindow(fullscreenvideo)")
