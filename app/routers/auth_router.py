from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import panel_erpgest
from app.auth import create_access_token, get_cuenta, get_current_user, hash_password, verify_password
from app.database import get_db
from app.models import Usuario
from app.permisos import permisos_de
from app.schemas import TokenOut, UsuarioCreate, UsuarioLogin, UsuarioOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


def usuario_out(persona: Usuario, cuenta: Usuario) -> UsuarioOut:
    """La persona que inicio sesion con los datos de empresa de su cuenta (la del titular) y los menús que puede usar."""
    return UsuarioOut(
        id=persona.id,
        nombre=persona.nombre,
        email=persona.email,
        telefono=persona.telefono,
        ruc_empresa=cuenta.ruc_empresa,
        razon_social=cuenta.razon_social,
        direccion=cuenta.direccion,
        es_titular=persona.cuenta_id is None,
        permisos=permisos_de(persona),
    )


@router.post("/registro", response_model=TokenOut)
def registro(payload: UsuarioCreate, db: Annotated[Session, Depends(get_db)]):
    if db.query(Usuario).filter(Usuario.email == payload.email).first():
        raise HTTPException(status_code=400, detail="El correo ya está registrado")
    # Cuentas activas contratadas con el proveedor (lo fija el panel de ERPGEST)
    limite = panel_erpgest.error_de_limite(db, None, True)
    if limite:
        raise HTTPException(status_code=409, detail=limite)

    user = Usuario(
        nombre=payload.nombre,
        email=payload.email.lower(),
        telefono=payload.telefono,
        ruc_empresa=payload.ruc_empresa,
        razon_social=payload.razon_social,
        direccion=payload.direccion,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    panel_erpgest.registrar_ingreso(db, user)  # la actividad que ve el proveedor en su panel
    token = create_access_token(user.email)
    return TokenOut(access_token=token, usuario=usuario_out(user, user))


@router.post("/login", response_model=TokenOut)
def login(payload: UsuarioLogin, db: Annotated[Session, Depends(get_db)]):
    user = db.query(Usuario).filter(Usuario.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciales incorrectas")
    # Quien el titular desactivó, o cuyo titular fue desactivado, no entra aunque la contraseña sea correcta
    cuenta = db.get(Usuario, user.cuenta_id) if user.cuenta_id is not None else user
    if cuenta is None or not (user.activo and cuenta.activo):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario desactivado")
    panel_erpgest.registrar_ingreso(db, user)
    token = create_access_token(user.email)
    return TokenOut(access_token=token, usuario=usuario_out(user, cuenta))


@router.get("/me", response_model=UsuarioOut)
def me(
    persona: Annotated[Usuario, Depends(get_current_user)],
    cuenta: Annotated[Usuario, Depends(get_cuenta)],
):
    return usuario_out(persona, cuenta)
