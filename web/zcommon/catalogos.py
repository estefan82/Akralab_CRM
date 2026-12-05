# web/zcommon/catalogos.py
# Opciones de los desplegables (catálogos y técnicos) leídas de la API.
from __future__ import annotations

from web.zcommon import api

# Clave de la API -> campo de la incidencia que la usa
CAMPOS_CATALOGO = {
    "estados-incidencia": "id_estado_incidencia",
    "tipos-equipo": "id_tipo_equipo",
    "marcas": "id_marca",
    "talleres": "id_taller",
    "tipos-incidencia": "id_tipo_incidencia",
    "estados-equipo": "id_estado_equipo",
}


async def opciones(tipo: str, incluir_id: int | None = None) -> dict[int, str]:
    """{id: nombre} de los elementos activos de un catálogo. `incluir_id` añade el valor actual
    aunque esté desactivado, para que el formulario lo siga mostrando."""
    datos = await api.try_get(f"/catalogos/{tipo}", default=[])
    return {d["id"]: d["nombre"] for d in datos if d["enable"] or d["id"] == incluir_id}


async def opciones_tecnicos(incluir_id: int | None = None) -> dict[int, str]:
    datos = await api.try_get("/catalogos/tecnicos", default=[])
    return {d["id"]: d["nombre"] for d in datos if d["enable"] or d["id"] == incluir_id}


async def todas(valores: dict | None = None) -> dict[str, dict[int, str]]:
    """Opciones de todos los catálogos de la incidencia, respetando los valores actuales."""
    valores = valores or {}
    return {tipo: await opciones(tipo, valores.get(campo)) for tipo, campo in CAMPOS_CATALOGO.items()}
