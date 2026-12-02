"""Abre la aplicación de Proton VPN en Android y Google TV."""

PROTON = "ch.protonvpn.android"


def gestionar():
    import xbmc
    import xbmcgui
    import xbmcvfs

    dialogo = xbmcgui.Dialog()
    if not xbmc.getCondVisibility("System.Platform.Android"):
        dialogo.ok("VPN", "El acceso a Proton VPN está disponible en Kodi para Android y Google TV.")
        return
    abrir = "StartAndroidActivity(%s)" % PROTON
    if xbmcvfs.exists("androidapp://sources/apps/%s.png" % PROTON):
        xbmc.executebuiltin(abrir)
        return
    opcion = dialogo.select("VPN · Proton VPN", [
        "Instalar Proton VPN desde Google Play",
        "Abrir Proton VPN si ya está instalada",
    ])
    if opcion == 0:
        xbmc.executebuiltin("StartAndroidActivity(com.android.vending,android.intent.action.VIEW,,market://details?id=%s)" % PROTON)
    elif opcion == 1:
        xbmc.executebuiltin(abrir)
