"""Pruebas de subtítulos (OpenSubtitles), Trakt y saltar intro.

python tools/prueba_extras.py
"""
import io
import json
import os
import sys
import tempfile
import types
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plugin.video.palantix"))
from resources.lib import intro, subtitulos, trakt  # noqa: E402

fallos = 0


def comprobar(nombre, cond):
    global fallos
    print(("OK    " if cond else "FALLO ") + nombre)
    fallos += 0 if cond else 1


class Aj(dict):
    def get(self, k, d=""):
        return dict.get(self, k, d)

    def set(self, k, v):
        self[k] = v


TMP = tempfile.mkdtemp(prefix="palantix_extras_")

# ---------------------------------------------------------------- subtítulos
os_ = subtitulos.OpenSubtitles("K", log=lambda m: None)
vistas = []


def falso(metodo, ruta, params=None, cuerpo=None):
    vistas.append((metodo, ruta, params, cuerpo))
    if ruta == "/subtitles":
        return {"data": [
            {"attributes": {"language": "es", "download_count": 50, "release": "Peli.1080p", "files": [{"file_id": 1}]}},
            {"attributes": {"language": "es", "download_count": 900, "release": "Peli.WEB", "ai_translated": True, "files": [{"file_id": 2}]}},
            {"attributes": {"language": "es", "download_count": 300, "release": "Peli.BluRay", "files": [{"file_id": 3}]}}]}
    if ruta == "/download":
        return {"link": "https://os/descarga.srt", "remaining": 4}
    raise AssertionError(ruta)


os_._pedir = falso
lista = os_.buscar(653)
comprobar("subs: los más descargados primero y las traducciones automáticas al final", [s["file_id"] for s in lista] == [3, 1, 2])
os_.buscar(100, temporada=1, episodio=2)
comprobar("subs: en capítulos busca por la serie + temporada + capítulo",
          vistas[-1][2] == {"parent_tmdb_id": 100, "season_number": 1, "episode_number": 2, "languages": "es"})

import urllib.request  # noqa: E402
real_urlopen = urllib.request.urlopen
urllib.request.urlopen = lambda req, timeout=0: io.BytesIO(b"1\n00:00:01,000 --> 00:00:02,000\nHola\n")
urllib.request.urlopen.__enter__ = None
class _R(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): pass
urllib.request.urlopen = lambda req, timeout=0: _R(b"1\n00:00:01,000 --> 00:00:02,000\nHola\n")
ruta = os_.descargar(3, os.path.join(TMP, "subs"), "Nosferatu (1922)")
urllib.request.urlopen = real_urlopen
comprobar("subs: descarga el .srt al perfil", os.path.exists(ruta) and ruta.endswith(".3.srt") and "Hola" in open(ruta, encoding="utf-8").read())
comprobar("subs: audio latino con preferencia castellano -> NO hacen falta (es español)",
          not subtitulos.hace_falta(1, ["LAT"], "CAST"))
comprobar("subs: audio en inglés -> sí", subtitulos.hace_falta(1, ["VO"], "CAST"))
comprobar("subs: audio desconocido -> sí (mejor tenerlos)", subtitulos.hace_falta(1, [], "CAST"))
comprobar("subs: modo Nunca / Siempre", not subtitulos.hace_falta(0, ["VO"], "CAST") and subtitulos.hace_falta(2, ["CAST"], "CAST"))
try:
    subtitulos.OpenSubtitles("clave-falsa").buscar(653)
    comprobar("subs real: clave falsa rechazada", False)
except subtitulos.SubError as e:
    comprobar("subs real: clave falsa rechazada (%s)" % e, True)

# ---------------------------------------------------------------- Trakt
aj = Aj(trakt_client_id="C", trakt_client_secret="S")
tk = trakt.Trakt(aj, log=lambda m: None)
guion = []
vistas_t = []


def t_falso(metodo, ruta, cuerpo=None, auth=True, reintento=True):
    vistas_t.append((metodo, ruta, cuerpo))
    return guion.pop(0)


tk._pedir = t_falso
guion[:] = [(400, {})]
comprobar("trakt: vinculación pendiente -> sigue esperando", tk.comprobar_pin({"device_code": "D"}) is False)
guion[:] = [(200, {"access_token": "T", "refresh_token": "R", "expires_in": 7776000, "created_at": 1700000000})]
comprobar("trakt: vinculación completa guarda la sesión y lo enciende", tk.comprobar_pin({"device_code": "D"})
          and aj["trakt_token"] == "T" and aj["trakt_activo"] == "true")
guion[:] = [(410, {})]
try:
    tk.comprobar_pin({"device_code": "D"})
except trakt.TraktError as e:
    comprobar("trakt: código caducado avisa (%s)" % e, "caducado" in str(e))
guion[:] = [(201, {})]
tk.scrobble("stop", {"tipo": "episodio", "tmdb": 1399, "s": 2, "e": 5}, 93.456)
comprobar("trakt: scrobble de capítulo con serie + temporada + número",
          vistas_t[-1] == ("POST", "/scrobble/stop", {"show": {"ids": {"tmdb": 1399}}, "episode": {"season": 2, "number": 5}, "progress": 93.46}))
guion[:] = [(409, {})]
tk.scrobble("stop", {"tipo": "pelicula", "tmdb": 653}, 100)
comprobar("trakt: 409 (ya apuntado) no es error", True)
guion[:] = [(201, {})]
tk.valorar({"tipo": "pelicula", "tmdb": 653}, 8)
comprobar("trakt: valoración de película", vistas_t[-1][2] == {"movies": [{"ids": {"tmdb": 653}, "rating": 8}]})
guion[:] = [(200, [{"movie": {"title": "A", "year": 2001, "ids": {"tmdb": 1}}}, {"movie": {"title": "B", "ids": {}}}])]
comprobar("trakt: pendientes (ignora los que no tienen id de TMDB)", tk.pendientes("movies") == [(1, "A", 2001)])
guion[:] = [(200, [{"type": "movie", "movie": {"title": "A", "year": 2001, "ids": {"tmdb": 1}}},
                   {"type": "show", "show": {"title": "S", "year": 2010, "ids": {"tmdb": 2}}},
                   {"type": "person", "person": {}}])]
comprobar("trakt: elementos de una lista personal", tk.lista(5) == [("pelicula", 1, "A", 2001), ("serie", 2, "S", 2010)])

guion[:] = [(201, {}), (200, {})]
tk.marcar_visto({"tipo": "episodio", "tmdb": 1399, "s": 2, "e": 5}, False)
comprobar("trakt: quitar visto sincroniza serie, temporada y episodio",
          vistas_t[-1] == ("POST", "/sync/history/remove",
                          {"shows": [{"ids": {"tmdb": 1399},
                                      "seasons": [{"number": 2, "episodes": [{"number": 5}]}]}]}))
tk.cambiar_pendiente("shows", 1399, True)
comprobar("trakt: añadir una serie a pendientes usa su id de TMDB",
          vistas_t[-1] == ("POST", "/sync/watchlist", {"shows": [{"ids": {"tmdb": 1399}}]}))

# gancho: scrobble al empezar y parar, y nota al terminar
aj2 = Aj(trakt_client_id="C", trakt_client_secret="S", trakt_token="T", trakt_activo="true", trakt_valorar="2", valorar_al_terminar="false")
notas = []
g = trakt.TraktGancho(aj2, preguntar=lambda meta: 9, log=lambda m: None)
llamadas = []
g.t.scrobble = lambda accion, meta, pct: llamadas.append((accion, round(pct)))
g.t.valorar = lambda meta, nota: notas.append(nota)
meta = {"tipo": "pelicula", "tmdb": 653, "titulo": "Nosferatu"}
g.al_empezar(meta, None)
g.al_avanzar(meta, None, 4500, 5000)
g.al_parar(meta, None, False)
comprobar("trakt gancho: start y stop al 90 %", llamadas == [("start", 0), ("stop", 90)])
comprobar("trakt gancho: al pasar del 80 % pregunta la nota y la guarda", notas == [9])
llamadas.clear()
notas.clear()
g.al_empezar(meta, None)
g.al_avanzar(meta, None, 1000, 5000)
g.al_parar(meta, None, False)
comprobar("trakt gancho: al 20 % no pregunta nota", llamadas == [("start", 0), ("stop", 20)] and notas == [])
llamadas.clear()
aj2.set("trakt_activo", "false")
g.al_empezar(meta, None)
g.al_parar(meta, None, True)
comprobar("trakt desactivado no envía reproducciones", not llamadas)
aj2.set("trakt_activo", "true")
g.al_empezar(meta, None)
g.al_parar(meta, None, True)
comprobar("trakt recién activado funciona sin reiniciar el servicio", llamadas == [("start", 0), ("stop", 100)])
notas.clear()
aj2.set("valorar_al_terminar", "true")
g.al_parar(meta, None, True)
g.al_parar(dict(meta, tipo="episodio", s=1, e=8, valoracion_titulo=True), None, True)
comprobar("Trakt conserva el scrobble sin duplicar la pregunta local de valoración",
          notas == [] and llamadas[-2:] == [("stop", 100), ("stop", 100)])
comprobar("trakt: «a veces» pregunta 1 de cada 3", trakt.toca_preguntar(1, lambda: 0.1) and not trakt.toca_preguntar(1, lambda: 0.9))

try:
    trakt.Trakt(Aj(trakt_client_id="falso", trakt_client_secret="x")).iniciar_pin()
    comprobar("trakt real: Client ID falso rechazado", False)
except trakt.TraktError as e:
    comprobar("trakt real: Client ID falso rechazado (%s)" % e, True)

# ---------------------------------------------------------------- saltar intro
m = {"tipo": "episodio", "tmdb": 100, "s": 1, "e": 1}
d = intro.Detector(TMP, m)
t, pos = 1000.0, 0
for _ in range(60):
    pos += 1; t += 1; d.paso(pos, "", t)
for _ in range(3):
    pos += 31; t += 1; d.paso(pos, "", t)
for _ in range(10):
    pos += 1; t += 1; d.paso(pos, "", t)
comprobar("intro: aprende 3 saltos seguidos como una sola intro (60 -> 153)", intro.leer(TMP).get("100") == {"inicio": 60, "fin": 153, "veces": 1})
d2 = intro.Detector(TMP, dict(m, e=2))
ev, t = None, 5000.0
for p in range(70):
    t += 1
    ev = d2.paso(p, "", t) or ev
comprobar("intro: en el capítulo siguiente ofrece el botón hasta el 153", ev == ("ofrecer", 153))
d3 = intro.Detector(TMP, dict(m, tmdb=200))
d3.paso(100, "", 9000.0)
d3.paso(110, "", 9010.0)  # 10 s de vídeo en 10 s reales (el botón estaba en pantalla): no es salto
for i in range(6):
    d3.paso(111 + i, "", 9011.0 + i)
comprobar("intro: el tiempo con el botón en pantalla no se confunde con un salto", "200" not in intro.leer(TMP))
d4 = intro.Detector(TMP, dict(m, tmdb=300))
for i in range(30):
    d4.paso(600 + i * 40, "", 100.0 + i)  # adelantar a los 10 min: no es la intro
comprobar("intro: saltos pasados los 8 primeros minutos no se aprenden", "300" not in intro.leer(TMP))
comprobar("intro: capítulo «Opening» del vídeo", intro.Detector(TMP, dict(m, tmdb=400)).paso(5, "Opening", 1.0) == ("capitulo", None))
comprobar("intro: no se abre en una película aunque el vídeo tenga capítulo Opening",
          intro.Detector(TMP, {"tipo": "pelicula", "tmdb": 1}).paso(5, "Opening", 1.0) is None)
en_ajustes = intro.Detector(TMP, m)
comprobar("intro: si los controles están abiertos, espera a que se cierren",
          en_ajustes.paso(5, "Opening", 1.0, ofrecer=False) is None and not en_ajustes.ofrecido
          and en_ajustes.paso(6, "Opening", 2.0) == ("capitulo", None))
intro.aprender(TMP, 100, 64, 157)
comprobar("intro: un segundo salto parecido afina la media", intro.leer(TMP)["100"] == {"inicio": 62.0, "fin": 155.0, "veces": 2})

eventos_intro = []
ventanas_intro = []
visibles_intro = {"Window.IsActive(fullscreenvideo)", intro.CONTROLES_KODI}


class VentanaIntroPrueba:
    def __init__(self, *args):
        ventanas_intro.append(self)

    def show(self):
        eventos_intro.append("mostrar")

    def close(self):
        eventos_intro.append("cerrar")


addon_intro = types.SimpleNamespace(getAddonInfo=lambda _k: "")
kodi_intro = types.SimpleNamespace(getCondVisibility=visibles_intro.__contains__, executebuiltin=eventos_intro.append,
                                   Player=lambda: types.SimpleNamespace(isPlayingVideo=lambda: True))
with patch.dict(sys.modules, {"xbmc": kodi_intro, "xbmcgui": types.SimpleNamespace(WindowXMLDialog=VentanaIntroPrueba)}):
    comprobar("intro: con audio, subtítulos o el menú de Kodi visibles no crea un diálogo",
              not intro.mostrar_boton(addon_intro) and not ventanas_intro)
    visibles_intro.remove(intro.CONTROLES_KODI)
    kodi_intro.sleep = lambda _ms: ventanas_intro[-1].onAction(types.SimpleNamespace(getId=lambda: 4))
    comprobar("intro: al pulsar una flecha devuelve el control al menú de vídeo",
              not intro.mostrar_boton(addon_intro) and eventos_intro == ["mostrar", "cerrar", "Action(OSD,fullscreenvideo)"])
    eventos_intro.clear()
    kodi_intro.sleep = lambda _ms: ventanas_intro[-1].onClick(3001)
    comprobar("intro: el botón sigue permitiendo saltar la intro",
              intro.mostrar_boton(addon_intro) and eventos_intro == ["mostrar", "cerrar"])

# ---------------------------------------------------------------- pantalla de inicio (filas)
from resources.lib import inicio, progreso as pg, seguimiento as sg, novedades as nv  # noqa: E402
from urllib.parse import urlencode  # noqa: E402

PERF = tempfile.mkdtemp(prefix="palantix_inicio_")
url = lambda **kw: "plugin://plugin.video.palantix/?" + urlencode(kw)


class TFalso:
    idioma = "es-ES"
    region = "ES"
    llamadas = 0

    def _r(self, n):
        TFalso.llamadas += 1
        return {"results": [{"id": n + i, "title": "Peli %d" % (n + i), "name": "Serie %d" % (n + i),
                             "release_date": "2025-05-01", "first_air_date": "2024-01-01", "vote_average": 7.8,
                             "poster_path": "/p%d.jpg" % i, "backdrop_path": "/f%d.jpg" % i, "overview": "Sinopsis"}
                            for i in range(25)]}

    def detalle(self, sid): return {"poster_path": "/reparada.jpg"}
    def tendencias(self, p): return self._r(1000)
    def s_tendencias(self, p): return self._r(2000)
    def s_capitulos_recientes(self, p): return self._r(8000)
    def en_cines(self, p): return self._r(3000)
    def mejor_valoradas(self, p): return self._r(4000)
    def novedades_streaming(self, p): return self._r(7000)


pg.apuntar(PERF, {"tipo": "pelicula", "tmdb": 653, "titulo": "Nosferatu", "anio": 1922, "fanart": "/n.jpg"}, 1200, 5640)
sg.marcar_visto(PERF, {"tipo": "episodio", "tmdb": 100, "s": 1, "e": 1, "titulo": "Ficción", "poster": "/s.jpg"})
sg.marcar_visto(PERF, {"tipo": "episodio", "tmdb": 200, "s": 2, "e": 3, "titulo": "Otra"})
nv._guardar(PERF, {"100": {"pendientes": 2, "nuevo": True, "siguiente": {"s": 1, "e": 2, "nombre": "Dos", "still": "/st.jpg"}},
                   "200": {"pendientes": 1, "nuevo": False, "siguiente": {"s": 2, "e": 4, "nombre": "Cuatro"}}})
filas = inicio.datos_filas(PERF, TFalso(), url, favoritas=[{"id": 9, "title": "Favorita", "release_date": "2000-01-01"}])
comprobar("inicio: recupera una carátula faltante en una película guardada antes del cambio",
          filas[101][0]["poster"].endswith("/reparada.jpg") and filas[101][0]["thumb"].endswith("/n.jpg"))
comprobar("inicio: «Continuar viendo» con la peli a medias y la serie sin novedad",
          [e["label"] for e in filas[101]] == ["Nosferatu", "Otra"] and filas[101][0]["resume"] == (1200, 5640))
comprobar("inicio: «Nuevos capítulos» con la serie que tiene NUEVO", [e["label"] for e in filas[102]] == ["Ficción"]
          and filas[102][0]["nuevo"] == "1" and "e=2" in filas[102][0]["url"])
comprobar("inicio: filas del catálogo con 20 carátulas cada una", all(len(filas[f]) == 20 for f in (103, 104, 106)) and 105 not in filas)
comprobar("inicio: película = reproducir, serie = abrir temporadas",
          filas[103][0]["tipo"] == "reproducir" and "accion=reproducir" in filas[103][0]["url"]
          and filas[104][0]["tipo"] == "carpeta" and "accion=temporadas" in filas[104][0]["url"])
comprobar("inicio: línea de información «2025 · ★ 7.8 · Película»", filas[103][0]["info"] == "2025   ·   ★ 7.8   ·   Película")
comprobar("inicio: Mi lista con las favoritas", [e["label"] for e in filas[107]] == ["Favorita"])
comprobar("inicio: novedades en streaming pasan por el filtro de fuentes",
          [e["label"] for e in inicio.datos_filas(
              PERF, TFalso(), url, filtrar_peliculas=lambda pelis: [p for p in pelis if p["id"] == 7001]
          )[108]] == ["Peli 7001"])
antes = TFalso.llamadas
inicio.datos_filas(PERF, TFalso(), url)
comprobar("inicio: la segunda vez abre al instante (catálogo en caché, sin pedir a TMDB)", TFalso.llamadas == antes)
filas = inicio.datos_filas(tempfile.mkdtemp(), None, url)
comprobar("inicio: sin clave de TMDB no se rompe (filas vacías)", all(v == [] for v in filas.values()))
comprobar("inicio: menú lateral compacto y retorno visible solo durante un vídeo",
          [m[0] for m in inicio.menu(url)] == ["Inicio", "Buscar", "Películas", "Series",
                                               "Mi espacio", "TV y deportes", "Más"]
          and inicio.menu(url, con_video=True)[1][0] == "Volver al vídeo")

# ---------------------------------------------------------------- pestañas Películas y Series
class TPestanas(TFalso):
    def populares(self, p): return self._r(5000)
    def por_genero(self, g, p): return self._r(6000 + g)
    def s_populares(self, p): return self._r(7000)
    def s_mejor_valoradas(self, p): return self._r(8000)
    def s_por_genero(self, g, p): return self._r(9000 + g)


PP = tempfile.mkdtemp(prefix="palantix_pestanas_")
pel = inicio.datos_pestana(PP, TPestanas(), url, "peliculas")
comprobar("pestaña Películas: 7 filas y ninguna de cine", sorted(pel) == [103, 104, 106, 107, 108, 109, 110]
          and all(len(v) == 20 for v in pel.values()))
comprobar("pestaña Películas: la fila Terror pide el género 27 y reproduce", pel[109][0]["label"] == "Peli %d" % (6000 + 27)
          and pel[109][0]["tipo"] == "reproducir")
ser = inicio.datos_pestana(PP, TPestanas(), url, "series")
comprobar("pestaña Series: las series abren sus temporadas", ser[106][0]["label"] == "Serie %d" % (9000 + 18)
          and ser[106][0]["tipo"] == "carpeta" and "accion=temporadas" in ser[106][0]["url"])
comprobar("pestaña Series: capítulos recientes abre la serie",
          ser[111][0]["label"] == "Serie 8000" and "accion=temporadas" in ser[111][0]["url"])
for sid, titulo in ((8001, "Completa"), (8002, "Al corriente"), (8003, "Con pendientes")):
    sg.marcar_visto(PP, {"tmdb": sid, "tipo": "episodio", "s": 1, "e": 1, "titulo": titulo})
nv._guardar(PP, {"8001": {"ultimo": {"e": 1}, "en_emision": False},
                 "8002": {"ultimo": {"e": 1}, "en_emision": True},
                 "8003": {"pendientes": 1}})
ser = inicio.datos_pestana(PP, TPestanas(), url, "series")
comprobar("pestaña Series: seguimiento visible y ordenado por estado",
          inicio.titulos("series")[101] == "Series en seguimiento" and
          [e["destacado"] for e in ser[101]] == ["Nuevo", "Al día", "Terminada"])
antes = TFalso.llamadas
inicio.datos_pestana(PP, TPestanas(), url, "peliculas")
comprobar("pestañas: la segunda vez abren al instante (caché)", TFalso.llamadas == antes)
comprobar("pestañas: títulos de las filas", inicio.titulos("series")[110] == "Documentales" and inicio.titulos("inicio")[101] == "Continuar viendo")
comprobar("menú lateral: Películas y Series cambian de pestaña sin salir",
          [(m[0], m[2], m[3]) for m in inicio.menu(url)][2:4] == [("Películas", "pestana", "peliculas"), ("Series", "pestana", "series")])

# Abre Suspense desde la misma pantalla que verá el usuario.
from resources.lib import explorar  # noqa: E402

acciones_genero = inicio.accesos_generos("peliculas", url, "logo.png")
comprobar("géneros: accesos directos a Suspense y a ocho géneros nuevos",
          {"Suspense", "Aventura", "Drama", "Crimen", "Animación", "Fantasía",
           "Romance", "Misterio", "Familiar"}.issubset({a["label"] for a in acciones_genero}))


class ElementoVisual:
    def __init__(self, etiqueta, label2=""):
        self.etiqueta, self.propiedades = etiqueta, {}
        self.tag = types.SimpleNamespace(setPlot=lambda plot: None, setResumePoint=lambda *args: None)

    def setArt(self, arte): self.arte = arte
    def getLabel(self): return self.etiqueta
    def setProperty(self, clave, valor): self.propiedades[clave] = valor
    def getProperty(self, clave): return self.propiedades.get(clave, "")
    def getVideoInfoTag(self): return self.tag


class FilaVisual:
    def __init__(self): self.reset()
    def reset(self): self.items, self.pos = [], 0
    def addItem(self, item): self.items.append(item)
    def addItems(self, items): self.items.extend(items)
    def size(self): return len(self.items)
    def getListItem(self, i): return self.items[i]
    def getSelectedItem(self): return self.items[self.pos] if self.items else None
    def getSelectedPosition(self): return self.pos
    def selectItem(self, i): self.pos = i


paginas_genero = []
abiertos_genero = []


def resultados_genero(parametros, pagina):
    paginas_genero.append((parametros["gid"], parametros.get("fuente"), pagina, parametros.get("orden")))
    fichas = [{"id": i, "title": "Suspense %d" % i, "poster_path": "/p.jpg", "backdrop_path": "/f.jpg"}
              for i in range(pagina * 20, pagina * 20 + 20)]
    return explorar.Resultados(fichas, 2, False, {str(pagina * 20)}, {str(pagina * 20 + 1)})


class VentanaInicioPrueba:
    def __init__(self, *args):
        self.filas = {i: FilaVisual() for i in [200, *inicio.TODAS]}
        self.propiedades = {}

    def getControl(self, i): return self.filas[i]
    def setProperty(self, k, v): self.propiedades[k] = v
    def getProperty(self, k): return self.propiedades.get(k, "")
    def clearProperty(self, k): self.propiedades.pop(k, None)
    def setFocusId(self, i): self.foco = i

    def doModal(self):
        self.onInit()
        self.filas[200].selectItem(2)
        self.onClick(200)
        indice = next(i for i, tarjeta in enumerate(self.filas[100].items) if tarjeta.etiqueta == "Suspense")
        self.filas[100].selectItem(indice)
        self.onClick(100)
        primera = self.filas[103].items[0]
        comprobar("explorador visual: abre Suspense con carátulas, fondo y estado en la misma ventana",
                  self.propiedades["pestana"] == "Suspense" and self.foco == 103
                  and primera.arte["poster"].endswith("/p.jpg") and primera.arte["fanart"].endswith("/f.jpg")
                  and primera.getProperty("seguida") == "Con fuente"
                  and len(self.filas[104].items) == 10 and not abiertos_genero)
        self.onClick(103)
        comprobar("explorador visual: abrir una carátula conserva el acceso a la ficha",
                  "accion=explorar_ficha" in abiertos_genero[-1] and "id=20" in abiertos_genero[-1])
        self.onAction(types.SimpleNamespace(getId=lambda: 6))
        comprobar("explorador visual: la página siguiente conserva el género",
                  paginas_genero[-1] == ("53", None, 2, None) and self.filas[103].items[0].etiqueta == "Suspense 40")
        self.filas[inicio.FILA_ORDEN].selectItem(2)
        self.onClick(inicio.FILA_ORDEN)
        comprobar("explorador visual: la pestaña de año queda activa y vuelve a la primera página",
                  paginas_genero[-1] == ("53", None, 1, "antiguo") and self.foco == inicio.FILA_ORDEN
                  and self.filas[inicio.FILA_ORDEN].getSelectedItem().getProperty("activa") == "1")
        self.filas[inicio.FILA_ACCIONES].selectItem(0)
        self.onClick(inicio.FILA_ACCIONES)
        comprobar("explorador visual: cambiar filtros vuelve a la primera página",
                  paginas_genero[-1] == ("53", "confirmadas", 1, "antiguo"))
        self.onAction(types.SimpleNamespace(getId=lambda: 92))
        comprobar("explorador visual: Atrás devuelve el foco al género que se abrió",
                  self.foco == 100 and self.filas[100].getSelectedItem().etiqueta == "Suspense")


gui_generos = types.SimpleNamespace(WindowXML=VentanaInicioPrueba, ListItem=ElementoVisual,
                                    Dialog=lambda: types.SimpleNamespace(select=lambda *args, **kw: 1))
addon_generos = types.SimpleNamespace(getAddonInfo=lambda k: "", getSetting=lambda k: "")
with patch.dict(sys.modules, {"xbmcgui": gui_generos,
                              "xbmc": types.SimpleNamespace(executebuiltin=abiertos_genero.append, getCondVisibility=lambda c: False)}):
    inicio.abrir(addon_generos, PP, TPestanas(), url, cargar_exploracion=resultados_genero)

class VentanaSubmenus(VentanaInicioPrueba):
    def getFocusId(self): return self.foco

    def doModal(self):
        self.onInit()
        self.cargar("series")
        self.setFocusId(106)
        self.filas[106].selectItem(1)
        serie = self.filas[106].getSelectedItem().etiqueta
        self.onClick(106)
        comprobar("submenús: las temporadas aparecen en el mismo menú visual",
                  self.propiedades["pestana"] == serie and self.filas[103].items[0].etiqueta == "Temporada 1")
        self.onClick(103)
        comprobar("submenús: la temporada abre episodios panorámicos en la misma ventana",
                  "Temporada 1" in self.propiedades["pestana"] and self.foco == 101
                  and self.filas[101].items[0].etiqueta == "1x01. Piloto")
        self.onAction(types.SimpleNamespace(getId=lambda: 92))
        self.onAction(types.SimpleNamespace(getId=lambda: 92))
        comprobar("submenús: Atrás vuelve a la serie seleccionada",
                  self.foco == 106 and self.filas[106].getSelectedItem().etiqueta == serie)
        accesos = inicio.FILA_ACCIONES
        comprobar("Series: géneros y novedades aparecen junto a Buscar series",
                  [item.etiqueta for item in self.filas[accesos].items] ==
                  ["Buscar series", "Explorar géneros", "Novedades"])
        self.setFocusId(accesos)
        self.filas[accesos].selectItem(0)
        self.onClick(accesos)
        orden = self.filas[inicio.FILA_ORDEN]
        comprobar("búsqueda visual: el texto y las pestañas aparecen juntos",
                  self.propiedades["pestana"] == "Mi serie" and orden.items[0].etiqueta == "Relevancia")
        orden.selectItem(3)
        self.onClick(inicio.FILA_ORDEN)
        comprobar("búsqueda visual: cambiar por año mantiene el texto y cambia las carátulas",
                  self.propiedades["pestana"] == "Mi serie" and self.filas[103].items[0].etiqueta == "antiguo"
                  and orden.getSelectedItem().getProperty("activa") == "1")
        self.onAction(types.SimpleNamespace(getId=lambda: 92))
        comprobar("búsqueda visual: Atrás vuelve directamente al acceso Buscar series",
                  self.foco == accesos and self.filas[accesos].getSelectedItem().etiqueta == "Buscar series")
        menu_lateral = self.filas[200]
        mi_espacio = next(i for i, item in enumerate(menu_lateral.items) if item.etiqueta == "Mi espacio")
        menu_lateral.selectItem(mi_espacio)
        self.setFocusId(200)
        self.onClick(200)
        comprobar("Mi espacio abre tarjetas y resalta su apartado lateral",
                  menu_lateral.getSelectedItem().getProperty("activa") == "1"
                  and self.filas[101].getSelectedItem().getProperty("opcion_menu") == "1")
        self.onClick(101)
        comprobar("seguimiento visual: inicialmente muestra la recomendación del 1x02",
                  self.filas[101].getSelectedItem().etiqueta == "1x02")
        sg.marcar_visto(PP, {"tipo": "episodio", "tmdb": 4242, "s": 1, "e": 3})
        self.onInit()
        comprobar("seguimiento visual: al volver del vídeo actualiza el episodio y conserva el foco",
                  self.foco == 101 and self.filas[101].getSelectedItem().etiqueta == "1x04")
        self.onClick(101)
        comprobar("seguimiento visual: cancelar abre los capítulos dentro de Palantix",
                  self.foco == 101 and self.filas[101].getSelectedItem().etiqueta == "1x01. Piloto"
                  and self.filas[accesos].items[0].etiqueta == "Ver temporadas")
        self.onAction(types.SimpleNamespace(getId=lambda: 92))
        comprobar("seguimiento visual: Atrás recupera la tarjeta de la serie",
                  self.filas[101].getSelectedItem().etiqueta == "1x04")
        self.reproducir(url(accion="reproducir", tipo="episodio", e=7, desde_seguimiento=1))
        comprobar("seguimiento visual: confirmar empieza desde cero sin el diálogo de Kodi",
                  abiertos_genero[-1].startswith("PlayMedia(")
                  and "desde_cero=1" in abiertos_genero[-1] and abiertos_genero[-1].endswith(",noresume)"))
        sg.quitar(PP, 4242)


from resources.lib import menu_visual  # noqa: E402


def directorio_visual_prueba(destino):
    param = menu_visual.parametros(destino)
    accion = param.get("accion")
    if accion == "temporadas":
        contenido, etiqueta, siguiente = "seasons", "Temporada 1", url(accion="capitulos", s=1, titulo=param["titulo"])
    elif accion == "capitulos":
        contenido, etiqueta, siguiente = "episodes", "1x01. Piloto", url(accion="reproducir", tipo="episodio", s=1, e=1)
    elif accion == "s_buscar":
        contenido, etiqueta, siguiente = "tvshows", param.get("orden", "origen"), url(accion="temporadas", id=1)
    elif accion == "mi_espacio":
        contenido, etiqueta, siguiente = "", "Mis series", url(accion="seguir", estado="todos")
    elif accion == "seguir":
        episodio = 4 if "4242" in sg.leer(PP) else 2
        contenido, etiqueta, siguiente = "episodes", "1x%02d" % episodio, url(accion="reproducir", e=episodio, desde_seguimiento=1)
    else:
        return None
    item = ElementoVisual(etiqueta)
    if accion == "seguir":
        item.setProperty("IsPlayable", "true")
    if accion == "mi_espacio":
        item.setProperty("opcion_menu", "1")
    item.getArt = lambda k: "/p.jpg"
    item.tag.getDuration = lambda: 90
    item.tag.getPlot = lambda: ""
    item.tag.getPlayCount = item.tag.getResumeTime = item.tag.getResumeTimeTotal = lambda: 0
    directorio = menu_visual.Directorio(None)
    directorio.contenido = contenido
    directorio.destino = destino
    if accion == "s_buscar":
        directorio.destino = url(accion=accion, q=param.get("q", "Mi serie"), orden=etiqueta)
        directorio.orden = (explorar.ORDENES_BUSQUEDA, etiqueta, "", directorio.destino)
    directorio.items.append((siguiente, menu_visual.Elemento(item), contenido == "seasons"))
    return directorio


gui_generos.WindowXML = VentanaSubmenus


def elegir_seguimiento_prueba(destino):
    if menu_visual.parametros(destino).get("e") == "7":
        return url(accion="reproducir", tipo="episodio", e=7, desde_cero=1), True
    return url(accion="capitulos", s=1, enfocar=1), False


with patch.dict(sys.modules, {"xbmcgui": gui_generos,
                              "xbmc": types.SimpleNamespace(executebuiltin=abiertos_genero.append, getCondVisibility=lambda c: False)}):
    inicio.abrir(addon_generos, PP, TPestanas(), url, cargar_directorio=directorio_visual_prueba,
                 elegir_seguimiento=elegir_seguimiento_prueba)

# La copia remota anterior sigue disponible al caducar o si el servidor falla.
from urllib.error import HTTPError  # noqa: E402
from resources.lib import listas  # noqa: E402

with tempfile.TemporaryDirectory() as cache_listas:
    origen = "https://ejemplo.invalid/catalogo.json"
    contenido = b'[{"titulo":"Ejemplo","url":"https://ejemplo.invalid/anterior.mp4"}]'
    respuesta = io.BytesIO(contenido)
    respuesta.headers = {"ETag": '"revision-a"'}
    with patch("urllib.request.urlopen", return_value=respuesta):
        listas.cargar(origen, cache_listas)
    solicitudes = []
    error_304 = HTTPError(origen, 304, "Not Modified", {}, None)
    with patch("urllib.request.urlopen", side_effect=error_304) as obtener:
        guardada = listas.cargar(origen, cache_listas, ttl=0, al_caducar=lambda: solicitudes.append(True))
        comprobar("listas: la copia caducada abre sin esperar a HTTP", bool(guardada) and solicitudes == [True]
                  and not obtener.called)
        revalidada = listas.cargar(origen, cache_listas, ttl=0)
        comprobar("listas: ETag y HTTP 304 conservan el catálogo",
                  revalidada == guardada and obtener.call_args.args[0].get_header("If-none-match") == '"revision-a"')
    with patch("urllib.request.urlopen", return_value=io.BytesIO(b"<html>Error</html>")):
        anterior = listas.cargar(origen, cache_listas, ttl=0)
        comprobar("listas: una respuesta inválida conserva la copia", anterior == revalidada)
    nueva = io.BytesIO(contenido.replace(b"anterior.mp4", b"nuevo.mp4"))
    with patch("urllib.request.urlopen", return_value=nueva):
        actualizada = listas.cargar(origen, cache_listas, ttl=0)
        comprobar("listas: guardar cambios conserva el título y actualiza el enlace",
                  actualizada[0]["url"].endswith("/nuevo.mp4")
                  and listas.cargar(origen, cache_listas, solo_cache=True) == actualizada)

comprobar("VPN aparece en el lateral solo en Android",
          "VPN" not in [item[0] for item in inicio.menu(url)]
          and "VPN" in [item[0] for item in inicio.menu(url, con_vpn=True)])
class VentanaInicioSinEspera(VentanaInicioPrueba):
    def getFocusId(self):
        return self.foco

    def doModal(self):
        antes = TFalso.llamadas
        self.onInit()
        comprobar("inicio abre sin consultar TMDB con la copia caducada y solicita renovación",
                  TFalso.llamadas == antes and self.filas[103].getSelectedItem().etiqueta == "Guardada"
                  and solicitudes_inicio == [("inicio", True, False, False)])
        inicio.renovar_catalogo(perfil_arranque, t_arranque, "inicio")
        self.onClick(inicio.CONTROL_RENOVAR)
        comprobar("inicio incorpora el catálogo nuevo sin cambiar de pantalla ni perder el foco",
                  self.filas[103].getSelectedItem().etiqueta != "Guardada" and self.foco == 103
                  and solicitudes_inicio == [("inicio", True, False, False)])


with tempfile.TemporaryDirectory() as perfil_arranque:
    t_arranque = TFalso()
    solicitudes_inicio = []
    with open(os.path.join(perfil_arranque, "inicio_cache.json"), "w", encoding="utf-8") as f:
        json.dump({"idioma": t_arranque.idioma, "region": t_arranque.region, "fecha": 0,
                   "datos": {"tendencias": [{"id": 123, "title": "Guardada"}]}}, f)
    gui_generos.WindowXML = VentanaInicioSinEspera
    with patch.dict(sys.modules, {"xbmcgui": gui_generos,
                                  "xbmc": types.SimpleNamespace(getCondVisibility=lambda c: False)}):
        inicio.abrir(addon_generos, perfil_arranque, t_arranque, url,
                     solicitar_actualizacion=lambda *a: solicitudes_inicio.append(a))

from resources.lib import vpn  # noqa: E402

for rutas, ip, mascara, puerta, esperado in (
    (("10.2.0.2", "10.2.0.2", ""), "10.2.0.2", "255.255.255.255", "", "verde"),
    (("10.2.0.2", "10.2.0.2", ""), "10.2.0.2", "255.255.255.0", "10.2.0.1", "ambar"),
    (("10.2.0.2", "10.2.0.2", "2001:db8::1"), "10.2.0.2", "255.255.255.255", "", "ambar"),
    (("", "", "2a07:b944::2:2"), "", "", "", "verde"),
    (("192.168.1.4", "192.168.1.4", ""), "192.168.1.4", "255.255.255.0", "192.168.1.1", "rojo"),
    (("192.168.1.4", "10.2.0.2", ""), "192.168.1.4", "255.255.255.0", "192.168.1.1", "ambar"),
    (("10.2.0.2", "10.2.0.2", ""), "", "", "", "ambar"),
):
    etiquetas_red = dict(zip(("Network.IPAddress", "Network.SubnetMask", "Network.GatewayAddress"), (ip, mascara, puerta)))
    with patch.object(vpn, "_origen", side_effect=rutas):
        comprobar(f"VPN: ruta {rutas} reconocida como {esperado}", vpn.estado(etiquetas_red.__getitem__) == esperado)

from resources.lib import audio, etiquetas  # noqa: E402
from resources.lib.providers import Fuente, Peli  # noqa: E402

with tempfile.TemporaryDirectory() as carpeta_audio:
    peli_audio = Peli("Ejemplo", tmdb_id=1, tipo="episodio", temporada=1, episodio=2)
    mal_anunciada = Fuente("Castellano · 4K", "https://ejemplo.invalid/1.mkv")
    con_audio = Fuente("Multi · 720p", "https://ejemplo.invalid/2.mkv")
    for fuente, pistas in ((mal_anunciada, [{"language": "eng"}]), (con_audio, [{"language": "es-es"}])):
        clave = audio.clave_fuente(peli_audio, fuente)
        audio.guardar_comprobacion(carpeta_audio, clave, audio.comprobar_pistas(pistas))
    verificadas = audio.leer_comprobaciones(carpeta_audio)
    ordenadas = etiquetas.ordenar([mal_anunciada, con_audio], idioma="CAST", calidad_primero=True,
                                  comprobar_audio=lambda f: verificadas.get(audio.clave_fuente(peli_audio, f)))
    comprobar("la pista comprobada sube por delante del falso castellano anunciado",
              ordenadas[0][0] == con_audio and ordenadas[0][1]["audio_verificado"]
              and "Sin español · Verificado" in etiquetas.resumen_fuente(*ordenadas[-1]))
comprobar("una pista sin metadatos de idioma no se guarda como negativa",
          audio.comprobar_pistas([{"language": "und"}]) is None)

elecciones = iter((0, 1))
pistas_kodi = {"audiostreams": [{"index": 3, "language": "eng"}, {"index": 7, "language": "es-es"}],
               "currentaudiostream": {"index": 3}}
aplicadas = []
reproduciendo = types.SimpleNamespace(isPlayingVideo=lambda: True, setAudioStream=aplicadas.append)
kodi_pistas = types.SimpleNamespace(Player=lambda: reproduciendo,
                                   executeJSONRPC=lambda _: json.dumps({"result": pistas_kodi}),
                                   executebuiltin=aplicadas.append)
gui_pistas = types.SimpleNamespace(Dialog=lambda: types.SimpleNamespace(select=lambda *a, **k: next(elecciones)))
with patch.dict(sys.modules, {"xbmc": kodi_pistas, "xbmcgui": gui_pistas}):
    audio.controles_video()
comprobar("el selector propio cambia a la pista real y devuelve el vídeo a pantalla completa",
          aplicadas == [7, "ActivateWindow(fullscreenvideo)"])

# Formatos de los complementos que usa la guía de Dani.
from resources.lib import catalogos_stremio, http, simkl, subtitulos  # noqa: E402

manifiesto_guiado = {"resources": ["catalog", "meta"], "catalogs": [
    {"type": "series", "id": "simkl.upnext", "name": "Siguiente episodio", "extraSupported": ["skip"]},
    {"type": "movie", "id": "mdblist.123", "name": "Estrenos digitales"},
    {"type": "series", "id": "mdblist.456", "name": "Episodios recién emitidos"},
    {"type": "movie", "id": "search", "name": "Buscar", "extra": [{"name": "search", "isRequired": True}]},
]}
serie_guiada = {"type": "series", "id": "simkl_upnext_tt123_S1E4", "name": "Ejemplo - S1E4",
                "behaviorHints": {"defaultVideoId": "tt123:1:4"},
                "poster": "https://ejemplo.invalid/miniatura.jpg"}
with tempfile.TemporaryDirectory() as perfil_guiado:
    def pedir_catalogos(enlace, **_):
        if enlace.endswith("/manifest.json"):
            return manifiesto_guiado
        if "/simkl.upnext" in enlace:
            return {"metas": [serie_guiada]}
        return {"metas": []}

    origen_guiado = "stremio://ejemplo.invalid/perfil/manifest.json"
    cliente_guiado = catalogos_stremio.CatalogosStremio(origen_guiado)
    with patch.object(http, "get_json", side_effect=pedir_catalogos) as peticion:
        nombre, filas, siguiente = cliente_guiado.pagina("series", "simkl.upnext", 20)
        comprobar("guía: enlace stremio, paginación skip y siguiente capítulo de Simkl",
                  (nombre, filas[0]["id"], filas[0]["episodio"], siguiente) ==
                  ("Siguiente episodio", "tt123", 4, 21)
                  and "/skip=20.json" in peticion.call_args.args[0])
        catalogos_stremio.renovar_inicio(perfil_guiado, origen_guiado)
    filas, fecha = catalogos_stremio.leer_inicio(perfil_guiado, origen_guiado)
    comprobar("guía: el inicio conserva el orden de las listas y separa los perfiles",
              list(filas) == ["series/simkl.upnext", "movie/mdblist.123", "series/mdblist.456"] and fecha > 0
              and not catalogos_stremio.leer_inicio(perfil_guiado, origen_guiado.replace("/perfil/", "/otro/"))[0])

subs_guia = {"subtitles": [
    {"url": "https://ejemplo.invalid/completo.srt", "lang": "spa"},
    {"url": "https://ejemplo.invalid/forzado.srt", "lang": "spa", "label": "Castellano [Forced]"},
    {"url": "https://ejemplo.invalid/english.srt", "lang": "eng", "forced": True},
]}
with patch.object(http, "get_json", side_effect=[{"types": ["series"], "resources": ["subtitles"]}, subs_guia]):
    sd = subtitulos.SubtitulosStremio("https://ejemplo.invalid/subdl/manifest.json")
    comprobar("guía: el respaldo en castellano solo elige pistas forzadas explícitas",
              sd.buscar("tt123", "es", 1, 4, forzados=True) == ["https://ejemplo.invalid/forzado.srt"])
comprobar("guía: Simkl registra el episodio concreto sin marcar toda la temporada",
          simkl.visto({"tipo": "episodio", "tmdb": 55, "s": 1, "e": 4}) ==
          {"shows": [{"ids": {"tmdb": "55"}, "seasons": [{"number": 1, "episodes": [{"number": 4}]}]}]})

print("\n%s" % ("TODO CORRECTO" if not fallos else "%d FALLOS" % fallos))
sys.exit(1 if fallos else 0)
