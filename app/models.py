from __future__ import annotations

import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class TipoDocumento(str, enum.Enum):
    FACTURA = "factura"
    BOLETA = "boleta"
    NOTA_VENTA = "nota_venta"
    COTIZACION = "cotizacion"
    NOTA_CREDITO = "nota_credito"
    NOTA_DEBITO = "nota_debito"
    RECIBO_HONORARIOS = "recibo_honorarios"
    GUIA_REMISION = "guia_remision"
    TICKET = "ticket"


class EstadoComprobante(str, enum.Enum):
    EMITIDO = "emitido"
    PAGADO = "pagado"
    NO_PAGADO = "no_pagado"
    ANULADO = "anulado"


class TipoAgenda(str, enum.Enum):
    REUNION = "reunion"
    CITA = "cita"
    NOTA = "nota"


class EstadoAgenda(str, enum.Enum):
    PROGRAMADO = "programado"
    FINALIZADO = "finalizado"
    ANULADO = "anulado"


class TipoMovimientoCaja(str, enum.Enum):
    INGRESO = "ingreso"
    EGRESO = "egreso"


class TipoMovimientoCombustible(str, enum.Enum):
    INGRESO = "ingreso"
    SALIDA = "salida"


class Adjunto(Base):
    """Archivos (PDF, imagen, Word, Excel) asociados a entidades del sistema."""

    __tablename__ = "adjuntos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    entidad_tipo: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    entidad_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    nombre: Mapped[str] = mapped_column(String(255), nullable=False)
    mime: Mapped[str] = mapped_column(String(120), nullable=False)
    path: Mapped[str] = mapped_column(String(500), nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), unique=True, index=True, nullable=False)
    telefono: Mapped[str | None] = mapped_column(String(20))
    ruc_empresa: Mapped[str | None] = mapped_column(String(11))
    razon_social: Mapped[str | None] = mapped_column(String(200))
    direccion: Mapped[str | None] = mapped_column(String(250))
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    telegram_chat_id: Mapped[str | None] = mapped_column(String(32))
    notificar_email: Mapped[bool] = mapped_column(Boolean, default=True)
    # Quien se registra solo es el titular de su cuenta (cuenta_id vacío) y dueño de los datos. Los usuarios que el
    # titular crea desde el menú Usuarios apuntan a él en cuenta_id: trabajan con los datos del titular y solo entran
    # a los menús de `permisos`. Ver app/permisos.py.
    cuenta_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    permisos: Mapped[str | None] = mapped_column(Text)  # lista JSON de menús, p. ej. ["cajas", "gastos"]
    # Las sesiones iniciadas antes de esto ya no valen (cambiar la contraseña las cierra). UTC sin zona.
    sesiones_desde: Mapped[datetime | None] = mapped_column(DateTime)

    comprobantes: Mapped[list[Comprobante]] = relationship(back_populates="usuario", cascade="all, delete-orphan")
    agendas: Mapped[list[Agenda]] = relationship(back_populates="usuario", cascade="all, delete-orphan")
    clientes: Mapped[list[Cliente]] = relationship(back_populates="usuario", cascade="all, delete-orphan")
    productos: Mapped[list[Producto]] = relationship(back_populates="usuario", cascade="all, delete-orphan")
    suscripciones: Mapped[list[PushSubscription]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )
    cajas: Mapped[list[Caja]] = relationship(back_populates="usuario", cascade="all, delete-orphan")
    movimientos_caja: Mapped[list[MovimientoCaja]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )
    contactos: Mapped[list[Contacto]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )
    movimientos_combustible: Mapped[list[MovimientoCombustible]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )
    gastos_externos: Mapped[list[GastoExterno]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )

    @property
    def es_titular(self) -> bool:
        return self.cuenta_id is None


class Cliente(Base):
    __tablename__ = "clientes"
    __table_args__ = (UniqueConstraint("usuario_id", "documento", name="uq_cliente_doc"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    documento: Mapped[str | None] = mapped_column(String(15))
    tipo_documento: Mapped[str | None] = mapped_column(String(10), default="RUC")
    email: Mapped[str | None] = mapped_column(String(180))
    telefono: Mapped[str | None] = mapped_column(String(20))
    direccion: Mapped[str | None] = mapped_column(String(250))
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    usuario: Mapped[Usuario] = relationship(back_populates="clientes")
    comprobantes: Mapped[list[Comprobante]] = relationship(back_populates="cliente")


class Producto(Base):
    __tablename__ = "productos"
    __table_args__ = (UniqueConstraint("usuario_id", "nombre", name="uq_producto_nombre"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(300), nullable=False)
    tipo: Mapped[str] = mapped_column(String(20), default="producto")  # producto | servicio
    codigo: Mapped[str | None] = mapped_column(String(40))
    unidad: Mapped[str] = mapped_column(String(20), default="NIU")
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    usuario: Mapped[Usuario] = relationship(back_populates="productos")


class Comprobante(Base):
    __tablename__ = "comprobantes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("clientes.id"))
    tipo: Mapped[TipoDocumento] = mapped_column(Enum(TipoDocumento, native_enum=False), nullable=False)
    serie: Mapped[str] = mapped_column(String(10), nullable=False)
    numero: Mapped[str] = mapped_column(String(20), nullable=False)
    fecha_emision: Mapped[date] = mapped_column(Date, nullable=False)
    fecha_vencimiento: Mapped[date | None] = mapped_column(Date)
    moneda: Mapped[str] = mapped_column(String(3), default="PEN")
    igv: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    estado: Mapped[EstadoComprobante] = mapped_column(
        Enum(EstadoComprobante, native_enum=False), default=EstadoComprobante.EMITIDO
    )
    observaciones: Mapped[str | None] = mapped_column(Text)
    zona: Mapped[str | None] = mapped_column(String(120))
    motivo: Mapped[str | None] = mapped_column(String(300))
    operacion: Mapped[str] = mapped_column(String(10), default="venta", nullable=False)
    caja_id: Mapped[int | None] = mapped_column(ForeignKey("cajas.id", ondelete="SET NULL"), index=True)
    cliente_nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    cliente_documento: Mapped[str | None] = mapped_column(String(15))
    adjunto_nombre: Mapped[str | None] = mapped_column(String(255))
    adjunto_mime: Mapped[str | None] = mapped_column(String(120))
    adjunto_path: Mapped[str | None] = mapped_column(String(500))
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    usuario: Mapped[Usuario] = relationship(back_populates="comprobantes")
    cliente: Mapped[Cliente | None] = relationship(back_populates="comprobantes")
    caja: Mapped[Caja | None] = relationship(foreign_keys=[caja_id])
    items: Mapped[list[ComprobanteItem]] = relationship(
        back_populates="comprobante", cascade="all, delete-orphan"
    )


class ComprobanteItem(Base):
    __tablename__ = "comprobante_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    comprobante_id: Mapped[int] = mapped_column(ForeignKey("comprobantes.id"), index=True)
    descripcion: Mapped[str] = mapped_column(String(300), nullable=False)
    cantidad: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unidad: Mapped[str] = mapped_column(String(20), default="NIU")
    aplica_igv: Mapped[bool] = mapped_column(Boolean, default=True)

    comprobante: Mapped[Comprobante] = relationship(back_populates="items")


class Agenda(Base):
    __tablename__ = "agendas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    tipo: Mapped[TipoAgenda] = mapped_column(Enum(TipoAgenda, native_enum=False), nullable=False)
    titulo: Mapped[str] = mapped_column(String(200), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text)
    fecha_inicio: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    fecha_fin: Mapped[datetime | None] = mapped_column(DateTime)
    ubicacion: Mapped[str | None] = mapped_column(String(250))
    participantes: Mapped[str | None] = mapped_column(Text)
    completado: Mapped[bool] = mapped_column(Boolean, default=False)
    estado: Mapped[EstadoAgenda] = mapped_column(
        Enum(EstadoAgenda, native_enum=False),
        default=EstadoAgenda.PROGRAMADO,
        nullable=False,
    )
    recordatorio_minutos: Mapped[int] = mapped_column(Integer, default=30)
    notificado: Mapped[bool] = mapped_column(Boolean, default=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    usuario: Mapped[Usuario] = relationship(back_populates="agendas")


class PushSubscription(Base):
    __tablename__ = "push_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    endpoint: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    p256dh: Mapped[str] = mapped_column(Text, nullable=False)
    auth: Mapped[str] = mapped_column(Text, nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    usuario: Mapped[Usuario] = relationship(back_populates="suscripciones")


class Notificacion(Base):
    __tablename__ = "notificaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    titulo: Mapped[str] = mapped_column(String(200), nullable=False)
    mensaje: Mapped[str] = mapped_column(Text, nullable=False)
    tipo: Mapped[str] = mapped_column(String(50), default="info")
    leida: Mapped[bool] = mapped_column(Boolean, default=False)
    enlace: Mapped[str | None] = mapped_column(String(250))
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SistemaConfig(Base):
    """Claves y ajustes persistentes (sobreviven redeploys en Railway)."""

    __tablename__ = "sistema_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    clave: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    valor: Mapped[str] = mapped_column(Text, nullable=False)


class Caja(Base):
    __tablename__ = "cajas"
    __table_args__ = (UniqueConstraint("usuario_id", "nombre", name="uq_caja_nombre"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(String(250))
    monto_apertura: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    fecha_apertura: Mapped[date | None] = mapped_column(Date)
    es_principal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    usuario: Mapped[Usuario] = relationship(back_populates="cajas")
    movimientos: Mapped[list[MovimientoCaja]] = relationship(
        back_populates="caja", cascade="all, delete-orphan"
    )


class MovimientoCaja(Base):
    __tablename__ = "movimientos_caja"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    caja_id: Mapped[int] = mapped_column(ForeignKey("cajas.id"), index=True)
    comprobante_id: Mapped[int | None] = mapped_column(
        ForeignKey("comprobantes.id", ondelete="CASCADE"), unique=True, index=True
    )
    tipo: Mapped[TipoMovimientoCaja] = mapped_column(
        Enum(TipoMovimientoCaja, native_enum=False), nullable=False
    )
    monto: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    metodo_pago: Mapped[str] = mapped_column(String(20), default="efectivo", nullable=False)
    numero_transaccion: Mapped[str | None] = mapped_column(String(80))
    concepto: Mapped[str] = mapped_column(String(300), nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    adjunto_nombre: Mapped[str | None] = mapped_column(String(255))
    adjunto_mime: Mapped[str | None] = mapped_column(String(120))
    adjunto_path: Mapped[str | None] = mapped_column(String(500))
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    usuario: Mapped[Usuario] = relationship(back_populates="movimientos_caja")
    caja: Mapped[Caja] = relationship(back_populates="movimientos")


class Contacto(Base):
    """Agenda telefónica del usuario (manual o importada del teléfono)."""

    __tablename__ = "contactos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    telefono: Mapped[str | None] = mapped_column(String(40), index=True)
    telefono_alt: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(180))
    empresa: Mapped[str | None] = mapped_column(String(200))
    notas: Mapped[str | None] = mapped_column(String(500))
    origen: Mapped[str] = mapped_column(String(20), default="manual")  # manual | telefono
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("clientes.id"))
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    usuario: Mapped[Usuario] = relationship(back_populates="contactos")
    cliente: Mapped[Cliente | None] = relationship()


class MovimientoCombustible(Base):
    __tablename__ = "movimientos_combustible"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    tipo: Mapped[TipoMovimientoCombustible] = mapped_column(
        Enum(TipoMovimientoCombustible, native_enum=False), nullable=False
    )
    galones: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    conductor: Mapped[str] = mapped_column(String(150), nullable=False)
    marca: Mapped[str | None] = mapped_column(String(80))
    placa: Mapped[str | None] = mapped_column(String(20))
    notas: Mapped[str | None] = mapped_column(String(300))
    adjunto_nombre: Mapped[str | None] = mapped_column(String(255))
    adjunto_mime: Mapped[str | None] = mapped_column(String(120))
    adjunto_path: Mapped[str | None] = mapped_column(String(500))
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    usuario: Mapped[Usuario] = relationship(back_populates="movimientos_combustible")


class GastoExterno(Base):
    """Gasto que no pasa por la caja: peaje, alimentación, hospedaje u otro tipo."""

    __tablename__ = "gastos_externos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    concepto: Mapped[str] = mapped_column(String(300), nullable=False)
    monto: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    proveedor: Mapped[str | None] = mapped_column(String(200))
    comprobante: Mapped[str | None] = mapped_column(String(40))
    metodo_pago: Mapped[str] = mapped_column(String(20), default="efectivo", nullable=False)
    notas: Mapped[str | None] = mapped_column(String(300))
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    usuario: Mapped[Usuario] = relationship(back_populates="gastos_externos")


class ReporteOperativo(Base):
    """Reporte llenado sobre uno de los formatos de app/services/reportes_formatos.py."""

    __tablename__ = "reportes_operativos"
    __table_args__ = (UniqueConstraint("usuario_id", "formato", "numero", name="uq_reporte_numero"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    formato: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    numero: Mapped[int] = mapped_column(Integer, nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    turno: Mapped[str | None] = mapped_column(String(30))
    equipo: Mapped[str | None] = mapped_column(String(80))
    responsable: Mapped[str | None] = mapped_column(String(200))
    datos: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class Mantenimiento(Base):
    """Mantenimiento preventivo (PM) de un equipo según su plan en app/services/mantenimiento_planes.py.

    Guarda una copia de los datos de placa del equipo para que el registro no cambie si el catálogo cambia.
    """

    __tablename__ = "mantenimientos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    equipo: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    equipo_tipo: Mapped[str] = mapped_column(String(60), nullable=False)
    marca: Mapped[str] = mapped_column(String(60), nullable=False)
    modelo: Mapped[str] = mapped_column(String(30), nullable=False)
    serie: Mapped[str | None] = mapped_column(String(30))
    motor_modelo: Mapped[str | None] = mapped_column(String(30))
    motor_serie: Mapped[str | None] = mapped_column(String(30))
    anio: Mapped[int | None] = mapped_column(Integer)
    pm: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    frecuencia_horas: Mapped[int] = mapped_column(Integer, nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    horometro: Mapped[Decimal | None] = mapped_column(Numeric(10, 1))
    responsable: Mapped[str | None] = mapped_column(String(150))
    observaciones: Mapped[str | None] = mapped_column(Text)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    repuestos: Mapped[list[MantenimientoRepuesto]] = relationship(
        back_populates="mantenimiento",
        cascade="all, delete-orphan",
        order_by="MantenimientoRepuesto.item",
    )


class MantenimientoRepuesto(Base):
    """Repuesto cambiado en un mantenimiento; `programado` indica si la hoja lo marca para ese PM."""

    __tablename__ = "mantenimiento_repuestos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mantenimiento_id: Mapped[int] = mapped_column(
        ForeignKey("mantenimientos.id", ondelete="CASCADE"), index=True
    )
    item: Mapped[int] = mapped_column(Integer, nullable=False)
    numero_parte: Mapped[str | None] = mapped_column(String(30))
    descripcion: Mapped[str] = mapped_column(String(200), nullable=False)
    cantidad: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    programado: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    mantenimiento: Mapped[Mantenimiento] = relationship(back_populates="repuestos")


class PlanConvencional(Base):
    """Labor diaria de minería convencional: una fila de la "BASE DE DATOS CONVENCIONAL".

    Guarda una copia de lo que el Excel trae de la hoja DATOS (labor, tarea, jefe de guardia...)
    para que el registro no cambie si esas listas cambian. Ver app/services/plan_trabajo_datos.py.
    """

    __tablename__ = "plan_convencional"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    fecha: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    turno: Mapped[str] = mapped_column(String(10), nullable=False)
    guardia: Mapped[str] = mapped_column(String(10), nullable=False)
    jefe_guardia: Mapped[str | None] = mapped_column(String(150))
    labor_codigo: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    labor: Mapped[str] = mapped_column(String(150), nullable=False)
    fase: Mapped[str | None] = mapped_column(String(60))
    unidad: Mapped[str | None] = mapped_column(String(60))
    nivel: Mapped[int | None] = mapped_column(Integer)
    meta: Mapped[str | None] = mapped_column(String(60))
    seccion: Mapped[str | None] = mapped_column(String(30))
    programa_m: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    maestro: Mapped[str] = mapped_column(String(150), nullable=False)
    tarea_codigo: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    tarea: Mapped[str] = mapped_column(String(150), nullable=False)
    material_codigo: Mapped[str | None] = mapped_column(String(2))
    material: Mapped[str | None] = mapped_column(String(20))
    tipo_codigo: Mapped[str | None] = mapped_column(String(4))
    tipo_perforacion: Mapped[str | None] = mapped_column(String(40))
    equipo_perforacion: Mapped[str | None] = mapped_column(String(60))
    numero_maquina: Mapped[str | None] = mapped_column(String(20))
    taladros_perforados: Mapped[int | None] = mapped_column(Integer)
    longitud_perforacion: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    pies_perforados: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    taladros_disparados: Mapped[int | None] = mapped_column(Integer)
    # Cantidades de aceros, voladura y sostenimiento: {"emulnor_3000": 18, "anfo": 11, ...}
    insumos: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    tn_oxidos: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    tn_sulfuros: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    avance_ml: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class PlanEquipo(Base):
    """Uso diario de una máquina: una fila de la "BASE DE DATOS DE EQUIPOS"."""

    __tablename__ = "plan_equipos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    fecha: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    turno: Mapped[str] = mapped_column(String(10), nullable=False)
    maquina_codigo: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    equipo: Mapped[str] = mapped_column(String(80), nullable=False)
    marca: Mapped[str | None] = mapped_column(String(60))
    modelo: Mapped[str | None] = mapped_column(String(60))
    horometro_inicial: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    horometro_final: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    horas_trabajadas: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    petroleo_gl: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class PanelEstado(Base):
    """Lo que el panel de ERPGEST (el proveedor) le ordeno a este sistema: una sola fila, id=1. Ver panel_erpgest.py."""

    __tablename__ = "panel_erpgest_estado"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    suspendido: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mensaje: Mapped[str] = mapped_column(String(300), default="")
    limite_usuarios: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # 0 = sin limite
    # Tokens emitidos antes de esto ya no valen (restablecer el acceso cierra todas las sesiones). UTC sin zona.
    sesiones_desde: Mapped[datetime | None] = mapped_column(DateTime)


class PanelIngreso(Base):
    """Ultimo ingreso de cada cuenta, para la actividad que ve el proveedor en su panel."""

    __tablename__ = "panel_erpgest_ingresos"

    usuario_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ultimo: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
