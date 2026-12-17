"""Simkl OAuth 2 de dispositivo y envío de vistos a Simkl y MDBList."""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import ganchos, seguimiento

API = "https://api.simkl.com"
PIN_URL = "https://simkl.com/pin"
AGENTE = "Palantix/0.6.65"
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"


class SimklError(ValueError):
    pass


def _post(ruta, datos, token=""):
    cabeceras = {"Accept": "application/json", "User-Agent": AGENTE}
    if token:
        cabeceras.update({"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        cuerpo = json.dumps(datos).encode("utf-8")
    else:
        cabeceras["Content-Type"] = "application/x-www-form-urlencoded"
        cuerpo = urlencode(datos).encode("ascii")
    req = Request(API + ruta, data=cuerpo, headers=cabeceras)
    try:
        with urlopen(req, timeout=8) as r:
            return json.loads(r.read())
    except HTTPError as e:
        try:
            error = json.loads(e.read(16384)).get("error")
        except (ValueError, AttributeError):
            error = None
        raise SimklError(error or "HTTP %d" % e.code) from None


def iniciar(client_id):
    return _post("/oauth2/device", {"client_id": client_id, "scope": "media:write"})


def comprobar(client_id, dispositivo):
    return _post("/oauth2/token", {"grant_type": DEVICE_GRANT, "client_id": client_id,
                                 "device_code": dispositivo})


def guardar(ajustes, datos, client_id):
    permisos = datos.get("scope")
    if permisos is not None and "media:write" not in permisos.split():
        raise SimklError("Falta permiso para guardar vistos")
    if not datos.get("access_token") or not datos.get("refresh_token"):
        raise SimklError("Simkl no devolvió los datos de acceso")
    paquete = {"access_token": datos["access_token"], "refresh_token": datos["refresh_token"],
               "caduca": time.time() + int(datos.get("expires_in", 0)), "client_id": client_id}
    ajustes.setSetting("simkl_sesion", json.dumps(paquete))


def token(ajustes, client_id):
    sesion = json.loads(ajustes.getSetting("simkl_sesion") or "{}")
    if sesion.get("client_id") != client_id:
        raise SimklError("Vincula tu cuenta de Simkl")
    if sesion["caduca"] > time.time() + 60:
        return sesion["access_token"]
    datos = _post("/oauth2/token", {"grant_type": "refresh_token", "client_id": client_id,
                                  "refresh_token": sesion["refresh_token"]})
    guardar(ajustes, datos, client_id)
    return datos["access_token"]


def visto(meta):
    if not meta.get("tmdb"):
        return None
    ids = {"tmdb": str(meta["tmdb"])}
    if meta.get("imdb"):
        ids["imdb"] = meta["imdb"]
    item = {"ids": ids}
    if meta["tipo"] == "pelicula":
        return {"movies": [item]}
    if meta["tipo"] == "episodio" and meta.get("e"):
        item["seasons"] = [{"number": int(meta["s"]), "episodes": [{"number": int(meta["e"])}]}]
        return {"shows": [item]}
    return None


def enviar_mdblist(datos, clave):
    url = "https://api.mdblist.com/sync/watched?" + urlencode({"apikey": clave})
    peticion = Request(url, data=json.dumps(datos).encode("utf-8"),
                       headers={"Content-Type": "application/json", "User-Agent": AGENTE})
    with urlopen(peticion, timeout=8) as respuesta:
        faltantes = json.loads(respuesta.read()).get("not_found") or {}
    if any(faltantes.values()):
        raise ValueError("MDBList no encontró el título")


@ganchos.registrar
class HistorialExterno:
    def __init__(self):
        self.pct = 0.0
        self.cola = ThreadPoolExecutor(max_workers=1)

    def al_empezar(self, meta, reproductor):
        self.pct = 0.0

    def al_avanzar(self, meta, reproductor, actual, total):
        self.pct = actual / total

    def al_parar(self, meta, reproductor, terminado):
        import xbmcaddon

        ajustes = xbmcaddon.Addon()
        if not (terminado or self.pct >= seguimiento.umbral_visto(ajustes.getSetting)):
            return
        datos = visto(meta)
        if not datos:
            return
        if ajustes.getSetting("simkl_activo") == "true" and ajustes.getSetting("simkl_sesion"):
            self.cola.submit(self._enviar_simkl, datos)
        if ajustes.getSetting("mdblist_activo") == "true" and ajustes.getSetting("mdblist_apikey").strip():
            self.cola.submit(self._enviar_mdblist, datos)

    @staticmethod
    def _enviar_simkl(datos):
        import xbmc
        import xbmcaddon

        try:
            ajustes = xbmcaddon.Addon()
            if ajustes.getSetting("simkl_activo") != "true":
                return
            client_id = ajustes.getSetting("simkl_client_id").strip()
            acceso = token(ajustes, client_id)
            consulta = urlencode({"client_id": client_id, "app-name": "Palantix", "app-version": AGENTE.split("/")[1]})
            _post("/sync/history?" + consulta, datos, acceso)
        except (OSError, ValueError, TypeError, KeyError) as error:
            xbmc.log("[Palantix] No se pudo enviar el visto a Simkl (%s)" % type(error).__name__, xbmc.LOGWARNING)

    @staticmethod
    def _enviar_mdblist(datos):
        import xbmc
        import xbmcaddon

        try:
            ajustes = xbmcaddon.Addon()
            clave = ajustes.getSetting("mdblist_apikey").strip()
            if clave and ajustes.getSetting("mdblist_activo") == "true":
                enviar_mdblist(datos, clave)
        except (OSError, ValueError, TypeError, AttributeError) as error:
            xbmc.log("[Palantix] No se pudo enviar el visto a MDBList (%s)" % type(error).__name__, xbmc.LOGWARNING)
