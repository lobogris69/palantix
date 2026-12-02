"""Instala Condemor con las operaciones nativas de Kodi."""
import json

import xbmc
import xbmcgui

ADDON = "plugin.video.condemor"
REPOSITORIO = "repository.palantix.condemor"
ORIGINAL = "repository.condemor"
FUENTE = "https://condemor.pages.dev/pecador/"


def activo(addon_id=ADDON):
    return xbmc.getCondVisibility("System.AddonIsEnabled(%s)" % addon_id)


def _consultar(metodo, **params):
    try:
        respuesta = xbmc.executeJSONRPC(json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": metodo, "params": params,
        }))
        return json.loads(respuesta).get("result", {})
    except (ValueError, TypeError, AttributeError):
        return {}


def _disponible(addon_id, tipo):
    resultados = _consultar("Addons.GetAddons", type=tipo, installed=False).get("addons", [])
    return any(a.get("addonid") == addon_id for a in resultados)


def _esperar_catalogo(addon_id, tipo):
    if _disponible(addon_id, tipo):
        return True
    xbmc.executebuiltin("UpdateAddonRepos")
    monitor = xbmc.Monitor()
    dialogo = xbmcgui.DialogProgress()
    dialogo.create("Condemor", "Buscando Condemor en los repositorios de Kodi…")
    try:
        for i in range(15):
            if dialogo.iscanceled() or monitor.waitForAbort(1):
                return None
            if _disponible(addon_id, tipo):
                return True
            dialogo.update((i + 1) * 100 // 15)
        return False
    finally:
        dialogo.close()


def _instalar_o_activar(addon_id, tipo):
    if _consultar("Addons.GetAddonDetails", addonid=addon_id).get("addon"):
        xbmc.executebuiltin("EnableAddon(%s)" % addon_id, True)
    else:
        disponible = _esperar_catalogo(addon_id, tipo)
        if disponible is not True:
            if disponible is False:
                _ayuda()
            return False
        xbmc.executebuiltin("InstallAddon(%s)" % addon_id, True)
    return activo(addon_id)


def preparar():
    """Devuelve si Condemor está activo. Kodi pide confirmar cada instalación."""
    if activo():
        return True
    instalado = _consultar("Addons.GetAddonDetails", addonid=ADDON).get("addon")
    if not instalado and not (activo(ORIGINAL) or activo(REPOSITORIO)):
        if not _instalar_o_activar(REPOSITORIO, "xbmc.addon.repository"):
            return False
    return _instalar_o_activar(ADDON, "xbmc.python.pluginsource")


def _ayuda():
    xbmcgui.Dialog().ok(
        "Condemor",
        "Kodi todavía no encuentra Condemor. Comprueba que Repositorio Palantix esté activo y "
        "vuelve a pulsar Instalar Condemor.\n\n"
        "También puedes instalarlo desde su repositorio original.\n" + FUENTE,
    )
