# web/zcommon/api.py
# Cliente HTTP único y asíncrono para hablar con la API (FastAPI).
#
# - Un solo httpx.AsyncClient compartido (pool de conexiones) para todos los usuarios.
#   El token va por petición, leído de app.storage.user (aislado por navegador),
#   así varios usuarios simultáneos no se mezclan ni se bloquean entre sí.
# - Errores centralizados: 401 -> vuelve al login; 4xx/5xx -> ui.notify con el `detail` de la API.
#
# Uso en una vista:
#     from web.zcommon import api
#     clientes = await api.get('/clientes', search='ana')
#     nuevo = await api.post('/clientes', json=payload)       # lanza api.ApiError si falla
#     ok = await api.try_post('/clientes', json=payload)      # devuelve None si falla (ya notificado)
from __future__ import annotations

import logging
import os
from typing import Any, Optional

import httpx
from nicegui import app, ui

logger = logging.getLogger("uvicorn.error")

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8079").rstrip("/")
API_TIMEOUT = float(os.getenv("API_TIMEOUT", "10"))

_client: Optional[httpx.AsyncClient] = None


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            base_url=API_BASE_URL,
            timeout=API_TIMEOUT,
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
    return _client


async def _cerrar_cliente() -> None:
    if _client is not None and not _client.is_closed:
        await _client.aclose()


app.on_shutdown(_cerrar_cliente)


class ApiError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail


def _notify(msg: str, tipo: str = "negative") -> None:
    try:
        ui.notify(msg, type=tipo, position="bottom-right", multi_line=True)
    except Exception:  # Sin contexto de UI (tarea en segundo plano)
        logger.warning(msg)


def _extraer_detalle(r: httpx.Response) -> str:
    try:
        data = r.json()
    except ValueError:
        return r.text or f"Error HTTP {r.status_code}"
    detail = data.get("detail", data) if isinstance(data, dict) else data
    if isinstance(detail, list):  # Errores de validación de Pydantic
        partes = []
        for err in detail:
            campo = ".".join(str(x) for x in err.get("loc", [])[1:]) if isinstance(err, dict) else ""
            msg = err.get("msg", str(err)) if isinstance(err, dict) else str(err)
            partes.append(f"{campo}: {msg}" if campo else msg)
        return "; ".join(partes)
    return str(detail)


def _headers(auth: bool) -> dict:
    headers = {"Accept": "application/json"}
    if auth:
        token = app.storage.user.get("access_token")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    return headers


def cerrar_sesion() -> None:
    app.storage.user.clear()
    ui.navigate.to("/")


async def request(method: str, path: str, *, params: Optional[dict] = None, json: Any = None,
                  data: Optional[dict] = None, files: Optional[dict] = None, auth: bool = True,
                  notify: bool = True, timeout: Optional[float] = None) -> Any:
    """Petición genérica. Devuelve el JSON (o None) y lanza ApiError en caso de error.
    `files` = {"campo": (nombre, bytes, content_type)} para subidas multipart."""
    if params:  # Quita filtros vacíos para no enviar ?search=&estado=
        params = {k: v for k, v in params.items() if v not in (None, "", [])}
    extra = {"timeout": timeout} if timeout else {}
    try:
        r = await _get_client().request(method, path, params=params, json=json, data=data, files=files,
                                        headers=_headers(auth), **extra)
    except httpx.RequestError as e:
        logger.error(f"API no disponible ({method} {path}): {e}")
        if notify:
            _notify("No hay conexión con la API. Inténtalo de nuevo en unos segundos.")
        raise ApiError(0, "Sin conexión con la API") from e

    if r.status_code == 401 and auth:
        if notify:
            _notify("Sesión caducada. Vuelve a iniciar sesión.", "warning")
        cerrar_sesion()
        raise ApiError(401, "Sesión caducada")

    if r.is_error:
        detalle = _extraer_detalle(r)
        logger.warning(f"API {method} {path} -> {r.status_code}: {detalle}")
        if notify:
            _notify(detalle if r.status_code < 500 else f"Error del servidor: {detalle}")
        raise ApiError(r.status_code, detalle)

    if r.status_code == 204 or not r.content:
        return None
    return r.json()


# Atajos que lanzan ApiError
async def get(path: str, **params) -> Any:
    return await request("GET", path, params=params)


async def post(path: str, json: Any = None, **kw) -> Any:
    return await request("POST", path, json=json, **kw)


async def put(path: str, json: Any = None, **kw) -> Any:
    return await request("PUT", path, json=json, **kw)


async def patch(path: str, json: Any = None, **kw) -> Any:
    return await request("PATCH", path, json=json, **kw)


async def delete(path: str, **kw) -> Any:
    return await request("DELETE", path, **kw)


# Variantes "try_": devuelven `default` si falla (el error ya se ha notificado al usuario)
async def try_get(path: str, default: Any = None, **params) -> Any:
    try:
        return await get(path, **params)
    except ApiError:
        return default


async def try_request(method: str, path: str, json: Any = None, **kw) -> Any:
    try:
        return await request(method, path, json=json, **kw)
    except ApiError:
        return None


async def login(username: str, password: str) -> dict:
    """POST /token (form-urlencoded). Lanza ApiError si las credenciales no son válidas."""
    return await request("POST", "/token", data={"username": username, "password": password},
                         auth=False, notify=False)


async def health() -> bool:
    try:
        r = await _get_client().get("/health", timeout=3)
        return r.status_code == 200
    except httpx.RequestError:
        return False
