"""Abre Proton VPN y comprueba la ruta de Kodi cuando se solicita."""
import ipaddress
import socket

PROTON = "ch.protonvpn.android"
PROPIEDAD = "palantix.vpn"
ALARMA = "PalantixEstadoVPN"
# Direcciones del cliente WireGuard publicadas en el código de Proton VPN para Android.
IP_PROTON = "10.2.0.2"
IP6_PROTON = "2a07:b944::2:2"

TEXTOS = {
    "verde": "Kodi detecta la ruta de Proton VPN.",
    "rojo": "Kodi detecta la ruta IPv4 de la red local.",
    "ambar": "Kodi no ha podido confirmar la ruta. Comprueba el estado en Proton VPN.",
}


def _origen(familia, destino):
    # Un connect UDP obtiene la dirección de salida del proceso sin enviar datos.
    try:
        with socket.socket(familia, socket.SOCK_DGRAM) as enlace:
            enlace.connect((destino, 443))
            return enlace.getsockname()[0]
    except OSError:
        return ""


def estado(leer):
    """Combina las direcciones de salida con la información de red de Kodi."""
    rutas = {_origen(socket.AF_INET, ip) for ip in ("1.1.1.1", "9.9.9.9")}
    ipv6 = _origen(socket.AF_INET6, "2606:4700:4700::1111")
    if ipv6 == IP6_PROTON:
        return "verde" if rutas <= {IP_PROTON, ""} else "ambar"
    ip = leer("Network.IPAddress").strip()
    mascara = leer("Network.SubnetMask").strip()
    if rutas == {IP_PROTON} and ip == IP_PROTON and mascara == "255.255.255.255":
        return "ambar" if ipv6 else "verde"
    if rutas != {ip} or not ip or ip == IP_PROTON or mascara == "255.255.255.255":
        return "ambar"
    try:
        red = ipaddress.IPv4Interface(f"{ip}/{mascara}").network
        puerta = ipaddress.IPv4Address(leer("Network.GatewayAddress").strip())
    except ValueError:
        return "ambar"
    return "rojo" if not puerta.is_unspecified and puerta != ipaddress.IPv4Address(ip) and puerta in red else "ambar"


def gestionar():
    import xbmc
    import xbmcgui
    import xbmcvfs

    dialogo = xbmcgui.Dialog()
    if not xbmc.getCondVisibility("System.Platform.Android"):
        dialogo.ok("VPN", "El acceso a Proton VPN está disponible en Kodi para Android y Google TV.")
        return

    instalada = xbmcvfs.exists("androidapp://sources/apps/%s.png" % PROTON)
    opciones = ["Comprobar conexión", "Abrir Proton VPN"]
    if not instalada:
        opciones.append("Instalar Proton VPN desde Google Play")
    opcion = dialogo.select("VPN · Proton VPN", opciones)
    if opcion < 0:
        return

    ventana = xbmcgui.Window(10000)
    xbmc.executebuiltin("CancelAlarm(%s,silent)" % ALARMA)
    if opcion == 0:
        resultado = estado(xbmc.getInfoLabel)
        ventana.setProperty(PROPIEDAD, resultado)
        xbmc.executebuiltin("AlarmClock(%s,ClearProperty(%s,10000),00:01:00,silent)" % (ALARMA, PROPIEDAD))
        dialogo.notification("VPN", TEXTOS[resultado], xbmcgui.NOTIFICATION_INFO, 4000)
        return
    ventana.clearProperty(PROPIEDAD)
    if opcion == 1:
        xbmc.executebuiltin("StartAndroidActivity(%s)" % PROTON)
    elif opcion == 2:
        xbmc.executebuiltin("StartAndroidActivity(com.android.vending,android.intent.action.VIEW,,market://details?id=%s)" % PROTON)
