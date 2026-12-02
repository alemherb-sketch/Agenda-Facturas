from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import (
    EstadoAgenda,
    EstadoComprobante,
    TipoAgenda,
    TipoDocumento,
    TipoMovimientoCaja,
    TipoMovimientoCombustible,
)


class AdjuntoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    mime: str
    es_imagen: bool = False
    tipo_icono: str = "file"  # image | pdf | word | excel | file
    creado_en: datetime | None = None

    @classmethod
    def from_row(cls, row) -> "AdjuntoOut":
        mime = (row.mime or "").lower()
        nombre = (row.nombre or "").lower()
        es_imagen = mime.startswith("image/")
        if es_imagen:
            tipo = "image"
        elif mime == "application/pdf" or nombre.endswith(".pdf"):
            tipo = "pdf"
        elif (
            "word" in mime
            or "msword" in mime
            or nombre.endswith(".doc")
            or nombre.endswith(".docx")
        ):
            tipo = "word"
        elif (
            "excel" in mime
            or "spreadsheet" in mime
            or nombre.endswith(".xls")
            or nombre.endswith(".xlsx")
        ):
            tipo = "excel"
        else:
            tipo = "file"
        return cls(
            id=row.id,
            nombre=row.nombre,
            mime=mime or row.mime or "",
            es_imagen=es_imagen,
            tipo_icono=tipo,
            creado_en=getattr(row, "creado_en", None),
        )


class UsuarioCreate(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=100)
    telefono: str | None = None
    ruc_empresa: str | None = None
    razon_social: str | None = None
    direccion: str | None = None


class UsuarioLogin(BaseModel):
    email: EmailStr
    password: str


class UsuarioOut(BaseModel):
    """Quien inició sesión. Si es un usuario de una cuenta, la empresa (RUC, razón social, dirección) es la del titular."""

    id: int
    nombre: str
    email: EmailStr
    telefono: str | None = None
    ruc_empresa: str | None = None
    razon_social: str | None = None
    direccion: str | None = None
    es_titular: bool = True
    permisos: list[str] = []  # los menús que puede usar; el titular, todos


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioOut


class PermisoOut(BaseModel):
    clave: str
    nombre: str
    descripcion: str


class UsuarioCuentaCreate(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=72)
    permisos: list[str] = []
    activo: bool = True


class UsuarioCuentaUpdate(BaseModel):
    """Solo cambia lo que viene: sin `password` conserva la contraseña actual."""

    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    email: EmailStr | None = None
    password: str | None = Field(default=None, min_length=6, max_length=72)
    permisos: list[str] | None = None
    activo: bool | None = None


class UsuarioCuentaOut(BaseModel):
    id: int
    nombre: str
    email: str
    activo: bool
    es_titular: bool = False
    permisos: list[str] = []
    creado_en: datetime | None = None
    ultimo_ingreso: datetime | None = None


class UsuariosCuentaOut(BaseModel):
    permisos_disponibles: list[PermisoOut]
    usuarios: list[UsuarioCuentaOut]  # el titular primero y luego los usuarios que creó


class ItemCreate(BaseModel):
    descripcion: str = Field(min_length=1, max_length=300)
    cantidad: Decimal = Field(gt=0)
    precio_unitario: Decimal = Field(ge=0)
    unidad: str = "NIU"
    aplica_igv: bool = True


class ItemOut(ItemCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subtotal: Decimal


class ComprobanteCreate(BaseModel):
    tipo: TipoDocumento
    serie: str = Field(min_length=1, max_length=10)
    numero: str = Field(min_length=1, max_length=20)
    fecha_emision: date
    fecha_vencimiento: date | None = None
    moneda: str = "PEN"
    estado: EstadoComprobante = EstadoComprobante.EMITIDO
    observaciones: str | None = None
    zona: str | None = Field(default=None, max_length=120)
    motivo: str | None = Field(default=None, max_length=300)
    cliente_nombre: str = Field(min_length=1, max_length=200)
    cliente_documento: str | None = None
    cliente_email: str | None = None
    cliente_telefono: str | None = None
    operacion: Literal["venta", "compra"] = "venta"
    caja_id: int | None = None
    items: list[ItemCreate] = Field(min_length=1)


class ComprobanteUpdate(BaseModel):
    tipo: TipoDocumento | None = None
    serie: str | None = None
    numero: str | None = None
    fecha_emision: date | None = None
    fecha_vencimiento: date | None = None
    moneda: str | None = None
    estado: EstadoComprobante | None = None
    observaciones: str | None = None
    zona: str | None = Field(default=None, max_length=120)
    motivo: str | None = Field(default=None, max_length=300)
    cliente_nombre: str | None = None
    cliente_documento: str | None = None
    operacion: Literal["venta", "compra"] | None = None
    caja_id: int | None = None
    items: list[ItemCreate] | None = None


class ComprobanteEstadoTotal(BaseModel):
    estado: str
    etiqueta: str
    cantidad: int
    total: Decimal


class ComprobanteMesTotal(BaseModel):
    mes: str
    etiqueta: str
    cantidad: int
    total: Decimal


class ComprobanteResumenOut(BaseModel):
    cantidad: int
    subtotal: Decimal
    igv: Decimal
    total: Decimal
    cantidad_vigente: int
    total_vigente: Decimal
    por_estado: list[ComprobanteEstadoTotal] = []
    por_mes: list[ComprobanteMesTotal] = []


class ComprobanteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo: TipoDocumento
    serie: str
    numero: str
    fecha_emision: date
    fecha_vencimiento: date | None
    moneda: str
    igv: Decimal
    subtotal: Decimal
    total: Decimal
    estado: EstadoComprobante
    observaciones: str | None
    zona: str | None = None
    motivo: str | None = None
    operacion: str = "venta"
    caja_id: int | None = None
    caja_nombre: str | None = None
    cliente_nombre: str
    cliente_documento: str | None
    items: list[ItemOut]
    adjuntos: list[AdjuntoOut] = []
    tiene_adjunto: bool = False
    creado_en: datetime


class AgendaCreate(BaseModel):
    tipo: TipoAgenda
    titulo: str = Field(min_length=1, max_length=200)
    descripcion: str | None = None
    fecha_inicio: datetime
    fecha_fin: datetime | None = None
    ubicacion: str | None = None
    participantes: str | None = None
    estado: EstadoAgenda = EstadoAgenda.PROGRAMADO
    recordatorio_minutos: int = 30


class AgendaUpdate(BaseModel):
    tipo: TipoAgenda | None = None
    titulo: str | None = None
    descripcion: str | None = None
    fecha_inicio: datetime | None = None
    fecha_fin: datetime | None = None
    ubicacion: str | None = None
    participantes: str | None = None
    completado: bool | None = None
    estado: EstadoAgenda | None = None
    recordatorio_minutos: int | None = None


class AgendaReprogramarIn(BaseModel):
    fecha_inicio: datetime
    fecha_fin: datetime | None = None


class AgendaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo: TipoAgenda
    titulo: str
    descripcion: str | None
    fecha_inicio: datetime
    fecha_fin: datetime | None
    ubicacion: str | None
    participantes: str | None
    completado: bool
    estado: EstadoAgenda = EstadoAgenda.PROGRAMADO
    recordatorio_minutos: int
    adjuntos: list[AdjuntoOut] = []
    tiene_adjunto: bool = False
    creado_en: datetime


class PushSubscriptionIn(BaseModel):
    endpoint: str
    keys: dict[str, str]
    reemplazar_todas: bool = True


class NotificacionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    titulo: str
    mensaje: str
    tipo: str
    leida: bool
    enlace: str | None
    creado_en: datetime


class PreferenciasAvisoIn(BaseModel):
    telegram_chat_id: str | None = None
    notificar_email: bool = True


class PreferenciasAvisoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    telegram_chat_id: str | None
    notificar_email: bool


class ClienteCreate(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    documento: str | None = None
    tipo_documento: str | None = "RUC"
    email: str | None = None
    telefono: str | None = None
    direccion: str | None = None


class ClienteUpdate(BaseModel):
    nombre: str | None = None
    documento: str | None = None
    tipo_documento: str | None = None
    email: str | None = None
    telefono: str | None = None
    direccion: str | None = None
    activo: bool | None = None


class ClienteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    documento: str | None = None
    tipo_documento: str | None = None
    email: str | None = None
    telefono: str | None = None
    direccion: str | None = None
    activo: bool = True
    adjuntos: list[AdjuntoOut] = []
    tiene_adjunto: bool = False


class ProductoCreate(BaseModel):
    nombre: str = Field(min_length=1, max_length=300)
    tipo: str = "producto"
    codigo: str | None = None
    unidad: str = "NIU"
    precio_unitario: Decimal = Field(ge=0)


class ProductoUpdate(BaseModel):
    nombre: str | None = None
    tipo: str | None = None
    codigo: str | None = None
    unidad: str | None = None
    precio_unitario: Decimal | None = None
    activo: bool | None = None


class ProductoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    tipo: str
    codigo: str | None = None
    unidad: str
    precio_unitario: Decimal
    activo: bool = True
    adjuntos: list[AdjuntoOut] = []
    tiene_adjunto: bool = False


class EmailShareIn(BaseModel):
    email: EmailStr
    mensaje: str | None = None


class WhatsAppShareOut(BaseModel):
    url: str
    mensaje: str


class DashboardOut(BaseModel):
    total_comprobantes: int
    total_facturado: Decimal
    total_cobrado: Decimal
    total_pendiente: Decimal
    total_anulado: Decimal
    por_estado: dict[str, int]
    por_tipo: dict[str, int]
    por_mes: list[dict]
    por_cliente: list[dict] = []
    por_zona: list[dict] = []
    agendas_proximas: int
    agendas_hoy: int
    documentos_vencidos: int
    total_egresos_comprobantes: Decimal = Decimal("0")
    recientes: list[ComprobanteOut]


class CajaCreate(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    descripcion: str | None = None
    monto_apertura: Decimal = Field(default=Decimal("0.00"), ge=0)
    fecha_apertura: date | None = None
    es_principal: bool = False


class CajaUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=120)
    descripcion: str | None = None
    monto_apertura: Decimal | None = Field(default=None, ge=0)
    fecha_apertura: date | None = None
    es_principal: bool | None = None
    activo: bool | None = None


class CajaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    descripcion: str | None = None
    monto_apertura: Decimal = Decimal("0.00")
    fecha_apertura: date | None = None
    es_principal: bool = False
    activo: bool = True
    saldo: Decimal = Decimal("0.00")
    total_ingresos: Decimal = Decimal("0.00")
    total_egresos: Decimal = Decimal("0.00")
    creado_en: datetime | None = None


MetodoPagoCaja = Literal["efectivo", "deposito", "yape", "plin"]


class MovimientoCajaCreate(BaseModel):
    caja_id: int
    tipo: TipoMovimientoCaja
    monto: Decimal = Field(gt=0)
    metodo_pago: MetodoPagoCaja = "efectivo"
    numero_transaccion: str | None = Field(default=None, max_length=80)
    concepto: str = Field(min_length=1, max_length=300)
    fecha: date


class MovimientoCajaUpdate(BaseModel):
    caja_id: int | None = None
    tipo: TipoMovimientoCaja | None = None
    monto: Decimal | None = Field(default=None, gt=0)
    metodo_pago: MetodoPagoCaja | None = None
    numero_transaccion: str | None = Field(default=None, max_length=80)
    concepto: str | None = Field(default=None, min_length=1, max_length=300)
    fecha: date | None = None


class MovimientoCajaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    caja_id: int
    caja_nombre: str
    comprobante_id: int | None = None
    tipo: TipoMovimientoCaja
    monto: Decimal
    metodo_pago: str = "efectivo"
    numero_transaccion: str | None = None
    concepto: str
    fecha: date
    adjuntos: list[AdjuntoOut] = []
    tiene_adjunto: bool = False
    creado_en: datetime


class CajaDashboardOut(BaseModel):
    fecha_desde: date
    fecha_hasta: date
    total_ingresos: Decimal = Decimal("0.00")
    total_egresos: Decimal = Decimal("0.00")
    saldo_periodo: Decimal = Decimal("0.00")
    cantidad_movimientos: int = 0
    por_caja: list[dict] = []
    por_dia: list[dict] = []
    movimientos: list[MovimientoCajaOut] = []


class ContactoCreate(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    telefono: str | None = Field(default=None, max_length=40)
    telefono_alt: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=180)
    empresa: str | None = Field(default=None, max_length=200)
    notas: str | None = Field(default=None, max_length=500)
    origen: str = "manual"


class ContactoUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=200)
    telefono: str | None = Field(default=None, max_length=40)
    telefono_alt: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=180)
    empresa: str | None = Field(default=None, max_length=200)
    notas: str | None = Field(default=None, max_length=500)
    activo: bool | None = None


class ContactoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    telefono: str | None = None
    telefono_alt: str | None = None
    email: str | None = None
    empresa: str | None = None
    notas: str | None = None
    origen: str = "manual"
    cliente_id: int | None = None
    activo: bool = True
    adjuntos: list[AdjuntoOut] = []
    tiene_adjunto: bool = False
    creado_en: datetime | None = None


class ContactoImportItem(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    telefono: str | None = Field(default=None, max_length=40)
    telefono_alt: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=180)
    empresa: str | None = Field(default=None, max_length=200)


class ContactoImportIn(BaseModel):
    contactos: list[ContactoImportItem] = Field(min_length=1, max_length=200)


class ContactoImportOut(BaseModel):
    creados: int
    actualizados: int
    omitidos: int
    total: int
    contactos: list[ContactoOut] = []


class MovimientoCombustibleCreate(BaseModel):
    tipo: TipoMovimientoCombustible
    galones: Decimal = Field(gt=0)
    fecha: date
    conductor: str = Field(min_length=1, max_length=150)
    marca: str | None = Field(default=None, max_length=80)
    placa: str | None = Field(default=None, max_length=20)
    notas: str | None = Field(default=None, max_length=300)


class MovimientoCombustibleUpdate(BaseModel):
    tipo: TipoMovimientoCombustible | None = None
    galones: Decimal | None = Field(default=None, gt=0)
    fecha: date | None = None
    conductor: str | None = Field(default=None, min_length=1, max_length=150)
    marca: str | None = Field(default=None, max_length=80)
    placa: str | None = Field(default=None, max_length=20)
    notas: str | None = Field(default=None, max_length=300)


class MovimientoCombustibleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo: TipoMovimientoCombustible
    galones: Decimal
    fecha: date
    conductor: str
    marca: str | None = None
    placa: str | None = None
    notas: str | None = None
    adjuntos: list[AdjuntoOut] = []
    tiene_adjunto: bool = False
    creado_en: datetime


class CombustibleResumenOut(BaseModel):
    total_ingresos: Decimal = Decimal("0.000")
    total_salidas: Decimal = Decimal("0.000")
    saldo_galones: Decimal = Decimal("0.000")
    cantidad_movimientos: int = 0
    por_dia: list[dict] = []
    por_placa: list[dict] = []
    por_conductor: list[dict] = []
    por_marca: list[dict] = []
    movimientos: list[MovimientoCombustibleOut] = []


class GastoExternoCreate(BaseModel):
    tipo: str = Field(min_length=1, max_length=80)
    concepto: str = Field(min_length=1, max_length=300)
    monto: Decimal = Field(gt=0, le=Decimal("999999999.99"))
    fecha: date
    proveedor: str | None = Field(default=None, max_length=200)
    comprobante: str | None = Field(default=None, max_length=40)
    metodo_pago: Literal["efectivo", "deposito", "yape", "plin"] = "efectivo"
    notas: str | None = Field(default=None, max_length=300)


class GastoExternoUpdate(BaseModel):
    tipo: str | None = Field(default=None, min_length=1, max_length=80)
    concepto: str | None = Field(default=None, min_length=1, max_length=300)
    monto: Decimal | None = Field(default=None, gt=0, le=Decimal("999999999.99"))
    fecha: date | None = None
    proveedor: str | None = Field(default=None, max_length=200)
    comprobante: str | None = Field(default=None, max_length=40)
    metodo_pago: Literal["efectivo", "deposito", "yape", "plin"] | None = None
    notas: str | None = Field(default=None, max_length=300)


class GastoExternoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo: str
    concepto: str
    monto: Decimal
    fecha: date
    proveedor: str | None = None
    comprobante: str | None = None
    metodo_pago: str
    notas: str | None = None
    adjuntos: list[AdjuntoOut] = []
    tiene_adjunto: bool = False
    creado_en: datetime


class GastoTipoTotal(BaseModel):
    tipo: str
    total: Decimal
    cantidad: int


class GastoExternoResumenOut(BaseModel):
    total: Decimal = Decimal("0.00")
    cantidad: int = 0
    por_tipo: list[GastoTipoTotal] = []
    tipos: list[str] = []
    gastos: list[GastoExternoOut] = []


class MantenimientoRepuestoIn(BaseModel):
    numero_parte: str | None = Field(default=None, max_length=30)
    descripcion: str = Field(min_length=1, max_length=200)
    cantidad: Decimal = Field(gt=0, le=Decimal("99999.99"))


class MantenimientoIn(BaseModel):
    equipo: str = Field(min_length=1, max_length=20)
    frecuencia_horas: int = Field(ge=1, le=100_000)
    fecha: date
    horometro: Decimal | None = Field(default=None, ge=0, le=Decimal("999999999.9"))
    responsable: str | None = Field(default=None, max_length=150)
    observaciones: str | None = Field(default=None, max_length=2000)
    repuestos: list[MantenimientoRepuestoIn] = Field(default_factory=list, max_length=80)


class MantenimientoRepuestoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    item: int
    numero_parte: str | None = None
    descripcion: str
    cantidad: Decimal
    programado: bool = False


class MantenimientoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    equipo: str
    equipo_tipo: str
    marca: str
    modelo: str
    serie: str | None = None
    motor_modelo: str | None = None
    motor_serie: str | None = None
    anio: int | None = None
    pm: str
    pm_label: str = ""
    frecuencia_horas: int
    fecha: date
    horometro: Decimal | None = None
    responsable: str | None = None
    observaciones: str | None = None
    repuestos: list[MantenimientoRepuestoOut] = []
    creado_en: datetime
    actualizado_en: datetime | None = None


_CANTIDAD_MAX = Decimal("9999999.99")


class PlanConvencionalIn(BaseModel):
    fecha: date
    turno: str = Field(min_length=1, max_length=10)
    guardia: str = Field(min_length=1, max_length=10)
    labor_codigo: str = Field(min_length=1, max_length=20)
    maestro: str = Field(min_length=1, max_length=150)
    tarea_codigo: str = Field(min_length=1, max_length=10)
    material_codigo: str | None = Field(default=None, max_length=2)
    tipo_codigo: str | None = Field(default=None, max_length=4)
    equipo_perforacion: str | None = Field(default=None, max_length=60)
    numero_maquina: str | None = Field(default=None, max_length=20)
    taladros_perforados: int | None = Field(default=None, ge=0, le=100_000)
    longitud_perforacion: Decimal | None = Field(default=None, ge=0, le=Decimal("10000"))
    taladros_disparados: int | None = Field(default=None, ge=0, le=100_000)
    insumos: dict[str, Decimal | None] = Field(default_factory=dict)
    tn_oxidos: Decimal | None = Field(default=None, ge=0, le=_CANTIDAD_MAX)
    tn_sulfuros: Decimal | None = Field(default=None, ge=0, le=_CANTIDAD_MAX)
    avance_ml: Decimal | None = Field(default=None, ge=0, le=_CANTIDAD_MAX)


class PlanConvencionalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fecha: date
    turno: str
    guardia: str
    jefe_guardia: str | None = None
    labor_codigo: str
    labor: str
    fase: str | None = None
    unidad: str | None = None
    nivel: int | None = None
    meta: str | None = None
    seccion: str | None = None
    programa_m: Decimal | None = None
    maestro: str
    tarea_codigo: str
    tarea: str
    material_codigo: str | None = None
    material: str | None = None
    tipo_codigo: str | None = None
    tipo_perforacion: str | None = None
    equipo_perforacion: str | None = None
    numero_maquina: str | None = None
    taladros_perforados: int | None = None
    longitud_perforacion: Decimal | None = None
    pies_perforados: Decimal | None = None
    taladros_disparados: int | None = None
    insumos: dict[str, Decimal] = {}
    tn_oxidos: Decimal | None = None
    tn_sulfuros: Decimal | None = None
    avance_ml: Decimal | None = None
    creado_en: datetime
    actualizado_en: datetime | None = None


class PlanConvencionalListaOut(BaseModel):
    registros: list[PlanConvencionalOut] = []
    cantidad: int = 0
    pies_perforados: Decimal = Decimal("0")
    taladros_disparados: int = 0
    avance_ml: Decimal = Decimal("0")
    toneladas: Decimal = Decimal("0")


class PlanEquipoIn(BaseModel):
    fecha: date
    turno: str = Field(min_length=1, max_length=10)
    maquina_codigo: str = Field(min_length=1, max_length=20)
    horometro_inicial: Decimal | None = Field(default=None, ge=0, le=_CANTIDAD_MAX)
    horometro_final: Decimal | None = Field(default=None, ge=0, le=_CANTIDAD_MAX)
    petroleo_gl: Decimal | None = Field(default=None, ge=0, le=_CANTIDAD_MAX)


class PlanEquipoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fecha: date
    turno: str
    maquina_codigo: str
    equipo: str
    marca: str | None = None
    modelo: str | None = None
    horometro_inicial: Decimal | None = None
    horometro_final: Decimal | None = None
    horas_trabajadas: Decimal | None = None
    petroleo_gl: Decimal | None = None
    creado_en: datetime
    actualizado_en: datetime | None = None


class PlanEquipoListaOut(BaseModel):
    registros: list[PlanEquipoOut] = []
    cantidad: int = 0
    horas_trabajadas: Decimal = Decimal("0")
    petroleo_gl: Decimal = Decimal("0")


class ReporteIn(BaseModel):
    formato: str = Field(min_length=1, max_length=20)
    numero: int | None = Field(default=None, ge=1, le=999_999_999)
    datos: dict = {}


class ReporteUpdate(BaseModel):
    numero: int | None = Field(default=None, ge=1, le=999_999_999)
    datos: dict | None = None


class ReporteOut(BaseModel):
    id: int
    formato: str
    formato_titulo: str
    numero: int
    numero_display: str
    fecha: date
    turno: str | None = None
    equipo: str | None = None
    responsable: str | None = None
    datos: dict | None = None
    creado_en: datetime
    actualizado_en: datetime | None = None
