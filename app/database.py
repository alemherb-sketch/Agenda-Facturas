from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

settings = get_settings()
db_url = settings.sqlalchemy_url

connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
engine = create_engine(db_url, connect_args=connect_args, pool_pre_ping=True)


@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record) -> None:
    if db_url.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_schema() -> None:
    """Añade columnas nuevas sin migraciones formales (SQLite y Postgres)."""
    is_sqlite = db_url.startswith("sqlite")
    with engine.begin() as conn:
        if is_sqlite:
            cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(clientes)").fetchall()}
            if cols:
                if "activo" not in cols:
                    conn.exec_driver_sql("ALTER TABLE clientes ADD COLUMN activo BOOLEAN DEFAULT 1")
                if "creado_en" not in cols:
                    conn.exec_driver_sql("ALTER TABLE clientes ADD COLUMN creado_en DATETIME")

            usuarios_cols = {
                row[1] for row in conn.exec_driver_sql("PRAGMA table_info(usuarios)").fetchall()
            }
            if usuarios_cols:
                if "telegram_chat_id" not in usuarios_cols:
                    conn.exec_driver_sql("ALTER TABLE usuarios ADD COLUMN telegram_chat_id VARCHAR(32)")
                if "notificar_email" not in usuarios_cols:
                    conn.exec_driver_sql(
                        "ALTER TABLE usuarios ADD COLUMN notificar_email BOOLEAN DEFAULT 1"
                    )
                if "cuenta_id" not in usuarios_cols:
                    conn.exec_driver_sql(
                        "ALTER TABLE usuarios ADD COLUMN cuenta_id INTEGER REFERENCES usuarios(id) ON DELETE CASCADE"
                    )
                if "permisos" not in usuarios_cols:
                    conn.exec_driver_sql("ALTER TABLE usuarios ADD COLUMN permisos TEXT")
                if "sesiones_desde" not in usuarios_cols:
                    conn.exec_driver_sql("ALTER TABLE usuarios ADD COLUMN sesiones_desde DATETIME")
                conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_usuarios_cuenta_id ON usuarios(cuenta_id)")

            item_cols = {
                row[1] for row in conn.exec_driver_sql("PRAGMA table_info(comprobante_items)").fetchall()
            }
            if item_cols and "aplica_igv" not in item_cols:
                conn.exec_driver_sql(
                    "ALTER TABLE comprobante_items ADD COLUMN aplica_igv BOOLEAN DEFAULT 1"
                )

            mov_cols = {
                row[1]
                for row in conn.exec_driver_sql("PRAGMA table_info(movimientos_caja)").fetchall()
            }
            if mov_cols:
                if "numero_transaccion" not in mov_cols:
                    conn.exec_driver_sql(
                        "ALTER TABLE movimientos_caja ADD COLUMN numero_transaccion VARCHAR(80)"
                    )
                if "adjunto_nombre" not in mov_cols:
                    conn.exec_driver_sql(
                        "ALTER TABLE movimientos_caja ADD COLUMN adjunto_nombre VARCHAR(255)"
                    )
                if "adjunto_mime" not in mov_cols:
                    conn.exec_driver_sql(
                        "ALTER TABLE movimientos_caja ADD COLUMN adjunto_mime VARCHAR(120)"
                    )
                if "adjunto_path" not in mov_cols:
                    conn.exec_driver_sql(
                        "ALTER TABLE movimientos_caja ADD COLUMN adjunto_path VARCHAR(500)"
                    )
                if "metodo_pago" not in mov_cols:
                    conn.exec_driver_sql(
                        "ALTER TABLE movimientos_caja ADD COLUMN metodo_pago VARCHAR(20) NOT NULL DEFAULT 'efectivo'"
                    )
                if "comprobante_id" not in mov_cols:
                    conn.exec_driver_sql(
                        "ALTER TABLE movimientos_caja ADD COLUMN comprobante_id INTEGER"
                    )
                conn.exec_driver_sql(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_movimiento_comprobante "
                    "ON movimientos_caja(comprobante_id)"
                )

            comp_cols = {
                row[1]
                for row in conn.exec_driver_sql("PRAGMA table_info(comprobantes)").fetchall()
            }
            if comp_cols:
                if "zona" not in comp_cols:
                    conn.exec_driver_sql("ALTER TABLE comprobantes ADD COLUMN zona VARCHAR(120)")
                if "motivo" not in comp_cols:
                    conn.exec_driver_sql("ALTER TABLE comprobantes ADD COLUMN motivo VARCHAR(300)")
                if "adjunto_nombre" not in comp_cols:
                    conn.exec_driver_sql("ALTER TABLE comprobantes ADD COLUMN adjunto_nombre VARCHAR(255)")
                if "adjunto_mime" not in comp_cols:
                    conn.exec_driver_sql("ALTER TABLE comprobantes ADD COLUMN adjunto_mime VARCHAR(120)")
                if "adjunto_path" not in comp_cols:
                    conn.exec_driver_sql("ALTER TABLE comprobantes ADD COLUMN adjunto_path VARCHAR(500)")
                if "operacion" not in comp_cols:
                    conn.exec_driver_sql(
                        "ALTER TABLE comprobantes ADD COLUMN operacion VARCHAR(10) NOT NULL DEFAULT 'venta'"
                    )
                if "caja_id" not in comp_cols:
                    conn.exec_driver_sql("ALTER TABLE comprobantes ADD COLUMN caja_id INTEGER")
                conn.exec_driver_sql(
                    "CREATE INDEX IF NOT EXISTS ix_comprobantes_caja_id ON comprobantes(caja_id)"
                )

            comb_cols = {
                row[1]
                for row in conn.exec_driver_sql("PRAGMA table_info(movimientos_combustible)").fetchall()
            }
            if comb_cols:
                if "adjunto_nombre" not in comb_cols:
                    conn.exec_driver_sql(
                        "ALTER TABLE movimientos_combustible ADD COLUMN adjunto_nombre VARCHAR(255)"
                    )
                if "adjunto_mime" not in comb_cols:
                    conn.exec_driver_sql(
                        "ALTER TABLE movimientos_combustible ADD COLUMN adjunto_mime VARCHAR(120)"
                    )
                if "adjunto_path" not in comb_cols:
                    conn.exec_driver_sql(
                        "ALTER TABLE movimientos_combustible ADD COLUMN adjunto_path VARCHAR(500)"
                    )

            caja_cols = {
                row[1] for row in conn.exec_driver_sql("PRAGMA table_info(cajas)").fetchall()
            }
            if caja_cols and "monto_apertura" not in caja_cols:
                conn.exec_driver_sql(
                    "ALTER TABLE cajas ADD COLUMN monto_apertura NUMERIC(12, 2) NOT NULL DEFAULT 0"
                )
            if caja_cols and "fecha_apertura" not in caja_cols:
                conn.exec_driver_sql("ALTER TABLE cajas ADD COLUMN fecha_apertura DATE")
            if caja_cols and "es_principal" not in caja_cols:
                conn.exec_driver_sql(
                    "ALTER TABLE cajas ADD COLUMN es_principal BOOLEAN NOT NULL DEFAULT 0"
                )

            agenda_cols = {
                row[1] for row in conn.exec_driver_sql("PRAGMA table_info(agendas)").fetchall()
            }
            if agenda_cols and "estado" not in agenda_cols:
                conn.exec_driver_sql(
                    "ALTER TABLE agendas ADD COLUMN estado VARCHAR(20) DEFAULT 'programado'"
                )
                conn.exec_driver_sql(
                    "UPDATE agendas SET estado = CASE WHEN completado = 1 THEN 'finalizado' ELSE 'programado' END"
                )
        else:
            conn.exec_driver_sql(
                "ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS telegram_chat_id VARCHAR(32)"
            )
            conn.exec_driver_sql(
                "ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS notificar_email BOOLEAN DEFAULT TRUE"
            )
            conn.exec_driver_sql(
                "ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS cuenta_id INTEGER REFERENCES usuarios(id) ON DELETE CASCADE"
            )
            conn.exec_driver_sql("ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS permisos TEXT")
            conn.exec_driver_sql("ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS sesiones_desde TIMESTAMP")
            conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_usuarios_cuenta_id ON usuarios(cuenta_id)")
            conn.exec_driver_sql(
                "ALTER TABLE comprobante_items ADD COLUMN IF NOT EXISTS aplica_igv BOOLEAN DEFAULT TRUE"
            )
            conn.exec_driver_sql(
                "ALTER TABLE movimientos_caja ADD COLUMN IF NOT EXISTS numero_transaccion VARCHAR(80)"
            )
            conn.exec_driver_sql(
                "ALTER TABLE comprobantes ADD COLUMN IF NOT EXISTS zona VARCHAR(120)"
            )
            conn.exec_driver_sql(
                "ALTER TABLE comprobantes ADD COLUMN IF NOT EXISTS motivo VARCHAR(300)"
            )
            conn.exec_driver_sql(
                "ALTER TABLE comprobantes ADD COLUMN IF NOT EXISTS operacion VARCHAR(10) NOT NULL DEFAULT 'venta'"
            )
            conn.exec_driver_sql(
                "ALTER TABLE comprobantes ADD COLUMN IF NOT EXISTS caja_id INTEGER"
            )
            conn.exec_driver_sql(
                "CREATE INDEX IF NOT EXISTS ix_comprobantes_caja_id ON comprobantes(caja_id)"
            )
            for table in ("comprobantes", "movimientos_caja", "movimientos_combustible"):
                conn.exec_driver_sql(
                    f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS adjunto_nombre VARCHAR(255)"
                )
                conn.exec_driver_sql(
                    f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS adjunto_mime VARCHAR(120)"
                )
                conn.exec_driver_sql(
                    f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS adjunto_path VARCHAR(500)"
                )
            conn.exec_driver_sql(
                "ALTER TABLE agendas ADD COLUMN IF NOT EXISTS estado VARCHAR(20) DEFAULT 'programado'"
            )
            conn.exec_driver_sql(
                "ALTER TABLE cajas ADD COLUMN IF NOT EXISTS monto_apertura NUMERIC(12, 2) NOT NULL DEFAULT 0"
            )
            conn.exec_driver_sql(
                "ALTER TABLE cajas ADD COLUMN IF NOT EXISTS fecha_apertura DATE"
            )
            conn.exec_driver_sql(
                "ALTER TABLE cajas ADD COLUMN IF NOT EXISTS es_principal BOOLEAN NOT NULL DEFAULT FALSE"
            )
            conn.exec_driver_sql(
                "ALTER TABLE movimientos_caja ADD COLUMN IF NOT EXISTS metodo_pago VARCHAR(20) NOT NULL DEFAULT 'efectivo'"
            )
            conn.exec_driver_sql(
                "ALTER TABLE movimientos_caja ADD COLUMN IF NOT EXISTS comprobante_id INTEGER"
            )
            conn.exec_driver_sql(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_movimiento_comprobante ON movimientos_caja(comprobante_id)"
            )
            conn.exec_driver_sql(
                "UPDATE agendas SET estado = 'finalizado' "
                "WHERE completado IS TRUE AND (estado IS NULL OR estado = '' OR estado = 'programado')"
            )
