"""Lee idioma y calidad del nombre de una fuente y ordena las fuentes según las preferencias del usuario.

Etiquetas de idioma: CAST (castellano), LAT (latino), VOSE (versión original subtitulada),
VO (versión original), DUAL / MULTI (varias pistas de audio).
"""
import re
from urllib.parse import parse_qs, unquote, urlsplit

AUDIO_ES = frozenset(("CAST", "LAT"))
_VARIANTES_LAT = r"419|ar|bo|cl|co|cr|cu|do|ec|gt|hn|mx|ni|pa|pe|pr|py|sv|uy|ve"
_LAT = re.compile(r"\b(?:latino(?:am[eé]ric(?:a|ano))?|latam|lat|hispanoam[eé]rica|latin america(?:n)?|es[-_](?:"
                  + _VARIANTES_LAT + r"))\b|🇲🇽|🇦🇷|🇨🇴|🇨🇱|🇵🇪|🇻🇪|🇺🇾|🇪🇨|🇩🇴|🇵🇷", re.I)
_CAST_EXPLICITO = re.compile(r"\b(?:castellano|castilian|cast|es[-_]es|espa[ñn]ol de españa|spanish spain)\b|🇪🇸", re.I)
_CAST = re.compile(r"\b(?:esp|spa|espa[ñn]ol|spanish)\b|[\[(]es[\])]", re.I)
_ES_SOLO = re.compile(r"(?:🌐\s*|(?:audio|language|idioma)\s*:\s*)?es", re.I)
_SUBS = re.compile(r"\b(?:sub|subs|subtitulos?|subtítulos?|subtitles?|captions?)\b|💬|📝", re.I)
_SIN_ES = re.compile(r"\b(?:sin|no|without) (?:audio )?(?:en )?(?:castellano|latino|espa[ñn]ol|spanish)\b", re.I)
_SEPARADORES_AUDIO = re.compile(r"[\n\r·,+|/;]")
_VOSE = re.compile(r"\bvose\b|\bvos\b|subtitulad|\bsubs?[ ._-]?esp", re.I)
_DUAL = re.compile(r"\bdual\b", re.I)
_MULTI = re.compile(r"\bmulti(?:audio|lenguaje|lingual)?\b", re.I)
_VO = re.compile(r"\bvo\b|\benglish\b|\beng\b", re.I)
_NOMBRES_IDIOMA = {"LAT": "Latino", "CAST": "Castellano", "VOSE": "VOSE",
                   "VO": "Versión original", "DUAL": "Audio dual", "MULTI": "Multiaudio", "ES": "Español"}
_TAMANO = re.compile(r"(?<!\w)([0-9]+(?:[.,][0-9]+)?)\s*(GiB|MiB|TiB|GB|MB|TB)\b", re.I)
_UNIDADES = {"gib": "GiB", "mib": "MiB", "tib": "TiB"}

_CALIDAD = [
    ("4K", re.compile(r"2160p|\b4k\b|\buhd\b", re.I)),
    ("1080p", re.compile(r"1080[pi]?\b|\bfhd\b", re.I)),
    ("720p", re.compile(r"720p?\b|\bhd\b", re.I)),
    ("SD", re.compile(r"480p|576p|\bsd\b|dvdrip|xvid|\bdivx\b", re.I)),
]
_RANGO = {"4K": 4, "1080p": 3, "720p": 2, "SD": 1, "": 2}  # sin dato: lo tratamos como 720p
_EXTRAS = [
    ("DV", re.compile(r"dolby[ ._-]?vision|\bdv\b|\bdovi\b", re.I)),
    ("HDR", re.compile(r"\bhdr(10)?\+?\b", re.I)),
    ("REMUX", re.compile(r"remux", re.I)),
    ("HEVC", re.compile(r"x265|hevc|h\.?265", re.I)),
    ("CAM", re.compile(r"\bcam(rip)?\b|\bhdcam\b|\bts\b|telesync|\btc\b|telecine", re.I)),
]


def _texto_audio(texto):
    # Respeta líneas de audio y subtítulos de proveedores como Comet y MediaFusion.
    partes = []
    for linea in re.split(r"[\r\n·|]", texto):
        marca = _SUBS.search(linea)
        if marca:
            texto_subs = linea[marca.end():]
            linea = linea[:marca.start()].strip()
            # «Spanish subs» en nombres de fichero expresa el idioma del subtítulo.
            sufijo = not texto_subs.lstrip().startswith(":")
            for patron in (_CAST, _LAT, _CAST_EXPLICITO) if sufijo else ():
                termina = list(patron.finditer(linea))
                if termina and termina[-1].end() == len(linea):
                    linea = linea[:termina[-1].start()]
        partes.append(_SIN_ES.sub(" ", linea))
    return "\n".join(partes)


def _archivo_url(url):
    try:
        partes = urlsplit(url)
    except ValueError:
        return ""
    if partes.scheme == "magnet":
        return parse_qs(partes.query).get("dn", [""])[0]
    return partes.path.rsplit("/", 1)[-1]


def analizar(*textos):
    """Devuelve los idiomas anunciados, la calidad y las etiquetas de una fuente."""
    t = " · ".join(unquote(x or "") for x in textos)
    t = re.sub(r"\bes_(?=[a-z]{2}\b|419\b)", "es-", t, flags=re.I)
    t = re.sub(r"[._]", " ", t)
    audio = re.sub(r"\bcastellano latino\b", "latino", _texto_audio(t), flags=re.I)
    partes = _SEPARADORES_AUDIO.split(audio)
    idiomas = []
    if _LAT.search(audio):
        idiomas.append("LAT")
    if _CAST_EXPLICITO.search(audio) or any(
            (_CAST.search(p) or _ES_SOLO.fullmatch(p.strip())) and not _LAT.search(p) for p in partes):
        idiomas.append("CAST")
    for etiqueta, rx in (("VOSE", _VOSE), ("DUAL", _DUAL), ("MULTI", _MULTI), ("VO", _VO)):
        if rx.search(t if etiqueta == "VOSE" else audio):
            idiomas.append(etiqueta)
    calidad = next((c for c, rx in _CALIDAD if rx.search(t)), "")
    extras = [e for e, rx in _EXTRAS if rx.search(t)]
    return {"idiomas": idiomas, "calidad": calidad, "extras": extras}


def en_espanol(analisis):
    return "ES" in analisis["idiomas"] or not AUDIO_ES.isdisjoint(analisis["idiomas"])


def ordenar(fuentes, idioma="", calidad_max="4K", solo_idioma=False,
            prioridad_idiomas=(), calidad_primero=False, comprobar_audio=None):
    """Ordena todas las fuentes por audio anunciado y calidad."""
    tope = _RANGO.get(calidad_max, 4)
    prioridades_idioma = prioridad_idiomas or ((idioma,) if idioma else ())
    español_primero = idioma in AUDIO_ES
    salida = []
    for f in fuentes:
        a = analizar(f.idioma, f.etiqueta, f.calidad, _archivo_url(f.url))
        verificado = comprobar_audio(f) if comprobar_audio else None
        if verificado is not None:
            variantes = AUDIO_ES | {"ES"}
            a["idiomas"] = [*verificado, *(i for i in a["idiomas"] if i not in variantes)]
            a["audio_verificado"] = bool(verificado)
        idioma_compatible = idioma in a["idiomas"] or (español_primero and "ES" in a["idiomas"])
        if solo_idioma and idioma and not idioma_compatible:
            continue
        nota_idioma = next((len(prioridades_idioma) - n for n, codigo in enumerate(prioridades_idioma)
                           if codigo in a["idiomas"]), 0)
        rango = _RANGO.get(a["calidad"], 0 if calidad_primero else 2)
        calidad = (rango <= tope, rango)
        prioridades = (*calidad, nota_idioma) if calidad_primero else (nota_idioma, *calidad)
        clave = (español_primero and en_espanol(a), "CAM" not in a["extras"],
                 español_primero and a.get("audio_verificado") is True, *prioridades,
                 "HDR" in a["extras"] or "DV" in a["extras"])
        salida.append((clave, f, a))
    salida.sort(key=lambda x: x[0], reverse=True)
    return [(f, a) for _, f, a in salida]


def texto_etiquetas(a):
    partes = ["[%s]" % i for i in a["idiomas"]]
    if a["calidad"]:
        partes.append("[%s]" % a["calidad"])
    partes += ["[%s]" % e for e in a["extras"] if e != "HEVC"]
    return " ".join(partes)


def resumen_fuente(fuente, analisis):
    """Datos breves para la primera línea del selector de Kodi."""
    texto = _texto_audio(unquote(" · ".join((fuente.idioma, fuente.etiqueta, _archivo_url(fuente.url)))))
    verificado = analisis.get("audio_verificado")
    idiomas = ["Español" if i == "CAST" and verificado is None and not _CAST_EXPLICITO.search(texto)
               else _NOMBRES_IDIOMA[i] for i in analisis["idiomas"]]
    tamano = _TAMANO.search(fuente.etiqueta)
    peso = "%s %s" % (tamano[1], _UNIDADES.get(tamano[2].lower(), tamano[2].upper())) if tamano else ""
    audio = " / ".join(idiomas) or "Idioma sin indicar"
    if verificado is False:
        audio = "Sin español · Verificado"
    elif en_espanol(analisis):
        audio += " " + ("verificado" if verificado else "anunciado")
    return " · ".join(filter(None, (audio, analisis["calidad"], formato_video(fuente.url, fuente.etiqueta), peso)))


def formato_video(url, etiqueta):
    """Contenedor anunciado por el proveedor o visible en la ruta."""
    patron = r"(?:\.|\b)(mkv|mp4|webm|m3u8|mpd|avi|mov|m4v)(?=\b)"
    encontrado = re.search(patron, etiqueta + " " + unquote(url.split("?", 1)[0]), re.I)
    return encontrado[1].upper() if encontrado else ""
