"""Cobertura de clientes y mascotas.

Cubre dos zonas:
  * backend/app/main.py (tramo 3451-3801): GET/POST/DELETE /api/mascotas,
    GET /api/clientes/{id}/mascotas, GET /api/clientes/{id}/perfil, las rutas
    legacy /mascotas, GET /api/usuario/mi-cliente y GET /api/usuario/historial.
  * backend/app/api/v1/clientes.py completo (montado en /api/v1/clientes y en
    /clientes): listado, alta, lectura, actualización y borrado de clientes.
"""
import pytest


# ----------------------------------------------------------------- utilidades
def _explotar(sql, params):
    """Regla de `bd.responder` que simula un fallo de MySQL al consultar."""
    raise RuntimeError("fallo simulado de BD")


def _sin_bd_en(monkeypatch, bd, *modulos):
    """Deja get_db_connection = None en los módulos bajo prueba.

    El fixture `api` enlaza get_db_connection de main, auth y clientes con
    `bd.conexion`; aquí auth sigue con la BD simulada (para que la sesión
    arranque) y los módulos indicados reciben None, de modo que se ejercite
    su propia rama `if not connection: raise 500`.
    """
    import app.core.auth as auth_mod

    monkeypatch.setattr(auth_mod, "get_db_connection", lambda *a, **k: bd.conexion)
    for modulo in modulos:
        monkeypatch.setattr(modulo, "get_db_connection", lambda *a, **k: None)


def _la_sesion_se_autentico(bd):
    """La 500 debe venir del endpoint, no de get_current_user."""
    assert bd.queries("FROM usuarios WHERE id_usuario"), (
        "la autenticación nunca consultó usuarios: la 500 sería de auth"
    )


# ------------------------------------- main.py: 500 por caída de la conexión
@pytest.mark.parametrize(
    "metodo,ruta,payload,detalle_esperado",
    [
        ("GET", "/api/mascotas", None, "Error de conexión"),
        ("GET", "/api/clientes/77/mascotas", None, "Error de conexion"),
        ("POST", "/api/mascotas",
         {"id_cliente": 77, "nombre": "Rex", "especie": "Perro"}, "Error de conexión"),
        ("DELETE", "/api/mascotas/77", None, "Error de conexión"),
        ("GET", "/api/clientes/77/perfil", None, "Error de conexion"),
        ("GET", "/api/usuario/mi-cliente", None, "Error de conexión"),
        ("GET", "/api/usuario/historial", None, "Error de conexión"),
    ],
)
def test_main_responde_500_sin_conexion(api, bd, monkeypatch, metodo, ruta,
                                        payload, detalle_esperado):
    import app.main as main_mod

    _sin_bd_en(monkeypatch, bd, main_mod)

    if payload is None:
        r = api.request(metodo, ruta)
    else:
        r = api.request(metodo, ruta, json=payload)

    assert r.status_code == 500
    # El detalle de auth sería "Error de conexión a BD"; el del endpoint es otro.
    assert r.json()["detail"] == detalle_esperado
    assert main_mod.get_db_connection() is None


@pytest.mark.parametrize(
    "metodo,ruta,payload",
    [
        ("GET", "/api/v1/clientes/", None),
        ("POST", "/api/v1/clientes/", {"nombre": "Ana", "apellido": "Perez"}),
        ("GET", "/api/v1/clientes/7", None),
        ("PUT", "/api/v1/clientes/7", {"nombre": "Ana"}),
        ("DELETE", "/api/v1/clientes/7", None),
    ],
)
def test_router_clientes_responde_500_sin_conexion(api, bd, monkeypatch,
                                                   metodo, ruta, payload):
    from app.api.v1 import clientes as clientes_mod

    _sin_bd_en(monkeypatch, bd, clientes_mod)

    if payload is None:
        r = api.request(metodo, ruta)
    else:
        r = api.request(metodo, ruta, json=payload)

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexión a BD"
    # La sesión sí tuvo conexión (si no, auth habría fallado antes) y el
    # router no.
    _la_sesion_se_autentico(bd)
    assert clientes_mod.get_db_connection() is None


# ------------------------------------------------------- GET /api/mascotas
def test_mascotas_admin_ve_todas(api, bd):
    bd.responder("from mascotas m", [
        {"id_mascota": 1, "nombre": "Rex", "cliente_nombre": "Ana",
         "cliente_apellido": "Perez"},
    ])

    r = api.get("/api/mascotas")

    assert r.status_code == 200
    datos = r.json()
    assert len(datos) == 1
    assert datos[0]["nombre"] == "Rex"
    assert datos[0]["cliente_nombre"] == "Ana"
    sql = bd.queries("from mascotas m")[0][0]
    assert "WHERE c.id_usuario" not in sql
    assert "INNER JOIN clientes" in sql


def test_mascotas_usuario_solo_las_suyas(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.responder("from mascotas m", [{"id_mascota": 2, "nombre": "Mishi"}])

    r = api.get("/api/mascotas")

    assert r.status_code == 200
    assert r.json()[0]["nombre"] == "Mishi"
    sql, params = bd.queries("from mascotas m")[0]
    assert "WHERE c.id_usuario = %s" in sql
    assert params == (1,)


def test_mascotas_error_de_bd_responde_500(api, bd):
    bd.responder("from mascotas m", _explotar)

    r = api.get("/api/mascotas")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ------------------------------------------ GET /api/clientes/{id}/mascotas
def test_mascotas_de_cliente_inexistente_404(api, bd):
    r = api.get("/api/clientes/999/mascotas")

    assert r.status_code == 404
    assert r.json()["detail"] == "Cliente no encontrado"
    assert not bd.queries("from mascotas m")


def test_mascotas_de_cliente_existente(api, bd):
    bd.responder("select id_cliente from clientes", {"id_cliente": 5})
    bd.responder("from mascotas m", [
        {"id_mascota": 1, "nombre": "Rex", "cliente_nombre": "Ana"},
    ])

    r = api.get("/api/clientes/5/mascotas")

    assert r.status_code == 200
    assert r.json()[0]["nombre"] == "Rex"
    sql, params = bd.queries("from mascotas m")[0]
    assert "WHERE m.id_cliente = %s" in sql
    assert params == (5,)


def test_mascotas_de_cliente_error_bd(api, bd):
    bd.responder("select id_cliente from clientes", _explotar)

    r = api.get("/api/clientes/5/mascotas")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# --------------------------------------------------------- POST /api/mascotas
def test_crear_mascota_ok(api, bd):
    bd.responder("select id_cliente from clientes", {"id_cliente": 5})

    r = api.post("/api/mascotas", json={
        "id_cliente": 5, "nombre": "Rex", "especie": "Perro",
        "raza": "Labrador",
    })

    assert r.status_code == 201
    cuerpo = r.json()
    assert cuerpo["message"] == "Mascota registrada exitosamente"
    assert cuerpo["id_mascota"] == 1  # lastrowid del cursor simulado
    inserts = bd.queries("INSERT INTO mascotas")
    assert len(inserts) == 1
    # (id_cliente, id_usuario, nombre, ...)
    assert inserts[0][1][:3] == (5, 1, "Rex")
    assert inserts[0][1][3] == "Perro"


def test_crear_mascota_cliente_inexistente_404(api, bd):
    r = api.post("/api/mascotas", json={
        "id_cliente": 999, "nombre": "Rex", "especie": "Perro",
    })

    assert r.status_code == 404
    assert r.json()["detail"] == "Cliente no encontrado"
    assert not bd.queries("INSERT INTO mascotas")


def test_crear_mascota_validacion_de_payload(api, bd):
    r = api.post("/api/mascotas", json={"id_cliente": 5})

    assert r.status_code == 422  # faltan nombre y especie (MascotaCreate)
    assert not bd.queries("INSERT INTO mascotas")


def test_crear_mascota_error_bd(api, bd):
    bd.responder("select id_cliente from clientes", _explotar)

    r = api.post("/api/mascotas", json={
        "id_cliente": 5, "nombre": "Rex", "especie": "Perro",
    })

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ----------------------------------------------------- DELETE /api/mascotas/{id}
def test_eliminar_mascota_inexistente_404(api, bd):
    r = api.delete("/api/mascotas/999")

    assert r.status_code == 404
    assert r.json()["detail"] == "Mascota no encontrada"
    assert not bd.queries("DELETE FROM mascotas")


def test_eliminar_mascota_ajena_403(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.responder("from mascotas where id_mascota",
                 {"id_mascota": 9, "id_usuario": 77})

    r = api.delete("/api/mascotas/9")

    assert r.status_code == 403
    assert "No tienes permisos" in r.json()["detail"]
    assert not bd.queries("DELETE FROM mascotas")


def test_eliminar_mascota_admin_con_citas(api, bd):
    bd.responder("from mascotas where id_mascota",
                 {"id_mascota": 9, "id_usuario": 77})
    bd.responder("select id_cita from citas where id_mascota",
                 [{"id_cita": 3}])

    r = api.delete("/api/mascotas/9")

    assert r.status_code == 200
    assert r.json() == {"message": "Mascota eliminada exitosamente"}
    # Limpieza completa de dependencias de la cita y de la mascota.
    assert bd.queries("DELETE FROM agenda")
    assert bd.queries("UPDATE historial_clinico SET id_cita")
    assert bd.queries("UPDATE facturas SET id_cita")
    assert bd.queries("DELETE FROM citas")
    assert bd.queries("DELETE FROM historial_clinico")
    borra_mascota = bd.queries("DELETE FROM mascotas")
    assert borra_mascota and borra_mascota[0][1] == (9,)


def test_eliminar_mascota_admin_sin_citas(api, bd):
    bd.responder("from mascotas where id_mascota",
                 {"id_mascota": 9, "id_usuario": 77})
    bd.responder("select id_cita from citas where id_mascota", [])

    r = api.delete("/api/mascotas/9")

    assert r.status_code == 200
    assert bd.queries("DELETE FROM mascotas")
    assert not bd.queries("DELETE FROM agenda")  # sin citas que limpiar


def test_eliminar_mascota_propia_de_usuario(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.responder("from mascotas where id_mascota",
                 {"id_mascota": 9, "id_usuario": 1})
    bd.responder("select id_cita from citas where id_mascota", [])

    r = api.delete("/api/mascotas/9")

    assert r.status_code == 200
    assert bd.queries("DELETE FROM mascotas")


def test_eliminar_mascota_error_bd(api, bd):
    bd.responder("from mascotas where id_mascota", _explotar)

    r = api.delete("/api/mascotas/9")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ------------------------------------------------ GET /api/clientes/{id}/perfil
def test_perfil_cliente_inexistente_404(api, bd):
    r = api.get("/api/clientes/999/perfil")

    assert r.status_code == 404
    assert r.json()["detail"] == "Cliente no encontrado"
    assert not bd.queries("from mascotas where id_cliente")


def test_perfil_cliente_completo(api, bd):
    bd.responder("from clientes where id_cliente", {
        "id_cliente": 5, "nombre": "Ana", "apellido": "Perez",
        "created_at": "2026-01-01 10:00:00",
    })
    bd.responder("from mascotas where id_cliente",
                 [{"id_mascota": 1, "nombre": "Rex"}])
    bd.responder("from historial_clinico h",
                 [{"id_historial": 10, "fecha": "2026-02-01",
                   "diagnostico": "Gripe"}])
    bd.responder("from medicamentos_asignados ma",
                 [{"id_asignacion": 3, "precio": "12.50"}])
    bd.responder("from citas c", [{"id_cita": 4, "fecha": "2026-03-01",
                                   "hora": "09:30",
                                   "servicio_precio": "25.00"}])
    bd.responder("from facturas f", [{"id_factura": 6, "subtotal": "10.00",
                                      "iva": "1.90", "total": "11.90"}])

    r = api.get("/api/clientes/5/perfil")

    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["cliente"]["nombre"] == "Ana"
    assert cuerpo["mascotas"][0]["nombre"] == "Rex"
    # El historial de cada mascota se anota con su nombre.
    assert cuerpo["historial"][0]["mascota_nombre"] == "Rex"
    assert cuerpo["historial"][0]["diagnostico"] == "Gripe"
    # Precios convertidos a float.
    assert cuerpo["medicamentos"][0]["precio"] == 12.5
    assert cuerpo["medicamentos"][0]["mascota_nombre"] == "Rex"
    assert cuerpo["citas_recientes"][0]["servicio_precio"] == 25.0
    assert cuerpo["citas_recientes"][0]["mascota_nombre"] == "Rex"
    assert cuerpo["facturas"][0]["subtotal"] == 10.0
    assert cuerpo["facturas"][0]["total"] == 11.9


def test_perfil_cliente_sin_mascotas(api, bd):
    bd.responder("from clientes where id_cliente",
                 {"id_cliente": 5, "nombre": "Ana"})
    bd.responder("from mascotas where id_cliente", [])
    bd.responder("from facturas f", [])

    r = api.get("/api/clientes/5/perfil")

    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["cliente"]["nombre"] == "Ana"
    assert cuerpo["mascotas"] == []
    assert cuerpo["historial"] == []
    assert cuerpo["medicamentos"] == []
    assert cuerpo["citas_recientes"] == []
    assert cuerpo["facturas"] == []


def test_perfil_cliente_error_bd(api, bd):
    bd.responder("from clientes where id_cliente", _explotar)

    r = api.get("/api/clientes/5/perfil")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ------------------------------------------------------------ rutas legacy
def test_ruta_legacy_get_mascotas(api, bd):
    bd.responder("from mascotas m", [{"id_mascota": 1, "nombre": "Rex"}])

    r = api.get("/mascotas")

    assert r.status_code == 200
    assert r.json()[0]["nombre"] == "Rex"
    assert "FROM mascotas" in bd.queries("from mascotas m")[0][0]


def test_ruta_legacy_post_mascotas(api, bd):
    bd.responder("select id_cliente from clientes", {"id_cliente": 5})

    r = api.post("/mascotas", json={"id_cliente": 5, "nombre": "Rex",
                                    "especie": "Perro"})

    assert r.status_code == 201
    assert r.json() == {"message": "Mascota registrada exitosamente",
                        "id_mascota": 1}
    assert bd.queries("INSERT INTO mascotas")


def test_ruta_legacy_delete_mascotas(api, bd):
    bd.responder("from mascotas where id_mascota",
                 {"id_mascota": 9, "id_usuario": 1})
    bd.responder("select id_cita from citas where id_mascota", [])

    r = api.delete("/mascotas/9")

    assert r.status_code == 200
    assert r.json() == {"message": "Mascota eliminada exitosamente"}


# --------------------------------------------------- GET /api/usuario/mi-cliente
def test_mi_cliente_ya_vinculado(api, bd):
    bd.responder("from clientes where id_usuario", {
        "id_cliente": 4, "nombre": "UAT", "apellido": "Tester",
        "email": "uat@example.com", "id_usuario": 1,
    })

    r = api.get("/api/usuario/mi-cliente")

    assert r.status_code == 200
    assert r.json()["id_cliente"] == 4
    assert not bd.queries("INSERT INTO clientes")
    assert not bd.queries("UPDATE clientes SET id_usuario")


def test_mi_cliente_se_vincula_por_email(api, bd):
    # Sin cliente por id_usuario, pero sí por email: se re-vincula.
    bd.responder("from clientes where email",
                 {"id_cliente": 8, "nombre": "Otro",
                  "email": "uat@example.com", "id_usuario": 99})

    r = api.get("/api/usuario/mi-cliente")

    assert r.status_code == 200
    assert r.json()["id_cliente"] == 8
    vincula = bd.queries("UPDATE clientes SET id_usuario")
    assert len(vincula) == 1
    assert vincula[0][1] == (1, 8)  # (id_usuario actual, id_cliente)
    assert not bd.queries("INSERT INTO clientes")


def test_mi_cliente_crea_cliente_nuevo(api, bd):
    # Ni por id_usuario ni por email: se da de alta el cliente.
    r = api.get("/api/usuario/mi-cliente")

    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["id_cliente"] == 1  # lastrowid
    assert cuerpo["id_usuario"] == 1
    assert cuerpo["nombre"] == "UAT"
    assert cuerpo["apellido"] == "Tester"
    assert cuerpo["email"] == "uat@example.com"
    inserts = bd.queries("INSERT INTO clientes")
    assert len(inserts) == 1
    assert inserts[0][1] == ("UAT", "Tester", "uat@example.com", 1)


def test_mi_cliente_error_bd(api, bd):
    bd.responder("from clientes where id_usuario", _explotar)

    r = api.get("/api/usuario/mi-cliente")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# -------------------------------------------------- GET /api/usuario/historial
def test_historial_sin_cliente_da_lista_vacia(api, bd):
    r = api.get("/api/usuario/historial")

    assert r.status_code == 200
    assert r.json() == []
    assert not bd.queries("FROM historial_clinico")


def test_historial_con_registros_y_medicamentos(api, bd):
    bd.responder("from clientes where id_usuario", {"id_cliente": 3})
    bd.responder("from historial_clinico h", [
        {"id_historial": 11, "fecha": "2026-02-01", "diagnostico": "Gripe"},
    ])
    bd.responder("from medicamentos_asignados ma",
                 [{"dosis": "5 ml", "medicamento_nombre": "Ibuprofeno"}])

    r = api.get("/api/usuario/historial")

    assert r.status_code == 200
    datos = r.json()
    assert len(datos) == 1
    assert datos[0]["id_historial"] == 11
    assert datos[0]["medicamentos"] == [
        {"dosis": "5 ml", "medicamento_nombre": "Ibuprofeno"},
    ]
    # Se consultó el historial con el id del cliente del usuario.
    consulta = bd.queries("FROM historial_clinico")[0]
    assert consulta[1] == (3,)


def test_historial_error_bd(api, bd):
    bd.responder("from clientes where id_usuario", _explotar)

    r = api.get("/api/usuario/historial")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ------------------------------------------- router clientes: GET /
def test_listar_clientes_admin(api, bd):
    bd.responder("from clientes c", [
        {"id_cliente": 1, "nombre": "Ana", "apellido": "Perez",
         "is_active": True, "num_mascotas": 2},
    ])

    r = api.get("/api/v1/clientes/")

    assert r.status_code == 200
    datos = r.json()
    assert len(datos) == 1
    assert datos[0]["nombre"] == "Ana"
    assert datos[0]["num_mascotas"] == 2
    sql, params = bd.queries("from clientes c")[0]
    assert "WHERE c.is_active = 1" in sql
    assert "c.id_usuario = %s" not in sql
    assert params is None


def test_listar_clientes_usuario_solo_los_suyos_por_prefijo_legacy(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.responder("from clientes c",
                 [{"id_cliente": 1, "nombre": "Mio", "is_active": True}])

    # Segundo prefijo con el que se monta el mismo router.
    r = api.get("/clientes/")

    assert r.status_code == 200
    assert r.json()[0]["nombre"] == "Mio"
    sql, params = bd.queries("from clientes c")[0]
    assert "c.id_usuario = %s" in sql
    assert params == (1,)


def test_listar_clientes_error_bd(api, bd):
    bd.responder("from clientes c", _explotar)

    r = api.get("/api/v1/clientes/")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ------------------------------------------- router clientes: POST /
def test_crear_cliente_ok(api, bd):
    r = api.post("/api/v1/clientes/", json={
        "nombre": "Ana", "apellido": "Perez", "email": "ana@example.com",
        "telefono": "3001234567",
    })

    assert r.status_code == 201
    cuerpo = r.json()
    assert cuerpo["message"] == "Cliente creado exitosamente"
    assert cuerpo["id_cliente"] == 1  # lastrowid
    # Sin duplicados: las comprobaciones devolvieron None.
    assert bd.queries("WHERE email = %s")
    assert bd.queries("WHERE telefono = %s")
    inserts = bd.queries("INSERT INTO clientes")
    assert len(inserts) == 1
    assert inserts[0][1][0:2] == ("Ana", "Perez")
    assert inserts[0][1][2] == "ana@example.com"
    assert inserts[0][1][-1] == 1  # id_usuario del usuario logueado


def test_crear_cliente_email_duplicado(api, bd):
    bd.responder("WHERE email = %s", {"id_cliente": 9})

    r = api.post("/api/v1/clientes/", json={
        "nombre": "Ana", "apellido": "Perez", "email": "ana@example.com",
    })

    assert r.status_code == 400
    assert r.json()["detail"] == "Email ya registrado"
    assert not bd.queries("INSERT INTO clientes")


def test_crear_cliente_telefono_duplicado(api, bd):
    bd.responder("WHERE telefono = %s", {"id_cliente": 9})

    r = api.post("/api/v1/clientes/", json={
        "nombre": "Ana", "apellido": "Perez", "telefono": "3001234567",
    })

    assert r.status_code == 400
    assert r.json()["detail"] == "Teléfono ya registrado"
    assert not bd.queries("INSERT INTO clientes")


def test_crear_cliente_email_invalido(api, bd):
    r = api.post("/api/v1/clientes/", json={
        "nombre": "Ana", "apellido": "Perez", "email": "no-es-un-email",
    })

    assert r.status_code == 422  # EmailStr de ClienteCreate
    assert not bd.queries("INSERT INTO clientes")


def test_crear_cliente_error_bd(api, bd):
    bd.responder("WHERE email = %s", _explotar)

    r = api.post("/api/v1/clientes/", json={
        "nombre": "Ana", "apellido": "Perez", "email": "ana@example.com",
    })

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ------------------------------------------- router clientes: GET /{id}
def test_obtener_cliente_inexistente_404(api, bd):
    r = api.get("/api/v1/clientes/999")

    assert r.status_code == 404
    assert r.json()["detail"] == "Cliente no encontrado"


def test_obtener_cliente_como_admin(api, bd):
    bd.responder("from clientes", {
        "id_cliente": 7, "nombre": "Ana", "apellido": "Perez",
        "id_usuario": 55, "is_active": True,
    })

    r = api.get("/api/v1/clientes/7")

    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["id_cliente"] == 7
    assert cuerpo["id_usuario"] == 55
    assert bd.queries("WHERE id_cliente = %s")[0][1] == (7,)


def test_obtener_cliente_de_otro_usuario_404(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.responder("from clientes", {"id_cliente": 7, "id_usuario": 55})

    r = api.get("/api/v1/clientes/7")

    assert r.status_code == 404
    assert r.json()["detail"] == "Cliente no encontrado"


def test_obtener_cliente_propio_de_usuario(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.responder("from clientes", {"id_cliente": 7, "id_usuario": 1})

    r = api.get("/api/v1/clientes/7")

    assert r.status_code == 200
    assert r.json()["id_cliente"] == 7


def test_obtener_cliente_error_bd(api, bd):
    bd.responder("from clientes", _explotar)

    r = api.get("/api/v1/clientes/7")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ------------------------------------------- router clientes: PUT /{id}
def test_actualizar_cliente_inexistente_404(api, bd):
    r = api.put("/api/v1/clientes/999", json={"nombre": "X"})

    assert r.status_code == 404
    assert r.json()["detail"] == "Cliente no encontrado"
    assert not bd.queries("UPDATE clientes SET")


def test_actualizar_cliente_de_otro_usuario_404(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.responder("from clientes where id_cliente",
                 {"id_cliente": 7, "id_usuario": 55})

    r = api.put("/api/v1/clientes/7", json={"nombre": "X"})

    assert r.status_code == 404
    assert not bd.queries("UPDATE clientes SET")


def test_actualizar_cliente_todos_los_campos(api, bd):
    bd.responder("from clientes where id_cliente",
                 {"id_cliente": 7, "id_usuario": 1})

    r = api.put("/api/v1/clientes/7", json={
        "nombre": "Ana", "apellido": "Perez", "email": "ana@example.com",
        "telefono": "300", "direccion": "Calle 1", "tipo_documento": "CC",
        "numero_documento": "12345",
    })

    assert r.status_code == 200
    assert r.json() == {"message": "Cliente actualizado exitosamente"}
    updates = bd.queries("UPDATE clientes SET")
    assert len(updates) == 1
    sql, params = updates[0]
    assert "nombre = %s" in sql
    assert "email = %s" in sql
    assert "numero_documento = %s" in sql
    assert "WHERE id_cliente = %s" in sql
    assert params == ["Ana", "Perez", "ana@example.com", "300", "Calle 1",
                      "CC", "12345", 7]


def test_actualizar_cliente_sin_campos(api, bd):
    bd.responder("from clientes where id_cliente",
                 {"id_cliente": 7, "id_usuario": 1})

    r = api.put("/api/v1/clientes/7", json={})

    assert r.status_code == 200
    assert r.json() == {"message": "No se enviaron campos para actualizar"}
    assert not bd.queries("UPDATE clientes SET")


def test_actualizar_cliente_email_duplicado(api, bd):
    bd.responder("from clientes where id_cliente",
                 {"id_cliente": 7, "id_usuario": 1})
    bd.responder("from clientes where email", {"id_cliente": 3})

    r = api.put("/api/v1/clientes/7", json={"email": "ana@example.com"})

    assert r.status_code == 400
    assert r.json()["detail"] == "Email ya registrado por otro cliente"
    assert not bd.queries("UPDATE clientes SET")


def test_actualizar_cliente_telefono_duplicado(api, bd):
    bd.responder("from clientes where id_cliente",
                 {"id_cliente": 7, "id_usuario": 1})
    bd.responder("from clientes where telefono", {"id_cliente": 3})

    r = api.put("/api/v1/clientes/7", json={"telefono": "300"})

    assert r.status_code == 400
    assert r.json()["detail"] == "Teléfono ya registrado por otro cliente"
    assert not bd.queries("UPDATE clientes SET")


def test_actualizar_cliente_error_bd(api, bd):
    bd.responder("from clientes where id_cliente", _explotar)

    r = api.put("/api/v1/clientes/7", json={"nombre": "X"})

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ------------------------------------------- router clientes: DELETE /{id}
def test_eliminar_cliente_inexistente_404(api, bd):
    r = api.delete("/api/v1/clientes/999")

    assert r.status_code == 404
    assert r.json()["detail"] == "Cliente no encontrado"
    assert not bd.queries("UPDATE clientes SET is_active")


def test_eliminar_cliente_de_otro_usuario_404(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.responder("from clientes where id_cliente",
                 {"id_cliente": 7, "id_usuario": 55, "is_active": 1})

    r = api.delete("/api/v1/clientes/7")

    assert r.status_code == 404
    assert not bd.queries("UPDATE clientes SET is_active")


def test_eliminar_cliente_ya_eliminado_400(api, bd):
    bd.responder("from clientes where id_cliente",
                 {"id_cliente": 7, "id_usuario": 1, "is_active": 0})

    r = api.delete("/api/v1/clientes/7")

    assert r.status_code == 400
    assert r.json()["detail"] == "El cliente ya está eliminado"
    assert not bd.queries("UPDATE clientes SET is_active")


def test_eliminar_cliente_con_mascotas_y_citas(api, bd):
    bd.responder("from clientes where id_cliente",
                 {"id_cliente": 7, "id_usuario": 1, "is_active": 1})
    bd.responder("select id_mascota from mascotas where id_cliente",
                 [{"id_mascota": 10}])
    bd.responder("select id_cita from citas where id_mascota",
                 [{"id_cita": 3}])

    r = api.delete("/api/v1/clientes/7")

    assert r.status_code == 200
    assert r.json() == {"message": "Cliente eliminado correctamente"}
    # Cascada: cita -> agenda/historial/facturas y luego mascota.
    assert bd.queries("DELETE FROM agenda")
    assert bd.queries("UPDATE historial_clinico SET id_cita")
    assert bd.queries("UPDATE facturas SET id_cita")
    assert bd.queries("DELETE FROM citas")
    assert bd.queries("DELETE FROM historial_clinico")
    borra_mascota = bd.queries("DELETE FROM mascotas")
    assert borra_mascota and borra_mascota[0][1] == (10,)
    soft_delete = bd.queries("UPDATE clientes SET is_active")
    assert soft_delete and soft_delete[0][1] == (7,)


def test_eliminar_cliente_sin_mascotas(api, bd):
    bd.responder("from clientes where id_cliente",
                 {"id_cliente": 7, "id_usuario": 1, "is_active": 1})
    bd.responder("select id_mascota from mascotas where id_cliente", [])

    r = api.delete("/api/v1/clientes/7")

    assert r.status_code == 200
    assert bd.queries("UPDATE clientes SET is_active")
    assert not bd.queries("DELETE FROM mascotas")


def test_eliminar_cliente_error_bd(api, bd):
    bd.responder("from clientes where id_cliente", _explotar)

    r = api.delete("/api/v1/clientes/7")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]
