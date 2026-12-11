"""Cobertura de los endpoints de FACTURAS de app/main.py.

Cubre: generar_numero_factura, POST/GET /api/facturas, GET /api/facturas/{id},
GET /api/facturas/{id}/pdf, DELETE /api/facturas/{id},
PUT /api/facturas/{id}/pagar y POST /api/facturas/{id}/enviar.

Los fixtures `api` y `bd` vienen de conftest.py: el rol del usuario sale de
`bd.usuario` (cambiado ANTES de la petición) y todas las respuestas SQL salen
de `bd.responder(patron, valor)` con patrones disjuntos del SQL de auth.
"""
import pytest

import app.main as main_module


# ----------------------------------------------------------------- utilidades
def _envio_falso(monkeypatch, acepta=True):
    """Sustituye send_invoice_email (sin SMTP real) y registra las llamadas."""
    llamadas = []

    def _falso(*args, **kwargs):
        llamadas.append(args)
        return acepta

    monkeypatch.setattr(main_module, "send_invoice_email", _falso)
    return llamadas


def _endpoint_sin_bd(monkeypatch):
    """La autenticación sigue con BD pero el endpoint no consigue conexión."""
    monkeypatch.setattr(main_module, "get_db_connection", lambda *a, **k: None)


def _explota(sql, params):
    raise RuntimeError("fallo simulado en la BD")


def _cliente(bd, **extra):
    """Regla para SELECT id_cliente, nombre, apellido FROM clientes."""
    fila = {"id_cliente": 9, "nombre": "Ana", "apellido": "Perez"}
    fila.update(extra)
    bd.responder("id_cliente, nombre, apellido FROM clientes", fila)
    return fila


def _body(**kwargs):
    cuerpo = {
        "id_cliente": 9,
        "id_cita": None,
        "fecha_emision": None,
        "fecha_vencimiento": "2026-12-31",
        "correo_notificacion": None,
        "detalles": [
            {"descripcion": "  Consulta general  ", "cantidad": 2, "precio_unitario": 50000}
        ],
    }
    cuerpo.update(kwargs)
    return cuerpo


def _factura(**extra):
    """Fila de factura con todas las columnas que leen GET {id} y el PDF."""
    fila = {
        "id_factura": 1,
        "numero": "FAC-0001",
        "fecha": "2026-12-01 10:30",
        "subtotal": "1000.00",
        "iva": "190.00",
        "total": "1190.00",
        "estado": "emitida",
        "id_cita": None,
        "fecha_vencimiento": "2026-12-31 00:00:00",
        "enviado": 0,
        "fecha_venc_fmt": "2026-12-31 00:00",
        "cliente_nombre": "Ana",
        "cliente_apellido": "Perez",
        "cliente_telefono": "3001112233",
        "cliente_email": "ana@example.com",
        "cliente_tipo_doc": "CC",
        "cliente_num_doc": "1012345678",
        "cliente_direccion": "Calle 1 #2-3",
        "usuario_nombre": "UAT",
        "usuario_apellido": "Tester",
        "mascota_nombre": "Firulais",
        "vet_nombre": "Dra",
        "vet_apellido": "Vet",
        "vet_telefono": "3009998877",
        "motivo_cita": "Control anual",
    }
    fila.update(extra)
    return fila


def _filas_detalle():
    return [
        {"id_detalle": 1, "id_factura": 1, "descripcion": "Consulta general",
         "cantidad": 1, "precio_unitario": "50000.00", "subtotal": "50000.00"},
        {"id_detalle": 2, "id_factura": 1, "descripcion": "Vacuna antirrabica",
         "cantidad": 2, "precio_unitario": "30000.50", "subtotal": "60001.00"},
    ]


class _CursorFake:
    """Cursor mínimo para probar generar_numero_factura sin petición HTTP."""

    def __init__(self, fila):
        self._fila = fila
        self.sql = None

    def execute(self, sql, params=None):
        self.sql = sql

    def fetchone(self):
        return self._fila


# ------------------------------------------------- generar_numero_factura
def test_generar_numero_factura_formatea_cuatro_digitos():
    cursor = _CursorFake({"siguiente": 7})

    assert main_module.generar_numero_factura(cursor) == "FAC-0007"
    assert "MAX(id_factura)" in cursor.sql


# ------------------------------------------------------------- POST /facturas
def test_create_admin_genera_factura_y_envia_correo(api, bd, monkeypatch):
    _cliente(bd)
    bd.responder("IFNULL(MAX(id_factura)", {"siguiente": 1})
    bd.responder("WHERE numero = %s", None)
    bd.responder("SELECT email, nombre, apellido FROM clientes",
                 {"email": "ana@example.com", "nombre": "Ana", "apellido": "Perez"})
    bd.responder("SELECT id_usuario FROM clientes", {"id_usuario": 4})
    envios = _envio_falso(monkeypatch, acepta=True)

    r = api.post("/api/facturas", json=_body())

    assert r.status_code == 201
    cuerpo = r.json()
    assert cuerpo["message"] == "Factura generada exitosamente"
    assert cuerpo["numero"] == "FAC-0001"
    assert cuerpo["id_factura"] == 1
    assert cuerpo["correo_enviado"] is True

    ins = bd.queries("INSERT INTO facturas")[0][1]
    assert ins[0] == "FAC-0001"
    assert ins[1] == 9 and ins[2] == 1
    assert ins[5] == 100000.0 and ins[6] == 19000.0 and ins[7] == 119000.0

    det = bd.queries("INSERT INTO factura_detalle")[0][1]
    assert det[1] == "Consulta general"  # descripción limpia de espacios
    assert det[3] == 50000.0 and det[4] == 100000.0

    assert bd.queries("INSERT INTO notificaciones")
    assert bd.queries("UPDATE facturas SET enviado")

    assert envios and envios[0][0] == "ana@example.com"
    assert envios[0][3]["numero"] == "FAC-0001"


def test_create_con_cita_notifica_al_veterinario(api, bd, monkeypatch):
    _cliente(bd)
    bd.responder("FROM citas WHERE id_cita", {"id_cita": 3})
    bd.responder("IFNULL(MAX(id_factura)", {"siguiente": 1})
    bd.responder("WHERE numero = %s", None)
    bd.responder("SELECT nombre, apellido FROM clientes",
                 {"nombre": "Ana", "apellido": "Perez"})
    bd.responder("SELECT id_usuario FROM clientes", {"id_usuario": 4})
    bd.responder("INNER JOIN usuarios u ON c.id_usuario_vet",
                 {"id_usuario_vet": 7, "email": "vet@clinic.com",
                  "nombre": "Dra", "apellido": "Vet"})
    # Fuerza la rama del hilo de correo al veterinario (línea if EMAIL_CONFIG).
    monkeypatch.setitem(main_module.EMAIL_CONFIG, "user", "smtp@test")
    envios = _envio_falso(monkeypatch, acepta=True)

    r = api.post("/api/facturas", json=_body(
        id_cita=3,
        fecha_emision="2026-12-01",
        correo_notificacion="gerente@lab.com",
    ))

    assert r.status_code == 201
    assert r.json()["numero"] == "FAC-0001"
    # correo manual: no se consulta el email del cliente para el remitente
    assert not bd.queries("SELECT email, nombre, apellido FROM clientes")
    notifs = bd.queries("INSERT INTO notificaciones")
    assert len(notifs) == 2
    assert any("/veterinario/mis-citas" in sql for sql, _ in notifs)
    assert envios and envios[0][0] == "gerente@lab.com"


def test_create_cliente_sin_correo_no_envia(api, bd, monkeypatch):
    _cliente(bd)
    bd.responder("IFNULL(MAX(id_factura)", {"siguiente": 1})
    bd.responder("WHERE numero = %s", None)
    # Sin regla para el email: fetchone devuelve None -> sin correo destino
    envios = _envio_falso(monkeypatch, acepta=True)

    r = api.post("/api/facturas", json=_body())

    assert r.status_code == 201
    assert r.json()["correo_enviado"] is False
    assert envios == []
    assert bd.queries("UPDATE facturas SET enviado") == []


def test_create_veterinario_con_permiso_de_su_cliente(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 7
    _cliente(bd)
    bd.responder("clientes WHERE id_cliente = %s AND id_usuario", {"id_cliente": 9})
    bd.responder("IFNULL(MAX(id_factura)", {"siguiente": 1})
    bd.responder("WHERE numero = %s", None)

    r = api.post("/api/facturas", json=_body())

    assert r.status_code == 201
    assert r.json()["correo_enviado"] is False
    dueño = bd.queries("clientes WHERE id_cliente = %s AND id_usuario")[0][1]
    assert dueño == (9, 7)


def test_create_veterinario_sin_permiso_recibe_403(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 7
    _cliente(bd)

    r = api.post("/api/facturas", json=_body())

    assert r.status_code == 403
    assert r.json()["detail"] == "No tienes permisos para facturar a este cliente"


def test_create_cliente_no_puede_facturar(api, bd):
    bd.usuario["rol"] = "usuario"

    r = api.post("/api/facturas", json=_body())

    assert r.status_code == 403
    assert "Los clientes no pueden generar facturas" in r.json()["detail"]
    assert bd.queries("FROM facturas") == []


def test_create_cliente_inexistente_devuelve_404(api, bd):
    r = api.post("/api/facturas", json=_body())

    assert r.status_code == 404
    assert r.json()["detail"] == "Cliente no encontrado"


def test_create_cita_inexistente_devuelve_404(api, bd):
    _cliente(bd)

    r = api.post("/api/facturas", json=_body(id_cita=99))

    assert r.status_code == 404
    assert r.json()["detail"] == "Cita no encontrada"


def test_create_sin_detalles_devuelve_400(api, bd):
    _cliente(bd)

    r = api.post("/api/facturas", json=_body(detalles=[]))

    assert r.status_code == 400
    assert r.json()["detail"] == "Debes agregar al menos un detalle a la factura"


def test_create_cantidad_invalida_devuelve_400(api, bd):
    _cliente(bd)
    cuerpo = _body(detalles=[{"descripcion": "X", "cantidad": 0, "precio_unitario": 100}])

    r = api.post("/api/facturas", json=cuerpo)

    assert r.status_code == 400
    assert r.json()["detail"] == "Cantidad y precio deben ser mayores a 0"


def test_create_precio_invalido_devuelve_400(api, bd):
    _cliente(bd)
    cuerpo = _body(detalles=[{"descripcion": "X", "cantidad": 1, "precio_unitario": 0}])

    r = api.post("/api/facturas", json=cuerpo)

    assert r.status_code == 400
    assert r.json()["detail"] == "Cantidad y precio deben ser mayores a 0"


def test_create_descripcion_vacia_devuelve_400(api, bd):
    _cliente(bd)
    cuerpo = _body(detalles=[{"descripcion": "   ", "cantidad": 1, "precio_unitario": 100}])

    r = api.post("/api/facturas", json=cuerpo)

    assert r.status_code == 400
    assert r.json()["detail"] == "La descripción de cada detalle es requerida"


def test_create_reintenta_si_el_numero_ya_existe(api, bd):
    _cliente(bd)
    siguientes = {"n": 0}

    def _siguiente(sql, params):
        siguientes["n"] += 1
        return {"siguiente": siguientes["n"]}  # FAC-0001 y luego FAC-0002

    colisiones = {"n": 0}

    def _numero_usado(sql, params):
        colisiones["n"] += 1
        return {"id_factura": 5} if colisiones["n"] == 1 else None

    bd.responder("IFNULL(MAX(id_factura)", _siguiente)
    bd.responder("WHERE numero = %s", _numero_usado)

    r = api.post("/api/facturas", json=_body())

    assert r.status_code == 201
    assert r.json()["numero"] == "FAC-0002"
    assert colisiones["n"] == 2
    assert len(bd.queries("IFNULL(MAX(id_factura)")) == 2
    assert len(bd.queries("WHERE numero = %s")) == 2


def test_create_excepcion_de_bd_devuelve_500(api, bd):
    _cliente(bd)
    bd.responder("IFNULL(MAX(id_factura)", _explota)

    r = api.post("/api/facturas", json=_body())

    assert r.status_code == 500
    assert "fallo simulado en la BD" in r.json()["detail"]
    bd.conexion.rollback.assert_called_once()


def test_create_sin_conexion_devuelve_500(api, bd, monkeypatch):
    _endpoint_sin_bd(monkeypatch)

    r = api.post("/api/facturas", json=_body())

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexión"


def test_create_fallo_al_notificar_al_cliente_no_rompe(api, bd, monkeypatch):
    """El except vacío del INSERT de notificación traga el error del commit."""
    _cliente(bd)
    bd.responder("IFNULL(MAX(id_factura)", {"siguiente": 1})
    bd.responder("WHERE numero = %s", None)
    bd.responder("SELECT email, nombre, apellido FROM clientes",
                 {"email": "ana@example.com", "nombre": "Ana", "apellido": "Perez"})
    bd.responder("SELECT id_usuario FROM clientes", {"id_usuario": 4})
    _envio_falso(monkeypatch, acepta=True)

    commits = {"n": 0}

    def _commit_falla_en_el_segundo():
        commits["n"] += 1
        if commits["n"] == 2:
            raise RuntimeError("fallo en la notificacion")

    bd.conexion.commit.side_effect = _commit_falla_en_el_segundo

    r = api.post("/api/facturas", json=_body())

    assert r.status_code == 201
    assert commits["n"] >= 3  # facturas, notificacion (falla) y enviado
    assert bd.queries("INSERT INTO notificaciones")
    assert bd.queries("UPDATE facturas SET enviado")
    bd.conexion.rollback.assert_not_called()


def test_create_fallo_al_notificar_al_veterinario_no_rompe(api, bd, monkeypatch):
    """El except vacío de la notificación al vet traga el error del commit."""
    _cliente(bd)
    bd.responder("FROM citas WHERE id_cita", {"id_cita": 3})
    bd.responder("IFNULL(MAX(id_factura)", {"siguiente": 1})
    bd.responder("WHERE numero = %s", None)
    bd.responder("SELECT email, nombre, apellido FROM clientes",
                 {"email": "ana@example.com", "nombre": "Ana", "apellido": "Perez"})
    bd.responder("SELECT id_usuario FROM clientes", {"id_usuario": 4})
    bd.responder("INNER JOIN usuarios u ON c.id_usuario_vet",
                 {"id_usuario_vet": 7, "email": "vet@clinic.com",
                  "nombre": "Dra", "apellido": "Vet"})
    _envio_falso(monkeypatch, acepta=True)

    commits = {"n": 0}

    def _commit_falla_en_el_tercero():
        commits["n"] += 1
        if commits["n"] == 3:
            raise RuntimeError("fallo notificando al veterinario")

    bd.conexion.commit.side_effect = _commit_falla_en_el_tercero

    r = api.post("/api/facturas", json=_body(id_cita=3))

    assert r.status_code == 201
    assert commits["n"] >= 4
    assert any("/veterinario/mis-citas" in sql
               for sql, _ in bd.queries("INSERT INTO notificaciones"))
    assert bd.queries("UPDATE facturas SET enviado")
    bd.conexion.rollback.assert_not_called()


# ----------------------------------------------------------- GET /api/facturas
@pytest.mark.parametrize("rol", ["administrador", "recepcionista"])
def test_get_facturas_personal_ve_todo(api, bd, rol):
    bd.usuario["rol"] = rol
    bd.responder("INNER JOIN clientes c ON f.id_cliente", [
        {"id_factura": 1, "numero": "FAC-0001", "subtotal": "1000.00",
         "iva": "190.00", "total": "1190.00", "estado": "emitida"},
    ])

    r = api.get("/api/facturas")

    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    fila = body["data"][0]
    assert fila["total"] == 1190.0
    assert isinstance(fila["subtotal"], float) and isinstance(fila["iva"], float)
    sql, params = bd.queries("INNER JOIN clientes c ON f.id_cliente")[0]
    assert "WHERE (c.id_usuario" not in sql
    assert "WHERE f.id_usuario = %s" not in sql
    assert params is None


def test_get_facturas_cliente_ve_las_suyas(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.usuario["id_usuario"] = 42
    bd.usuario["email"] = "cli@example.com"
    bd.responder("INNER JOIN clientes c ON f.id_cliente", [])

    r = api.get("/api/facturas")

    assert r.status_code == 200
    assert r.json()["data"] == []
    sql, params = bd.queries("INNER JOIN clientes c ON f.id_cliente")[0]
    assert "(c.id_usuario = %s OR c.email = %s)" in sql
    assert "f.estado != 'anulada'" in sql
    assert params == (42, "cli@example.com")


def test_get_facturas_veterinario_ve_las_que_emitio(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 7
    bd.responder("INNER JOIN clientes c ON f.id_cliente", [])

    r = api.get("/api/facturas")

    assert r.status_code == 200
    sql, params = bd.queries("INNER JOIN clientes c ON f.id_cliente")[0]
    assert "WHERE f.id_usuario = %s" in sql
    assert "(c.id_usuario = %s OR c.email = %s)" not in sql
    assert params == (7,)


def test_get_facturas_excepcion_de_bd_devuelve_500(api, bd):
    bd.responder("INNER JOIN clientes c ON f.id_cliente", _explota)

    r = api.get("/api/facturas")

    assert r.status_code == 500
    assert "fallo simulado en la BD" in r.json()["detail"]


def test_get_facturas_sin_conexion_devuelve_500(api, bd, monkeypatch):
    _endpoint_sin_bd(monkeypatch)

    r = api.get("/api/facturas")

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexión"


# ------------------------------------------------------ GET /api/facturas/{id}
def test_get_factura_por_id_con_detalles(api, bd):
    bd.responder("LEFT JOIN mascotas m ON ct.id_mascota", _factura())
    bd.responder("FROM factura_detalle WHERE id_factura", _filas_detalle())

    r = api.get("/api/facturas/1")

    assert r.status_code == 200
    body = r.json()
    assert body["numero"] == "FAC-0001"
    assert body["total"] == 1190.0
    assert isinstance(body["subtotal"], float) and isinstance(body["iva"], float)
    assert len(body["detalles"]) == 2
    assert body["detalles"][1]["precio_unitario"] == 30000.5
    assert isinstance(body["detalles"][0]["subtotal"], float)
    # El administrador no consulta permisos
    assert bd.queries("AND id_usuario = %s") == []


def test_get_factura_por_id_inexistente_devuelve_404(api, bd):
    bd.responder("LEFT JOIN mascotas m ON ct.id_mascota", None)

    r = api.get("/api/facturas/99")

    assert r.status_code == 404
    assert r.json()["detail"] == "Factura no encontrada"


def test_get_factura_cliente_con_acceso(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.usuario["id_usuario"] = 42
    bd.usuario["email"] = "cli@example.com"
    bd.responder("LEFT JOIN mascotas m ON ct.id_mascota", _factura())
    bd.responder("AND (c.id_usuario = %s OR c.email = %s)", {"id_factura": 1})

    r = api.get("/api/facturas/1")

    assert r.status_code == 200
    assert r.json()["numero"] == "FAC-0001"
    _, params = bd.queries("AND (c.id_usuario = %s OR c.email = %s)")[0]
    assert params == (1, 42, "cli@example.com")


def test_get_factura_cliente_sin_acceso_devuelve_403(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.responder("LEFT JOIN mascotas m ON ct.id_mascota", _factura())
    # Sin regla de permisos -> fetchone None -> 403

    r = api.get("/api/facturas/1")

    assert r.status_code == 403
    assert r.json()["detail"] == "No tienes permisos sobre esta factura"
    assert bd.queries("FROM factura_detalle") == []


def test_get_factura_veterinario_con_acceso(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 1
    bd.responder("LEFT JOIN mascotas m ON ct.id_mascota", _factura())
    bd.responder("WHERE id_factura = %s AND id_usuario", {"id_factura": 1})

    r = api.get("/api/facturas/1")

    assert r.status_code == 200
    _, params = bd.queries("WHERE id_factura = %s AND id_usuario")[0]
    assert params == (1, 1)


def test_get_factura_veterinario_sin_acceso_devuelve_403(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 1
    bd.responder("LEFT JOIN mascotas m ON ct.id_mascota", _factura())

    r = api.get("/api/facturas/1")

    assert r.status_code == 403
    assert r.json()["detail"] == "No tienes permisos sobre esta factura"


def test_get_factura_excepcion_de_bd_devuelve_500(api, bd):
    bd.responder("LEFT JOIN mascotas m ON ct.id_mascota", _explota)

    r = api.get("/api/facturas/1")

    assert r.status_code == 500
    assert "fallo simulado en la BD" in r.json()["detail"]


def test_get_factura_sin_conexion_devuelve_500(api, bd, monkeypatch):
    _endpoint_sin_bd(monkeypatch)

    r = api.get("/api/facturas/1")

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexión"


# --------------------------------------------------- GET /api/facturas/{id}/pdf
@pytest.mark.parametrize("estado", ["emitida", "pagada", "anulada"])
def test_pdf_con_todos_los_campos(api, bd, estado):
    bd.responder("LEFT JOIN mascotas m ON ct.id_mascota", _factura(estado=estado))
    bd.responder("FROM factura_detalle WHERE id_factura", _filas_detalle())

    r = api.get("/api/facturas/1/pdf")

    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/pdf")
    assert r.content.startswith(b"%PDF")
    assert "attachment" in r.headers.get("content-disposition", "")
    assert "factura_FAC-0001.pdf" in r.headers.get("content-disposition", "")


def test_pdf_sin_campos_opcionales(api, bd):
    bd.responder("LEFT JOIN mascotas m ON ct.id_mascota", {
        "id_factura": 1, "numero": "FAC-0001", "fecha": "2026-12-01 10:30",
        "subtotal": "1000.00", "iva": "190.00", "total": "1190.00",
        "estado": "emitida",
        "cliente_nombre": "Ana", "cliente_apellido": "Perez",
        "usuario_nombre": "UAT", "usuario_apellido": "Tester",
    })
    bd.responder("FROM factura_detalle WHERE id_factura", [])

    r = api.get("/api/facturas/1/pdf")

    assert r.status_code == 200
    assert r.content.startswith(b"%PDF")


def test_pdf_factura_inexistente_devuelve_404(api, bd):
    bd.responder("LEFT JOIN mascotas m ON ct.id_mascota", None)

    r = api.get("/api/facturas/99/pdf")

    assert r.status_code == 404
    assert r.json()["detail"] == "Factura no encontrada"


def test_pdf_cliente_con_acceso(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.usuario["id_usuario"] = 42
    bd.responder("LEFT JOIN mascotas m ON ct.id_mascota", _factura())
    bd.responder("AND (c.id_usuario = %s OR c.email = %s)", {"id_factura": 1})

    r = api.get("/api/facturas/1/pdf")

    assert r.status_code == 200
    assert r.content.startswith(b"%PDF")


def test_pdf_cliente_sin_acceso_devuelve_403(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.responder("LEFT JOIN mascotas m ON ct.id_mascota", _factura())

    r = api.get("/api/facturas/1/pdf")

    assert r.status_code == 403
    assert r.json()["detail"] == "No tienes permisos sobre esta factura"
    assert bd.queries("FROM factura_detalle") == []


def test_pdf_veterinario_valida_su_propia_factura(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 1
    bd.responder("LEFT JOIN mascotas m ON ct.id_mascota", _factura())
    bd.responder("WHERE id_factura = %s AND id_usuario", {"id_factura": 1})

    r = api.get("/api/facturas/1/pdf")

    assert r.status_code == 200
    assert r.content.startswith(b"%PDF")
    assert bd.queries("WHERE id_factura = %s AND id_usuario")


def test_pdf_excepcion_de_bd_devuelve_500(api, bd):
    bd.responder("LEFT JOIN mascotas m ON ct.id_mascota", _explota)

    r = api.get("/api/facturas/1/pdf")

    assert r.status_code == 500
    assert "Error al generar PDF" in r.json()["detail"]
    assert "fallo simulado en la BD" in r.json()["detail"]


def test_pdf_sin_conexion_devuelve_500(api, bd, monkeypatch):
    _endpoint_sin_bd(monkeypatch)

    r = api.get("/api/facturas/1/pdf")

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexion"


# ------------------------------------------------- DELETE /api/facturas/{id}
def _factura_estado(bd, estado):
    bd.responder("id_usuario, estado FROM facturas",
                 {"id_factura": 1, "id_usuario": 3, "estado": estado})


def test_delete_admin_anula_la_factura(api, bd):
    _factura_estado(bd, "emitida")

    r = api.delete("/api/facturas/1")

    assert r.status_code == 200
    assert r.json()["message"] == "Factura anulada exitosamente"
    update = bd.queries("UPDATE facturas SET estado = 'anulada'")
    assert update and update[0][1] == (1,)
    bd.conexion.commit.assert_called()


def test_delete_factura_inexistente_devuelve_404(api, bd):
    r = api.delete("/api/facturas/404")

    assert r.status_code == 404
    assert r.json()["detail"] == "Factura no encontrada"


def test_delete_no_admin_recibe_403(api, bd):
    bd.usuario["rol"] = "recepcionista"
    _factura_estado(bd, "emitida")

    r = api.delete("/api/facturas/1")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo el administrador puede anular facturas"
    assert bd.queries("UPDATE facturas SET estado") == []


def test_delete_factura_ya_anulada_devuelve_400(api, bd):
    _factura_estado(bd, "anulada")

    r = api.delete("/api/facturas/1")

    assert r.status_code == 400
    assert r.json()["detail"] == "La factura ya está anulada"
    assert bd.queries("UPDATE facturas SET estado") == []


def test_delete_excepcion_de_bd_devuelve_500(api, bd):
    bd.responder("id_usuario, estado FROM facturas", _explota)

    r = api.delete("/api/facturas/1")

    assert r.status_code == 500
    assert "fallo simulado en la BD" in r.json()["detail"]
    bd.conexion.rollback.assert_called_once()


def test_delete_sin_conexion_devuelve_500(api, bd, monkeypatch):
    _endpoint_sin_bd(monkeypatch)

    r = api.delete("/api/facturas/1")

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexión"


# ------------------------------------------- PUT /api/facturas/{id}/pagar
def _factura_para_pagar(bd, estado):
    bd.responder("estado, total, numero FROM facturas",
                 {"id_factura": 1, "id_usuario": 3, "estado": estado,
                  "total": "1190.00", "numero": "FAC-0001"})


@pytest.mark.parametrize("rol", ["administrador", "recepcionista"])
def test_pagar_marca_pagada_y_descuenta_stock(api, bd, rol):
    bd.usuario["rol"] = rol
    _factura_para_pagar(bd, "emitida")
    bd.responder("SELECT descripcion, cantidad FROM factura_detalle", [
        {"descripcion": " Amoxicilina 500mg ", "cantidad": 2},
        {"descripcion": "Shampoo medicado", "cantidad": 1},
        {"descripcion": "Producto fantasma", "cantidad": 3},
    ])

    def _buscar_medicamento(sql, params):
        nombre = params[0] if params else None
        if nombre == "Amoxicilina 500mg":
            return {"id_medicamento": 11, "stock": 10}
        if nombre == "Shampoo medicado":
            return {"id_medicamento": 12, "stock": 0}
        return None

    bd.responder("FROM medicamentos WHERE nombre", _buscar_medicamento)

    r = api.put("/api/facturas/1/pagar")

    assert r.status_code == 200
    assert r.json()["message"] == "Factura marcada como pagada exitosamente"
    assert bd.queries("UPDATE facturas SET estado = 'pagada'")

    updates = bd.queries("UPDATE medicamentos SET stock")
    assert len(updates) == 1
    assert updates[0][1] == (2, 11)  # solo se descuenta con stock suficiente
    assert len(bd.queries("FROM medicamentos WHERE nombre")) == 3
    bd.conexion.commit.assert_called()


def test_pagar_rol_no_autorizado_recibe_403(api, bd):
    bd.usuario["rol"] = "veterinario"
    _factura_para_pagar(bd, "emitida")

    r = api.put("/api/facturas/1/pagar")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo administrador o recepcionista pueden registrar pagos"
    assert bd.queries("UPDATE facturas SET estado") == []


def test_pagar_factura_inexistente_devuelve_404(api, bd):
    r = api.put("/api/facturas/404/pagar")

    assert r.status_code == 404
    assert r.json()["detail"] == "Factura no encontrada"


def test_pagar_factura_ya_pagada_devuelve_400(api, bd):
    _factura_para_pagar(bd, "pagada")

    r = api.put("/api/facturas/1/pagar")

    assert r.status_code == 400
    assert r.json()["detail"] == "La factura ya esta pagada"
    assert bd.queries("UPDATE facturas SET estado") == []


def test_pagar_factura_anulada_devuelve_400(api, bd):
    _factura_para_pagar(bd, "anulada")

    r = api.put("/api/facturas/1/pagar")

    assert r.status_code == 400
    assert r.json()["detail"] == "No se puede pagar una factura anulada"
    assert bd.queries("UPDATE facturas SET estado") == []


def test_pagar_excepcion_de_bd_devuelve_500(api, bd):
    bd.responder("estado, total, numero FROM facturas", _explota)

    r = api.put("/api/facturas/1/pagar")

    assert r.status_code == 500
    assert "fallo simulado en la BD" in r.json()["detail"]
    bd.conexion.rollback.assert_called_once()


def test_pagar_sin_conexion_devuelve_500(api, bd, monkeypatch):
    _endpoint_sin_bd(monkeypatch)

    r = api.put("/api/facturas/1/pagar")

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexion"


# --------------------------------------------- POST /api/facturas/{id}/enviar
def _factura_para_enviar(bd, email="cliente@example.com"):
    bd.responder("c.email AS cliente_email", {
        "id_factura": 1, "numero": "FAC-0001", "total": "1190.00",
        "subtotal": "1000.00", "iva": "190.00", "estado": "emitida",
        "fecha_vencimiento": "2026-12-31 00:00:00", "fecha": "2026-12-01 10:30",
        "cliente_nombre": "Ana", "cliente_apellido": "Perez",
        "cliente_email": email,
    })


def test_enviar_factura_exitosa(api, bd, monkeypatch):
    _factura_para_enviar(bd)
    bd.responder("FROM factura_detalle WHERE id_factura", _filas_detalle())
    envios = _envio_falso(monkeypatch, acepta=True)

    r = api.post("/api/facturas/1/enviar")

    assert r.status_code == 200
    assert r.json()["message"] == "Factura enviada a cliente@example.com"
    assert envios and envios[0][0] == "cliente@example.com"
    assert envios[0][3]["numero"] == "FAC-0001"
    assert len(envios[0][3]["detalles"]) == 2
    assert envios[0][3]["detalles"][1]["precio_unitario"] == 30000.5
    assert bd.queries("UPDATE facturas SET enviado")
    bd.conexion.commit.assert_called()


def test_enviar_factura_proveedor_rechaza(api, bd, monkeypatch):
    _factura_para_enviar(bd)
    bd.responder("FROM factura_detalle WHERE id_factura", _filas_detalle())
    _envio_falso(monkeypatch, acepta=False)

    r = api.post("/api/facturas/1/enviar")

    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["enviada"] is False
    assert "No se pudo enviar la factura a cliente@example.com" in cuerpo["message"]
    assert bd.queries("UPDATE facturas SET enviado") == []


def test_enviar_factura_inexistente_devuelve_404(api, bd):
    r = api.post("/api/facturas/404/enviar")

    assert r.status_code == 404
    assert r.json()["detail"] == "Factura no encontrada"


def test_enviar_cliente_no_puede_enviar(api, bd, monkeypatch):
    bd.usuario["rol"] = "usuario"
    _factura_para_enviar(bd)
    envios = _envio_falso(monkeypatch, acepta=True)

    r = api.post("/api/facturas/1/enviar")

    assert r.status_code == 403
    assert r.json()["detail"] == "No tienes permisos"
    assert envios == []


def test_enviar_factura_sin_correo_devuelve_400(api, bd, monkeypatch):
    _factura_para_enviar(bd, email=None)
    envios = _envio_falso(monkeypatch, acepta=True)

    r = api.post("/api/facturas/1/enviar")

    assert r.status_code == 400
    assert r.json()["detail"] == "El cliente no tiene correo electronico registrado"
    assert envios == []
    assert bd.queries("FROM factura_detalle") == []


def test_enviar_excepcion_de_bd_devuelve_500(api, bd, monkeypatch):
    _envio_falso(monkeypatch, acepta=True)
    bd.responder("c.email AS cliente_email", _explota)

    r = api.post("/api/facturas/1/enviar")

    assert r.status_code == 500
    assert "fallo simulado en la BD" in r.json()["detail"]


def test_enviar_sin_conexion_devuelve_500(api, bd, monkeypatch):
    _endpoint_sin_bd(monkeypatch)

    r = api.post("/api/facturas/1/enviar")

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexion"
