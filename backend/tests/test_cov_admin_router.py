"""Cobertura del router de administración y de endpoints pequeños de main.py.

Se usan los fixtures `api` y `bd` de conftest.py (peticiones HTTP con sesión
válida y BD simulada) y el patrón de llamada directa con monkeypatch de
`get_db_connection` (como en tests/test_servicios.py y tests/test_db_roles.py).
"""
import asyncio
import re
from datetime import datetime
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

import app.main as main_module
from app.api.v1 import admin as admin_mod


# ----------------------------------------------------------------- utilidades
def _datos(**cambios):
    """UserCreate válido; `cambios` permite forzar cada rama de validación."""
    datos = dict(
        nombre="Vet",
        apellido="Nuevo",
        email="vet@prueba.com",
        contraseña="VetManager2026!",
        rol="veterinario",
        telefono="+573001112233",
        direccion="Calle 1 #2-3",
        tipo_documento="CC",
        numero_documento="100000001",
    )
    datos.update(cambios)
    return admin_mod.UserCreate(**datos)


def _estalla(mensaje):
    """Regla de `bd.responder` que lanza dentro de fetchone/fetchall."""

    def _f(sql, params):
        raise RuntimeError(mensaje)

    return _f


# ============================================ POST /api/v1/admin/usuarios
@pytest.mark.parametrize("cambio,esperado", [
    ({"contraseña": ""}, "obligatoria"),
    ({"contraseña": "corta"}, "al menos 10 caracteres"),
    ({"contraseña": "todasminusculas123!"}, "mayúscula"),
    ({"contraseña": "TODOENMAYUSCULAS1!"}, "minúscula"),
    ({"contraseña": "SinNumerosEspeciales!"}, "número"),
    ({"contraseña": "SinCaracterEspecial1"}, "carácter especial"),
    ({"rol": "superadmin"}, "Rol inválido"),
    ({"rol": "administrador", "clave_admin": None}, "clave maestra"),
    ({"rol": "administrador", "clave_admin": "OTRA-CLAVE"}, "incorrecta"),
])
def test_create_usuario_validaciones_rechazan(api, bd, cambio, esperado):
    r = api.post("/api/v1/admin/usuarios", json=_datos(**cambio).model_dump())

    assert r.status_code == 400
    assert esperado in r.json()["detail"]
    # La validación falla antes de escribir nada en la BD.
    assert bd.queries("INSERT INTO usuarios") == []


def test_create_usuario_sin_correo_se_crea_activo(api, bd, monkeypatch):
    monkeypatch.setattr(admin_mod, "EMAIL_CONFIG", {"user": "", "password": "", "from": ""})

    r = api.post("/api/v1/admin/usuarios", json=_datos().model_dump())

    assert r.status_code == 201
    cuerpo = r.json()
    assert cuerpo["message"] == "Usuario creado exitosamente"
    assert cuerpo["id_usuario"] == 1
    params = bd.queries("INSERT INTO usuarios")[0][1]
    assert params[3].startswith("$pbkdf2-sha256$")  # contraseña guardada con hash
    assert params[10] == 1  # created_by = administrador que lo registra
    assert params[11] is True  # is_active sin correo de verificación
    assert params[12] is None  # sin código de verificación
    assert bd.conexion.commit.called


def test_create_usuario_email_duplicado(api, bd):
    bd.responder("FROM usuarios WHERE email = %s", [{"id_usuario": 5}])

    r = api.post("/api/v1/admin/usuarios", json=_datos().model_dump())

    assert r.status_code == 400
    assert "email ya está registrado" in r.json()["detail"]
    assert bd.queries("INSERT INTO usuarios") == []


def test_create_usuario_documento_duplicado(api, bd):
    bd.responder("WHERE numero_documento = %s", [{"id_usuario": 5}])

    r = api.post("/api/v1/admin/usuarios", json=_datos().model_dump())

    assert r.status_code == 400
    assert "número de documento" in r.json()["detail"]
    assert bd.queries("INSERT INTO usuarios") == []


def test_create_usuario_error_inesperado_hace_rollback(api, bd):
    bd.responder("FROM usuarios WHERE email = %s", _estalla("tabla rota"))

    r = api.post("/api/v1/admin/usuarios", json=_datos().model_dump())

    assert r.status_code == 500
    assert "tabla rota" in r.json()["detail"]
    bd.conexion.rollback.assert_called_once()
    assert bd.queries("INSERT INTO usuarios") == []


# ============================================= GET /api/v1/admin/usuarios
def test_get_usuarios_formatea_created_at(api, bd):
    bd.responder("WHERE rol = 'usuario'", [
        {"id_usuario": 3, "nombre": "Ana", "created_at": datetime(2026, 1, 2, 3, 4, 5)},
        {"id_usuario": 4, "nombre": "Beto", "created_at": None},
    ])

    r = api.get("/api/v1/admin/usuarios")

    assert r.status_code == 200
    filas = r.json()
    assert filas[0]["created_at"] == "2026-01-02 03:04:05"
    assert filas[1]["created_at"] is None


def test_get_usuarios_error_de_bd(api, bd):
    bd.responder("WHERE rol = 'usuario'", _estalla("sin conexión"))

    r = api.get("/api/v1/admin/usuarios")

    assert r.status_code == 500
    assert "sin conexión" in r.json()["detail"]


# ======================================= GET /api/v1/admin/usuarios/{id}
def test_get_usuario_inexistente_responde_404(api, bd):
    # La regla distingue esta consulta de la de autenticación (que también
    # contiene "FROM usuarios WHERE id_usuario").
    bd.responder("is_active, created_at", None)

    r = api.get("/api/v1/admin/usuarios/99")

    assert r.status_code == 404
    assert r.json()["detail"] == "Usuario no encontrado"


def test_get_usuario_de_otro_sin_permiso_responde_403(api, bd):
    bd.responder("is_active, created_at", {"id_usuario": 2, "created_by": 99})

    r = api.get("/api/v1/admin/usuarios/2")

    assert r.status_code == 403
    assert "permisos" in r.json()["detail"]


def test_get_usuario_formatea_su_fecha(api, bd):
    bd.responder("is_active, created_at", {
        "id_usuario": 2,
        "created_by": 1,
        "created_at": datetime(2026, 5, 4, 10, 30, 0),
    })

    r = api.get("/api/v1/admin/usuarios/2")

    assert r.status_code == 200
    assert r.json()["created_at"] == "2026-05-04 10:30:00"


def test_get_usuario_error_de_bd(api, bd):
    bd.responder("is_active, created_at", _estalla("fallo"))

    r = api.get("/api/v1/admin/usuarios/2")

    assert r.status_code == 500


# ================================================ GET /api/v1/admin/bloc
_BLOC = re.compile(r"FROM usuarios\s+ORDER BY", re.I)


def test_get_bloc_devuelve_todos_ordenados(api, bd):
    bd.responder(_BLOC, [
        {"id_usuario": 1, "rol": "administrador", "created_at": datetime(2026, 2, 3, 4, 5, 6)},
        {"id_usuario": 2, "rol": "veterinario", "created_at": None},
    ])

    r = api.get("/api/v1/admin/bloc")

    assert r.status_code == 200
    filas = r.json()
    assert len(filas) == 2
    assert filas[0]["created_at"] == "2026-02-03 04:05:06"
    assert filas[1]["created_at"] is None


def test_get_bloc_error_de_bd(api, bd):
    bd.responder(_BLOC, _estalla("fallo"))

    r = api.get("/api/v1/admin/bloc")

    assert r.status_code == 500


# =================================== PUT /api/v1/admin/usuarios/{id}
_OBJETIVO = "rol, is_active, created_by"


def test_update_usuario_inexistente_responde_404(api, bd):
    bd.responder(_OBJETIVO, None)

    r = api.put("/api/v1/admin/usuarios/99", json={"nombre": "X"})

    assert r.status_code == 404
    assert r.json()["detail"] == "Usuario no encontrado"


def test_update_usuario_de_otro_responde_403(api, bd):
    bd.responder(_OBJETIVO, {
        "id_usuario": 2, "rol": "veterinario", "is_active": 1, "created_by": 99,
    })

    r = api.put("/api/v1/admin/usuarios/2", json={"nombre": "X"})

    assert r.status_code == 403
    assert bd.queries("UPDATE usuarios SET") == []


def test_update_usuario_acepta_solicitud_de_admin_pendiente(api, bd):
    bd.responder(_OBJETIVO, {
        "id_usuario": 2, "rol": "administrador", "is_active": 0, "created_by": 99,
    })

    r = api.put("/api/v1/admin/usuarios/2", json={"nombre": "Solicitante"})

    assert r.status_code == 200
    assert "actualizado" in r.json()["message"]
    sql, params = bd.queries("UPDATE usuarios SET")[0]
    assert "nombre = %s" in sql
    assert params[-1] == 2


def test_update_usuario_rechaza_email_repetido(api, bd):
    bd.responder(_OBJETIVO, {
        "id_usuario": 1, "rol": "veterinario", "is_active": 1, "created_by": None,
    })
    bd.responder("WHERE email = %s AND id_usuario", [{"id_usuario": 7}])

    r = api.put("/api/v1/admin/usuarios/1", json={"email": "ocupado@prueba.com"})

    assert r.status_code == 400
    assert "Email ya registrado" in r.json()["detail"]
    assert bd.queries("UPDATE usuarios SET") == []


def test_update_usuario_sin_campos_no_escribe(api, bd):
    bd.responder(_OBJETIVO, {
        "id_usuario": 1, "rol": "veterinario", "is_active": 1, "created_by": None,
    })

    r = api.put("/api/v1/admin/usuarios/1", json={})

    assert r.status_code == 200
    assert r.json()["message"] == "No se enviaron campos para actualizar"
    assert bd.queries("UPDATE usuarios SET") == []


def test_update_usuario_modifica_los_campos_enviados(api, bd):
    bd.responder(_OBJETIVO, {
        "id_usuario": 1, "rol": "veterinario", "is_active": 1, "created_by": None,
    })

    r = api.put(
        "/api/v1/admin/usuarios/1",
        json={"nombre": "Renombrado", "especialidad": "Cardiología"},
    )

    assert r.status_code == 200
    assert "actualizado" in r.json()["message"]
    sql, params = bd.queries("UPDATE usuarios SET")[0]
    assert "nombre = %s" in sql
    assert "especialidad = %s" in sql
    assert params[-1] == 1
    assert bd.conexion.commit.called


def test_update_usuario_error_de_bd_hace_rollback(api, bd):
    bd.responder(_OBJETIVO, _estalla("fallo"))

    r = api.put("/api/v1/admin/usuarios/1", json={"nombre": "X"})

    assert r.status_code == 500
    bd.conexion.rollback.assert_called_once()


# =================================== DELETE /api/v1/admin/usuarios/{id}
def test_delete_usuario_inexistente_responde_404(api, bd):
    bd.responder(_OBJETIVO, None)

    r = api.delete("/api/v1/admin/usuarios/99")

    assert r.status_code == 404
    assert r.json()["detail"] == "Usuario no encontrado"


def test_delete_usuario_no_se_puede_borrar_a_si_mismo(api, bd):
    bd.responder(_OBJETIVO, {
        "id_usuario": 1, "rol": "veterinario", "is_active": 1, "created_by": None,
    })

    r = api.delete("/api/v1/admin/usuarios/1")

    assert r.status_code == 400
    assert "propia cuenta" in r.json()["detail"]
    assert bd.queries("UPDATE usuarios SET is_active") == []
    assert bd.queries("DELETE FROM usuarios") == []


def test_delete_usuario_de_otro_responde_403(api, bd):
    bd.responder(_OBJETIVO, {
        "id_usuario": 2, "rol": "veterinario", "is_active": 1, "created_by": 99,
    })

    r = api.delete("/api/v1/admin/usuarios/2")

    assert r.status_code == 403
    assert bd.queries("UPDATE usuarios SET is_active") == []


def test_delete_rechaza_solicitud_de_admin_pendiente(api, bd):
    bd.responder(_OBJETIVO, {
        "id_usuario": 2, "rol": "administrador", "is_active": 0, "created_by": 99,
    })

    r = api.delete("/api/v1/admin/usuarios/2")

    assert r.status_code == 200
    assert "rechazada" in r.json()["message"]
    assert bd.queries("DELETE FROM usuarios")


def test_delete_usuario_ya_inactivo_responde_400(api, bd):
    bd.responder(_OBJETIVO, {
        "id_usuario": 2, "rol": "veterinario", "is_active": 0, "created_by": 1,
    })

    r = api.delete("/api/v1/admin/usuarios/2")

    assert r.status_code == 400
    assert "ya está inactivo" in r.json()["detail"]
    assert bd.queries("UPDATE usuarios SET is_active") == []


def test_delete_usuario_desactiva_al_que_no_es_admin(api, bd):
    bd.responder(_OBJETIVO, {
        "id_usuario": 2, "rol": "veterinario", "is_active": 1, "created_by": 1,
    })

    r = api.delete("/api/v1/admin/usuarios/2")

    assert r.status_code == 200
    assert "desactivado" in r.json()["message"]
    sql, params = bd.queries("UPDATE usuarios SET is_active")[0]
    assert params == (2,)
    assert bd.conexion.commit.called


def test_delete_usuario_error_de_bd_hace_rollback(api, bd):
    bd.responder(_OBJETIVO, _estalla("fallo"))

    r = api.delete("/api/v1/admin/usuarios/2")

    assert r.status_code == 500
    bd.conexion.rollback.assert_called_once()


# ============================================ GET /api/v1/admin/informes
def test_informes_devuelve_el_resumen_completo(api, bd):
    # Regla amplia para todos los COUNT(*); las específicas, añadidas
    # después, tienen prioridad (LIFO).
    bd.responder("as total", {"total": 7})
    bd.responder("GROUP BY rol", [
        {"rol": "administrador", "total": 3},
        {"rol": "veterinario", "total": 2},
    ])
    bd.responder("ORDER BY ct.fecha DESC LIMIT 10", [
        {"fecha": datetime(2026, 3, 4, 5, 6), "mascota": "Firula", "estado": "programada"},
    ])

    r = api.get("/api/v1/admin/informes")

    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["total_usuarios"] == 7
    assert cuerpo["usuarios_activos"] == 7
    assert cuerpo["total_clientes"] == 7
    assert cuerpo["ingresos_totales"] == 7.0
    assert cuerpo["usuarios_por_rol"] == {"administrador": 3, "veterinario": 2}
    assert cuerpo["citas_por_mes"][0]["total"] == 7
    assert cuerpo["mascotas_por_especie"][0]["total"] == 7
    assert cuerpo["top_veterinarios"] and cuerpo["top_clientes"]
    assert cuerpo["actividad_reciente"][0]["fecha"] == "2026-03-04 05:06"


def test_informes_error_de_bd_responde_500(api, bd):
    bd.responder("as total", _estalla("sin estadísticas"))

    r = api.get("/api/v1/admin/informes")

    assert r.status_code == 500
    assert "sin estadísticas" in r.json()["detail"]


# ------------------------------------------- guardas y BD caída (directo)
def test_router_admin_deniega_a_rol_no_administrador(api, bd):
    bd.usuario["rol"] = "veterinario"

    r = api.get("/api/v1/admin/usuarios")

    assert r.status_code == 403
    assert "administrador" in r.json()["detail"]


def test_endpoints_admin_sin_bd_responde_500(monkeypatch):
    monkeypatch.setattr(admin_mod, "get_db_connection", lambda: None)
    usuario = {"id_usuario": 1}
    casos = [
        (admin_mod.create_usuario, (_datos(), usuario)),
        (admin_mod.get_usuarios, (usuario,)),
        (admin_mod.get_usuario, (5, usuario)),
        (admin_mod.get_bloc, (usuario,)),
        (admin_mod.update_usuario, (5, admin_mod.UserUpdate(nombre="X"), usuario)),
        (admin_mod.delete_usuario, (5, usuario)),
        (admin_mod.get_informes, (usuario,)),
    ]
    for funcion, args in casos:
        with pytest.raises(HTTPException) as exc:
            asyncio.run(funcion(*args))
        assert exc.value.status_code == 500, funcion.__name__
        assert "conexión" in exc.value.detail, funcion.__name__


# ============================================================ GET /
def test_raiz_informa_bd_conectada(api, bd):
    r = api.get("/")

    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["message"] == "Vet Manager API"
    assert cuerpo["status"] == "online"
    assert cuerpo["database"] == "conectada"
    assert bd.conexion.close.called


def test_raiz_informa_bd_caída(client):
    r = client.get("/")

    assert r.status_code == 200
    assert r.json()["database"] == "error"


# ================================== GET /api/servicios|consultorios|veterinarios|recepcionistas
_LISTADOS = [
    ("/api/servicios", "FROM servicios WHERE activo = TRUE", "activo = TRUE"),
    ("/api/consultorios", "FROM consultorio WHERE estado", "estado = 'activo'"),
    ("/api/veterinarios", "WHERE rol = 'veterinario'", "rol = 'veterinario'"),
    ("/api/recepcionistas", "WHERE rol = 'recepcionista'", "rol = 'recepcionista'"),
]


@pytest.mark.parametrize("ruta,patron,fragmento", _LISTADOS)
def test_listado_devuelve_sus_filas(api, bd, ruta, patron, fragmento):
    bd.responder(patron, [{"id": 1, "nombre": "X"}])

    r = api.get(ruta)

    assert r.status_code == 200
    assert r.json() == [{"id": 1, "nombre": "X"}]
    assert fragmento in bd.queries(patron)[0][0]


@pytest.mark.parametrize("ruta,patron,fragmento", _LISTADOS)
def test_listado_error_de_bd_responde_500(api, bd, ruta, patron, fragmento):
    bd.responder(patron, _estalla("fallo"))

    r = api.get(ruta)

    assert r.status_code == 500
    assert "fallo" in r.json()["detail"]


@pytest.mark.parametrize("funcion", [
    "get_servicios", "get_consultorios", "get_veterinarios", "get_recepcionistas",
])
def test_listado_sin_bd_responde_500(monkeypatch, funcion):
    monkeypatch.setattr(main_module, "get_db_connection", lambda owner=False: None)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(getattr(main_module, funcion)({"id_usuario": 1}))

    assert exc.value.status_code == 500


# ==================================================== /mascotas (alias)
# La rama de personal une cliente y mascota sin WHERE entre ellas.
_STAFF = re.compile(r"m\.id_cliente = c\.id_cliente\s+ORDER BY m\.nombre", re.I)


def test_mascotas_admin_ve_todas(api, bd):
    bd.responder(_STAFF, [{"id_mascota": 1, "nombre": "Firu"}])

    r = api.get("/mascotas")

    assert r.status_code == 200
    assert r.json() == [{"id_mascota": 1, "nombre": "Firu"}]
    sql = bd.queries(_STAFF)[0][0]
    assert "WHERE c.id_usuario" not in sql


def test_mascotas_usuario_ve_solo_las_suyas(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.usuario["id_usuario"] = 7
    bd.responder("WHERE c.id_usuario = %s", [{"id_mascota": 2, "nombre": "Mishi"}])

    r = api.get("/mascotas")

    assert r.status_code == 200
    assert r.json() == [{"id_mascota": 2, "nombre": "Mishi"}]
    sql, params = bd.queries("WHERE c.id_usuario = %s")[0]
    assert "WHERE c.id_usuario = %s" in sql
    assert params == (7,)


def test_mascotas_error_de_bd_responde_500(api, bd):
    bd.responder(_STAFF, _estalla("fallo"))

    r = api.get("/mascotas")

    assert r.status_code == 500


def test_crear_mascota_alias_registra_la_mascota(api, bd):
    bd.responder("FROM clientes WHERE id_cliente = %s", {"id_cliente": 9})

    r = api.post("/mascotas", json={"id_cliente": 9, "nombre": "Firu", "especie": "Perro"})

    assert r.status_code == 201
    cuerpo = r.json()
    assert cuerpo["id_mascota"] == 1
    assert "registrada" in cuerpo["message"]
    sql, params = bd.queries("INSERT INTO mascotas")[0]
    assert params[0] == 9  # id_cliente
    assert params[1] == 1  # id_usuario del que crea
    assert bd.conexion.commit.called


def test_crear_mascota_cliente_inexistente(api, bd):
    bd.responder("FROM clientes WHERE id_cliente = %s", None)

    r = api.post("/mascotas", json={"id_cliente": 99, "nombre": "Firu", "especie": "Perro"})

    assert r.status_code == 404
    assert bd.queries("INSERT INTO mascotas") == []


def test_crear_mascota_error_de_bd(api, bd):
    bd.responder("FROM clientes WHERE id_cliente = %s", _estalla("fallo"))

    r = api.post("/mascotas", json={"id_cliente": 9, "nombre": "Firu", "especie": "Perro"})

    assert r.status_code == 500
    bd.conexion.rollback.assert_called_once()


def test_eliminar_mascota_alias_borra_sus_dependencias(api, bd):
    bd.responder("FROM mascotas WHERE id_mascota = %s", {"id_mascota": 5, "id_usuario": 42})
    bd.responder("FROM citas WHERE id_mascota = %s", [{"id_cita": 7}])

    r = api.delete("/mascotas/5")

    assert r.status_code == 200
    assert "eliminada" in r.json()["message"]
    assert bd.queries("DELETE FROM agenda WHERE id_cita")
    assert bd.queries("DELETE FROM citas WHERE id_cita")
    assert bd.queries("DELETE FROM historial_clinico WHERE id_mascota")
    assert bd.queries("DELETE FROM mascotas WHERE id_mascota")
    assert bd.conexion.commit.called


def test_eliminar_mascota_inexistente(api, bd):
    bd.responder("FROM mascotas WHERE id_mascota = %s", None)

    r = api.delete("/mascotas/99")

    assert r.status_code == 404
    assert bd.queries("DELETE FROM mascotas") == []


def test_eliminar_mascota_de_otro_usuario_responde_403(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.usuario["id_usuario"] = 1
    bd.responder("FROM mascotas WHERE id_mascota = %s", {"id_mascota": 5, "id_usuario": 42})

    r = api.delete("/mascotas/5")

    assert r.status_code == 403
    assert bd.queries("DELETE FROM mascotas") == []


def test_eliminar_mascota_error_de_bd(api, bd):
    bd.responder("FROM mascotas WHERE id_mascota = %s", _estalla("fallo"))

    r = api.delete("/mascotas/5")

    assert r.status_code == 500
    bd.conexion.rollback.assert_called_once()


def test_mascotas_endpoints_sin_bd_responde_500(monkeypatch):
    monkeypatch.setattr(main_module, "get_db_connection", lambda owner=False: None)
    usuario = {"id_usuario": 1, "rol": "usuario"}
    mascota = main_module.MascotaCreate(id_cliente=1, nombre="Firu", especie="Perro")

    with pytest.raises(HTTPException) as exc:
        asyncio.run(main_module.get_mascotas(usuario))
    assert exc.value.status_code == 500

    with pytest.raises(HTTPException) as exc:
        asyncio.run(main_module.create_mascota(mascota, usuario))
    assert exc.value.status_code == 500

    with pytest.raises(HTTPException) as exc:
        asyncio.run(main_module.delete_mascota(5, usuario))
    assert exc.value.status_code == 500


# ================================================== semillas del arranque
def test_seed_servicios_omite_los_que_ya_existen(monkeypatch):
    conexion = MagicMock()
    cursor = conexion.cursor.return_value
    cursor.fetchone.return_value = (3,)
    monkeypatch.setattr(main_module, "get_db_connection", lambda owner=False: conexion)

    main_module.seed_servicios()

    inserts = [c for c in cursor.execute.call_args_list if "INSERT INTO servicios" in str(c)]
    assert inserts == []
    conexion.commit.assert_not_called()
    conexion.close.assert_called_once()


def test_seed_servicios_si_falla_no_rompe_el_arranque(monkeypatch):
    conexion = MagicMock()
    cursor = conexion.cursor.return_value
    cursor.execute.side_effect = RuntimeError("sin tabla servicios")
    monkeypatch.setattr(main_module, "get_db_connection", lambda owner=False: conexion)

    main_module.seed_servicios()  # el aviso no debe propagarse

    conexion.commit.assert_not_called()
    conexion.close.assert_called_once()


def test_seed_medicamentos_si_falla_no_rompe_el_arranque(monkeypatch):
    conexion = MagicMock()
    cursor = conexion.cursor.return_value
    cursor.execute.side_effect = RuntimeError("sin tabla medicamentos")
    monkeypatch.setattr(main_module, "get_db_connection", lambda owner=False: conexion)

    main_module.seed_medicamentos()  # el aviso no debe propagarse

    conexion.commit.assert_not_called()
    conexion.close.assert_called_once()


def test_aplicar_schema_base_ignora_sentencias_que_fallan(monkeypatch):
    conexion = MagicMock()
    cursor = conexion.cursor.return_value
    cursor.fetchone.return_value = (0,)  # BD vacía: hay que aplicar el DDL

    def ejecutar(sql, *args, **kwargs):
        if "CREATE TABLE citas" in sql:
            raise RuntimeError("tabla ya existe")

    cursor.execute.side_effect = ejecutar
    monkeypatch.setattr(main_module, "get_db_connection", lambda owner=False: conexion)

    schema = MagicMock()
    schema.read_text.return_value = (
        "-- comentario\n"
        "CREATE TABLE usuarios (id INT);\n"
        "CREATE TABLE citas (id INT);\n"
    )
    monkeypatch.setattr(main_module, "RUTA_SCHEMA_BASE", schema)

    main_module.aplicar_schema_base()

    # Comprobación + dos CREATE; el fallo de "citas" se salta sin abortar.
    assert cursor.execute.call_count == 3
    conexion.commit.assert_called_once()
    conexion.close.assert_called_once()


# ================================================== migraciones del arranque
@pytest.mark.parametrize("nombre", [
    "migrate_usuarios_table",
    "migrate_clientes_table",
    "migrate_citas_table",
    "migrate_facturas_tables",
    "migrate_facturas_pago",
    "migrate_medicamentos_asignados",
    "migrate_veterinario_horarios",
    "migrate_roles",
    "migrate_admin_columns",
])
def test_migraciones_tragan_los_errores_de_ddl(monkeypatch, nombre):
    """Cada ALTER/CREATE que ya existe se salta sin romper el arranque."""
    conexion = MagicMock()
    cursor = conexion.cursor.return_value
    cursor.execute.side_effect = RuntimeError("Duplicate column name")
    monkeypatch.setattr(main_module, "get_db_connection", lambda owner=False: conexion)

    assert getattr(main_module, nombre)() is None

    assert cursor.execute.call_count >= 1
    conexion.close.assert_called_once()


def test_hash_existing_passwords_convierte_las_planas(monkeypatch):
    conexion = MagicMock()
    cursor = conexion.cursor.return_value
    cursor.fetchall.return_value = [
        {"id_usuario": 1, "contrasea": "claveplana"},
        {"id_usuario": 2, "contrasea": "$pbkdf2-sha256$ya-convertida"},
    ]
    monkeypatch.setattr(main_module, "get_db_connection", lambda owner=False: conexion)

    main_module.hash_existing_passwords()

    updates = [
        c for c in cursor.execute.call_args_list
        if "UPDATE usuarios SET contrasea" in str(c)
    ]
    assert len(updates) == 1  # solo la contraseña en texto plano
    assert updates[0].args[1][1] == 1
    assert updates[0].args[1][0].startswith("$pbkdf2-sha256$")
    conexion.commit.assert_called_once()
    conexion.close.assert_called_once()


def test_hash_existing_passwords_tolerancia_error(monkeypatch):
    conexion = MagicMock()
    cursor = conexion.cursor.return_value
    cursor.fetchall.side_effect = RuntimeError("tabla rota")
    monkeypatch.setattr(main_module, "get_db_connection", lambda owner=False: conexion)

    main_module.hash_existing_passwords()  # el aviso no debe propagarse

    conexion.commit.assert_not_called()
    conexion.close.assert_called_once()
