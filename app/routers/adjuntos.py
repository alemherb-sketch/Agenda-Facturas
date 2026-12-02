from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.auth import get_cuenta, get_current_user
from app.database import get_db
from app.models import Adjunto, Usuario
from app.permisos import MODULO_DE_ADJUNTO, exigir_acceso
from app.schemas import AdjuntoOut
from app.services.adjuntos import eliminar_adjunto, file_response, get_owned_adjunto, reemplazar_adjunto

router = APIRouter(prefix="/api/adjuntos", tags=["adjuntos"])


def _adjunto_con_acceso(db: Session, persona: Usuario, cuenta: Usuario, adjunto_id: int) -> Adjunto:
    """El adjunto de la cuenta, si la persona puede usar el menú del registro al que pertenece."""
    row = get_owned_adjunto(db, cuenta, adjunto_id)
    modulo = MODULO_DE_ADJUNTO.get(row.entidad_tipo)
    if modulo is not None:
        exigir_acceso(persona, modulo)
    elif persona.cuenta_id is not None:
        raise HTTPException(status_code=403, detail="Tu usuario no tiene acceso a este archivo.")
    return row


@router.get("/{adjunto_id}")
def ver_adjunto(
    adjunto_id: int,
    persona: Annotated[Usuario, Depends(get_current_user)],
    cuenta: Annotated[Usuario, Depends(get_cuenta)],
    db: Annotated[Session, Depends(get_db)],
):
    row = _adjunto_con_acceso(db, persona, cuenta, adjunto_id)
    return file_response(row.path, row.nombre, row.mime)


@router.post("/{adjunto_id}/reemplazar", response_model=AdjuntoOut)
async def cambiar_adjunto(
    adjunto_id: int,
    persona: Annotated[Usuario, Depends(get_current_user)],
    cuenta: Annotated[Usuario, Depends(get_cuenta)],
    db: Annotated[Session, Depends(get_db)],
    archivo: UploadFile = File(...),
):
    _adjunto_con_acceso(db, persona, cuenta, adjunto_id)
    row = await reemplazar_adjunto(db, cuenta, adjunto_id, archivo)
    return AdjuntoOut.from_row(row)


@router.delete("/{adjunto_id}", response_model=AdjuntoOut)
def borrar_adjunto(
    adjunto_id: int,
    persona: Annotated[Usuario, Depends(get_current_user)],
    cuenta: Annotated[Usuario, Depends(get_cuenta)],
    db: Annotated[Session, Depends(get_db)],
):
    row = _adjunto_con_acceso(db, persona, cuenta, adjunto_id)
    out = AdjuntoOut.from_row(row)
    eliminar_adjunto(db, cuenta, adjunto_id)
    return out
