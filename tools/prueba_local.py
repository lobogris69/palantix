"""Prueba el addon fuera de Kodi con módulos xbmc* simulados.

Uso: python tools/prueba_local.py
"""
import importlib
import json
import os
import runpy
import sys
import tempfile
from unittest.mock import patch
import types

RAIZ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plugin.video.palantix")
sys.path.insert(0, RAIZ)
TMP = tempfile.mkdtemp(prefix="palantix_")

# ---------------------------------------------------------------- listas de ejemplo
LISTA_JSON = os.path.join(TMP, "lista.json")
LISTA_M3U = os.path.join(TMP, "lista.m3u")
json.dump({"nombre": "Prueba", "peliculas": [
    {"titulo": "Nosferatu", "anio": 1922, "tmdb_id": 653, "url": "https://ejemplo.invalid/nosferatu.mp4",
     "calidad": "720p", "grupo": "Terror"},
    {"titulo": "El chico", "anio": 1921, "url": "https://ejemplo.invalid/kid.mp4", "grupo": "Comedia"},
]}, open(LISTA_JSON, "w", encoding="utf-8"))
open(LISTA_M3U, "w", encoding="utf-8").write(
    '#EXTM3U\n#EXTINF:-1 tvg-logo="https://ejemplo.invalid/p.jpg" group-title="Clásicos",The General (1926)\n'
    'https://ejemplo.invalid/general.mp4\n')

LISTA_SERIES = os.path.join(TMP, "series.json")
_ep = dict(serie="Ficción", tmdb_id=100, temporada=1, episodio=2, grupo="Series")
json.dump([
    dict(_ep, url="https://ejemplo.invalid/ficcion.s01e02.LATINO.1080p.mkv"),
    dict(_ep, url="https://ejemplo.invalid/ficcion.s01e02.720p.mkv", idioma="CAST"),
    dict(_ep, url="https://ejemplo.invalid/ficcion.s01e02.CASTELLANO.2160p.mkv"),
    dict(_ep, url="https://ejemplo.invalid/ficcion.s01e02.HDCAM.Castellano.1080p.mkv"),
    dict(_ep, url="magnet:?xt=urn:btih:abc&dn=Ficcion.S01E02.CASTELLANO.2160p.HDR"),
    dict(_ep, episodio=3, url="https://ejemplo.invalid/ficcion.s01e03.mkv"),
    dict(_ep, episodio=1, url="https://ejemplo.invalid/ficcion.s01e01.CASTELLANO.1080p.mkv"),
], open(LISTA_SERIES, "w", encoding="utf-8"))

# ---------------------------------------------------------------- Kodi simulado
AJUSTES = {"tmdb_key": "clave-prueba", "lista_1": LISTA_JSON, "lista_2": LISTA_M3U, "lista_3": LISTA_SERIES,
           "cache_min": "60", "prov_archive_org": "false", "prov_listas": "true", "tdtchannels_activo": "false",
           "idioma_pref": "0", "calidad_max": "0", "solo_idioma": "false", "autoplay": "false", "inicio_plataforma": "false", "preguntado_idioma": "true"}
TMDB_FALSO = {
    "/movie/653": {"poster_path": "/nosferatu.jpg", "backdrop_path": "/nosferatu-fondo.jpg"},
    "/discover/movie": {"page": 1, "total_pages": 3, "results": [{"id": 1, "title": "Peli A", "release_date": "2001-01-01"}]},
    "/search/tv": {"page": 1, "total_pages": 1, "results": [
        {"id": 100, "name": "Ficción", "original_name": "Fiction", "first_air_date": "2020-01-01"}]},
    "/search/collection": {"results": [{"id": 10, "name": "Saga X"}]},
    "/collection/10": {"name": "Saga X", "parts": [{"id": 2, "title": "Parte 2", "release_date": "2005-01-01"},
                                                  {"id": 1, "title": "Parte 1", "release_date": "2001-01-01"}]},
    "/trending/tv/week": {"page": 1, "total_pages": 1, "results": [
        {"id": 100, "name": "Ficción", "original_name": "Fiction", "first_air_date": "2020-01-01"}]},
    "/tv/100": {"last_episode_to_air": {"season_number": 1, "episode_number": 2, "air_date": "2020-01-08"},
                "next_episode_to_air": {"season_number": 1, "episode_number": 3, "air_date": "2099-01-01"},
                "in_production": True, "poster_path": "/serie.jpg", "backdrop_path": "/fondo.jpg",
                "seasons": [{"season_number": 0, "name": "Especiales", "episode_count": 1},
                            {"season_number": 1, "name": "Temporada 1", "episode_count": 3}]},
    "/tv/100/season/1": {"episodes": [
        {"season_number": 1, "episode_number": 1, "name": "Piloto", "air_date": "2020-01-01", "runtime": 50},
        {"season_number": 1, "episode_number": 2, "name": "Dos", "air_date": "2020-01-08"},
        {"season_number": 1, "episode_number": 3, "name": "Tres", "air_date": "2099-01-01"}]},
}
REGISTRO = {"items": [], "resuelto": None, "avisos": [], "select": 0, "builtin": []}
PROPIEDADES = {}


class _Ventana:
    def __init__(self, *a): pass
    def setProperty(self, k, v): PROPIEDADES[k] = v
    def getProperty(self, k): return PROPIEDADES.get(k, "")
    def clearProperty(self, k): PROPIEDADES.pop(k, None)


class _Player:
    def __init__(self, *a): pass


LIS = []


class ListItem:
    def __init__(self, label="", label2="", path=""):
        self.label, self.path, self.props, self.menu = label, path, {}, []
        self.label2 = label2
        self.tag = _Tag()
        LIS.append(self)

    def setLabel(self, l): self.label = l
    def getLabel(self): return self.label

    def setArt(self, d): self.arte = d
    def getArt(self, k): return getattr(self, "arte", {}).get(k, "")
    def setProperty(self, k, v): self.props[k] = v
    def getProperty(self, k): return self.props.get(k, "")
    def addContextMenuItems(self, m): self.menu = m
    def getVideoInfoTag(self):
        return self.tag


class _Tag:
    def __init__(self):
        self.__dict__["datos"] = {}

    def __getattr__(self, nombre):  # acepta cualquier setXxx de InfoTagVideo y lo apunta
        if nombre == "getPlot":
            return lambda: self.datos.get("setPlot", ("",))[0]
        if nombre in ("getResumeTime", "getResumeTimeTotal"):
            return lambda: self.datos.get("setResumePoint", (0, 0))[nombre == "getResumeTimeTotal"]
        if nombre == "getPlayCount":
            return lambda: self.datos.get("setPlaycount", (0,))[0]
        if nombre == "getDuration":
            return lambda: self.datos.get("setDuration", (0,))[0]
        return lambda *a: self.datos.__setitem__(nombre, a)


def _mod(nombre, **attrs):
    m = types.ModuleType(nombre)
    m.__dict__.update(attrs)
    sys.modules[nombre] = m


def _seleccionar(titulo, opciones, **ajustes):
    if titulo == "Ya hay fuentes disponibles":
        return REGISTRO.get("fuentes_anticipadas", lambda: 1)()
    if opciones and isinstance(opciones[0], ListItem) and opciones[0].label.startswith(
            ("Reanudar desde ", "Volver a ver", "Reproducir desde el principio")):
        REGISTRO["confirmacion_capitulo"] = (titulo, opciones)
        return REGISTRO.get("confirmar_capitulo", 0)
    REGISTRO["selector"] = (titulo, opciones, ajustes)
    return REGISTRO["select"]


_mod("xbmc", LOGINFO=1, log=lambda m, l=0: print("   LOG", m),
     executebuiltin=lambda c: REGISTRO["builtin"].append(c), sleep=lambda ms: None, Player=_Player, getInfoLabel=lambda k: "", getSkinDir=lambda: "skin.estuary", getLanguage=lambda *a: "es", ISO_639_1=0, executeJSONRPC=lambda q: "{\"result\":true}",
     Monitor=lambda: types.SimpleNamespace(abortRequested=lambda: True, waitForAbort=lambda s: True), getCondVisibility=lambda c: False)
_mod("xbmcvfs", translatePath=lambda p: TMP)
_mod("xbmcaddon", Addon=lambda: types.SimpleNamespace(
    getSetting=lambda k: AJUSTES.get(k, ""), setSetting=lambda k, v: AJUSTES.__setitem__(k, v), getAddonInfo=lambda k: TMP, openSettings=lambda: None))
_mod("xbmcgui", ListItem=ListItem, NOTIFICATION_INFO=0, NOTIFICATION_WARNING=1, Window=_Ventana,
     DialogProgress=lambda: types.SimpleNamespace(create=lambda *a: None, close=lambda: None,
                                                 update=lambda *a: None, iscanceled=lambda: False),
     Dialog=lambda: types.SimpleNamespace(
         notification=lambda t, m, *a: REGISTRO["avisos"].append(m),
         ok=lambda t, m: REGISTRO.setdefault("dialogos", []).append((t, m)),
         textviewer=lambda t, m: REGISTRO.setdefault("dialogos", []).append((t, m)),
         input=lambda *a: REGISTRO.get("input", ""), contextmenu=lambda ops: (print("   MENÚ:", ops), REGISTRO.get("menu", 0))[1], select=_seleccionar))
_mod("xbmcplugin", SORT_METHOD_LABEL=1, SORT_METHOD_VIDEO_YEAR=2, SORT_METHOD_UNSORTED=0,
     addDirectoryItem=lambda h, u, li, isFolder=False: REGISTRO["items"].append((li.label, u)),
     addDirectoryItems=lambda h, its, n=0: REGISTRO["items"].extend((li.label, u) for u, li, _ in its),
     endOfDirectory=lambda h, succeeded=True, cacheToDisc=True: REGISTRO.__setitem__("fin", succeeded), setContent=lambda h, c: None,
     addSortMethod=lambda h, m: None,
     setResolvedUrl=lambda h, ok, li: (REGISTRO.__setitem__("resuelto", (ok, li.path)), REGISTRO.__setitem__("li", li)))


def abrir(consulta="", pedir_trakt=None, mostrar_guia=None, mostrar_inicio=None):
    REGISTRO.update(items=[], resuelto=None, avisos=[], selector=None, confirmacion_capitulo=None)
    del LIS[:]
    sys.argv = ["plugin://plugin.video.palantix/", "1", consulta]
    for m in [m for m in sys.modules if m.startswith("resources")]:
        del sys.modules[m]
    import resources.lib.tmdb as tm  # TMDB simulado (sin red ni clave real)
    tm.TMDB._get = lambda self, ruta, **p: TMDB_FALSO[ruta]
    if pedir_trakt:
        from resources.lib.trakt import Trakt
        Trakt._pedir = lambda self, metodo, ruta, cuerpo=None: pedir_trakt(metodo, ruta)
    if mostrar_guia:
        from resources.lib import cuadricula_tv
        cuadricula_tv.mostrar = mostrar_guia
    if mostrar_inicio:
        from resources.lib import inicio
        inicio.abrir = mostrar_inicio
    runpy.run_path(os.path.join(RAIZ, "main.py"), run_name="__main__")
    return REGISTRO


fallos = 0


def comprobar(nombre, cond):
    global fallos
    print(("OK    " if cond else "FALLO ") + nombre)
    fallos += 0 if cond else 1


from urllib.parse import urlencode  # noqa: E402

r = abrir("")
comprobar("menú principal incluye Cine libre y documentales",
          any(i[0] == "Cine libre y documentales" for i in r["items"]))
comprobar("menú principal ofrece TV, Deportes y TV internacional",
          any(titulo == "TV" and u.endswith("?accion=tv") for titulo, u in r["items"])
          and {"Deportes", "TV internacional"}.issubset({i[0] for i in r["items"]}))
r = abrir("?accion=deportes")
comprobar("Deportes ofrece agenda, canales y fuentes",
          [i[0] for i in r["items"]] == ["Canales en directo", "Hoy", "Eventos en directo", "Próximos eventos", "Detener reproducción", "Guía TV", "Cuadrícula de Palantix", "Mis fuentes"])
r = abrir("?accion=deportes_canales")
comprobar("Deportes incorpora Teledeporte", any(i[0] == "Teledeporte" for i in r["items"]))
cid = "a" * 40
consulta_ace = "?" + urlencode({"accion": "deportes_play", "u": "acestream://" + cid})
r = abrir(consulta_ace)
comprobar("Ace Stream sin Horus termina con un fallo controlado", r["resuelto"] == (False, ""))
visibilidad_original = sys.modules["xbmc"].getCondVisibility
addon_original = sys.modules["xbmcaddon"].Addon
try:
    kodi = sys.modules["xbmc"]
    condiciones_pvr = {"System.AddonIsEnabled(pvr.iptvsimple)"}
    kodi.getCondVisibility = lambda c: any(opcion in condiciones_pvr for opcion in c.split(" | "))
    r = abrir("?accion=deportes")
    comprobar("Deportes ofrece el acceso nativo con IPTV Simple habilitado",
              any(i[0] == "Cuadrícula de canales de Kodi" for i in r["items"]))
    r["builtin"].clear()
    r = abrir("?accion=deportes_cuadricula")
    comprobar("sin canales PVR se cierra la espera, se explica el requisito y se indica la guía propia",
              r["fin"] is False and "no tiene canales" in r["dialogos"][-1][1]
              and "Cuadrícula de Palantix" in r["dialogos"][-1][1] and not r["builtin"])
    condiciones_pvr = {"PVR.HasTVChannels"}
    r = abrir("?accion=deportes")
    comprobar("Deportes admite canales PVR de cualquier cliente",
              any(i[0] == "Cuadrícula de canales de Kodi" for i in r["items"]))
    r = abrir("?accion=deportes_cuadricula")
    comprobar("con canales PVR se abre la guía nativa",
              r["fin"] is False and r["builtin"][-1] == "ActivateWindow(TVGuide)")
finally:
    sys.modules["xbmc"].getCondVisibility = visibilidad_original

nombre_ace = "Horus"
ajustes_ace = []


def addon_simulado(addon_id=None):
    if addon_id == "script.module.horus":
        return types.SimpleNamespace(getAddonInfo=lambda clave: nombre_ace,
                                     openSettings=lambda: ajustes_ace.append(nombre_ace))
    return addon_original()


try:
    sys.modules["xbmc"].getCondVisibility = lambda c: c == "System.AddonIsEnabled(script.module.horus)"
    sys.modules["xbmcaddon"].Addon = addon_simulado
    r = abrir(consulta_ace)
    comprobar("Ace Stream delega en Horus",
              r["resuelto"] == (True, "plugin://script.module.horus?action=play&id=acestream%3A%2F%2F" + cid))
    r = abrir("?accion=deportes")
    comprobar("Horus original sin catálogo EKHorus", not any(i[0] == "Canales de EKHorus" for i in r["items"]))
    nombre_ace = "EKHorus"
    r = abrir("?accion=deportes")
    from ast import literal_eval
    from base64 import b64decode, b64encode
    from urllib.parse import unquote, urlsplit
    ruta = next((u for titulo, u in r["items"] if titulo == "Canales de EKHorus"), "")
    partes = urlsplit(ruta)
    comprobar("EKHorus abre su catálogo clásico", partes.netloc == "script.module.horus" and
              literal_eval(b64decode(unquote(partes.query)).decode()) == {"action": "catalogo", "clasico": 1})
    importar = next((u for titulo, u in r["items"] if titulo == "Importar canales de EKHorus"), "")
    comprobar("TV permite abrir el exportador oficial de EKHorus", "accion=tv_importar_ekhorus" in importar)
    r = abrir("?accion=tv_importar_ekhorus")
    destino = r["builtin"][-1][len("RunPlugin("):-1]
    comprobar("Importar canales de EKHorus delega en su diálogo de exportación",
              literal_eval(b64decode(unquote(urlsplit(destino).query)).decode()) == {"action": "tv_exportar"})
    r = abrir("?accion=deportes_fuentes")
    comprobar("Mis fuentes identifica la variante instalada", any(i[0] == "Configurar EKHorus" for i in r["items"]))
    abrir("?accion=deportes_horus")
    comprobar("Palantix abre los ajustes de EKHorus", ajustes_ace == ["EKHorus"])
    r = abrir(consulta_ace)
    comprobar("EKHorus recibe el enlace Ace Stream", r["resuelto"][0] and r["resuelto"][1].endswith(cid))
    from pathlib import Path
    from time import time
    from urllib.parse import quote
    epg_cache = Path(TMP, "cache")
    epg_cache.mkdir(exist_ok=True)
    hora = time()
    Path(epg_cache, "epg-doblem.json").write_text(json.dumps({
        "nombres": {"Teledeporte": ["Teledeporte HD"], "La 1 HD": ["La 1"]},
        "programas": {"Teledeporte": [[hora - 60, hora + 60, "Partido"]]},
    }), encoding="utf-8")
    exportacion = Path(TMP, "ekhorus.m3u")
    enlace = "plugin://script.module.horus/?" + quote(b64encode(
        repr({"action": "play", "infohash": cid, "motor": 1}).encode()))
    hash_local = "b" * 40
    ruta_local = "plugin://script.module.horus/?" + quote(b64encode(
        repr({"action": "play", "infohash": hash_local, "label": "Canal Costa 1080p **", "motor": 1}).encode()))
    catalogo_ekhorus = Path(TMP, "catalogo.json")
    catalogo_ekhorus.write_text(json.dumps({"canales": [{"infohash": hash_local, "paises": ["es"]}]}),
                                encoding="utf-8")
    exportacion.write_text("#EXTM3U\n#EXTINF:-1,Teledeporte HD\n" + enlace +
                           '\n#EXTINF:-1 group-title="España",Canal local\nhttps://ejemplo.invalid/local.m3u8\n'
                           '#EXTINF:-1 group-title="Chile, Noticias" tvg-country="CL",La 1 HD\n'
                           "https://ejemplo.invalid/chile.m3u8\n"
                           '#EXTINF:-1 group-title="España",ES | TVE 1 UHD\nhttps://ejemplo.invalid/tve.m3u8\n'
                           '#EXTINF:-1 group-title="Favoritos;Deportes",Canal Costa 1080p **\n' + ruta_local + "\n",
                           encoding="utf-8")
    vfs = sys.modules["xbmcvfs"]
    traducir = vfs.translatePath
    try:
        archivos_ekhorus = {"ekhorus.m3u": exportacion, "catalogo.json": catalogo_ekhorus}
        vfs.translatePath = lambda ruta: str(archivos_ekhorus.get(ruta.rsplit("/", 1)[-1], TMP))
        r = abrir("?accion=deportes_epg")
        teledeporte = [(titulo, u) for titulo, u in r["items"] if titulo.startswith("Teledeporte")]
        comprobar("Guía: EKHorus tiene prioridad para Teledeporte", len(teledeporte) == 1 and
                  "Partido" in teledeporte[0][0] and
                  literal_eval(b64decode(unquote(urlsplit(teledeporte[0][1]).query)).decode()) ==
                  {"action": "play", "infohash": cid, "origen": "tv", "motor": 1})
        comprobar("Guía: Madrid avisa que falta señal directa",
                  any(t.startswith("Real Madrid TV") and "Sin señal directa" in t and not u for t, u in r["items"]))
        comprobar("Guía: conserva el directo si no está exportado",
                  any(t.startswith("Esport3") and "deportes_play" in u for t, u in r["items"]))
        r = abrir("?accion=tv_internacional")
        comprobar("TV internacional agrupa y no mezcla los canales de España",
                  [titulo for titulo, _ in r["items"]] == ["Chile, Noticias (1)"])
        r = abrir("?" + urlencode({"accion": "tv_internacional", "grupo": "Chile, Noticias"}))
        comprobar("TV internacional deja elegir el canal del grupo",
                  len(r["items"]) == 1 and "chile.m3u8" in r["items"][0][1])

        def mostrar_guia(addon, canales, programas, hora, ocultar, seleccionar, logos=None, grupos=None):
            comprobar("TV entra directamente a la guía española y normaliza el nombre de La 1",
                      canales.get("La 1 HD", (None, None))[1] == "https://ejemplo.invalid/tve.m3u8"
                      and all("chile.m3u8" not in u for _, u in canales.values()))
            comprobar("TV conserva un canal español sin EPG ni país en el M3U usando el catálogo de EKHorus",
                      any(nombre == "Canal Costa 1080p **" and enlace == ruta_local
                          for nombre, enlace in canales.values()))
            canal, directo = next(v for v in canales.values() if v[0] == "Canal local")
            return not seleccionar(canal, directo, hora, hora + 100, "")

        abrir("?accion=tv", mostrar_guia=mostrar_guia)
        comprobar("TV permite reproducir una fila sin programación",
                  REGISTRO["builtin"][-1].startswith("PlayMedia(") and "local.m3u8" in REGISTRO["builtin"][-1])
    finally:
        vfs.translatePath = traducir

finally:
    sys.modules["xbmcaddon"].Addon = addon_original
    sys.modules["xbmc"].getCondVisibility = visibilidad_original
# Comprueba el diseño y la navegación con los controles de Kodi simulados.
from resources.lib import cuadricula_tv as cuadricula_real  # noqa: E402
importlib.reload(cuadricula_real)


class ControlGuia:
    def __init__(self, x, y, ancho, alto, etiqueta, **kwargs):
        self.x, self.y, self.ancho, self.etiqueta = x, y, ancho, etiqueta
        self.cambios_navegacion = 0

    def getId(self): return id(self)
    def getX(self): return self.x
    def getWidth(self): return self.ancho
    def setNavigation(self, *vecinos):
        self.vecinos = vecinos
        self.cambios_navegacion += 1
    def setLabel(self, etiqueta): self.etiqueta = etiqueta
    def setPosition(self, x, y): self.x, self.y = x, y
    def setVisible(self, visible): self.visible = visible


class VentanaGuia:
    def __init__(self, *args): self.renderizados = []
    def addControl(self, control): self.renderizados.append(control)
    def removeControls(self, controles):
        for control in controles:
            self.renderizados.remove(control)
    def setFocus(self, control): self.foco_actual = control
    def close(self): pass

    def doModal(self):
        self.onInit()
        etiquetas = [c.etiqueta for c in self.renderizados]
        comprobar("guía compacta: muestra once canales y un logotipo en la primera página",
                  "Canal 11" in etiquetas and "Canal 12" not in etiquetas
                  and "https://ejemplo.invalid/logo.png" in etiquetas)
        comprobar("guía compacta: abre con el foco en la primera fila, tras una cabecera corta",
                  self.foco_actual.y == cuadricula_real.INICIO_FILAS and self.foco_actual.vecinos)
        saliente = self.filas["1"]
        compartida = self.filas["6"]
        medio = compartida.navegables[0][1]
        controles_anteriores = set(self.renderizados)
        navegacion_anterior = medio.cambios_navegacion
        y_anterior = medio.y
        ultimo = next(c for c in self.renderizados if c.etiqueta == "Canal 11")
        self.onFocus(ultimo.getId())
        self.onFocus(ultimo.vecinos[1].getId())
        comprobar("guía: la flecha abajo al final desplaza una fila y mantiene el foco en los canales",
                  self.pagina == 1 and self.foco_actual.etiqueta == "Canal 12")
        comprobar("guía: bajar mueve las filas compartidas y solo cambia los controles del canal del borde",
                  medio.y == y_anterior - cuadricula_real.ALTO_FILA and compartida is self.filas["6"]
                  and medio.cambios_navegacion == navegacion_anterior and self.contador.etiqueta == "2–12 de 12 canales"
                  and controles_anteriores - set(self.renderizados) == {c for c, _, _ in saliente.controles}
                  and set(self.renderizados) - controles_anteriores == {c for c, _, _ in self.filas["12"].controles})
        ultimo = self.foco_actual
        self.onFocus(ultimo.vecinos[1].getId())
        comprobar("guía: el límite inferior mantiene visible y seleccionado el último canal",
                  self.pagina == 1 and self.foco_actual.etiqueta == "Canal 12")
        primero = next(c for c in self.renderizados if c.etiqueta == "Canal 2")
        self.onFocus(primero.getId())
        self.onFocus(primero.vecinos[0].getId())
        comprobar("guía: la flecha arriba al inicio recupera la fila anterior",
                  self.pagina == 0 and self.foco_actual.etiqueta == "Canal 1")
        comprobar("guía: subir conserva los controles y devuelve la fila a su posición",
                  compartida is self.filas["6"] and medio.y == y_anterior)
        self.onAction(types.SimpleNamespace(getId=lambda: 105))
        comprobar("guía: la rueda del ratón desplaza los canales",
                  self.pagina == 1 and self.foco_actual.etiqueta == "Canal 12")
        self.onAction(types.SimpleNamespace(getId=lambda: 104))
        self.onAction(types.SimpleNamespace(getId=lambda: 6))
        comprobar("guía compacta: el avance de página lleva a los canales restantes",
                  "Canal 12" in [c.etiqueta for c in self.renderizados]
                  and "Canal 1" not in [c.etiqueta for c in self.renderizados])
        cabecera = self.botones[:]
        anterior = self.filas["6"]
        self.onClick(cabecera[1].getId())
        comprobar("guía: al cambiar de horario se renuevan los programas y se mantiene la cabecera",
                  self.filas["6"] is not anterior and self.botones == cabecera and self.foco_actual is cabecera[1]
                  and not self.marca_cabecera.visible)

        opcion = next(c for c in self.renderizados if c.etiqueta == "Grupos")
        REGISTRO["select"] = 1
        try:
            self.onClick(opcion.getId())
        finally:
            REGISTRO["select"] = 0
        etiquetas = [c.etiqueta for c in self.renderizados]
        comprobar("guía: el selector de grupos filtra la cuadrícula y vuelve a la primera página",
                  "Canal 12" in etiquetas and "Canal 1" not in etiquetas and self.pagina == 0)


with patch.multiple(sys.modules["xbmcgui"], create=True, WindowXMLDialog=VentanaGuia,
                    ControlButton=ControlGuia, ControlLabel=ControlGuia, ControlImage=ControlGuia):
    cuadricula_real.mostrar(addon_original(), {str(n): ("Canal %d" % n, "https://ejemplo.invalid/tv") for n in range(1, 13)},
                            {}, time(), False, lambda *args: True, logos={"1": "https://ejemplo.invalid/logo.png"},
                            grupos={"1": "Regional", "12": "Generalistas"})

# Los tres recursos de TDTChannels se prueban por las rutas públicas del complemento.
from datetime import datetime, timezone  # noqa: E402
from gzip import compress  # noqa: E402
from io import BytesIO  # noqa: E402

tdt_lista = (
    '#EXTM3U\n#EXTINF:-1 tvg-id="La1.TV" group-title="Generalistas",La 1\nhttps://ejemplo.invalid/la1.m3u8\n'
    '#EXTINF:-1 group-title="Regional",Canal comarcal\nhttps://ejemplo.invalid/comarca.m3u8\n'
    '#EXTINF:-1 tvg-id="Mundo.TV" group-title="Int. Europa",Canal europeo\nhttps://ejemplo.invalid/europa.m3u8\n'
).encode()
tdt_radio_lista = (
    '#EXTM3U\n#EXTINF:-1 tvg-id="A.Radio" group-title="Radio_Populares",Emisora A\nhttps://ejemplo.invalid/a.aac\n'
    '#EXTINF:-1 tvg-id="A.Radio" group-title="Radio_Populares",Emisora A\nhttps://ejemplo.invalid/a.mp3\n'
).encode()
hora_programa = lambda instante: datetime.fromtimestamp(instante, timezone.utc).strftime("%Y%m%d%H%M%S +0000")
tdt_xml = compress(('<tv><channel id="La1.TV"><display-name>La1.TV</display-name></channel>'
                    '<programme channel="La1.TV" start="%s" stop="%s"><title>Programa de TDT</title></programme></tv>'
                    % (hora_programa(time() - 60), hora_programa(time() + 3600))).encode())
tdt_peticiones = []


def abrir_tdt(origen, timeout):
    ruta = getattr(origen, "full_url", origen)
    tdt_peticiones.append(ruta)
    recursos = {"https://www.tdtchannels.com/lists/tv.m3u8": tdt_lista,
                "https://www.tdtchannels.com/lists/radio.m3u8": tdt_radio_lista,
                "https://www.tdtchannels.com/epg/TV.xml.gz": tdt_xml}
    return BytesIO(recursos[ruta])


try:
    AJUSTES["tdtchannels_activo"] = "true"
    with patch("urllib.request.urlopen", side_effect=abrir_tdt):
        r = abrir("?accion=deportes_epg")
        comprobar("TDTChannels: la guía enlaza por tvg-id y combina programación dobleM",
                  any(t.startswith("La 1") and "Programa de TDT" in t and "la1.m3u8" in u for t, u in r["items"])
                  and any(t.startswith("Teledeporte") and "Partido" in t for t, _ in r["items"]))
        comprobar("TDTChannels: conserva los canales nacionales sin ficha de programación",
                  any("Canal comarcal" in t and "Sin programación" in t and "comarca.m3u8" in u for t, u in r["items"]))
        r = abrir("?accion=tv_internacional")
        comprobar("TDTChannels: los canales internacionales quedan en su grupo",
                  any(t == "Int. Europa (1)" for t, _ in r["items"]))
        r = abrir("?accion=radio_tdt")
        comprobar("Radio: muestra los grupos y agrupa señales duplicadas de la misma emisora",
                  [t for t, _ in r["items"]] == ["Populares (1)"])
        r = abrir("?accion=radio_tdt&grupo=Populares")
        comprobar("Radio: se puede seleccionar una señal directa de la emisora",
                  len(r["items"]) == 1 and "a.aac" in r["items"][0][1] and LIS[0].props["IsPlayable"] == "true")
        comprobar("TDTChannels: sólo descarga una vez cada recurso durante la sesión de prueba",
                  len(tdt_peticiones) == len(set(tdt_peticiones)) == 3)
finally:
    AJUSTES["tdtchannels_activo"] = "false"

from threading import Event  # noqa: E402
from resources.lib import tv as tv_prueba  # noqa: E402

liberar_fuente = Event()
try:
    resultados = tv_prueba.recoger_fuentes({"lista": lambda: ["Canal local"],
                                            "epg": lambda: liberar_fuente.wait(10)},
                                           lambda: False, espera=0.15)
    comprobar("TV: una guía remota pendiente no impide devolver los canales disponibles",
              resultados == {"lista": ["Canal local"]} and not liberar_fuente.is_set())
finally:
    liberar_fuente.set()

with patch.object(sys.modules["xbmcgui"], "DialogProgress",
                  return_value=types.SimpleNamespace(create=lambda *a: None, close=lambda: None,
                                                     iscanceled=lambda: True)):
    llamadas_guia = []
    abrir("?accion=tv", mostrar_guia=lambda *a, **k: llamadas_guia.append(True))
    comprobar("TV: cancelar la espera vuelve al menú sin abrir la cuadrícula", not llamadas_guia)

r = abrir("?accion=cine_libre")
comprobar("cine libre: muestra categorías", any(i[0] == "Documentales" for i in r["items"]))
r = abrir("?accion=cine_libre&g=Documentales")
comprobar("cine libre: muestra el documental con reproducción directa",
          any("The Eagle Has Landed" in i[0] and "accion=reproducir_directo" in i[1] for i in r["items"]))

r = abrir("?accion=listas")
etiquetas_ = [i[0] for i in r["items"]]
comprobar("Mis listas: «Añadir», las 3 listas (pasadas desde Ajustes) con su nº de títulos y la ayuda",
          len(etiquetas_) == 6 and "Instalar Condemor" in etiquetas_ and "Añadir una lista" in etiquetas_[0] and "2 títulos" in etiquetas_[1]
          and "1 título" in etiquetas_[2] and "Qué dirección" in etiquetas_[-1])
comprobar("Mis listas: las casillas antiguas de Ajustes quedan vacías tras pasarlas", AJUSTES.get("lista_1") == "")

kodi = sys.modules["xbmc"]
vfs = sys.modules["xbmcvfs"]
with patch.dict(REGISTRO, {"select": 1}), \
        patch.object(kodi, "getCondVisibility", lambda c: c == "System.Platform.Android"), \
        patch.object(vfs, "exists", lambda u: u == "androidapp://sources/apps/ch.protonvpn.android.png", create=True):
    PROPIEDADES["palantix.vpn"] = "verde"
    r = abrir("?accion=vpn")
    comprobar("VPN: abrir Proton borra el resultado anterior",
              r["builtin"][-1] == "StartAndroidActivity(ch.protonvpn.android)" and "palantix.vpn" not in PROPIEDADES)
with patch.dict(REGISTRO, {"select": 2}), \
        patch.object(kodi, "getCondVisibility", lambda c: c == "System.Platform.Android"), \
        patch.object(vfs, "exists", lambda u: False, create=True):
    r = abrir("?accion=vpn")
    comprobar("VPN: instala desde Google Play si falta la app",
              "market://details?id=ch.protonvpn.android" in r["builtin"][-1])
from resources.lib import vpn as vpn_prueba  # noqa: E402
with patch.dict(REGISTRO, {"select": 0}), \
        patch.object(kodi, "getCondVisibility", lambda c: c == "System.Platform.Android"), \
        patch.object(vfs, "exists", lambda u: True, create=True), \
        patch.object(vpn_prueba, "estado", return_value="verde"):
    vpn_prueba.gestionar()
    comprobar("VPN: la comprobación manual actualiza el indicador y programa su caducidad",
              PROPIEDADES.get("palantix.vpn") == "verde"
              and "ClearProperty(palantix.vpn,10000),00:01:00" in REGISTRO["builtin"][-1])
    PROPIEDADES.pop("palantix.vpn", None)

catalogo_actualizacion = b'<addons><addon id="plugin.video.palantix" version="9.0.0"/></addons>'
addon_actualizacion = sys.modules["xbmcaddon"].Addon()
addon_actualizacion.getAddonInfo = lambda clave: "0.6.61" if clave == "version" else TMP
with patch.object(kodi, "getCondVisibility", lambda c: c == "System.Platform.Android"), \
        patch.object(sys.modules["xbmcaddon"], "Addon", return_value=addon_actualizacion), \
        patch("urllib.request.urlopen", return_value=BytesIO(catalogo_actualizacion)):
    antes = len(REGISTRO["builtin"])
    r = abrir("?accion=actualizar")
    comprobar("Android: una versión nueva se instala desde la ficha de Kodi",
              "Pulsa Actualizar o Versiones" in r["dialogos"][-1][1]
              and "UpdateAddonRepos" not in r["builtin"][antes:])


r = abrir("?accion=mi_espacio")
comprobar("Mi espacio conserva historial, favoritas y listas", {"Historial de vistos", "Favoritas", "Mis listas"} <= {i[0] for i in r["items"]})
with patch.dict(AJUSTES, {"tdtchannels_activo": "true"}):
    r = abrir("?accion=tv_y_deportes")
    comprobar("TV y deportes conserva guía, deportes y radio",
              {"Guía TV", "Deportes", "TV internacional", "Radio"} <= {i[0] for i in r["items"]})
kodi = sys.modules["xbmc"]
condemor_id = "plugin.video.condemor"
repo_condemor_id = "repository.palantix.condemor"
activos_condemor = set()
instalados_condemor = set()
comandos_condemor = []
aceptar_repo_condemor = True


def rpc_condemor(peticion):
    datos = json.loads(peticion)
    if datos["method"] == "Addons.GetAddonDetails":
        addon_id = datos["params"]["addonid"]
        resultado = {"addon": {"addonid": addon_id}} if addon_id in instalados_condemor else {}
    else:
        disponibles = [repo_condemor_id]
        if activos_condemor.intersection({repo_condemor_id, "repository.condemor"}):
            disponibles.append(condemor_id)
        resultado = {"addons": [{"addonid": addon_id} for addon_id in disponibles]}
    return json.dumps({"result": resultado})


def comando_condemor(comando, bloqueante=False):
    comandos_condemor.append(comando)
    if comando.startswith(("InstallAddon(", "EnableAddon(")):
        addon_id = comando.partition("(")[2][:-1]
        if addon_id != repo_condemor_id or aceptar_repo_condemor:
            activos_condemor.add(addon_id)
            instalados_condemor.add(addon_id)


with patch.object(kodi, "getCondVisibility", lambda c: c.partition("(")[2][:-1] in activos_condemor), \
        patch.object(kodi, "executeJSONRPC", rpc_condemor), patch.object(kodi, "executebuiltin", comando_condemor):
    aceptar_repo_condemor = False
    abrir("?accion=abrir_condemor")
    comprobar("Condemor: cancelar la fuente detiene la instalación",
              comandos_condemor == ["InstallAddon(repository.palantix.condemor)"])
    comandos_condemor.clear()
    aceptar_repo_condemor = True
    abrir("?accion=abrir_condemor")
    destino_condemor = "ActivateWindow(Videos,plugin://plugin.video.condemor/,return)"
    comprobar("Condemor: instala la fuente, luego el addon y lo abre en Kodi",
              comandos_condemor == ["InstallAddon(repository.palantix.condemor)",
                                     "InstallAddon(plugin.video.condemor)", destino_condemor])
    comandos_condemor.clear()
    abrir("?accion=abrir_condemor")
    comprobar("Condemor instalado se abre sin reinstalar", comandos_condemor == [destino_condemor])
    comandos_condemor.clear()
    activos_condemor.remove(condemor_id)
    abrir("?accion=abrir_condemor")
    comprobar("Condemor instalado pero desactivado se puede habilitar",
              comandos_condemor == ["EnableAddon(plugin.video.condemor)", destino_condemor])
    comandos_condemor.clear()
    activos_condemor.clear()
    instalados_condemor.clear()
    activos_condemor.add("repository.condemor")
    abrir("?accion=abrir_condemor")
    comprobar("Condemor usa el repositorio original si ya está activo",
              comandos_condemor == ["InstallAddon(plugin.video.condemor)", destino_condemor])

r = abrir("?accion=listas&n=1")
comprobar("lista JSON agrupada (Todas + Comedia + Terror)", [i[0] for i in r["items"]] == ["[Todas] (2)", "Comedia (1)", "Terror (1)"])

r = abrir("?accion=listas&n=1&g=Terror")
comprobar("grupo Terror con Nosferatu y su etiqueta en color", r["items"] and r["items"][0][0] == "Nosferatu (1922)  [COLOR gold][720p][/COLOR]")
r = abrir("?" + r["items"][0][1].partition("?")[2])
comprobar("reproducción desde Mis listas usa el enlace del título elegido",
          r["resuelto"] == (True, "https://ejemplo.invalid/nosferatu.mp4"))
AJUSTES["mostrar_etiquetas"] = "false"
r = abrir("?accion=listas&n=1&g=Terror")
comprobar("etiquetas en títulos se pueden ocultar", r["items"][0][0] == "Nosferatu (1922)")
AJUSTES["mostrar_etiquetas"] = "true"

r = abrir("?accion=listas&n=2")
comprobar("lista M3U: título y año separados", r["items"] and r["items"][0][0] == "The General (1926)")

r = abrir("?" + urlencode({"accion": "reproducir_directo", "u": "https://ejemplo.invalid/kid.mp4"}))
comprobar("reproducción directa desde lista", r["resuelto"] == (True, "https://ejemplo.invalid/kid.mp4"))

REGISTRO["select"] = -1
r = abrir("?" + urlencode({"accion": "reproducir", "id": 653, "titulo": "Nosferatu", "anio": "1922"}))
comprobar("sin reproducción automática, una sola fuente requiere confirmación",
          r["resuelto"] == (False, ""))
REGISTRO["select"] = 0
r = abrir("?" + urlencode({"accion": "reproducir", "id": 653, "titulo": "Nosferatu", "anio": "1922"}))
comprobar("ficha TMDB encuentra su fuente en la lista por tmdb_id", r["resuelto"] == (True, "https://ejemplo.invalid/nosferatu.mp4"))
_, opciones, ajustes = r["selector"]
comprobar("el selector abre la vista detallada y muestra el idioma desconocido en primera línea",
          ajustes == {"useDetails": True} and
          opciones[0].label == "Idioma sin indicar · 720p · MP4" and
          "Nosferatu" in opciones[0].label2)

r = abrir("?" + urlencode({"accion": "reproducir", "id": 961, "titulo": "El maquinista de la General",
                          "original": "The General", "anio": "1926"}))
comprobar("ficha TMDB encuentra fuente en la M3U por título original", r["resuelto"] == (True, "https://ejemplo.invalid/general.mp4"))

r = abrir("?" + urlencode({"accion": "reproducir", "id": 1, "titulo": "No existe", "anio": "2001"}))
comprobar("sin fuentes: avisa y no reproduce", r["resuelto"] == (False, "") and r["avisos"])

r = abrir("?" + urlencode({"accion": "fav_poner", "id": 653, "datos": json.dumps(
    {"id": 653, "title": "Nosferatu", "release_date": "1922-03-04", "poster_path": "/x.jpg"})}))
r = abrir("?accion=favoritas")
comprobar("favorita guardada y listada", r["items"] and r["items"][0][0] == "Nosferatu (1922)")
r = abrir("?" + urlencode({"accion": "fav_quitar", "id": 653, "datos": "{}"}))
r = abrir("?accion=favoritas")
comprobar("favorita quitada", r["items"] == [])

# ---------------------------------------------------------------- series
r = abrir("?accion=m_series")
comprobar("menú Series integra seguimiento, novedades y exploración de géneros",
          r["items"][0][0] == "Series en seguimiento"
          and {"Capítulos recientes", "Novedades", "Explorar géneros"}.issubset({t for t, _ in r["items"]}))
r = abrir("?accion=s_novedades")
comprobar("Novedades de series ofrece estrenos y nuevos capítulos", [t for t, _ in r["items"]] ==
          ["Series de estreno", "Capítulos recientes"])
r = abrir("?accion=m_peliculas")
comprobar("menú Películas con Novedades en streaming",
          len(r["items"]) == 8 and any(i[0] == "Novedades en streaming" for i in r["items"]))
REGISTRO["builtin"] = []
with patch.object(sys.modules["xbmc"], "getCondVisibility", side_effect=lambda cond: cond == "Player.HasVideo"):
    abrir("?accion=volver_video")
comprobar("volver al vídeo abre pantalla completa sin iniciar otra reproducción",
          REGISTRO["builtin"] == ["ActivateWindow(fullscreenvideo)"])
REGISTRO["builtin"] = []
r = abrir("?accion=volver_video")
comprobar("volver al vídeo avisa si no hay ninguna reproducción",
          not REGISTRO["builtin"] and "No hay ningún vídeo en reproducción" in r["avisos"])
r = abrir("?accion=anios&destino=anio")
comprobar("por año: empieza por el año actual", r["items"][0][0] == __import__("time").strftime("%Y"))
r = abrir("?accion=anio&a=2001")
comprobar("listado de un año con página siguiente", r["items"][0][0] == "Peli A (2001)" and "Página siguiente (2)" in r["items"][-1][0])
AJUSTES["paginas"] = "2"  # 60 por pantalla = 3 páginas de TMDB
r = abrir("?accion=anio&a=2001")
comprobar("60 por pantalla junta 3 páginas y no ofrece más (TMDB tiene 3)",
          len(r["items"]) == 4 and r["items"][-1][0].startswith("Orden · "))
AJUSTES["paginas"] = "0"
r = abrir("?accion=sagas")
comprobar("menú de sagas con buscador y sagas conocidas", r["items"][0][0].startswith("[B]Buscar") and len(r["items"]) > 10)
r = abrir("?accion=sagas_buscar&q=Saga")
comprobar("buscar saga", r["items"] == [("Saga X", r["items"][0][1])] and "accion=saga" in r["items"][0][1])
r = abrir("?accion=saga&id=10")
comprobar("saga en orden de estreno", [i[0] for i in r["items"]][:2] == ["Parte 1 (2001)", "Parte 2 (2005)"])
r = abrir("?accion=saga&id=10&orden=nuevo")
comprobar("saga permite invertir el orden de estreno", [i[0] for i in r["items"]][:2] == ["Parte 2 (2005)", "Parte 1 (2001)"])
r = abrir("?accion=orden_resultados&listado=anio&a=2001&orden=titulo&page=2")
comprobar("menú clásico de ordenación conserva la página actual y el año",
          any(t == "✓ Título A–Z" and "page=2" in u and "a=2001" in u for t, u in r["items"]))
r = abrir("?accion=s_buscar&q=Ficci%C3%B3n")
r = abrir("?accion=s_buscar")
comprobar("búsquedas recientes recordadas", [i[0] for i in r["items"]][:2] == ["[B]Nueva búsqueda...[/B]", "Ficción"])
r = abrir("?accion=s_tendencias")
comprobar("tendencias de series", r["items"] and r["items"][0][0] == "Ficción (2020)")
r = abrir("?" + urlencode({"accion": "temporadas", "id": 100, "titulo": "Ficción", "original": "Fiction", "anio": "2020"}))
comprobar("temporadas con Especiales al final", [i[0] for i in r["items"]] == ["Temporada 1 (3 capítulos)", "Especiales (1 capítulos)"])
r = abrir("?" + urlencode({"accion": "capitulos", "id": 100, "s": 1, "titulo": "Ficción", "original": "Fiction", "anio": "2020"}))
comprobar("capítulos numerados y el futuro en gris", r["items"][1][0] == "1x02. Dos" and "sale el 01-01-2099" in r["items"][2][0])

EP = "?" + urlencode({"accion": "reproducir", "tipo": "episodio", "id": 100, "titulo": "Ficción", "anio": "2020", "s": 1, "e": 2})
REGISTRO["select"] = 1  # el usuario elige la 2ª del selector (la 1ª es el magnet)
r = abrir(EP)
comprobar("capítulo: selector ordenado y reproduce la elegida",
          r["resuelto"] == (True, "https://ejemplo.invalid/ficcion.s01e02.CASTELLANO.2160p.mkv"))


def fuente_sin_respuesta(*args, **kwargs):
    raise TimeoutError()


with patch.dict(AJUSTES, {"prov_stremio": "true", "stremio_1": "https://ejemplo.invalid/manifest.json",
                         "prov_listas": "false"}), patch.dict(TMDB_FALSO, {"/tv/100/external_ids": {"imdb_id": "tt100"}}):
    with patch("urllib.request.build_opener",
               return_value=types.SimpleNamespace(open=fuente_sin_respuesta)):
        r = abrir(EP)
    titulo_error, detalle_error = r["dialogos"][-1]
    comprobar("capítulo: si un proveedor agota el tiempo, muestra el motivo completo y no reproduce",
              r["resuelto"][0] is False and titulo_error == "Búsqueda incompleta"
              and "Stremio 1 · manifiesto: tiempo de espera agotado" in detalle_error and "1x02" in detalle_error)

    def manifiesto_o_espera(req, **kwargs):
        if req.full_url.endswith("/manifest.json"):
            return BytesIO(b'{"name":"Prueba","resources":["stream"],"types":["series"]}')
        raise TimeoutError()

    with patch("urllib.request.build_opener",
               return_value=types.SimpleNamespace(open=manifiesto_o_espera)):
        r = abrir(EP)
    comprobar("capítulo: diferencia un fallo del manifiesto de un fallo al buscar el capítulo",
              "Stremio 1 · consulta del capítulo: tiempo de espera agotado" in r["dialogos"][-1][1])

    def manifiesto_o_lista_vacia(req, **kwargs):
        if req.full_url.endswith("/manifest.json"):
            return BytesIO(b'{"name":"Prueba","resources":["stream"],"types":["series"]}')
        return BytesIO(b'{"streams":[]}')

    with patch("urllib.request.build_opener",
               return_value=types.SimpleNamespace(open=manifiesto_o_lista_vacia)):
        r = abrir(EP)
    comprobar("capítulo: una respuesta vacía se distingue de un fallo de conexión",
              r["dialogos"][-1][0] == "Sin fuentes compatibles"
              and "Stremio 1 · respondió sin enlaces compatibles" in r["dialogos"][-1][1])

terminar_fuente = Event()
manifiesto_prueba = b'{"name":"Respaldo","resources":["stream"],"types":["series"]}'
fuente_rapida = b'{"streams":[{"name":"1080p","title":"Castellano","url":"https://ejemplo.invalid/rapida.mp4"}]}'
fuente_lenta = b'{"streams":[{"name":"4K","title":"Castellano","url":"https://ejemplo.invalid/lenta.mp4"}]}'


def abrir_fuentes_prueba(req, **kwargs):
    if req.full_url.endswith("/manifest.json"):
        return BytesIO(manifiesto_prueba)
    if "lento.invalid" in req.full_url:
        terminar_fuente.wait(3)
        return BytesIO(fuente_lenta)
    return BytesIO(fuente_rapida)


def esperar_todas():
    terminar_fuente.set()
    return 1


with patch.dict(AJUSTES, {"prov_stremio": "true", "stremio_1": "https://lento.invalid/manifest.json",
                         "stremio_8": "https://rapido.invalid/manifest.json",
                         "stremio_9": "https://rapido.invalid/manifest.json", "prov_listas": "false"}), \
        patch.dict(TMDB_FALSO, {"/tv/100/external_ids": {"imdb_id": "tt100"}}), \
        patch("urllib.request.build_opener", return_value=types.SimpleNamespace(open=abrir_fuentes_prueba)):
    try:
        with patch.dict(REGISTRO, {"fuentes_anticipadas": lambda: 0, "select": 0}):
            r = abrir(EP)
            comprobar("capítulo: un manifiesto adicional puede responder mientras la primera fuente sigue esperando",
                      r["resuelto"] == (True, "https://ejemplo.invalid/rapida.mp4")
                      and "Resultados parciales" in r["selector"][0] and not terminar_fuente.is_set())
    finally:
        terminar_fuente.set()
    # Usa una fuente lenta distinta en la segunda búsqueda y libera ambas solicitudes.
    terminar_fuente = Event()
    try:
        with patch.dict(REGISTRO, {"fuentes_anticipadas": esperar_todas, "select": 0}):
            r = abrir(EP)
            comprobar("capítulo: esperar conserva las dos fuentes sin duplicar manifiestos y respeta la calidad",
                      r["resuelto"] == (True, "https://ejemplo.invalid/lenta.mp4")
                      and len(r["selector"][1]) == 2 and "Resultados parciales" not in r["selector"][0])
    finally:
        terminar_fuente.set()
    terminar_fuente = Event()
    datos_rapidos = fuente_rapida
    fuente_rapida = fuente_rapida.replace(b"1080p", b"4K").replace(b"Castellano", b"Multi")
    datos_lentos = fuente_lenta
    fuente_lenta = fuente_lenta.replace(b"4K", b"720p")
    try:
        with patch.dict(AJUSTES, {"orden_fuentes": "1"}), \
                patch.dict(REGISTRO, {"fuentes_anticipadas": lambda: 0, "select": 0}):
            r = abrir(EP)
            comprobar("capítulo: espera al proveedor en español y lo pone primero aunque Multi llegue antes en 4K",
                      r["resuelto"] == (True, "https://ejemplo.invalid/lenta.mp4")
                      and "Resultados parciales" not in r["selector"][0]
                      and r["selector"][1][0].label == "Castellano anunciado · 720p · MP4")
    finally:
        terminar_fuente.set()
        fuente_rapida, fuente_lenta = datos_rapidos, datos_lentos

with patch.dict(AJUSTES, {"stremio_9": "https://privado.invalid/configuracion/manifest.json"}), \
        patch("urllib.request.build_opener",
              return_value=types.SimpleNamespace(open=lambda req, **_: BytesIO(manifiesto_prueba))):
    r = abrir("?accion=comprobar_manifiestos")
    titulo, diagnostico = r["dialogos"][-1]
    comprobar("ajustes: el diagnóstico incluye la última casilla y oculta sus datos privados",
              titulo == "Fuentes de Stremio" and "Fuente 9 · Manifiesto accesible" in diagnostico
              and "Fuente 8 · Sin configurar" in diagnostico and "privado.invalid" not in diagnostico)

r = abrir(EP)
titulo_selector, opciones, _ = r["selector"]
identidad, confirmacion = r["confirmacion_capitulo"]
comprobar("capítulo: identifica la serie, el número, el título y el estado antes de listar las fuentes",
          identidad == "1x02 · Ficción" and confirmacion[0].label2 == "Dos · Pendiente"
          and titulo_selector.startswith("1x02 · Ficción · Pendiente"))
comprobar("la primera línea de las opciones distingue castellano y latino",
          opciones[1].label == "Castellano anunciado · 4K · MKV" and
          any(op.label == "Latino anunciado · 1080p · MKV" for op in opciones))
from resources.lib import progreso as progreso_capitulos  # noqa: E402
en_curso = {"tipo": "episodio", "tmdb": 100, "s": 1, "e": 2, "titulo": "Ficción"}
progreso_capitulos.apuntar(TMP, en_curso, 170, 2700)
with patch.dict(REGISTRO, {"confirmar_capitulo": 0, "select": 1}):
    r = abrir(EP)
    li = r["li"]
    comprobar("capítulo: reanudar en 2:50 entrega el punto y la duración al marcador nativo de Kodi",
              r["resuelto"][0] and li.tag.datos.get("setResumePoint") == (170.0, 2700.0)
              and li.tag.datos.get("setEpisode") == (2,)
              and "Desde 2:50" in r["selector"][0]
              and r["confirmacion_capitulo"][1][0].label == "Reanudar desde 2:50")
    repetir = json.loads(PROPIEDADES["palantix.meta"])["reintento"]
    _, _, consulta_reintento = repetir.partition("?")
    r = abrir("?" + consulta_reintento)
    comprobar("capítulo: otra fuente conserva la elección de reanudar",
              r["resuelto"][0] and r["li"].tag.datos.get("setResumePoint") == (170.0, 2700.0)
              and r["confirmacion_capitulo"] is None)
with patch.dict(REGISTRO, {"confirmar_capitulo": 1, "select": 1}):
    r = abrir(EP)
    comprobar("capítulo: empezar desde cero sustituye el marcador anterior",
              r["resuelto"][0] and r["li"].tag.datos.get("setResumePoint") == (0.0, 2700.0))
    r = abrir(EP + "&desde_cero=1")
    comprobar("capítulo: la elección del menú se aplica sin volver a preguntar",
              r["resuelto"][0] and r["confirmacion_capitulo"] is None
              and r["li"].tag.datos.get("setResumePoint") == (0.0, 2700.0))
    r = abrir(EP + "&continuar=1")
    comprobar("capítulo: reanudar desde el menú conserva el minuto sin volver a preguntar",
              r["resuelto"][0] and r["confirmacion_capitulo"] is None
              and r["li"].tag.datos.get("setResumePoint") == (170.0, 2700.0))
r = abrir("?accion=capitulos&id=100&s=1&titulo=Ficción")
comprobar("capítulo: el listado nativo muestra el estado y evita el diálogo de Kodi",
          "A medias" in r["items"][1][0] and LIS[1].tag.datos.get("setResumePoint") == (0.0, 2700.0)
          and any(comando.endswith(",noresume)") for etiqueta, comando in LIS[1].menu if etiqueta == "Elegir fuente"))
with patch.dict(REGISTRO, {"confirmar_capitulo": -1}):
    r = abrir(EP)
    comprobar("capítulo: cancelar la identificación no abre el selector ni reproduce",
              r["resuelto"][0] is False and r["selector"] is None)
with patch.dict(AJUSTES, {"series_sin_destripes": "true"}), patch.dict(REGISTRO, {"select": 1}):
    r = abrir(EP + "&capitulo=Dos")
    comprobar("capítulo: la confirmación respeta la opción sin destripes",
              r["confirmacion_capitulo"][1][0].label2 == "A medias")
progreso_capitulos.quitar(TMP, progreso_capitulos.clave(en_curso))
REGISTRO["select"] = 0
from resources.lib import etiquetas as et  # noqa: E402
from resources.lib.providers import ListaURL as LU, Peli as P  # noqa: E402
from resources.lib.providers.stremio import Stremio  # noqa: E402
fuente_stream = Stremio._fuente({
    "name": "4K",
    "description": "Película de ejemplo con un nombre largo que precede a los datos de audio [ES]\n19.33 GB",
    "url": "https://ejemplo.invalid/video.mkv",
}, "Proveedor de prueba")
comprobar("idioma y tamaño de Stremio se extraen aunque estén al final de la descripción",
          et.resumen_fuente(fuente_stream, et.analizar(fuente_stream.etiqueta)) == "Español anunciado · 4K · MKV · 19.33 GB")
pruebas_idioma = (
    ({"description": "MULTI 4K\nAudio: English, French\nSubtitles: Spanish, German"}, False),
    ({"title": "Multi 4K Spanish Subs", "url": "https://ejemplo.invalid/video.mkv?language=spanish"}, False),
    ({"title": "English · No Spanish audio"}, False),
    ({"description": "Audio: English + 🇪🇸\nSubtitles: French"}, True),
    ({"description": "Audio: English", "title": "1080p · es_MX"}, True),
    ({"description": "1080p\nAudio: ES"}, True),
)
for datos, anunciado in pruebas_idioma:
    bruto = {"url": "https://ejemplo.invalid/video.mkv", **datos}
    fuente = Stremio._fuente(bruto, "Proveedor de prueba")
    analisis = et.ordenar([fuente], idioma="CAST")[0][1]
    comprobar("audio anunciado en Stremio: " + repr(datos), et.en_espanol(analisis) == anunciado)
from resources.lib.audio import pista_preferida  # noqa: E402
comprobar("audio: si falta la variante favorita, usa la otra pista española antes que el inglés",
          pista_preferida([{"index": 0, "language": "en"}, {"index": 1, "language": "es-es"}],
                          ("LAT",), 0) == 1)
fu = LU([LISTA_SERIES]).buscar(P("Ficción", tmdb_id=100, tipo="episodio", temporada=1, episodio=2))
orden = [f.url.rsplit("/", 1)[-1] for f, _ in et.ordenar(fu, idioma="CAST")]
print("   orden CAST:", orden)
comprobar("orden CAST: 4K HDR, 4K, 720p, latino, CAM", len(orden) == 5 and "HDR" in orden[0] and "2160p" in orden[1]
          and "720p" in orden[2] and "LATINO" in orden[3] and "HDCAM" in orden[4])
orden = [f.url for f, _ in et.ordenar(fu, idioma="LAT", calidad_max="1080p")]
comprobar("preferencia latino primero", "LATINO" in orden[0])
orden = [f.url for f, _ in et.ordenar(fu, idioma="CAST", calidad_max="720p")]
comprobar("tope 720p: la de 720p castellano primero", orden[0].endswith("720p.mkv"))
comprobar("ocultar otros idiomas quita la latina", not any("LATINO" in f.url for f, _ in et.ordenar(fu, idioma="CAST", solo_idioma=True)))
comprobar("el capítulo 3 no se mezcla con el 2", not any("e03" in f.url for f in fu))
from resources.lib import listas as ls  # noqa: E402
it = ls.parsear("#EXTM3U\n#EXTINF:-1,Ficción S01E03 Castellano\nhttps://x/y.mkv\n")[0]
comprobar("M3U entiende «Serie S01E03»", (it["titulo"], it["temporada"], it["episodio"], it["tipo"]) == ("Ficción", 1, 3, "episodio"))

AJUSTES["autoplay"] = "true"
r = abrir(EP)
comprobar("automático: el magnet falla (sin AllDebrid) y salta a la siguiente, castellano 4K",
          r["resuelto"] == (True, "https://ejemplo.invalid/ficcion.s01e02.CASTELLANO.2160p.mkv"))
AJUSTES["autoplay"] = "false"

# ---------------------------------------------------------------- siguiente capítulo
r = abrir(EP)
meta = json.loads(PROPIEDADES.get("palantix.meta", "{}"))
comprobar("al reproducir deja los datos para el servicio", meta.get("tipo") == "episodio" and meta.get("e") == 2)
comprobar("1x02: el 1x03 aún no se ha emitido -> no ofrece siguiente", "palantix.siguiente" not in PROPIEDADES)
r = abrir("?" + urlencode({"accion": "reproducir", "tipo": "episodio", "id": 100, "titulo": "Ficción", "anio": "2020", "s": 1, "e": 1}))
sig = json.loads(PROPIEDADES.get("palantix.siguiente", "{}"))
comprobar("1x01: deja preparado el 1x02", "e=2" in sig.get("url", "") and sig.get("etiqueta") == "Ficción 1x02. Dos")

import runpy as _rp  # noqa: E402
servicio = _rp.run_path(os.path.join(RAIZ, "service.py"), run_name="servicio")
marca_inicio = "palantix.arranque_comprobado"
kodi = sys.modules["xbmc"]
arranque = servicio["abrir_al_arrancar"]
monitor_prueba = types.SimpleNamespace(waitForAbort=lambda segundos: False)
reproductor_prueba = types.SimpleNamespace(isPlaying=lambda: False)
try:
    kodi.getCondVisibility = lambda condicion: condicion == "Window.IsActive(Home)"
    REGISTRO["builtin"] = []
    arranque(monitor_prueba, reproductor_prueba)
    AJUSTES["inicio_automatico"] = "true"
    arranque(monitor_prueba, reproductor_prueba)
    comprobar("arranque: desactivado por defecto y activar el ajuste se aplica al próximo arranque",
              not REGISTRO["builtin"])
    PROPIEDADES.pop(marca_inicio, None)
    comprobadas = []

    def cargando_inicio(condicion):
        if condicion == "Window.IsActive(Home)":
            comprobadas.append(condicion)
            return len(comprobadas) > 1
        return "Window.IsActive(Startup)" in condicion

    kodi.getCondVisibility = cargando_inicio
    arranque(monitor_prueba, reproductor_prueba)
    arranque(monitor_prueba, reproductor_prueba)
    comprobar("arranque: espera al menú de Kodi y abre Palantix una sola vez por sesión",
              REGISTRO["builtin"] == ["RunAddon(plugin.video.palantix)"] and len(comprobadas) == 2)
    PROPIEDADES.pop(marca_inicio, None)
    REGISTRO["builtin"] = []
    reproductor_prueba.isPlaying = lambda: True
    arranque(monitor_prueba, reproductor_prueba)
    comprobar("arranque: respeta una reproducción ya iniciada", not REGISTRO["builtin"])
    PROPIEDADES.pop(marca_inicio, None)
    reproductor_prueba.isPlaying = lambda: False
    kodi.getCondVisibility = lambda condicion: condicion in ("Window.IsActive(Home)", "System.HasActiveModalDialog")
    arranque(monitor_prueba, reproductor_prueba)
    comprobar("arranque: respeta un diálogo abierto en Kodi", not REGISTRO["builtin"])
finally:
    kodi.getCondVisibility = visibilidad_original
    AJUSTES.pop("inicio_automatico", None)
    PROPIEDADES.pop(marca_inicio, None)
rep = servicio["Reproductor"]()
rep.onAVStarted()
comprobar("servicio: recoge los datos y los borra de la ventana", rep.siguiente and "palantix.siguiente" not in PROPIEDADES)
rep.isPlayingVideo = lambda: True
rep.getTotalTime = lambda: 2700.0
rep.getTime = lambda: 2600.0  # faltan 100 s: aún no
REGISTRO["builtin"] = []
rep.vigilar()
comprobar("servicio: a 100 s del final todavía no ofrece nada", REGISTRO["builtin"] == [])
rep.getTime = lambda: 2680.0  # faltan 20 s
from resources.lib.intro import CONTROLES_KODI  # noqa: E402
with patch.object(kodi, "getCondVisibility", side_effect=lambda c: c in ("Window.IsActive(fullscreenvideo)", CONTROLES_KODI)):
    rep.vigilar()
    comprobar("servicio: no interrumpe los ajustes de vídeo para ofrecer el siguiente capítulo",
              not REGISTRO["builtin"] and not rep.ofrecido)
with patch.object(kodi, "getCondVisibility", side_effect=lambda c: c == "Window.IsActive(fullscreenvideo)"):
    rep.vigilar()
comprobar("servicio: a 20 s del final lanza el siguiente capítulo", REGISTRO["builtin"] and "e=2" in REGISTRO["builtin"][0])
rep.vigilar()
comprobar("servicio: no lo ofrece dos veces", len(REGISTRO["builtin"]) == 1)

# Un error intermedio de Kodi se descarta si el vídeo acaba arrancando.
rep = servicio["Reproductor"]()
rep.isPlayingVideo = lambda: False
reloj = servicio["time"]
PROPIEDADES["palantix.meta"] = json.dumps({"inicio_solicitado": reloj.time()})
with patch.object(reloj, "monotonic", return_value=100):
    rep.onPlayBackError()
rep.isPlayingVideo = lambda: True
with patch.object(reloj, "monotonic", return_value=104):
    rep.comprobar_error()
comprobar("un aviso transitorio no aparece mientras el canal se reproduce",
          not PROPIEDADES.get("palantix.ultimo_error") and rep.error_pendiente is None)
rep.isPlayingVideo = lambda: False
with patch.object(reloj, "monotonic", return_value=105):
    rep.onPlayBackError()
with patch.object(reloj, "monotonic", return_value=109):
    rep.comprobar_error()
comprobar("el servicio mantiene el aviso cuando Kodi realmente se queda sin vídeo",
          bool(PROPIEDADES.get("palantix.ultimo_error")) and
          any("Kodi no pudo" in aviso for aviso in REGISTRO["avisos"]))
PROPIEDADES.pop("palantix.ultimo_error", None)

# ---------------------------------------------------------------- seguimiento de series
from resources.lib import seguimiento as sg  # noqa: E402
sg.quitar(TMP, 100)  # la simulación del final del 1x01 ya cruzó el umbral del servicio
g = sg.Seguimiento(TMP)
m1 = {"tipo": "episodio", "tmdb": 100, "s": 1, "e": 1, "titulo": "Ficción", "original": "Fiction", "anio": 2020,
      "poster": "/p.jpg", "fanart": "/f.jpg"}
g.al_empezar(m1, None)
g.al_avanzar(m1, None, 600, 3000)
g.al_parar(m1, None, False)
comprobar("seguimiento: parar al 20 % no cuenta como visto", "100" not in sg.leer(TMP))
g.al_avanzar(m1, None, 2700, 3000)
comprobar("seguimiento: al superar el umbral queda guardado antes de volver al menú",
          sg.leer(TMP).get("100", {}).get("e") == 1)
g.al_parar(m1, None, False)
comprobar("seguimiento: al 90 % el capítulo cuenta como visto", sg.leer(TMP).get("100", {}).get("e") == 1)
r = abrir("?accion=seguir")
comprobar("Seguir viendo ofrece el 1x02 con «1 pendiente»", r["items"] and r["items"][0][0].startswith("Ficción · 1x02. Dos")
          and "1 pendiente" in r["items"][0][0] and "e=2" in r["items"][0][1])
comprobar("y la piel recibe el número de pendientes", LIS[0].props.get("UnWatchedEpisodes") == "1")
r = abrir("?" + urlencode({"accion": "capitulos", "id": 100, "s": 1, "titulo": "Ficción"}))
comprobar("capítulos: el 1x01 con marca de visto y el 1x02 sin ella",
          LIS[0].tag.datos.get("setPlaycount") == (1,) and "setPlaycount" not in LIS[1].tag.datos)
r = abrir("")
comprobar("menú: Series en seguimiento con contador de pendientes", any("1 con capítulos pendientes" in i[0] for i in r["items"]))
sg.marcar_visto(TMP, dict(m1, e=2))
sg.marcar_visto(TMP, dict(m1, e=1))
comprobar("seguimiento: volver a ver un capítulo antiguo no retrocede", sg.leer(TMP)["100"]["e"] == 2)
r = abrir("?accion=seguir")
comprobar("al día (1x03 sin emitir): se oculta y avisa", r["items"] == [] and r["avisos"])
AJUSTES["ocultar_al_dia"] = "false"
r = abrir("?accion=seguir")
comprobar("al día: si no se oculta, se muestra el estado", r["items"] and "Al día" in r["items"][0][0])
r = abrir("?accion=seguir&estado=todos")
comprobar("Series en seguimiento ofrece los tres estados",
          [i[0] for i in r["items"][:3]] == ["Nuevo (0)", "Al día (1)", "Terminada (0)"])
r = abrir("?accion=seguir&estado=al_dia")
comprobar("filtro Al día abre las temporadas", len(r["items"]) == 1 and "accion=temporadas" in r["items"][0][1])
from resources.lib import novedades as novedades_vista  # noqa: E402
datos_estado = novedades_vista.leer(TMP)
datos_estado["100"]["en_emision"] = False
datos_estado["100"]["proximo"] = None
novedades_vista._guardar(TMP, datos_estado)
r = abrir("?accion=seguir&estado=terminada")
comprobar("filtro Terminada muestra la serie completa", len(r["items"]) == 1 and "Terminada" in r["items"][0][0])
r = abrir("?accion=dejar_seguir&id=100")
comprobar("quitar de seguimiento", "100" not in sg.leer(TMP))

# ---------------------------------------------------------------- capítulo NUEVO
sg.marcar_visto(TMP, dict(m1, e=1), ahora=1546300800)  # visto el 1x01 en 2019: el 1x02 salió después
import resources.lib.tmdb as _tm  # noqa: E402
_tm.TMDB._get = lambda self, ruta, **p: TMDB_FALSO[ruta]
from resources.lib import novedades as nv  # noqa: E402
est = nv.estado(_tm.TMDB("x"), 100, 1, 1, 1546300800)
comprobar("novedades: 1 pendiente y marcado como NUEVO", est["pendientes"] == 1 and est["nuevo"] and est["siguiente"]["e"] == 2)
est = nv.estado(_tm.TMDB("x"), 100, 1, 1, __import__("time").time())
comprobar("novedades: si ya lo sabías (visto hoy), aparece en Nuevo sin repetir el aviso",
          est["pendientes"] == 1 and not est["nuevo"] and nv.estado_vista(est) == "nuevo")
r = abrir("?accion=seguir")
comprobar("Seguir viendo: distintivo ● NUEVO", r["items"] and "● NUEVO" in r["items"][0][0])
r = abrir("")
comprobar("menú: «● 1 con capítulos nuevos»", any("● 1 con capítulos nuevos" in i[0] for i in r["items"]))
r = abrir("?accion=s_tendencias")
comprobar("listado de series: la seguida lleva su marca y el contador", "● NUEVO" in r["items"][0][0]
          and LIS[0].props.get("UnWatchedEpisodes") == "1")
datos = nv.leer(TMP)
datos["100"]["ultimo"] = {"s": 1, "e": 1, "emitido": "2020-01-01"}  # como si antes el último fuese el 1x01
datos["100"]["comprobado"] = 0
nv._guardar(TMP, datos)
recien = nv.refrescar(TMP, _tm.TMDB("x"))
comprobar("aviso de capítulo nuevo al refrescar", recien == [("Ficción", {"s": 1, "e": 2, "emitido": "2020-01-08"})])
sg.quitar(TMP, 100)

# Si hay un episodio anterior sin registrar, el siguiente debe continuar desde el último visto.
abrir("?accion=seguir&estado=todos")
serie_con_cuatro = dict(TMDB_FALSO["/tv/100"], last_episode_to_air={
    "season_number": 1, "episode_number": 4, "air_date": "2020-01-22"})
temporada_con_cuatro = {"episodes": TMDB_FALSO["/tv/100/season/1"]["episodes"][:2] + [
    {"season_number": 1, "episode_number": 3, "name": "Tres", "air_date": "2020-01-15"},
    {"season_number": 1, "episode_number": 4, "name": "Cuatro", "air_date": "2020-01-22"}]}
with patch.dict(TMDB_FALSO, {"/tv/100": serie_con_cuatro, "/tv/100/season/1": temporada_con_cuatro}):
    sg.marcar_visto(TMP, m1)
    abrir("?accion=seguir&estado=todos")
    sg.marcar_visto(TMP, dict(m1, e=3))
    comprobar("seguimiento: el cambio invalida la recomendación guardada",
              nv.progreso_desactualizado(TMP))
    r = abrir("?accion=seguir&estado=todos")
    est = nv.leer(TMP)["100"]
    comprobar("Mis series: tras ver el 1x03 recomienda 1x04 y conserva el 1x02 pendiente",
              "1x04. Cuatro" in r["items"][3][0] and "e=4" in r["items"][3][1]
              and est["episodios_pendientes"] == [[1, 2], [1, 4]])
    sg.marcar_visto(TMP, dict(m1, e=4))
    r = abrir("?accion=seguir&estado=todos")
    comprobar("Mis series: si solo queda un hueco, lo identifica como pendiente anterior",
              "1x02. Dos · Pendiente anterior" in r["items"][3][0])
sg.quitar(TMP, 100)
abrir("?accion=seguir&estado=todos")

# ---------------------------------------------------------------- películas a medias
from resources.lib import progreso as pg  # noqa: E402
pm = {"tipo": "pelicula", "tmdb": 653, "titulo": "Nosferatu", "anio": 1922, "poster": "/n.jpg"}
comprobar("progreso: 30 s no se apuntan", pg.apuntar(TMP, pm, 30, 5640) == "nada")
comprobar("progreso: a los 20 min se apunta", pg.apuntar(TMP, pm, 1200, 5640) == "guardado")
r = abrir("")
comprobar("menú: Continuar viendo películas (1)", any("Continuar viendo películas" in i[0] and "(1)" in i[0] for i in r["items"]))
r = abrir("?accion=a_medias")
comprobar("a medias: el listado nativo muestra «20:00 de 1:34:00» y deja que pregunte Palantix",
          "20:00 de 1:34:00" in r["items"][0][0] and LIS[0].tag.datos.get("setResumePoint") == (0.0, 5640.0))
REGISTRO["menu"] = 0
r = abrir("?" + urlencode({"accion": "reproducir", "id": 653, "titulo": "Nosferatu", "anio": "1922"}))
comprobar("película: entrega a Kodi un marcador en el segundo 1200",
          r["resuelto"][0] and REGISTRO["li"].tag.datos.get("setResumePoint") == (1200.0, 5640.0))
REGISTRO["menu"] = 1
r = abrir("?" + urlencode({"accion": "reproducir", "id": 653, "titulo": "Nosferatu", "anio": "1922"}))
comprobar("película: desde el principio reemplaza el marcador de Kodi",
          r["resuelto"][0] and REGISTRO["li"].tag.datos.get("setResumePoint") == (0.0, 5640.0))
comprobar("progreso: al 95 % se da por vista y desaparece", pg.apuntar(TMP, pm, 5400, 5640) == "borrado" and not pg.peliculas(TMP))
REGISTRO["menu"] = 0

# ---------------------------------------------------------------- clave de TMDB (fallo visto en la tele)
AJUSTES["tmdb_key"] = ""
REGISTRO["input"] = "  CLAVE-NUEVA \n"
r = abrir("?accion=s_tendencias")
comprobar("sin clave: la pide en un cuadro, la limpia, la guarda y carga el catálogo al momento",
          AJUSTES["tmdb_key"] == "CLAVE-NUEVA" and r["items"] and r["items"][0][0].startswith("Ficción"))
REGISTRO["input"] = ""
AJUSTES["tmdb_key"] = ""
r = abrir("?accion=s_tendencias")
comprobar("sin clave y sin escribir nada: no se cuelga", r["items"] == [])
AJUSTES["tmdb_key"] = "clave-prueba"

# ---------------------------------------------------------------- añadir / quitar listas
NUEVA = os.path.join(TMP, "nueva.m3u")
open(NUEVA, "w", encoding="utf-8").write("#EXTM3U\n#EXTINF:-1,Peli Uno (2001)\nhttps://x/1.mp4\n#EXTINF:-1,Peli Dos (2002)\nhttps://x/2.mp4\n")
WEB = os.path.join(TMP, "web.html")
open(WEB, "w", encoding="utf-8").write("<html><body>Una web normal</body></html>")
from resources.lib import mislistas as ml  # noqa: E402
antes = len(ml.leer(TMP))
REGISTRO["input"] = WEB
abrir("?accion=lista_nueva")
comprobar("añadir lista: una página web se rechaza con explicación", len(ml.leer(TMP)) == antes)
REGISTRO["input"] = NUEVA
abrir("?accion=lista_nueva")
comprobar("añadir lista: un M3U válido se añade", len(ml.leer(TMP)) == antes + 1 and ml.leer(TMP)[-1]["origen"] == NUEVA)
abrir("?accion=lista_nueva")
comprobar("añadir lista: la misma dirección no se duplica", len(ml.leer(TMP)) == antes + 1)
REGISTRO["input"] = "Pelis de prueba"
abrir("?accion=lista_renombrar&i=%d" % antes)
comprobar("renombrar lista", ml.leer(TMP)[-1]["nombre"] == "Pelis de prueba")
REGISTRO["input"] = ""
ml.quitar(TMP, antes)
comprobar("quitar lista", len(ml.leer(TMP)) == antes)
from resources.lib import tmdb as _t  # noqa: E402
comprobar("idioma del catálogo: Latinoamérica = es-MX / MX", _t.idioma_de(1) == ("es-MX", "MX") and _t.idioma_de("x") == ("es-ES", "ES"))

# ---------------------------------------------------------------- aviso de caducidad
from resources.lib import debrid as dbr  # noqa: E402


class _S:
    def __init__(self, nombre, dias):
        self.nombre, self.d = nombre, dias

    def dias_restantes(self):
        if isinstance(self.d, Exception):
            raise self.d
        return self.d


av = dbr.avisos_caducidad([_S("Real-Debrid", 3), _S("AllDebrid", 40), _S("Premiumize", 0), _S("X", RuntimeError())])
comprobar("aviso de caducidad solo para las que caducan pronto", av == ["Real-Debrid caduca en 3 días", "Premiumize ha caducado"])

# Una temporada combina marcas de ambos historiales y conserva los huecos.
sg.quitar(TMP, 100)
sg.marcar_visto(TMP, dict(m1, e=2))
AJUSTES.update(trakt_token="sesion-prueba", trakt_activo="true")
llamadas_historial = []


def pedir_historial(metodo, ruta):
    llamadas_historial.append((metodo, ruta))
    return 200, [{"show": {"ids": {"tmdb": 100}}, "seasons": [
        {"number": 1, "episodes": [{"number": 1, "plays": 2}, {"number": 3, "plays": 0}]}
    ]}]


ruta_capitulos = "?accion=capitulos&id=100&s=1&titulo=Ficción"
abrir(ruta_capitulos, pedir_trakt=pedir_historial)
comprobar("temporada: muestra episodios vistos en Trakt y en local, sin marcar los pendientes",
          [li.tag.datos.get("setPlaycount") for li in LIS] == [(1,), (1,), None])
r = abrir("?accion=seguir&estado=al_dia", pedir_trakt=pedir_historial)
comprobar("seguimiento: usa los vistos de Trakt y reutiliza el historial recién consultado",
          len(r["items"]) == 1 and "Al día" in r["items"][0][0]
          and llamadas_historial == [("GET", "/sync/watched/shows")])
AJUSTES["trakt_token"] = "otra-sesion"


def trakt_no_disponible(metodo, ruta):
    raise OSError("conexión de prueba")


abrir(ruta_capitulos, pedir_trakt=trakt_no_disponible)
comprobar("si Trakt falla, el historial de otra cuenta no se mezcla con el local",
          [li.tag.datos.get("setPlaycount") for li in LIS] == [None, (1,), None])
AJUSTES.update(trakt_token="", trakt_activo="false")

# Historial: por título, sin Trakt obligatorio y sin marcar series a medias.
from resources.lib import historial as archivo_vistos  # noqa: E402

notas_pedidas = []
gancho_historial = archivo_vistos.Historial(
    perfil=TMP, ajustes=lambda k: AJUSTES.get(k, ""),
    valorar=lambda titulo: (notas_pedidas.append(titulo), 4)[1])
peli_vista = {"tipo": "pelicula", "tmdb": 653, "titulo": "Nosferatu", "anio": 1922}
gancho_historial.al_empezar(peli_vista, None)
gancho_historial.al_avanzar(peli_vista, None, 40, 100)
gancho_historial.al_parar(peli_vista, None, False)
comprobar("historial: una película a medias no se archiva", not archivo_vistos.leer(TMP, "pelicula"))
gancho_historial.al_avanzar(peli_vista, None, 90, 100)
gancho_historial.al_parar(peli_vista, None, False)
gancho_historial.al_valorar(peli_vista, None)
gancho_historial.al_parar(peli_vista, None, True)
gancho_historial.al_valorar(peli_vista, None)
comprobar("historial: terminar o repetir una película conserva una única valoración",
          [ficha["nota"] for ficha in archivo_vistos.leer(TMP, "pelicula")] == [4]
          and notas_pedidas == ["Nosferatu"])
r = abrir("?accion=historial_vistos&tipo=pelicula")
comprobar("historial: la carpeta muestra estrellas y permite volver a ver la película",
          r["items"] == [("Nosferatu (1922) · ★★★★ 4/5", r["items"][0][1])]
          and "accion=reproducir" in r["items"][0][1]
          and LIS[0].menu[0][0] == "Valorar o cambiar las estrellas")
REGISTRO["select"] = 3
abrir("?accion=valorar_visto&tipo=pelicula&id=653&titulo=Nosferatu")
REGISTRO["select"] = 0
comprobar("historial: editar estrellas en la carpeta cambia solo la valoración",
          [ficha["nota"] for ficha in archivo_vistos.leer(TMP, "pelicula")] == [2])

with tempfile.TemporaryDirectory() as perfil_serie:
    ficha_tmdb = {"status": "Ended", "in_production": False,
                  "last_episode_to_air": {"season_number": 1, "episode_number": 2},
                  "seasons": [{"season_number": 1, "episode_count": 2}]}
    t_historial = types.SimpleNamespace(serie=lambda sid: ficha_tmdb)
    gh_serie = archivo_vistos.Historial(perfil=perfil_serie, ajustes=lambda k: "false",
                                         cliente=lambda: t_historial, vistos_trakt=lambda sid: ["1:1"])
    episodio_final = dict(m1, e=2)
    gh_serie.al_parar(episodio_final, None, True)
    comprobar("historial: una serie con capítulos pendientes no se archiva",
              archivo_vistos.leer(perfil_serie, "serie") == [])
    sg.marcar_visto(perfil_serie, episodio_final)
    ficha_tmdb["in_production"] = True
    gh_serie.al_parar(episodio_final, None, True)
    comprobar("historial: una serie en producción no se archiva aunque esté al día",
              archivo_vistos.leer(perfil_serie, "serie") == [])
    ficha_tmdb["in_production"] = False
    gh_serie.al_parar(episodio_final, None, True)
    comprobar("historial: archiva la serie completa cuando coinciden Trakt y el seguimiento local",
              [(f["titulo"], f["nota"]) for f in archivo_vistos.leer(perfil_serie, "serie")] == [("Ficción", None)])

# Índice local: se guarda la disponibilidad y la búsqueda al abrir el título puede actualizarla.
from resources.lib import disponibilidad as indice  # noqa: E402

config = (("proveedores",), {"idioma": "CAST"})
ficha = {"id": 42, "title": "Ejemplo"}
with tempfile.TemporaryDirectory() as cache:
    with patch.object(indice.time, "time", return_value=100):
        indice.filtrar([ficha], cache, config)
        indice.comprobar_lote(cache, config, lambda f: True)
    with patch.object(indice.time, "time", return_value=10 * indice.DIA):
        comprobar("una fuente confirmada sigue visible y no vuelve a la cola al navegar",
                  indice.filtrar([ficha], cache, config) == ([ficha], False))
        indice.registrar(cache, config, ficha["id"], False)
        comprobar("una búsqueda completa sin fuentes al abrir el título actualiza el índice",
                  indice.filtrar([ficha], cache, config) == ([], False))
        otro = {"id": 43}
        indice.filtrar([otro], cache, config)

        def comprobar_en_paralelo(f):
            indice.registrar(cache, config, f["id"], True)
            return False

        indice.comprobar_lote(cache, config, comprobar_en_paralelo)
        comprobar("un lote antiguo no pisa la comprobación al abrir el título",
                  indice.filtrar([otro], cache, config) == ([otro], False))
        comprobar("una configuración distinta de idioma vuelve a comprobar",
                  indice.filtrar([otro], cache, (config[0], {"idioma": "LAT"})) == ([], True))

def probar_menu_visual(addon, perfil, t, url, cargar_directorio, elegir_seguimiento, **kwargs):
    from resources.lib import explorar, menu_visual

    # runpy sustituye argv[0]; en Kodi es la URL base del complemento.
    url.__globals__["BASE"] = "plugin://plugin.video.palantix/"
    temporadas = cargar_directorio(url(accion="temporadas", id=100, titulo="Ficción"))
    tarjetas, nombres = menu_visual.filas(temporadas, "/logo.png")
    comprobar("submenús: el recorrido real entrega temporadas en carátulas con su fondo",
              temporadas.correcto and nombres[103] == "Temporadas"
              and len(tarjetas[103]) == 2 and tarjetas[103][0]["fanart"].endswith("/fondo.jpg"))
    destino = tarjetas[103][0]["url"]
    resultado = cargar_directorio(destino)
    filas, _ = menu_visual.filas(resultado, "/logo.png")
    episodios = filas[101]
    comprobar("submenús: los capítulos conservan duración, portada, reproducción y acciones",
              episodios[0]["info"].startswith("50 min") and episodios[0]["poster"].endswith("/serie.jpg")
              and episodios[0]["tipo"] == "reproducir"
              and any("Elegir fuente" == etiqueta for etiqueta, _ in episodios[0]["contexto"]))
    marcar = next(comando[len("RunPlugin("):-1] for etiqueta, comando in episodios[1]["contexto"]
                   if etiqueta in ("Marcar como visto", "Marcar como no visto"))
    comprobar("submenús: marcar un capítulo actualiza sus datos sin abrir ni refrescar Kodi Videos",
              cargar_directorio(marcar, mutacion=True).correcto and "Container.Refresh" not in REGISTRO["builtin"])
    filas, _ = menu_visual.filas(cargar_directorio(destino), "/logo.png")
    comprobar("submenús: el cambio aparece en la tarjeta al recargar el directorio",
              filas[101][1]["destacado"] != episodios[1]["destacado"])
    comprobar("submenús: también se adaptan directorios como el historial y los grupos de TV",
              cargar_directorio(url(accion="historial_vistos")).correcto
              and cargar_directorio(url(accion="tv_internacional")).correcto)
    deportes = cargar_directorio(url(accion="deportes"))
    filas, _ = menu_visual.filas(deportes, "/logo.png")
    comprobar("Deportes abre el menú visual con Canales en directo en primer lugar",
              deportes.correcto and filas[101][0]["label"] == "Canales en directo"
              and menu_visual.parametros(filas[101][0]["url"]).get("accion") == "deportes_canales")
    comprobar("submenús: los destinos ajenos quedan fuera de la captura",
              cargar_directorio("plugin://script.module.horus/") is None)
    t.s_buscar = lambda texto, page: {"total_pages": 6, "results": [
        {"id": 500 + page, "name": "Otra %d" % page, "first_air_date": "200%d-01-01" % page}]}
    consulta = url(accion="s_buscar", q="Otra", orden="nuevo")
    resultados = cargar_directorio(consulta)
    filas, _ = menu_visual.filas(resultados, "/logo.png")
    comprobar("búsqueda ordenada: año compara las primeras páginas y avisa del alcance",
              resultados.correcto and resultados.orden[1:3] == ("nuevo", "Primeros 100 resultados de TMDB")
              and filas[103][0]["label"] == "Otra 5 (2005)")
    resultados = cargar_directorio(url(accion="s_buscar", q="Otra", orden="antiguo"))
    filas, _ = menu_visual.filas(resultados, "/logo.png")
    comprobar("búsqueda ordenada: cambiar dirección conserva el texto y ordena los mismos resultados",
              resultados.correcto and menu_visual.parametros(resultados.destino)["q"] == "Otra"
              and filas[103][0]["label"] == "Otra 1 (2001)")
    comprobar("género ordenado: usa orden de TMDB antes de paginar en series y películas",
              explorar.consulta("tv", "80", explorar.filtros({"orden": "antiguo"}), 2)["sort_by"] == "first_air_date.asc"
              and explorar.consulta("movie", "53", explorar.filtros({"orden": "titulo"}), 1)["sort_by"] == "title.asc")
    destino = url(accion="reproducir", tipo="episodio", id=100, s=1, e=7, titulo="Ficción",
                  capitulo="Siete", desde_seguimiento=1)
    for opcion in (-1, 1):
        with patch.dict(REGISTRO, {"confirmar_capitulo": opcion}):
            alternativo, reproducir = elegir_seguimiento(destino)
        datos = menu_visual.parametros(alternativo)
        comprobar("seguimiento: Cancelar o Ver capítulos abre la temporada y señala el 1x06",
                  not reproducir and datos.get("accion") == "capitulos" and datos.get("enfocar") == "6"
                  and datos.get("id") == "100" and datos.get("s") == "1")
    alternativo, reproducir = elegir_seguimiento(destino)
    datos = menu_visual.parametros(alternativo)
    comprobar("seguimiento: confirmar conserva el 1x07 sin abrir un segundo diálogo",
              reproducir and datos.get("e") == "7" and datos.get("desde_cero") == "1" and "desde_seguimiento" not in datos)


REGISTRO["builtin"] = []
with patch.dict(AJUSTES, {"inicio_plataforma": "true"}):
    abrir("", mostrar_inicio=probar_menu_visual)

# Internet Archive real (necesita Internet)
from resources.lib.providers import Peli  # noqa: E402
from resources.lib.providers.archive_org import ArchiveOrg  # noqa: E402
try:
    f = ArchiveOrg().buscar(Peli("El maquinista de la General", "The General", 1926))
    print("   Internet Archive:", len(f), "fuentes;", f[0].url if f else "-")
    comprobar("Internet Archive devuelve fuentes reales", len(f) > 0)
except Exception as e:
    comprobar("Internet Archive accesible (%s)" % e, False)

print("\n%s" % ("TODO CORRECTO" if not fallos else "%d FALLOS" % fallos))
sys.exit(1 if fallos else 0)
