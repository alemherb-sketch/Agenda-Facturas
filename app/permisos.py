"""Usuarios de una cuenta y los menús que puede usar cada uno.

Quien se registra es el titular de su cuenta: ve todo y es el único que administra usuarios. Desde el menú Usuarios crea
otros (correo y contraseña propios) y marca los menús a los que pueden entrar. Esos usuarios trabajan con los datos del
titular (ver `auth.get_cuenta`), pero cada router de datos exige su menú con `requiere(...)`.

Un menú de la lista no se puede conceder a medias: da acceso a todo lo que hace esa pantalla. Lo único que se comparte
entre menús son las listas que un formulario necesita de otro (los clientes al emitir un comprobante, por ejemplo):
`LECTURAS_CRUZADAS`.
"""
from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from app.auth import get_current_user
from app.models import Usuario

# (clave, nombre en el menú, qué permite). El orden es el del menú lateral.
MODULOS: tuple[tuple[str, str, str], ...] = (
    ("dashboard", "Dashboard", "Resumen de comprobantes y cajas"),
    ("comprobantes", "Comprobantes", "Ver, emitir, editar, enviar y eliminar comprobantes"),
    ("clientes", "Clientes", "Catálogo de clientes"),
    ("contactos", "Agenda tel.", "Teléfonos y contactos"),
    ("productos", "Productos", "Catálogo de productos y servicios"),
    ("cajas", "Cajas", "Cajas, movimientos y sus reportes"),
    ("combustibles", "Combustibles", "Ingresos y salidas de combustible"),
    ("gastos", "Gasto externo", "Peajes, viáticos y otros gastos fuera de caja"),
    ("reportes", "Reportes", "Reportes operativos de los formatos de la empresa"),
    ("mantenimientos", "Reporte mantenimiento", "Mantenimientos preventivos de los equipos"),
    ("plan_trabajo", "Plan trabajo", "Labores de minería convencional y uso de equipos"),
    ("agenda", "Agenda", "Reuniones, citas y notas con recordatorio"),
)
CLAVES: tuple[str, ...] = tuple(clave for clave, _, _ in MODULOS)
ETIQUETAS = {clave: etiqueta for clave, etiqueta, _ in MODULOS}

# Archivos adjuntos: el menú que da acceso al archivo según el registro al que pertenece.
MODULO_DE_ADJUNTO = {
    "comprobante": "comprobantes",
    "caja": "cajas",
    "combustible": "combustibles",
    "gasto_externo": "gastos",
    "agenda": "agenda",
    "cliente": "clientes",
    "producto": "productos",
    "contacto": "contactos",
}

# Listas que una pantalla pide a otro menú para llenar sus formularios: (método, ruta) -> menús que también pueden
# pedirla, además del dueño de la ruta. Todo lo demás de ese router sigue pidiendo su propio menú.
LECTURAS_CRUZADAS: dict[tuple[str, str], tuple[str, ...]] = {
    ("GET", "/api/clientes"): ("comprobantes",),  # autocompletar el cliente al emitir
    ("GET", "/api/productos"): ("comprobantes",),  # autocompletar el producto al emitir
    ("GET", "/api/comprobantes"): ("cajas",),  # vincular un movimiento de caja con su comprobante
    ("GET", "/api/cajas"): ("dashboard",),  # saldos en el Dashboard
    ("GET", "/api/cajas/dashboard"): ("dashboard",),
    ("GET", "/api/mantenimientos/equipos"): ("reportes",),  # códigos de equipo en los reportes
}


def limpiar_permisos(valores: Iterable[str]) -> list[str]:
    """Los menús pedidos sin repetir y en el orden del menú lateral. ValueError si alguno no existe."""
    pedidos = set(valores)
    desconocidos = sorted(pedidos - set(CLAVES))
    if desconocidos:
        raise ValueError("Menú desconocido: " + ", ".join(desconocidos))
    return [clave for clave in CLAVES if clave in pedidos]


def guardar_permisos(valores: Iterable[str]) -> str:
    return json.dumps(limpiar_permisos(valores))


def permisos_de(usuario: Usuario) -> list[str]:
    """Los menús que puede usar: todos si es titular, si no los que se le concedieron."""
    if usuario.cuenta_id is None:
        return list(CLAVES)
    try:
        return limpiar_permisos(json.loads(usuario.permisos or "[]"))
    except (TypeError, ValueError):
        return []  # un valor dañado no concede nada


def tiene_acceso(usuario: Usuario, modulos: Iterable[str]) -> bool:
    permitidos = permisos_de(usuario)
    return any(modulo in permitidos for modulo in modulos)


def exigir_acceso(usuario: Usuario, modulo: str, *tambien: str) -> None:
    """403 si el usuario no tiene ninguno de esos menús (el titular siempre pasa)."""
    if not tiene_acceso(usuario, (modulo, *tambien)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Tu usuario no tiene acceso a «{ETIQUETAS[modulo]}». Pídele al titular de la cuenta que te lo conceda.",
        )


def requiere(modulo: str, *tambien: str):
    """Dependencia para un router entero: solo pasa quien tiene ese menú (el titular siempre).

    `APIRouter(..., dependencies=[Depends(requiere("cajas"))])`. Con varios menús basta tener uno. Un router sin ella
    queda abierto a cualquier usuario de la cuenta: tests/test_usuarios.py comprueba que todas las rutas de /api la
    tengan."""
    for clave in (modulo, *tambien):
        if clave not in CLAVES:
            raise ValueError(f"Menú desconocido: {clave}")

    def comprobar(request: Request, persona: Annotated[Usuario, Depends(get_current_user)]) -> None:
        ruta = getattr(request.scope.get("route"), "path", None)
        otros = LECTURAS_CRUZADAS.get((request.method, ruta), ())
        exigir_acceso(persona, modulo, *tambien, *otros)

    comprobar.modulo = modulo
    return comprobar


def solo_titular(persona: Annotated[Usuario, Depends(get_current_user)]) -> Usuario:
    """Dependencia de las rutas que administran usuarios: solo el titular de la cuenta."""
    if persona.cuenta_id is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Solo el titular de la cuenta puede administrar usuarios."
        )
    return persona
