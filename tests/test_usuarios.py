"""Menú Usuarios: el titular crea credenciales para su equipo y elige los menús de cada uno.

Los usuarios creados trabajan con los datos del titular, solo entran a los menús que se les concedió, y el servidor
lo exige en cada ruta (no solo el menú de la pantalla).
"""
import json
import os
import sys
import tempfile

_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _RAIZ)
_tmp = tempfile.mkdtemp(prefix="agenda-usuarios-")
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp, "test.db").replace("\\", "/")
os.environ["SECRET_KEY"] = "clave-solo-para-tests"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.chdir(_tmp)  # sin el .env de la carpeta del proyecto

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import panel_erpgest  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import PanelEstado, Usuario  # noqa: E402
from app.permisos import CLAVES, LECTURAS_CRUZADAS  # noqa: E402

# Una lista de cada menú: la ruta GET que sirve de prueba para saber si un usuario entra a él
LISTA_DE = {
    "dashboard": "/api/dashboard",
    "comprobantes": "/api/comprobantes",
    "clientes": "/api/clientes",
    "contactos": "/api/contactos",
    "productos": "/api/productos",
    "cajas": "/api/cajas",
    "combustibles": "/api/combustibles",
    "gastos": "/api/gastos-externos",
    "reportes": "/api/reportes",
    "mantenimientos": "/api/mantenimientos",
    "plan_trabajo": "/api/plan-trabajo/catalogo",
    "agenda": "/api/agenda",
}
CLAVE = "clave1234"


@pytest.fixture
def client():
    return TestClient(app)


def _bearer(res):
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _titular(client, email, razon_social="Minera Test SAC"):
    return _bearer(
        client.post(
            "/api/auth/registro",
            json={"nombre": "Ana Titular", "email": email, "password": "secreto8", "razon_social": razon_social},
        )
    )


def _usuario(client, titular, email, permisos, **extra):
    res = client.post(
        "/api/usuarios",
        headers=titular,
        json={"nombre": "Luis Ramos", "email": email, "password": CLAVE, "permisos": permisos, **extra},
    )
    assert res.status_code == 201, res.text
    return res.json()


def _entrar(client, email, password=CLAVE):
    return _bearer(client.post("/api/auth/login", json={"email": email, "password": password}))


def test_el_titular_crea_un_usuario_que_ingresa_con_sus_menus(client):
    titular = _titular(client, "ana1@mina.pe")
    lista = client.get("/api/usuarios", headers=titular).json()
    assert [p["clave"] for p in lista["permisos_disponibles"]] == list(CLAVES)
    assert [(u["email"], u["es_titular"]) for u in lista["usuarios"]] == [("ana1@mina.pe", True)]

    creado = _usuario(client, titular, "Luis1@Mina.pe", ["gastos", "cajas", "cajas"])
    assert creado["email"] == "luis1@mina.pe"
    assert (creado["es_titular"], creado["activo"], creado["ultimo_ingreso"]) == (False, True, None)
    assert creado["permisos"] == ["cajas", "gastos"]  # sin repetir y en el orden del menú

    login = client.post("/api/auth/login", json={"email": "luis1@mina.pe", "password": CLAVE})
    assert login.status_code == 200
    yo = login.json()["usuario"]
    assert (yo["es_titular"], yo["permisos"], yo["nombre"]) == (False, ["cajas", "gastos"], "Luis Ramos")
    assert yo["razon_social"] == "Minera Test SAC"  # la empresa es la del titular
    luis = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=luis).json() == yo

    mio = client.get("/api/auth/me", headers=titular).json()
    assert mio["es_titular"] is True and mio["permisos"] == list(CLAVES)
    despues = client.get("/api/usuarios", headers=titular).json()["usuarios"]
    assert [u["email"] for u in despues] == ["ana1@mina.pe", "luis1@mina.pe"]  # el titular primero
    assert despues[1]["ultimo_ingreso"] is not None  # el ingreso que acaba de hacer


def test_los_usuarios_trabajan_con_los_datos_del_titular(client):
    titular = _titular(client, "ana2@mina.pe")
    _usuario(client, titular, "luis2@mina.pe", ["cajas", "comprobantes"])
    luis = _entrar(client, "luis2@mina.pe")
    caja = {"nombre": "Caja chica", "monto_apertura": 50, "fecha_apertura": "2026-11-01"}

    creada = client.post("/api/cajas", headers=titular, json=caja)
    assert creada.status_code == 201, creada.text
    assert [c["nombre"] for c in client.get("/api/cajas", headers=luis).json()] == ["Caja chica"]

    doc = {
        "tipo": "nota_venta", "serie": "NV01", "numero": "7", "fecha_emision": "2026-11-02",
        "cliente_nombre": "Cliente Sur", "items": [{"descripcion": "Flete", "cantidad": 1, "precio_unitario": 80,
                                                     "aplica_igv": False}],
    }
    assert client.post("/api/comprobantes", headers=luis, json=doc).status_code == 201
    visto = client.get("/api/comprobantes", headers=titular).json()
    assert [d["numero"] for d in visto] == ["7"]  # lo que emitió Luis es del titular

    # El PDF sale con la empresa del titular, no con los datos de quien lo pide
    pdf = client.get(f"/api/comprobantes/{visto[0]['id']}/pdf", headers=luis)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")

    otro = _titular(client, "otra2@mina.pe")
    assert client.get("/api/cajas", headers=otro).json() == []  # nada se mezcla con otras cuentas


def test_cada_menu_exige_su_permiso_en_el_servidor(client):
    assert set(LISTA_DE) == set(CLAVES)  # un menú nuevo obliga a sumarlo aquí
    titular = _titular(client, "ana3@mina.pe")
    for i, (menu, _) in enumerate(LISTA_DE.items()):
        _usuario(client, titular, f"solo{i}@mina.pe", [menu])
    for i, (menu, _) in enumerate(LISTA_DE.items()):
        h = _entrar(client, f"solo{i}@mina.pe")
        for otro, ruta in LISTA_DE.items():
            esperado = 200 if otro == menu or menu in LECTURAS_CRUZADAS.get(("GET", ruta), ()) else 403
            res = client.get(ruta, headers=h)
            assert res.status_code == esperado, f"con solo «{menu}», GET {ruta}: {res.status_code} {res.text[:120]}"
    # El titular entra a todo
    for ruta in LISTA_DE.values():
        assert client.get(ruta, headers=titular).status_code == 200, ruta


def test_solo_se_comparten_las_listas_que_otro_menu_necesita(client):
    titular = _titular(client, "ana4@mina.pe")
    _usuario(client, titular, "emisor4@mina.pe", ["comprobantes"])
    h = _entrar(client, "emisor4@mina.pe")
    # Emitir un comprobante necesita las listas de clientes y productos, pero no administrarlos
    assert client.get("/api/clientes", headers=h).status_code == 200
    assert client.get("/api/productos", headers=h).status_code == 200
    assert client.post("/api/clientes", headers=h, json={"nombre": "X"}).status_code == 403
    assert client.post("/api/productos", headers=h, json={"nombre": "X"}).status_code == 403

    _usuario(client, titular, "ver4@mina.pe", ["reportes"])
    r = _entrar(client, "ver4@mina.pe")
    assert client.get("/api/mantenimientos/equipos", headers=r).status_code == 200  # códigos de equipo
    assert client.get("/api/mantenimientos", headers=r).status_code == 403  # pero no los mantenimientos

    _usuario(client, titular, "cajero4@mina.pe", ["cajas"])
    c = _entrar(client, "cajero4@mina.pe")
    assert client.get("/api/comprobantes", headers=c).status_code == 200  # vincular un comprobante a un movimiento
    assert client.get("/api/comprobantes/resumen", headers=c).status_code == 403
    assert client.post("/api/comprobantes", headers=c, json={}).status_code == 403


def test_ninguna_ruta_de_datos_queda_abierta_a_un_usuario_sin_menus(client):
    titular = _titular(client, "ana5@mina.pe")
    _usuario(client, titular, "nada5@mina.pe", [])
    h = _entrar(client, "nada5@mina.pe")
    # Estas no piden menú a propósito: sesión y avisos de cada persona, cron con su clave y los archivos, que
    # miran el menú del registro al que pertenecen (probado aparte)
    libres = ("/api/auth/", "/api/notificaciones", "/api/cron/", "/api/meta", "/api/adjuntos/")
    revisadas = 0
    for ruta, metodos in app.openapi()["paths"].items():
        if not ruta.startswith("/api/") or ruta.startswith(libres):
            continue
        for metodo in metodos:
            if metodo not in ("get", "post", "put", "patch", "delete"):
                continue
            url = ruta.replace("{", "").replace("}", "")
            for parte in {p for p in ruta.split("/") if p.startswith("{")}:
                url = url.replace(parte.strip("{}"), "1")
            res = client.request(metodo.upper(), url, headers=h, json={} if metodo != "get" else None)
            assert res.status_code == 403, f"{metodo.upper()} {ruta} deja pasar a un usuario sin menús: {res.status_code}"
            revisadas += 1
    assert revisadas > 60


def test_solo_el_titular_administra_usuarios_y_solo_los_de_su_cuenta(client):
    ana = _titular(client, "ana6@mina.pe")
    beto = _titular(client, "beto6@mina.pe")
    de_ana = _usuario(client, ana, "luis6@mina.pe", ["cajas"])
    luis = _entrar(client, "luis6@mina.pe")

    assert client.get("/api/usuarios", headers=luis).status_code == 403
    assert client.post("/api/usuarios", headers=luis, json={
        "nombre": "Yo mismo", "email": "yo6@mina.pe", "password": CLAVE, "permisos": ["cajas"]}).status_code == 403
    assert client.put(f"/api/usuarios/{de_ana['id']}", headers=luis, json={"permisos": list(CLAVES)}).status_code == 403
    assert client.get("/api/auth/me", headers=luis).json()["permisos"] == ["cajas"]  # no pudo darse más menús

    # Otro titular no ve ni toca a los usuarios de Ana
    assert [u["email"] for u in client.get("/api/usuarios", headers=beto).json()["usuarios"]] == ["beto6@mina.pe"]
    assert client.put(f"/api/usuarios/{de_ana['id']}", headers=beto, json={"activo": False}).status_code == 404
    assert client.delete(f"/api/usuarios/{de_ana['id']}", headers=beto).status_code == 404
    assert client.get("/api/cajas", headers=luis).status_code == 200  # sigue entrando
    # y el titular mismo no se edita desde esta lista
    yo = client.get("/api/usuarios", headers=ana).json()["usuarios"][0]["id"]
    assert client.put(f"/api/usuarios/{yo}", headers=ana, json={"activo": False}).status_code == 404
    assert client.delete(f"/api/usuarios/{yo}", headers=ana).status_code == 404


def test_cambiar_menus_surte_efecto_de_inmediato(client):
    titular = _titular(client, "ana7@mina.pe")
    u = _usuario(client, titular, "luis7@mina.pe", ["cajas"])
    luis = _entrar(client, "luis7@mina.pe")
    assert client.get("/api/gastos-externos", headers=luis).status_code == 403
    res = client.put(f"/api/usuarios/{u['id']}", headers=titular, json={"permisos": ["gastos"], "nombre": " Luis R. "})
    assert res.status_code == 200 and (res.json()["permisos"], res.json()["nombre"]) == (["gastos"], "Luis R.")
    assert client.get("/api/gastos-externos", headers=luis).status_code == 200  # con el mismo token
    assert client.get("/api/cajas", headers=luis).status_code == 403
    assert client.put(f"/api/usuarios/{u['id']}", headers=titular, json={"permisos": ["inventado"]}).status_code == 400


def test_desactivar_y_eliminar_cortan_el_acceso(client):
    titular = _titular(client, "ana8@mina.pe")
    u = _usuario(client, titular, "luis8@mina.pe", ["cajas"])
    luis = _entrar(client, "luis8@mina.pe")
    assert client.put(f"/api/usuarios/{u['id']}", headers=titular, json={"activo": False}).json()["activo"] is False
    assert client.get("/api/cajas", headers=luis).status_code == 401
    rechazado = client.post("/api/auth/login", json={"email": "luis8@mina.pe", "password": CLAVE})
    assert (rechazado.status_code, rechazado.json()["detail"]) == (401, "Usuario desactivado")
    assert client.post("/api/auth/login", json={"email": "luis8@mina.pe", "password": "otra-clave"}).json()[
        "detail"] == "Credenciales incorrectas"  # sin la contraseña no se sabe ni que existe

    client.put(f"/api/usuarios/{u['id']}", headers=titular, json={"activo": True})
    luis = _entrar(client, "luis8@mina.pe")
    assert client.get("/api/cajas", headers=luis).status_code == 200

    assert client.delete(f"/api/usuarios/{u['id']}", headers=titular).json() == {"ok": True}
    assert client.get("/api/cajas", headers=luis).status_code == 401
    assert client.post("/api/auth/login", json={"email": "luis8@mina.pe", "password": CLAVE}).status_code == 401
    assert [x["email"] for x in client.get("/api/usuarios", headers=titular).json()["usuarios"]] == ["ana8@mina.pe"]


def test_cambiar_la_contrasena_o_el_correo_cierra_sus_sesiones(client):
    titular = _titular(client, "ana9@mina.pe")
    u = _usuario(client, titular, "luis9@mina.pe", ["cajas"])
    vieja = _entrar(client, "luis9@mina.pe")
    assert client.get("/api/cajas", headers=vieja).status_code == 200

    res = client.put(f"/api/usuarios/{u['id']}", headers=titular, json={"password": "nueva-clave-9"})
    assert res.status_code == 200
    assert client.get("/api/cajas", headers=vieja).status_code == 401  # la sesión abierta ya no vale
    assert client.post("/api/auth/login", json={"email": "luis9@mina.pe", "password": CLAVE}).status_code == 401
    nueva = _entrar(client, "luis9@mina.pe", "nueva-clave-9")
    assert client.get("/api/cajas", headers=nueva).status_code == 200

    # Sin contraseña en el pedido se conserva, y cambiar solo el nombre no cierra sesiones
    client.put(f"/api/usuarios/{u['id']}", headers=titular, json={"nombre": "Luis R."})
    assert client.get("/api/cajas", headers=nueva).status_code == 200
    client.put(f"/api/usuarios/{u['id']}", headers=titular, json={"email": "luis9b@mina.pe"})
    assert client.get("/api/cajas", headers=nueva).status_code == 401  # la sesión iba por el correo anterior
    assert _entrar(client, "luis9b@mina.pe", "nueva-clave-9")


def test_si_el_titular_se_desactiva_su_equipo_tampoco_entra(client):
    titular = _titular(client, "ana10@mina.pe")
    _usuario(client, titular, "luis10@mina.pe", ["cajas"])
    luis = _entrar(client, "luis10@mina.pe")
    with SessionLocal() as db:
        db.query(Usuario).filter(Usuario.email == "ana10@mina.pe").one().activo = False
        db.commit()
    assert client.get("/api/cajas", headers=luis).status_code == 401
    assert client.post("/api/auth/login", json={"email": "luis10@mina.pe", "password": CLAVE}).status_code == 401
    with SessionLocal() as db:
        db.query(Usuario).filter(Usuario.email == "ana10@mina.pe").one().activo = True
        db.commit()
    assert client.get("/api/cajas", headers=luis).status_code == 200


def test_correos_y_contrasenas_validos(client):
    titular = _titular(client, "ana11@mina.pe")
    _titular(client, "beto11@mina.pe")
    _usuario(client, titular, "luis11@mina.pe", [])

    def crear(**cambios):
        datos = {"nombre": "Pedro", "email": "pedro11@mina.pe", "password": CLAVE, "permisos": []}
        return client.post("/api/usuarios", headers=titular, json={**datos, **cambios})

    assert crear(email="LUIS11@mina.pe").status_code == 400  # ya existe, aunque cambien las mayúsculas
    assert crear(email="beto11@mina.pe").status_code == 400  # es de otra cuenta
    assert crear(email="ana11@mina.pe").status_code == 400  # es el mismo titular
    assert crear(permisos=["cajas", "inventado"]).status_code == 400
    assert crear(password="corta").status_code == 422
    assert crear(email="no-es-correo").status_code == 422
    largo = crear(password="ñ" * 40)  # 80 bytes: bcrypt no admite más de 72
    assert largo.status_code == 400 and "demasiado larga" in largo.json()["detail"]
    assert crear().status_code == 201
    # al editar tampoco se puede tomar el correo de otro
    otro = client.get("/api/usuarios", headers=titular).json()["usuarios"][1]["id"]
    assert client.put(f"/api/usuarios/{otro}", headers=titular, json={"email": "beto11@mina.pe"}).status_code == 400
    assert client.put(f"/api/usuarios/{otro}", headers=titular, json={"password": "corta"}).status_code == 422


def test_el_limite_de_cuentas_del_proveedor_cuenta_tambien_al_equipo(client):
    titular = _titular(client, "ana12@mina.pe")
    with SessionLocal() as db:
        activas = db.query(Usuario).filter(Usuario.activo.is_(True)).count()
        db.add(PanelEstado(id=1, suspendido=False, mensaje="", limite_usuarios=activas + 1))
        db.commit()
    try:
        _usuario(client, titular, "luis12@mina.pe", [])  # entra justo en el límite
        lleno = client.post("/api/usuarios", headers=titular, json={
            "nombre": "Pedro", "email": "pedro12@mina.pe", "password": CLAVE, "permisos": []})
        assert lleno.status_code == 409 and "cuentas activas" in lleno.json()["detail"]
        inactivo = _usuario(client, titular, "pedro12@mina.pe", [], activo=False)  # uno inactivo no cuenta
        assert client.put(f"/api/usuarios/{inactivo['id']}", headers=titular, json={"activo": True}).status_code == 409
        with SessionLocal() as db:
            db.query(PanelEstado).one().limite_usuarios = 0  # sin límite
            db.commit()
        assert client.put(f"/api/usuarios/{inactivo['id']}", headers=titular, json={"activo": True}).status_code == 200
    finally:
        with SessionLocal() as db:
            db.query(PanelEstado).delete()
            db.commit()


def test_los_archivos_se_abren_segun_el_menu_del_registro(client):
    titular = _titular(client, "ana13@mina.pe")
    doc = client.post("/api/comprobantes", headers=titular, json={
        "tipo": "ticket", "serie": "T001", "numero": "13", "fecha_emision": "2026-11-24", "cliente_nombre": "Cliente",
        "items": [{"descripcion": "Servicio", "cantidad": 1, "precio_unitario": 10, "aplica_igv": False}]}).json()
    subido = client.post(f"/api/comprobantes/{doc['id']}/adjuntos", headers=titular,
                         files=[("archivos", ("voucher.pdf", b"%PDF-1.4 voucher", "application/pdf"))])
    assert subido.status_code == 200, subido.text
    adjunto = subido.json()["adjuntos"][0]["id"]

    _usuario(client, titular, "caja13@mina.pe", ["cajas"])
    _usuario(client, titular, "conta13@mina.pe", ["comprobantes"])
    sin = _entrar(client, "caja13@mina.pe")
    con = _entrar(client, "conta13@mina.pe")
    assert client.get(f"/api/adjuntos/{adjunto}", headers=sin).status_code == 403
    assert client.delete(f"/api/adjuntos/{adjunto}", headers=sin).status_code == 403
    assert client.get(f"/api/adjuntos/{adjunto}", headers=con).content == b"%PDF-1.4 voucher"
    # y un usuario de otra cuenta, con todos los menús, ni siquiera lo encuentra
    ajeno = _titular(client, "otra13@mina.pe")
    assert client.get(f"/api/adjuntos/{adjunto}", headers=ajeno).status_code == 404


def test_los_avisos_son_de_cada_persona(client):
    titular = _titular(client, "ana14@mina.pe")
    _usuario(client, titular, "luis14@mina.pe", [])
    luis = _entrar(client, "luis14@mina.pe")
    assert client.get("/api/notificaciones", headers=luis).status_code == 200  # Avisos lo usan todos
    guardado = client.post("/api/notificaciones/preferencias", headers=luis,
                           json={"telegram_chat_id": "777", "notificar_email": False})
    assert guardado.status_code == 200
    assert client.get("/api/notificaciones/preferencias", headers=titular).json()["telegram_chat_id"] in (None, "")
    assert client.get("/api/notificaciones/preferencias", headers=luis).json()["telegram_chat_id"] == "777"


def test_el_panel_del_proveedor_ve_a_los_usuarios_de_cada_cuenta(client):
    titular = _titular(client, "ana15@mina.pe", razon_social="Minera Quince SAC")
    _usuario(client, titular, "luis15@mina.pe", ["cajas"])
    with SessionLocal() as db:
        cuentas = json.loads(panel_erpgest._usuarios(db, {}, "agenda").body)["usuarios"]
    roles = {c["usuario"]: c["rol"] for c in cuentas}
    assert roles["ana15@mina.pe"] == "Minera Quince SAC"
    assert roles["luis15@mina.pe"] == "Usuario de Minera Quince SAC"
