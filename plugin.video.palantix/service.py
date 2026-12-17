"""Servicio en segundo plano de Palantix (arranca con Kodi).

Vigila lo que se reproduce desde Palantix y:
  - Siguiente capítulo: al acercarse el final, cuenta atrás y lanza el siguiente (se puede cancelar).
  - Avisa a los módulos opcionales (Trakt, saltar intro) mediante «ganchos».

main.py deja los datos de lo que va a sonar en propiedades de la ventana principal (10000):
  palantix.meta       JSON {tipo, tmdb, s, e, titulo}
  palantix.siguiente  JSON {url, etiqueta}
"""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import xbmc
import xbmcaddon
import xbmcgui

VENTANA = xbmcgui.Window(10000)


def ajuste(clave, defecto=""):
    try:
        return xbmcaddon.Addon().getSetting(clave) or defecto
    except Exception:
        return defecto


def propiedad_json(nombre):
    try:
        return json.loads(VENTANA.getProperty(nombre) or "null")
    except ValueError:
        return None


def log(msg):
    xbmc.log("[Palantix servicio] %s" % msg, xbmc.LOGINFO)


class Reproductor(xbmc.Player):
    def __init__(self):
        super().__init__()
        self.meta = None
        self.siguiente = None
        self.reintento = ""
        self.error_pendiente = None
        self.ofrecido = False
        self.intentos_audio = 0
        self.cola_subtitulos = ThreadPoolExecutor(max_workers=1)
        self.subtitulos_pendientes = None
        self.ganchos = []  # módulos opcionales: objetos con al_empezar/al_avanzar/al_parar
        try:
            from resources.lib import ganchos
            self.ganchos = ganchos.cargar(log)
        except Exception as e:
            log("Sin ganchos opcionales: %s" % e)

    # --- eventos de Kodi
    def onAVStarted(self):
        self.reintento = ""
        self.error_pendiente = None
        self.subtitulos_pendientes = None
        self.meta = propiedad_json("palantix.meta")
        self.siguiente = propiedad_json("palantix.siguiente")
        self.ofrecido = False
        # las propiedades son de un solo uso: si luego se reproduce otra cosa, no la confundimos
        VENTANA.clearProperty("palantix.meta")
        VENTANA.clearProperty("palantix.siguiente")
        if self.meta:
            log("Reproduciendo %s" % self.meta.get("titulo"))
            self.intentos_audio = 3
            self._gancho("al_empezar", self.meta, self)

    def comprobar_audio(self):
        from resources.lib import audio, intro

        self.intentos_audio -= 1
        datos = audio.propiedades(xbmc)
        pistas = datos.get("audiostreams") or []
        variantes = audio.comprobar_pistas(pistas)
        if self.intentos_audio and not variantes:
            return
        self.intentos_audio = 0
        prioridad = self.meta.get("prioridad_audio") or ()
        actual = (datos.get("currentaudiostream") or {}).get("index")
        pista = audio.pista_preferida(pistas, prioridad, actual)
        pista_activa = actual
        if (pista is not None and pista != actual and not xbmc.getCondVisibility(intro.CONTROLES_KODI)
                and not xbmc.getCondVisibility("System.HasActiveModalDialog")):
            try:
                self.setAudioStream(pista)
                pista_activa = pista
            except RuntimeError:
                log("Kodi no pudo aplicar el idioma de audio preferido")
        clave = self.meta.get("clave_audio")
        if clave:
            import xbmcvfs

            perfil = xbmcvfs.translatePath(xbmcaddon.Addon().getAddonInfo("profile"))
            audio.guardar_comprobacion(os.path.join(perfil, "cache"), clave, variantes)
        if variantes == [] and self.meta.get("anuncia_espanol"):
            xbmcgui.Dialog().notification(
                "Audio de la fuente", "Kodi no detectó ninguna pista en español.", xbmcgui.NOTIFICATION_INFO, 5000)

        pista_real = next((p for p in pistas if p.get("index") == pista_activa), datos.get("currentaudiostream") or {})
        self.preparar_subtitulos(datos, pista_real)

    def preparar_subtitulos(self, datos, pista):
        from resources.lib import audio, intro, subtitulos

        config = self.meta.get("subtitulos")
        if not config or config["modo"] == 0 or intro.controles_en_uso(xbmc):
            return
        codigo = (pista.get("language") or "").lower()
        en_espanol = bool(audio.idioma(pista))
        if not en_espanol and codigo in ("", "und", "unknown", "unk", "mul", "mis", "zxx"):
            if self.intentos_audio == 0 and not self.meta.get("subtitulos_reintento"):
                self.meta["subtitulos_reintento"] = True
                self.intentos_audio = 2
            return
        forzada = next((p for p in datos.get("subtitles", []) if en_espanol and audio.idioma(p)
                        and subtitulos.es_forzado(p)), None)
        if forzada:
            self.setSubtitleStream(forzada["index"])
            self.showSubtitles(True)
            return
        if en_espanol:
            self.showSubtitles(False)
        elif datos.get("subtitleenabled"):
            actual = datos.get("currentsubtitle") or {}
            if audio.idioma(actual):
                return
        if ajuste("os_apikey") or ajuste("subdl_manifiesto"):
            tarea = self.cola_subtitulos.submit(descargar_subtitulos, config, en_espanol)
            self.subtitulos_pendientes = tarea, pista.get("index")

    def aplicar_subtitulos(self):
        from resources.lib import audio, intro

        pendiente = self.subtitulos_pendientes
        if pendiente is None or not pendiente[0].done():
            return
        self.subtitulos_pendientes = None
        tarea, indice = pendiente
        ruta = tarea.result()
        pista_actual = audio.propiedades(xbmc).get("currentaudiostream") or {}
        if (ruta and pista_actual.get("index") == indice and not intro.controles_en_uso(xbmc)
                and not xbmc.getCondVisibility("System.HasActiveModalDialog")):
            self.setSubtitles(ruta)
            self.showSubtitles(True)

    def onPlayBackError(self):
        solicitud = propiedad_json("palantix.meta") or {}
        reciente = time.time() - solicitud.get("inicio_solicitado", 0) < 90
        if self.meta or reciente:
            # Kodi puede comunicar el error del intento anterior durante un cambio de canal.
            self.error_pendiente = (time.monotonic() + 3, solicitud, bool(self.meta), reciente)

    def comprobar_error(self):
        if self.error_pendiente is None or time.monotonic() < self.error_pendiente[0]:
            return
        _, solicitud, continuacion, reciente = self.error_pendiente
        self.error_pendiente = None
        nueva = propiedad_json("palantix.meta") or {}
        if self.isPlayingVideo() or nueva.get("inicio_solicitado") != solicitud.get("inicio_solicitado"):
            return
        VENTANA.setProperty("palantix.ultimo_error", "Error de Kodi al continuar el vídeo" if continuacion
                            else "Error de Kodi al iniciar el vídeo")
        if reciente and solicitud.get("reintento"):
            self.reintento = solicitud["reintento"]
        else:
            xbmcgui.Dialog().notification("Palantix", "Kodi no pudo abrir o continuar el vídeo. Prueba otra fuente.",
                                         xbmcgui.NOTIFICATION_WARNING, 7000)
        VENTANA.clearProperty("palantix.meta")
        VENTANA.clearProperty("palantix.siguiente")
        self._fin(terminado=False)

    def onPlayBackStopped(self):
        self._fin(terminado=False)

    def onPlayBackEnded(self):
        self._fin(terminado=True)

    def _fin(self, terminado):
        meta, self.meta = self.meta, None
        self.siguiente = None
        self.intentos_audio = 0
        self.subtitulos_pendientes = None
        if meta:
            self._gancho("al_parar", meta, self, terminado)
            self._gancho("al_valorar", meta, self)

    def _gancho(self, nombre, *args):
        for g in self.ganchos:
            try:
                getattr(g, nombre, lambda *a: None)(*args)
            except Exception as e:
                log("Gancho %s.%s falló: %s" % (type(g).__name__, nombre, e))

    # --- cada segundo
    def vigilar(self):
        self.comprobar_error()
        if self.reintento and not self.isPlayingVideo():
            destino = self.reintento
            self.reintento = ""
            if xbmcgui.Dialog().yesno("Palantix", "Kodi no pudo iniciar el vídeo. ¿Quieres elegir otra fuente?"):
                from resources.lib.progreso import comando_reproducir
                xbmc.executebuiltin(comando_reproducir(destino))
        if not self.meta or not self.isPlayingVideo():
            return
        try:
            if self.intentos_audio:
                self.comprobar_audio()
            self.aplicar_subtitulos()
        except (RuntimeError, ValueError, OSError):
            log("No se pudo aplicar el subtítulo")
        try:
            total, actual = self.getTotalTime(), self.getTime()
        except RuntimeError:
            return
        if total <= 0:
            return
        self._gancho("al_avanzar", self.meta, self, actual, total)
        quedan = total - actual
        aviso = int(ajuste("siguiente_seg", "30") or 30)
        if (self.siguiente and not self.ofrecido and ajuste("siguiente_activo", "true") == "true"
                and 0 < quedan <= aviso and total > 300):
            from resources.lib.intro import puede_mostrar_aviso

            if puede_mostrar_aviso(xbmc):
                self.ofrecido = True
                self.ofrecer_siguiente(quedan)

    def ofrecer_siguiente(self, quedan):
        from resources.lib.intro import controles_en_uso
        from resources.lib.progreso import comando_reproducir

        sig = self.siguiente
        espera = max(3, min(10, int(quedan) - 2))
        android = xbmc.getCondVisibility("System.Platform.Android")
        if android:
            dlg = xbmcgui.DialogProgressBG()
            instruccion = "Abre los controles de Kodi para cancelar."
        else:
            dlg = xbmcgui.DialogProgress()
            instruccion = "Pulsa Cancelar para terminar de ver este."
        dlg.create("Siguiente capítulo", "%s · %s" % (sig["etiqueta"], instruccion))
        try:
            for i in range(espera * 10):
                if ((not android and dlg.iscanceled()) or not self.isPlayingVideo()
                        or controles_en_uso(xbmc)):
                    return
                texto = "%s · %d s. %s" % (sig["etiqueta"], espera - i // 10, instruccion)
                porcentaje = 100 * i // (espera * 10)
                if android:
                    dlg.update(porcentaje, "Siguiente capítulo", texto)
                else:
                    dlg.update(porcentaje, texto)
                xbmc.sleep(100)
        finally:
            dlg.close()
        log("Siguiente capítulo: %s" % sig["etiqueta"])
        xbmc.executebuiltin(comando_reproducir(sig["url"]))


def descargar_subtitulos(datos, forzados):
    import xbmcvfs
    from resources.lib import subtitulos, tmdb

    addon = xbmcaddon.Addon()
    perfil = xbmcvfs.translatePath(addon.getAddonInfo("profile"))
    cliente = tmdb.TMDB(tmdb.limpiar_clave(ajuste("tmdb_key")))
    carpeta = os.path.join(perfil, "subtitulos")
    ruta = subtitulos.buscar_descarga(ajuste, datos, carpeta, cliente.imdb_id, forzados=forzados, log=log)
    if ruta:
        subtitulos.limpiar_cache(carpeta)
    return ruta


def avisar_caducidad():
    """Una vez al día: avisa si alguna cuenta Debrid caduca en 7 días o menos."""
    import time
    hoy = time.strftime("%Y-%m-%d")
    addon = xbmcaddon.Addon()
    if addon.getSetting("aviso_caducidad") == "false" or addon.getSetting("ultimo_aviso") == hoy:
        return
    addon.setSetting("ultimo_aviso", hoy)
    try:
        import os
        import xbmcvfs
        from resources.lib import debrid

        class Aj:
            def get(self, k):
                return addon.getSetting(k)

            def set(self, k, v):
                addon.setSetting(k, v)

        cache = os.path.join(xbmcvfs.translatePath(addon.getAddonInfo("profile")), "cache")
        for texto in debrid.avisos_caducidad(debrid.activos(Aj(), cache_dir=cache, log=log)):
            xbmcgui.Dialog().notification("Palantix", texto, xbmcgui.NOTIFICATION_WARNING, 8000)
            log(texto)
    except Exception as e:
        log("Aviso de caducidad: %s" % e)


def comprobar_novedades():
    """Refresca las series en seguimiento y avisa de cada capítulo nuevo."""
    addon = xbmcaddon.Addon()
    clave = "".join(addon.getSetting("tmdb_key").split())
    if not clave or addon.getSetting("aviso_novedades") == "false":
        return
    try:
        import xbmcvfs
        from resources.lib import novedades, seguimiento, tmdb, trakt
        perfil = xbmcvfs.translatePath(addon.getAddonInfo("profile"))
        idioma, region = tmdb.idioma_de(addon.getSetting("idioma_cat") or 0)
        t = tmdb.TMDB(clave, idioma, region)
        vistos = {}
        if seguimiento.leer(perfil):
            ajustes = SimpleNamespace(get=addon.getSetting, set=addon.setSetting)
            vistos = trakt.Trakt(ajustes, log=log, timeout=5).historial_episodios(os.path.join(perfil, "cache"))
        for titulo, ult in novedades.refrescar(perfil, t, log=log, vistos_trakt=vistos):
            texto = "Nuevo capítulo de %s: %dx%02d" % (titulo, ult["s"], ult["e"])
            xbmcgui.Dialog().notification("Palantix", texto, xbmcaddon.Addon().getAddonInfo("icon"), 10000)
            log(texto)
    except Exception as e:
        log("Novedades: %s" % e)


def actualizar_solo():
    """Avisa al detectar una versión. En Android, Kodi gestiona la instalación."""
    addon = xbmcaddon.Addon()
    try:
        from resources.lib import actualizar
        local, remota = addon.getAddonInfo("version"), actualizar.version_remota()
        if not actualizar.hay_nueva(local, remota):
            return
        if addon.getSetting("ultima_version_avisada") != remota:
            xbmcgui.Dialog().notification(
                "Palantix", "Versión %s disponible. Actualiza desde la ficha del complemento en Kodi." % remota,
                addon.getAddonInfo("icon"), 8000)
            addon.setSetting("ultima_version_avisada", remota)
        if (not xbmc.getCondVisibility("System.Platform.Android")
                and addon.getSetting("auto_actualizar") != "false"):
            actualizar.pedir_a_kodi(log)
    except Exception as e:
        log("Actualización: %s" % e)


def comprobar_fuentes(revisar_avisos=False):
    """Procesa un lote sin bloquear el reproductor ni los listados."""
    import xbmcvfs
    from resources.lib import avisos_fuentes, disponibilidad, fuentes_catalogo, mislistas, tmdb

    addon = xbmcaddon.Addon()
    ajustes = addon.getSetting
    episodios = ajustes("comprobar_fuentes_episodios") == "true"
    perfil = xbmcvfs.translatePath(addon.getAddonInfo("profile"))
    cache = os.path.join(perfil, "cache")
    avisos = avisos_fuentes.leer(perfil) if revisar_avisos else []
    por_avisar = [f for f, avisado in avisos if not avisado]
    ahora = time.time()
    plataformas = avisos_fuentes.lista_plataformas(perfil, pendientes=True, ahora=ahora) if revisar_avisos else []
    if not (por_avisar or plataformas) and not os.path.isfile(os.path.join(cache, "disponibilidad.sqlite")):
        return
    clave = tmdb.limpiar_clave(ajustes("tmdb_key"))
    idioma, region = tmdb.idioma_de(ajustes("idioma_cat") or 0)
    cliente = tmdb.TMDB(clave, idioma, region) if clave else None
    if cliente:
        for id_aviso, ficha, ids, _ in plataformas:
            try:
                datos = cliente.donde_ver(ficha["tipo"], ficha["tmdb_id"])
                coincide = ", ".join(avisos_fuentes.proveedores_disponibles(datos, ids))
                espera = 6 * 3600
            except (OSError, ValueError):
                coincide, espera = "", 900
            guardado = avisos_fuentes.registrar_plataforma(perfil, id_aviso, ids, ahora + espera, coincide)
            if coincide and guardado:
                xbmcgui.Dialog().notification("Disponible en plataforma", "%s · %s" % (ficha["title"], coincide),
                                             xbmcgui.NOTIFICATION_INFO, 5500)
    origenes = [l["origen"] for l in mislistas.leer(perfil)]
    _, proveedores = fuentes_catalogo.consulta(cliente, ajustes, origenes, cache, log)
    pref = fuentes_catalogo.preferencias(ajustes)

    def consultar(ficha):
        fallos = []
        buscar, _ = fuentes_catalogo.consulta(
            cliente, ajustes, origenes, cache, log, fallos.append, segundo_plano=True)
        disponible = fuentes_catalogo.hay_fuentes(ficha, buscar, pref)
        return None if fallos and not disponible else disponible

    if por_avisar:
        cola_avisos = (proveedores, pref, "avisos")
        disponibilidad.filtrar(por_avisar[:200], cache, cola_avisos)
        disponibilidad.comprobar_lote(cache, cola_avisos, consultar)
        confirmadas, _ = disponibilidad.filtrar(por_avisar[:200], cache, cola_avisos)
        for ficha in confirmadas:
            if avisos_fuentes.avisar(perfil, ficha["id"]):
                titulo = ficha["title"]
                if "episodio" in ficha:
                    titulo += " · %dx%02d" % (ficha["temporada"], ficha["episodio"])
                xbmcgui.Dialog().notification("Fuente confirmada", titulo, xbmcgui.NOTIFICATION_INFO, 5500)
    if episodios:
        disponibilidad.comprobar_lote(cache, (proveedores, pref, "episodios"), consultar)
    disponibilidad.comprobar_lote(cache, (proveedores, pref), consultar)


def abrir_al_arrancar(monitor, reproductor):
    """Abre Palantix una vez por sesión de Kodi, aunque se recargue el servicio."""
    marca = "palantix.arranque_comprobado"
    if VENTANA.getProperty(marca):
        return
    VENTANA.setProperty(marca, "1")

    if ajuste("inicio_automatico") != "true" or monitor.waitForAbort(1):
        return
    inicio_kodi = "Window.IsActive(Startup) | Window.IsActive(Splash) | Window.IsActive(StartWindow)"
    for _ in range(15):
        if reproductor.isPlaying() or xbmc.getCondVisibility("System.HasActiveModalDialog"):
            return
        if xbmc.getCondVisibility("Window.IsActive(Home)"):
            xbmc.executebuiltin("RunAddon(plugin.video.palantix)")
            return
        if not xbmc.getCondVisibility(inicio_kodi) or monitor.waitForAbort(1):
            return


def main():
    monitor = xbmc.Monitor()
    reproductor = Reproductor()
    log("Arrancado")
    abrir_al_arrancar(monitor, reproductor)
    if not monitor.waitForAbort(20):  # dejamos que Kodi termine de arrancar
        actualizar_solo()
        avisar_caducidad()
    segundos = 0
    pendiente = None
    ultimo_aviso = -60
    with ThreadPoolExecutor(max_workers=1) as consultas:
        while not monitor.abortRequested():
            reproductor.vigilar()
            if segundos % 3 == 0 and (pendiente is None or pendiente.done()):
                if pendiente is not None and pendiente.exception() is not None:
                    log("No se pudo actualizar el índice de fuentes")
                if not reproductor.isPlayingVideo():
                    revisar_avisos = segundos - ultimo_aviso >= 60
                    if revisar_avisos:
                        ultimo_aviso = segundos
                    pendiente = consultas.submit(comprobar_fuentes, revisar_avisos)
                else:
                    pendiente = None
            if segundos % (6 * 3600) == 40 and not reproductor.isPlayingVideo():  # al arrancar y cada 6 h
                comprobar_novedades()
                if segundos > 40:
                    actualizar_solo()
            segundos += 1
            if monitor.waitForAbort(1):
                break
    log("Parado")


if __name__ == "__main__":
    main()
