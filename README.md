# Palantix

Addon de vídeo para Kodi (20 «Nexus» o superior): catálogo de películas y series de TMDB,
fuentes enchufables (listas propias JSON/M3U, Internet Archive) y servicios Debrid.

## Instalar en la tele (igual que Palantir 3)
1. Ajustes > Sistema > Complementos > activar **Orígenes desconocidos**.
2. Ajustes > Explorador de archivos > **Añadir fuente** > `https://lobogris69.github.io/palantix/` · nombre `palantix`.
3. Complementos > **Instalar desde un archivo zip** > `palantix` > `repository.palantix-1.0.0.zip`.
4. **Instalar desde repositorio** > Repositorio Palantix > Complementos de vídeo > **Palantix**.
5. Abre Palantix > Ajustes: pega tu clave gratuita de TMDB (themoviedb.org > Ajustes > API).

A partir de ahí las versiones nuevas llegan solas.

### Publicar una versión nueva
1. Sube el número de `version` en `plugin.video.palantix/addon.xml`.
2. `python tools/construir_repo.py https://lobogris69.github.io/palantix/`
3. Sube a GitHub (la carpeta `docs/` es la que sirve GitHub Pages: Settings > Pages > rama main, carpeta /docs).

## Qué tiene

**Catálogo**
- Películas: Tendencias, Populares, Novedades en streaming, Mejor valoradas, Géneros, **Por año**, **Sagas**, Buscar.
- Series: Tendencias, Populares, Mejor valoradas, Géneros, Por año, Buscar → temporadas → capítulos.
- Orden configurable (populares, recientes, mejor valoradas, alfabético) y 20/40/60 elementos por pantalla.
- Búsquedas recientes recordadas.

**Seguir viendo**
- **Continuar viendo películas**: barra de progreso en la carátula; al abrir, «Reanudar desde…» o «Desde el principio».
- **Series en seguimiento**: se apuntan solas al ver un capítulo (85 %). Cada una abre su siguiente capítulo.
  Primero las que tienen capítulos **● NUEVOS** (salidos después de la última vez que la viste), luego las pendientes,
  y las que tienes al día (opcional) con la fecha del próximo capítulo.
- La piel pinta el número de capítulos pendientes en la carátula; los capítulos vistos llevan ✓.
- Aviso en la tele cuando sale un capítulo nuevo (al arrancar y cada 6 h).
- **Siguiente capítulo** automático con cuenta atrás al final (se puede cancelar).

**Avisos de plataformas y guías**
- En **Dónde ver** puedes elegir las plataformas que usas y pedir un aviso cuando
  haya disponibilidad en tu región. Palantix comprueba suscripciones y opciones
  gratuitas según los datos de JustWatch vía TMDB.
- Desde **Hoy para ti → Perfiles para elegir juntos**, guarda el género favorito
  y la duración máxima de cada persona. Marca las películas que ya vio cada perfil
  mediante el menú contextual. La selección conjunta aplica ambos géneros, la
  duración más corta y excluye lo que ambos marcaron como visto.
- **TV** abre la cuadrícula de canales españoles con datos de dobleM. Permite
  abrir la emisión activa o recordar una futura. Si falta programación, la
  casilla del canal queda en blanco y se puede pulsar para abrir su señal.
- **TV internacional** presenta los canales de tus listas por grupo. Las listas
  y la agenda se gestionan desde **TV → Opciones de TV**.
- **TDTChannels** aporta las listas de TV y radio y su guía por identificador. En
  **TV → Grupos** puedes elegir generalistas, autonómicas y otros grupos. **Radio**
  reúne emisoras por categorías. Los recursos se consultan desde las listas del
  [proyecto TDTChannels](https://github.com/LaQuay/TDTChannels) para uso personal y no comercial.

**Inicio, avisos y perfiles**
- En Ajustes → Catálogo puedes priorizar capítulos nuevos, ocultar las
  recomendaciones y elegir alto contraste o un inicio con menos imágenes.
- **Avísame cuando tenga fuente** usa las comprobaciones en segundo plano.
  Los títulos confirmados aparecen en el inicio. Los avisos se guardan en el
  perfil activo de Kodi.
- Si Kodi falla al iniciar una reproducción y quedan alternativas, Palantix
  ofrece abrir el selector de nuevo con el punto de reanudación guardado.
- **Comprobar mi configuración** permite guardar un informe limitado a estados
  de conexión y configuración. **Gestionar perfiles de casa** abre los perfiles
  de Kodi. La cuadrícula de TV requiere un cliente PVR configurado.

**Hoy para ti y reproducción**
- **Hoy para ti** reúne la reanudación, el seguimiento, las favoritas con fuente
  confirmada y la agenda deportiva. **Elegid algo para ver** recoge el género de
  cada persona y una duración máxima con el mando y muestra hasta tres coincidencias
  con fuente confirmada por el índice local.
- Si un enlace falla antes de comenzar el vídeo, la selección manual vuelve a las
  alternativas que ya encontró. El selector indica el formato cuando lo reconoce.
- **Dónde ver** está en el menú contextual de cada película o serie. Muestra datos
  regionales de JustWatch a través de TMDB y enlaza a la ficha de disponibilidad.
- En el menú contextual de una serie se pueden guardar preferencias de audio y
  subtítulos. Las descargas de subtítulos usan la cuenta de OpenSubtitles configurada.
- **Copiar preferencias a otro Kodi → Conectar móvil en la red local** ofrece un
  enlace temporal para exportar o enviar un archivo de preferencias sin credenciales.
  Si está disponible pyqrcode con soporte PNG, también se muestra el QR. Confirma
  cualquier importación en la tele.

**Opciones de TV**
- La agenda deportiva agrupa **Hoy**, **Eventos en directo** y **Próximos eventos**. Una
  lista JSON de deportes también puede usar el campo raíz `eventos`. Cada
  entrada admite `inicio` y `fin` en ISO 8601, `canal` y
  `resultado_en_titulo` para ocultar títulos con marcador. Para un evento
  futuro se puede programar un aviso mientras Kodi esté abierto.
- **Guía TV** muestra qué emite cada canal ahora y a continuación con los horarios
  de [EPG dobleM](https://github.com/davidmuma/EPG_dobleM). Pulsa el canal para verlo en directo.
  Las horas se muestran en la zona horaria de Kodi y la programación se guarda durante cuatro horas.
- Palantix lee las listas que añadas en **Mis fuentes** y la exportación de TV de
  EKHorus. Para identificar canales españoles, tiene en cuenta campos M3U como
  `tvg-country="ES"` y `group-title="España"`, además del identificador y el
  nombre del canal en la guía.
- **Canales en directo** incluye Teledeporte, Esport3 y Top Barça. Real Madrid TV conserva su programación en la guía y se puede abrir si coincide con un canal exportado desde EKHorus.
  La disponibilidad de cada señal depende del canal y de la ubicación.
- En **Mis fuentes** puedes pegar un enlace Ace Stream, un código de 40 caracteres
  o la URL de una lista M3U o JSON. Las direcciones se guardan en el perfil de Kodi.
- **Mis fuentes** abre los ajustes del reproductor habilitado en Kodi (Horus o
  EKHorus). La reproducción P2P usa ese complemento y el motor Ace Stream del equipo.
- Con EKHorus habilitado, **Canales de EKHorus** abre los canales del propio
  complemento. Horus y EKHorus comparten identificador en Kodi.
- **Hoy** ordena los eventos de tus listas por hora local. En JSON se indica
  `inicio` en formato ISO 8601 (p. ej. `2026-11-19T20:00:00+01:00`) en cada
  entrada del formato mostrado más abajo. En M3U utiliza el atributo
  `inicio="2026-11-19T20:00:00+01:00"` en la línea `#EXTINF`.
  Los enlaces sin fecha quedan disponibles en su propia lista.
- Para consultar más señales y programación puedes usar
  [TDTChannels](https://www.tdtchannels.com/listas/) y
  [RTVE Play Deportes](https://www.rtve.es/play/videos/directo/deportes/).
  [Ace Stream Broadcast Search](https://search-ace.stream/) permite buscar códigos
  de emisiones. Su disponibilidad puede variar.

**Fuentes e idioma**
- **Mis listas**: hasta 3 enlaces o ficheros JSON/M3U (formato abajo), con caché y por grupos.
- Etiquetas leídas del nombre: [CAST] [LAT] [VOSE] [DUAL] [4K] [1080p] [HDR] [CAM], con color a elegir.
- Orden por idioma preferido y calidad máxima; las CAM siempre al final; opción de ocultar otros idiomas.
- **Reproducción automática**: la mejor fuente sin preguntar y, si falla, la siguiente.

**Servicios Debrid** (Ajustes > Servicios Debrid)
- AllDebrid y Real-Debrid: se vinculan con un **código en pantalla** (lo metes desde el móvil).
- Premiumize y TorBox: con la clave de la API de tu cuenta.
- Se prueban en orden: si uno falla, el siguiente. Magnets solo si ya están descargados en el servicio
  (si no, se quedan descargando en tu cuenta para más tarde).
- Aviso cuando a una cuenta le quedan 7 días o menos.

**Trakt** (Ajustes > Trakt)
- En Ajustes → Trakt, pulsa **Vincular con un código en pantalla** y autoriza tu cuenta. El Client ID incluido
  corresponde a la aplicación Development de Palantix, disponible para sus usuarios de prueba.
  Si usas tu propia aplicación, puedes indicar su Client ID en el mismo menú.
- Lo que ves se marca solo en tu Trakt (a partir del 80 %).
- Menú Trakt: películas y series pendientes y tus listas personales (también directamente en el menú principal).
- Al terminar te pregunta qué te ha parecido (nunca / a veces / siempre) y guarda la nota en Trakt.

**Subtítulos** (Ajustes > Subtítulos)
- Con una clave gratuita de OpenSubtitles (opensubtitles.com > API consumers): si el audio no está en tu idioma,
  se descarga y se pone solo el mejor subtítulo en español (los más descargados; las traducciones automáticas, al final).

**Saltar intro**
- Si el vídeo trae un capítulo «Intro»/«Opening», sale el botón «Saltar intro ▶▶».
- Y aprende de ti: la primera vez que adelantas la intro de una serie, la apunta; en los siguientes capítulos
  te ofrece el botón en ese momento (y afina la media cada vez).

**Otros**: favoritas, tráiler (con el addon de YouTube), Internet Archive (cine de dominio público).

## Menú visual y listas propias

- **Mi espacio** agrupa el seguimiento de series, las favoritas, el historial y
  **Mis listas**. **TV y deportes** reúne la guía, los deportes, la TV internacional
  y la radio si está habilitada. **Más** incluye Ajustes, Actualizar y el menú clásico.
- En **Mi espacio → Mis listas → Instalar Condemor**, Kodi pide confirmar la
  fuente opcional y el complemento. Si ya está instalado, se muestra **Abrir
  Condemor**. Kodi descarga el complemento y sus actualizaciones desde el
  [servidor del autor](https://condemor.pages.dev/pecador/).
- Las listas remotas se abren con la última copia guardada. Si ha caducado,
  Palantix pide los cambios en segundo plano y conserva la copia si hay un fallo.
  **Recargar ahora** comprueba los cambios de forma inmediata.

## VPN en Android y Google TV

Pulsa **VPN** en el menú lateral para abrir Proton VPN. La primera vez puedes
instalarla desde Google Play, iniciar sesión con una cuenta gratuita y aceptar
el permiso de VPN de Android. Pulsa **Conectar** o **Desconectar** en Proton VPN
y vuelve a Kodi. [Guía de Proton VPN para Android TV](https://protonvpn.com/support/android-tv)

Pulsa **VPN → Comprobar conexión** para ver el estado en el menú lateral.
Verde indica la ruta de Proton VPN detectada, rojo indica la ruta de la
red local y ámbar indica que Kodi no pudo confirmar la ruta. La lectura
caduca al minuto y se borra al abrir Proton. Palantix consulta la ruta
local solo a petición, sin enviar tráfico de comprobación.

En Android, Palantix avisa de las versiones nuevas y la instalación se
gestiona desde la ficha del complemento en Kodi.

## Fuentes de Stremio en Kodi

En **Palantix → Ajustes → Fuentes**, activa **Buscar fuentes en complementos de
Stremio**. Torrentio, Internet Archive, MediaFusion (ElfHosted), Comet y
una segunda instancia de MediaFusion vienen configurados de serie. Las
casillas son editables y admiten manifiestos HTTPS compatibles con
consultas de vídeo mediante identificadores IMDb.

| Casilla | Complemento | Dónde obtener el manifiesto |
| --- | --- | --- |
| 4 | Comet | [Manifiesto público de Midnight](https://cometfortheweebs.midnightignite.me/manifest.json) incluido |
| 5 | AIOStreams | [Elegir una instancia y configurar AIOStreams](https://aiostreams.org/getting-started/public-instances/) |
| 6 | Jackettio | [Configurar Jackettio](https://jackettio.elfhosted.com/configure) con tus propios servicios |
| 7 | MediaFusion alternativo | [Manifiesto público de Midnight](https://mediafusionfortheweebs.midnightignite.me/manifest.json) incluido. El proyecto Nuvio Streams [retiró su instancia pública](https://github.com/tapframe/NuvioStreamsAddon/issues/80). |
| 8 | DMM Cast u otra fuente | [DMM Cast](https://notes.debridmediamanager.com/es/dmm/stremio/) genera un enlace privado para tu cuenta, también con AllDebrid |
| 9 | Otra fuente | Manifiesto de un complemento compatible de tu elección |

Los resultados de tipo magnet se reproducen con el servicio Debrid que
ya hayas configurado en Palantix. Para las fuentes que requieren una
configuración personal, copia la URL HTTPS del manifiesto que genere
el complemento y pégala en la casilla correspondiente. Usa **Comprobar manifiestos de Stremio** para ver el
estado de cada casilla. Un manifiesto accesible confirma que se puede leer su
configuración. La disponibilidad de cada película o capítulo se comprueba al
buscar fuentes. Si AIOStreams ya incluye un proveedor que has configurado
por separado, puedes dejar una de esas dos entradas vacía para no repetir
consultas al mismo servicio.

Las casillas vacías se omiten en la búsqueda. Guarda tus manifiestos privados
en Kodi y usa estas fuentes solo para contenido que tengas autorización para
reproducir.

## Usar la configuración de Stremio en Palantix

- En **Ajustes → Integraciones**, pega el **manifiesto de instalación** de tu AIOMetadata.
  Admite el enlace `stremio://` que genera el configurador y el manifiesto HTTPS.
  En **Películas** y **Series** aparece **Listas de Stremio**. Inicio carga en segundo plano
  la fila **Up Next** de Simkl y hasta dos listas de MDBList, si las activaste en ese perfil.
  Los títulos se identifican con IMDb o TMDB y al abrirlos usan las fichas y la reproducción de Palantix.
- Para registrar en Simkl lo que ves en Kodi, añade en **Integraciones** el Client ID de una
  aplicación propia de [Simkl OAuth 2](https://simkl.com/settings/developer/) y pulsa **Vincular Simkl con un
  código en pantalla**. Usa la misma cuenta que vinculaste en AIOMetadata. Palantix envía los
  títulos que Kodi da por vistos. La fila Up Next se lee del catálogo de AIOMetadata.
- Para enviar los títulos vistos también a **MDBList**, activa su ajuste en **Integraciones**
  y añade la clave API de la misma cuenta que vinculaste en AIOMetadata.
- En **Ajustes → Fuentes**, puedes pegar tus manifiestos de **Torrentio (1)**,
  **AIOStreams (5)** y **PeLis (10)**. Activa **Buscar fuentes en complementos de Stremio**.
  Deja vacías las entradas independientes que ya agrupaste en AIOStreams si quieres evitar
  consultas duplicadas. Las cuentas Debrid se siguen gestionando desde **Servicios Debrid**.
- En **Ajustes → Subtítulos**, pega el manifiesto de subtítulos de Stremio que genere **SubDL**.
  Palantix lo prueba cuando OpenSubtitles no ofrece una pista utilizable. Si activas **Según el audio real**,
  intenta mostrar solo pistas marcadas como forzadas con el audio en español y subtítulos normales con otro audio.
  Las preferencias guardadas para cada serie tienen prioridad.
- Introduce los manifiestos privados en los ajustes de tu Kodi. Pueden contener acceso personal
  a los catálogos y servicios de la cuenta.

## Formato de una lista
JSON:
```json
{"nombre": "Mi lista", "peliculas": [
  {"titulo": "Nosferatu", "anio": 1922, "tmdb_id": 653, "url": "https://.../video.mp4",
   "calidad": "720p", "idioma": "CAST", "grupo": "Terror", "poster": "https://...", "sinopsis": "..."},
  {"serie": "Mi serie", "tmdb_id": 1399, "temporada": 1, "episodio": 2, "url": "https://..."}
]}
```
M3U:
```
#EXTM3U
#EXTINF:-1 tvg-logo="https://.../poster.jpg" group-title="Terror" tmdb-id="653",Nosferatu (1922)
https://.../video.mp4
#EXTINF:-1,Mi serie S01E02 Castellano
https://.../capitulo.mkv
```
Con `tmdb_id` el emparejamiento con el catálogo es exacto (en capítulos, el de la serie).
Sin él, por título (o título original) y año. Las URL pueden ser directas, de alojamientos o magnets
(estas dos últimas necesitan un servicio Debrid).

## Añadir otra fuente por código
Clase en `resources/lib/providers/` que herede de `Proveedor` (ver `base.py`), añadida a `PROVEEDORES`.

## Pruebas (sin Kodi)
- `python tools/prueba_local.py`: simula Kodi y recorre menús, listas, series, seguimiento, progreso y servicio.
- `python tools/prueba_debrid.py`: Real-Debrid, Premiumize y el orden entre servicios (+ API pública real).
- `python tools/prueba_alldebrid.py`: AllDebrid (con `ALLDEBRID_APIKEY=...` prueba tu cuenta real).
- `python tools/prueba_extras.py`: subtítulos, Trakt y saltar intro (+ API reales con claves falsas).
- `python tools/crear_logo.py`: regenera icon.png y fanart.jpg.
