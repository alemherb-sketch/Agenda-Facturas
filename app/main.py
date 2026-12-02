from contextlib import asynccontextmanager
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import panel_erpgest
from app.config import get_settings
from app.database import Base, SessionLocal, engine, ensure_schema
from app.routers import (
    adjuntos,
    agenda,
    auth_router,
    cajas,
    clientes,
    combustibles,
    comprobantes,
    gastos,
    consulta,
    contactos,
    cron,
    dashboard,
    mantenimientos,
    notificaciones,
    plan_trabajo,
    productos,
    reportes,
    usuarios,
)
from app.services.adjuntos import migrar_adjuntos_legados
from app.services.caja_comprobante import desvincular_comprobantes_de_cajas
from app.services.reminders import procesar_recordatorios
from app.services.seed import ensure_demo_user
from app.services.vapid_keys import ensure_vapid_keys

settings = get_settings()
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

Base.metadata.create_all(bind=engine)
ensure_schema()
with SessionLocal() as _db:
    migrar_adjuntos_legados(_db)
with SessionLocal() as _db:
    desvincular_comprobantes_de_cajas(_db)
ensure_demo_user()
ensure_vapid_keys(settings)

scheduler = BackgroundScheduler(timezone="America/Lima")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not scheduler.running:
        scheduler.add_job(
            procesar_recordatorios,
            "interval",
            seconds=30,
            id="recordatorios",
            max_instances=1,
            coalesce=True,
        )
        scheduler.start()
        procesar_recordatorios()
    yield
    if scheduler.running:
        scheduler.shutdown(wait=False)


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
# Conector del panel de ERPGEST (el proveedor): ordenes firmadas y suspension del servicio. Ver panel_erpgest.py.
app.add_middleware(panel_erpgest.MiddlewareSuspension)
app.include_router(panel_erpgest.router)
app.include_router(auth_router.router)
app.include_router(usuarios.router)
app.include_router(comprobantes.router)
app.include_router(agenda.router)
app.include_router(dashboard.router)
app.include_router(notificaciones.router)
app.include_router(consulta.router)
app.include_router(clientes.router)
app.include_router(productos.router)
app.include_router(cajas.router)
app.include_router(combustibles.router)
app.include_router(gastos.router)
app.include_router(contactos.router)
app.include_router(reportes.router)
app.include_router(mantenimientos.router)
app.include_router(plan_trabajo.router)
app.include_router(adjuntos.router)
app.include_router(cron.router)


@app.get("/api/meta")
def meta():
    return {
        "nombre": settings.app_name,
        "tipos_documento": [
            {"value": "factura", "label": "Factura Electrónica", "serie": "F001"},
            {"value": "boleta", "label": "Boleta de Venta", "serie": "B001"},
            {"value": "nota_venta", "label": "Nota de Venta", "serie": "NV01"},
            {"value": "cotizacion", "label": "Cotización", "serie": "CT01"},
            {"value": "nota_credito", "label": "Nota de Crédito", "serie": "FC01"},
            {"value": "nota_debito", "label": "Nota de Débito", "serie": "FD01"},
            {"value": "recibo_honorarios", "label": "Recibo por Honorarios", "serie": "E001"},
            {"value": "guia_remision", "label": "Guía de Remisión", "serie": "T001"},
            {"value": "ticket", "label": "Ticket / Comprobante", "serie": "T001"},
        ],
        "estados": [
            {"value": "emitido", "label": "Emitido"},
            {"value": "pagado", "label": "Pagado"},
            {"value": "no_pagado", "label": "No pagado"},
            {"value": "anulado", "label": "Anulado"},
        ],
        "tipos_agenda": [
            {"value": "reunion", "label": "Reunión"},
            {"value": "cita", "label": "Cita"},
            {"value": "nota", "label": "Nota"},
        ],
        "estados_agenda": [
            {"value": "programado", "label": "Programado"},
            {"value": "finalizado", "label": "Finalizado"},
            {"value": "anulado", "label": "Anulado"},
        ],
        "tipos_movimiento_caja": [
            {"value": "ingreso", "label": "Ingreso"},
            {"value": "egreso", "label": "Egreso"},
        ],
        "metodos_pago_caja": [
            {"value": "efectivo", "label": "Efectivo"},
            {"value": "deposito", "label": "Depósito"},
            {"value": "yape", "label": "Yape"},
            {"value": "plin", "label": "Plin"},
        ],
        "tipos_movimiento_combustible": [
            {"value": "ingreso", "label": "Ingreso"},
            {"value": "salida", "label": "Salida"},
        ],
        "tipos_gasto_externo": [
            "Peaje",
            "Alimentación",
            "Hospedaje",
            "Pasajes",
            "Movilidad",
            "Repuestos",
            "Materiales",
            "Servicios",
            "Viáticos",
            "Mantenimiento",
            "Otros",
        ],
    }


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(STATIC_DIR / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js")
def service_worker():
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Service-Worker-Allowed": "/",
        },
    )
