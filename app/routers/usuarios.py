"""Menú Usuarios: el titular de la cuenta crea las credenciales de su equipo y elige a qué menús entra cada uno.

Los usuarios que se crean aquí no tienen datos propios: trabajan con los del titular (auth.get_cuenta) y solo pueden
usar los menús que se les concedió (permisos.requiere). Solo el titular administra usuarios; ellos no pueden.
"""
from datetime import timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import panel_erpgest
from app.auth import hash_password
from app.database import get_db
from app.models import Notificacion, PanelIngreso, Usuario
from app.permisos import MODULOS, guardar_permisos, limpiar_permisos, permisos_de, solo_titular
from app.schemas import (
    PermisoOut,
    UsuarioCuentaCreate,
    UsuarioCuentaOut,
    UsuarioCuentaUpdate,
    UsuariosCuentaOut,
)

router = APIRouter(prefix="/api/usuarios", tags=["usuarios"], dependencies=[Depends(solo_titular)])

MAX_BYTES_CLAVE = 72  # bcrypt no admite más


def _utc(valor):
    return valor.replace(tzinfo=timezone.utc) if valor else None


def _out(user: Usuario, ingresos: dict) -> UsuarioCuentaOut:
    return UsuarioCuentaOut(
        id=user.id,
        nombre=user.nombre,
        email=user.email,
        activo=bool(user.activo),
        es_titular=user.cuenta_id is None,
        permisos=permisos_de(user),
        creado_en=_utc(user.creado_en),
        ultimo_ingreso=_utc(ingresos.get(user.id)),
    )


def _de_la_cuenta(db: Session, titular: Usuario, usuario_id: int) -> Usuario:
    """Un usuario creado por este titular; los de otras cuentas (y el titular mismo) no existen para él."""
    user = db.query(Usuario).filter(Usuario.id == usuario_id, Usuario.cuenta_id == titular.id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return user


def _correo_libre(db: Session, email: str, excepto: int | None = None) -> None:
    q = db.query(Usuario).filter(func.lower(Usuario.email) == email)
    if excepto is not None:
        q = q.filter(Usuario.id != excepto)
    if q.first() is not None:
        raise HTTPException(status_code=400, detail="El correo ya está registrado")


def _permisos(valores: list[str]) -> list[str]:
    try:
        return limpiar_permisos(valores)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _clave(valor: str) -> str:
    if len(valor.encode("utf-8")) > MAX_BYTES_CLAVE:
        raise HTTPException(status_code=400, detail="La contraseña es demasiado larga (máximo 72 caracteres).")
    return hash_password(valor)


@router.get("", response_model=UsuariosCuentaOut)
def listar(titular: Annotated[Usuario, Depends(solo_titular)], db: Annotated[Session, Depends(get_db)]):
    equipo = (
        db.query(Usuario).filter(Usuario.cuenta_id == titular.id).order_by(func.lower(Usuario.nombre), Usuario.id).all()
    )
    ids = [titular.id, *(u.id for u in equipo)]
    ingresos = dict(
        db.query(PanelIngreso.usuario_id, PanelIngreso.ultimo).filter(PanelIngreso.usuario_id.in_(ids)).all()
    )
    return UsuariosCuentaOut(
        permisos_disponibles=[PermisoOut(clave=c, nombre=n, descripcion=d) for c, n, d in MODULOS],
        usuarios=[_out(u, ingresos) for u in (titular, *equipo)],
    )


@router.post("", response_model=UsuarioCuentaOut, status_code=201)
def crear(
    payload: UsuarioCuentaCreate,
    titular: Annotated[Usuario, Depends(solo_titular)],
    db: Annotated[Session, Depends(get_db)],
):
    email = payload.email.lower()
    _correo_libre(db, email)
    permisos = _permisos(payload.permisos)
    clave = _clave(payload.password)
    if payload.activo:
        # Cuentas activas contratadas con el proveedor (lo fija el panel de ERPGEST): cuenta también a este equipo
        limite = panel_erpgest.error_de_limite(db, None, True)
        if limite:
            raise HTTPException(status_code=409, detail=limite)
    user = Usuario(
        nombre=payload.nombre.strip(),
        email=email,
        hashed_password=clave,
        activo=payload.activo,
        cuenta_id=titular.id,
        permisos=guardar_permisos(permisos),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _out(user, {})


@router.put("/{usuario_id}", response_model=UsuarioCuentaOut)
def actualizar(
    usuario_id: int,
    payload: UsuarioCuentaUpdate,
    titular: Annotated[Usuario, Depends(solo_titular)],
    db: Annotated[Session, Depends(get_db)],
):
    user = _de_la_cuenta(db, titular, usuario_id)
    datos = payload.model_dump(exclude_unset=True)

    if datos.get("email") is not None:
        email = datos["email"].lower()
        if email != user.email.lower():
            _correo_libre(db, email, excepto=user.id)
            user.email = email  # la sesión abierta, que va por el correo, deja de valer
    if datos.get("nombre") is not None:
        user.nombre = datos["nombre"].strip()
    if datos.get("permisos") is not None:
        user.permisos = guardar_permisos(_permisos(datos["permisos"]))
    if datos.get("activo") is not None:
        if datos["activo"] and not user.activo:
            limite = panel_erpgest.error_de_limite(db, user.id, True)
            if limite:
                raise HTTPException(status_code=409, detail=limite)
        user.activo = datos["activo"]
    if datos.get("password") is not None:
        user.hashed_password = _clave(datos["password"])
        user.sesiones_desde = panel_erpgest.ahora_utc()  # con la contraseña nueva se cierran sus sesiones abiertas

    db.commit()
    db.refresh(user)
    ingreso = db.query(PanelIngreso).filter(PanelIngreso.usuario_id == user.id).first()
    return _out(user, {user.id: ingreso.ultimo} if ingreso else {})


@router.delete("/{usuario_id}")
def eliminar(
    usuario_id: int,
    titular: Annotated[Usuario, Depends(solo_titular)],
    db: Annotated[Session, Depends(get_db)],
):
    user = _de_la_cuenta(db, titular, usuario_id)
    # Lo único que un usuario de la cuenta guarda a su nombre: sus avisos y su último ingreso. Los datos son del titular.
    db.query(Notificacion).filter(Notificacion.usuario_id == user.id).delete(synchronize_session=False)
    db.query(PanelIngreso).filter(PanelIngreso.usuario_id == user.id).delete(synchronize_session=False)
    db.delete(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="No se pudo eliminar a este usuario. Desactívalo para quitarle el acceso."
        ) from None
    return {"ok": True}
