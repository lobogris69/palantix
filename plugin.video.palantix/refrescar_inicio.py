"""Renueva las filas de inicio fuera de la ventana de Kodi."""
import os
import sys
from types import SimpleNamespace

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib import catalogos_stremio, inicio, novedades, progreso, seguimiento, tmdb, trakt


def main():
    if len(sys.argv) != 6:
        return
    pestana, catalogo, actualizar_seguimiento, carteles, ventana = sys.argv[1:]
    if pestana not in inicio.NOMBRE_PESTANA or not ventana.isdecimal():
        return
    ventana = int(ventana)
    addon = xbmcaddon.Addon("plugin.video.palantix")
    clave = tmdb.limpiar_clave(addon.getSetting("tmdb_key"))
    if not clave:
        return
    idioma, region = tmdb.idioma_de(addon.getSetting("idioma_cat") or 0)
    try:
        orden = int(addon.getSetting("orden_listas"))
    except ValueError:
        orden = 0
    ordenes = list(tmdb.ORDENES)
    t = tmdb.TMDB(clave, idioma, region, orden=ordenes[orden] if 0 <= orden < len(ordenes) else ordenes[0])
    perfil = xbmcvfs.translatePath(addon.getAddonInfo("profile"))
    cache = os.path.join(perfil, "cache")

    def avisar():
        try:
            if xbmcgui.Window(ventana).getProperty("palantix.inicio") == "1":
                xbmc.executebuiltin("SendClick(%d,%d)" % (ventana, inicio.CONTROL_RENOVAR))
        except RuntimeError:
            pass  # la ventana ya se cerró; la copia queda disponible al volver a abrirla

    if catalogo == "1":
        try:
            inicio.renovar_catalogo(perfil, t, pestana)
        except (OSError, ValueError):
            xbmc.log("[Palantix] No se pudo renovar el catálogo de inicio", xbmc.LOGWARNING)
        avisar()
    origen = addon.getSetting("catalogos_stremio_url").strip()
    if pestana == "inicio" and origen and not catalogos_stremio.vigente(perfil, origen):
        try:
            catalogos_stremio.renovar_inicio(perfil, origen)
        except (OSError, ValueError, TypeError, KeyError):
            xbmc.log("[Palantix] No se pudieron renovar los catálogos de Stremio", xbmc.LOGWARNING)
        avisar()
    if actualizar_seguimiento == "1":
        try:
            ajustes = SimpleNamespace(get=addon.getSetting, set=addon.setSetting)
            vistos = trakt.Trakt(ajustes, timeout=5).historial_episodios(cache) if seguimiento.leer(perfil) else {}
            novedades.refrescar(perfil, t, vistos_trakt=vistos)
        except (OSError, ValueError):
            xbmc.log("[Palantix] No se pudo renovar el seguimiento en inicio", xbmc.LOGWARNING)
        avisar()
    if carteles == "1":
        progreso.con_caratulas(progreso.peliculas(perfil)[:10], t, cache)
        avisar()



if __name__ == "__main__":
    main()
