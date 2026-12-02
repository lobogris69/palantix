"""Registro de proveedores. Se consultan todos en paralelo y se juntan los resultados."""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from .archive_org import ArchiveOrg
from .base import Fuente, Peli, Proveedor  # noqa: F401  (reexportados)
from .cine_libre import CineLibre
from .lista_url import ListaURL  # noqa: F401

# Proveedores fijos. Los que dependen de ajustes (Mis listas) se pasan en `extra`.
PROVEEDORES = [
    ArchiveOrg(),
    CineLibre(),
]


def buscar_fuentes(peli, activo=lambda prov_id: True, log=print, extra=(), fallo=lambda proveedor: None, avance=None):
    """Lanza la búsqueda en todos los proveedores activos a la vez.

    `activo` decide por id si un proveedor está encendido (en Kodi lo lee de los ajustes).
    Un proveedor que falle no tumba a los demás: se registra y se sigue.
    """
    elegidos = list(extra) + [p for p in PROVEEDORES if activo(p.id)]
    if not elegidos:
        return []

    def _uno(prov):
        try:
            return prov.buscar(peli)
        except Exception as e:  # una fuente caída no debe romper la app
            fallo(prov.nombre)
            log("[Palantix] %s falló: %s" % (prov.nombre, type(e).__name__))
            return []

    pool = ThreadPoolExecutor(max_workers=len(elegidos))
    pendientes = {pool.submit(_uno, proveedor): i for i, proveedor in enumerate(elegidos)}
    resultados = [[] for _ in elegidos]
    fuentes = []
    try:
        while pendientes:
            listas, _ = wait(pendientes, timeout=0.1 if avance else None, return_when=FIRST_COMPLETED)
            for futuro in listas:
                resultados[pendientes.pop(futuro)] = futuro.result()
            if listas:
                fuentes = [f for lista in resultados for f in lista]
            if avance and not avance(fuentes, len(elegidos) - len(pendientes), len(elegidos)):
                break
        return fuentes
    finally:
        for futuro in pendientes:
            futuro.cancel()
        pool.shutdown(wait=False)
