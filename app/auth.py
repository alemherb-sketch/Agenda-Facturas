import time
from datetime import datetime, timedelta, timezone
from typing import Annotated

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import PanelEstado, Usuario

security = HTTPBearer(auto_error=False)
settings = get_settings()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(subject: str) -> str:
    expire = datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
    # Cuando se emitio (en milisegundos) permite cerrar de una vez todas las sesiones: ver _sesion_vigente
    return jwt.encode(
        {"sub": subject, "exp": expire, "emitido_ms": int(time.time() * 1000)},
        settings.secret_key,
        algorithm=settings.algorithm,
    )


def _sesion_vigente(db: Session, payload, usuario: Usuario | None = None) -> bool:
    """False si el token se emitio antes de que se cerraran las sesiones.

    Las cierra el panel de ERPGEST para todas las cuentas (restablecer el acceso) o el titular para un usuario suyo
    (le cambia la contraseña): `sesiones_desde`. Sin esa marca no cambia nada; con ella, un token sin fecha de emision
    (de antes de esta version) ya no vale."""
    estado = db.query(PanelEstado).filter(PanelEstado.id == 1).first()
    cortes = [c for c in (estado.sesiones_desde if estado else None, usuario.sesiones_desde if usuario else None) if c]
    if not cortes:
        return True
    emitido = payload.get("emitido_ms")
    if not isinstance(emitido, int) or isinstance(emitido, bool):
        return False
    return datetime.fromtimestamp(emitido / 1000, timezone.utc).replace(tzinfo=None) >= max(cortes)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    db: Annotated[Session, Depends(get_db)],
) -> Usuario:
    """La persona que inicio sesion. Para los datos del negocio (comprobantes, cajas...) usar `get_cuenta`."""
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No autenticado")
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.secret_key,
            algorithms=[settings.algorithm],
        )
        email = payload.get("sub")
        if not email:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido")
    except JWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido") from exc

    user = db.query(Usuario).filter(Usuario.email == email, Usuario.activo.is_(True)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario no encontrado")
    if user.cuenta_id is not None:
        # Un usuario de la cuenta deja de entrar si el titular se desactiva (lo hace el panel de ERPGEST)
        titular = db.get(Usuario, user.cuenta_id)
        if titular is None or not titular.activo:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Cuenta desactivada")
    if not _sesion_vigente(db, payload, user):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sesión cerrada")
    return user


def get_cuenta(
    persona: Annotated[Usuario, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Usuario:
    """El titular de la cuenta con la que se trabaja: dueño de los datos del negocio.

    Es la misma persona si ella es la titular; si es un usuario creado desde el menú Usuarios, es su titular, y asi
    ve y guarda en los mismos comprobantes, cajas, clientes... Los routers de datos filtran por `user.id` de esta."""
    if persona.cuenta_id is None:
        return persona
    return db.get(Usuario, persona.cuenta_id)
