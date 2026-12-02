"""Comprueba la ruta IPv4 de Kodi y abre Proton VPN en Android."""
import re
import socket
import struct

PROTON = "ch.protonvpn.android"
AYUDA = "https://protonvpn.com/support/android-tv"
PROPIEDAD = "palantix.vpn"
DESTINOS = ("1.1.1.1", "9.9.9.9")
TUNEL = re.compile(r"(?:tun|tap|wg|ppp)\d+")
RED_LOCAL = re.compile(r"(?:v4-)?(?:wlan|eth|rmnet_data)\d+")
TEXTOS = {
    "verde": "Ruta VPN detectada para Kodi (IPv4).",
    "rojo": "Kodi está usando la red normal (IPv4).",
    "ambar": "No se pudo confirmar la ruta de Kodi.",
}


def _origen(destino):
    # connect() en UDP selecciona la ruta y la IP de origen sin enviar datos.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as enlace:
        enlace.connect((destino, 443))
        return enlace.getsockname()[0]


def _interfaces():
    import fcntl

    # Sondea los nombres habituales aunque Android devuelva una lista de interfaces parcial.
    nombres = {f"{prefijo}{i}" for prefijo in ("tun", "wg", "ppp", "tap", "wlan", "eth") for i in range(4)}
    try:
        nombres.update(nombre for _, nombre in socket.if_nameindex())
    except (OSError, AttributeError):
        pass
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as consulta:
        for nombre in nombres:
            try:
                datos = fcntl.ioctl(consulta.fileno(), 0x8915, struct.pack("256s", nombre.encode()))
            except OSError:
                continue
            yield nombre.partition(":")[0], socket.inet_ntoa(datos[20:24])


def estado():
    try:
        origenes = {_origen(destino) for destino in DESTINOS}
        interfaces = list(_interfaces())
    except (OSError, ImportError, AttributeError):
        return "ambar"
    tuneles = {ip for nombre, ip in interfaces if TUNEL.fullmatch(nombre)}
    redes = {ip for nombre, ip in interfaces if RED_LOCAL.fullmatch(nombre)}
    if origenes and origenes <= tuneles - redes:
        return "verde"
    if origenes and origenes <= redes - tuneles:
        return "rojo"
    return "ambar"


def publicar(ventana):
    resultado = estado()
    if ventana.getProperty(PROPIEDAD) != resultado:
        ventana.setProperty(PROPIEDAD, resultado)
    return resultado


def gestionar():
    import xbmc
    import xbmcgui
    import xbmcvfs

    dialogo = xbmcgui.Dialog()
    if not xbmc.getCondVisibility("System.Platform.Android"):
        dialogo.ok("VPN", "El acceso a Proton VPN está disponible en Kodi para Android y Google TV.")
        return
    resultado = publicar(xbmcgui.Window(10000))
    abrir = "StartAndroidActivity(%s)" % PROTON
    if xbmcvfs.exists("androidapp://sources/apps/%s.png" % PROTON):
        xbmc.executebuiltin(abrir)
        return
    opcion = dialogo.select("VPN · Proton VPN", [
        "Instalar Proton VPN desde Google Play",
        "Abrir Proton VPN si ya está instalada",
        "Estado · " + TEXTOS[resultado],
    ])
    if opcion == 0:
        xbmc.executebuiltin("StartAndroidActivity(com.android.vending,android.intent.action.VIEW,,market://details?id=%s)" % PROTON)
    elif opcion == 1:
        xbmc.executebuiltin(abrir)
    elif opcion == 2:
        dialogo.ok("VPN", TEXTOS[resultado] + "\n\n"
                   "Pulsa Conectar en Proton VPN y vuelve a Kodi. Para usar el plan gratuito "
                   "necesitas una cuenta de Proton.\n\n" + AYUDA)
