# api/api.py
from __future__ import annotations

import logging

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from api.routers.auth import router as auth_router
from api.routers.catalogos import router as catalogos_router
from api.routers.clientes import router as clientes_router
from api.routers.dashboard import router as dashboard_router
from api.routers.incidencias import router as incidencias_router

# =====================================================================
# CONFIGURACIÓN DE LA APLICACIÓN Y MONTAJE DE ROUTERS
# =====================================================================
app = FastAPI(title="CRM Core API - Akralab", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class _SinHealthFilter(logging.Filter):
    """Descarta del log de accesos de uvicorn las peticiones a /health."""

    def filter(self, record: logging.LogRecord) -> bool:
        # args de uvicorn.access: (cliente, method, ruta, versión_http, status)
        args = record.args
        return not (isinstance(args, tuple) and len(args) >= 3 and str(args[2]).split("?")[0] == "/health")


logging.getLogger("uvicorn.access").addFilter(_SinHealthFilter())


@app.get("/", include_in_schema=False)
def index():
    return RedirectResponse(url="/docs")


@app.get("/health", include_in_schema=False, status_code=status.HTTP_200_OK)
async def health_check():
    return {"status": "online"}


app.include_router(auth_router)
app.include_router(clientes_router)
app.include_router(incidencias_router)
app.include_router(catalogos_router)
app.include_router(dashboard_router)

# uvicorn api.api:app --host 127.0.0.1 --port 8089 --reload
