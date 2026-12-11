"""Cobertura de notificaciones, fotos de perfil, medicamentos, estadísticas
y endpoints de datos (/data/vista, /data/procedimiento, /users, /api/stats).

Todos los tests usan los fixtures `api` (cliente autenticado) y `bd` (BD
simulada) definidos en conftest.py.
"""
import base64
import re

import pytest


# ------------------------------------------------------------------ helpers
class _Resultado:
    """Resultado simulado de un procedimiento almacenado (callproc)."""

    def __init__(self, filas):
        self._filas = filas

    def fetchall(self):
        return list(self._filas)


def _preparar_sp(bd, filas):
    """Adjunta callproc/stored_results al cursor simulado de la BD."""
    cursor = bd.conexion.cursor.return_value
    cursor.callproc = lambda *a, **k: None
    cursor.stored_results = lambda: [_Resultado(filas)]
    return cursor


def _fallo(sql, params):
    """Regla de respuesta que lanza un error (simula fallo de BD)."""
    raise RuntimeError("fallo simulado")


def _total_stats(sql, params):
    """Devuelve el recuento que toca según el SQL de COUNT(*)."""
    plano = " ".join(sql.split())
    if "COUNT(DISTINCT" in plano:
        return {"total": 13}
    if "FROM clientes" in plano:
        return {"total": 11}
    if "FROM mascotas" in plano:
        return {"total": 12}
    if "FROM servicios" in plano:
        return {"total": 14}
    if "FROM usuarios" in plano:
        return {"total": 15}
    if "MONTH(fecha)" in plano:
        return {"total": 16}
    if "fecha" in plano:
        return {"total": 17}
    if "realizada" in plano:
        return {"total": 18}
    if "cancelada" in plano:
        return {"total": 19}
    if "programada" in plano:
        return {"total": 20}
    return {"total": 21}


# ------------------------------------------------------- GET /data/vista
def test_vista_admin_ve_todo_y_convierte_peso(api, bd):
    bd.responder(
        re.compile(r"FROM vista_mascotas_clientes\s*$"),
        [{"id_mascota": 1, "mascota_nombre": "Firulais", "peso": 5}],
    )

    r = api.get("/data/vista")

    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["success"] is True
    assert cuerpo["total"] == 1
    assert cuerpo["data"][0]["peso"] == 5.0
    assert isinstance(cuerpo["data"][0]["peso"], float)
    assert bd.queries("CREATE OR REPLACE VIEW vista_mascotas_clientes")
    sqls = bd.queries("FROM vista_mascotas_clientes")
    assert len(sqls) == 1
    assert "WHERE id_usuario" not in sqls[0][0]


def test_vista_no_admin_solo_sus_mascotas(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 7
    bd.responder(
        "vista_mascotas_clientes WHERE",
        [{"id_mascota": 2, "mascota_nombre": "Mia", "peso": None}],
    )

    r = api.get("/data/vista")

    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["total"] == 1
    # peso None no es numérico: se queda tal cual
    assert cuerpo["data"][0]["peso"] is None
    sql, params = bd.queries("vista_mascotas_clientes WHERE")[0]
    assert "WHERE id_usuario = %s" in sql
    assert params == (7,)


def test_vista_fallo_de_bd_devuelve_500(api, bd):
    bd.responder(re.compile(r"FROM vista_mascotas_clientes\s*$"), _fallo)

    r = api.get("/data/vista")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ------------------------------------------- GET /data/procedimiento
def test_procedimiento_admin_recibe_todo(api, bd):
    _preparar_sp(
        bd,
        [{"id_cita": 1, "estado": "programada"}, {"id_cita": 2, "estado": "realizada"}],
    )

    r = api.get("/data/procedimiento")

    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["success"] is True
    assert cuerpo["total"] == 2
    assert [f["id_cita"] for f in cuerpo["data"]] == [1, 2]
    assert bd.queries("DROP PROCEDURE IF EXISTS sp_citas_activas")
    assert bd.queries("sp_citas_activas")
    # El admin no aplica filtro por usuario
    assert bd.queries("SELECT id_cita FROM citas") == []


def test_procedimiento_vet_filtra_sus_citas(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 7
    _preparar_sp(bd, [{"id_cita": 1}, {"id_cita": 9}])
    bd.responder("FROM citas WHERE id_usuario_vet", [{"id_cita": 1}, {"id_cita": 2}])

    r = api.get("/data/procedimiento")

    assert r.status_code == 200
    assert [f["id_cita"] for f in r.json()["data"]] == [1]
    sql, params = bd.queries("FROM citas WHERE id_usuario_vet")[0]
    assert params == (7,)


def test_procedimiento_usuario_filtra_sus_citas(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.usuario["id_usuario"] = 42
    _preparar_sp(bd, [{"id_cita": 5}, {"id_cita": 6}])
    bd.responder("FROM citas WHERE id_usuario = %s", [{"id_cita": 5}])

    r = api.get("/data/procedimiento")

    assert r.status_code == 200
    assert [f["id_cita"] for f in r.json()["data"]] == [5]
    sql, params = bd.queries("FROM citas WHERE id_usuario = %s")[0]
    assert params == (42,)


def test_procedimiento_usa_sp_existente_si_no_puede_recrear(api, bd):
    # commit() lanza -> rama create_error (no tiene permisos de CREATE ROUTINE)
    bd.conexion.commit.side_effect = Exception("sin permisos SUPER")
    _preparar_sp(bd, [{"id_cita": 1}])

    r = api.get("/data/procedimiento")

    assert r.status_code == 200
    assert r.json()["total"] == 1
    assert bd.queries("DROP PROCEDURE IF EXISTS sp_citas_activas")


def test_procedimiento_sin_callproc_devuelve_500(api, bd):
    # Sin callproc simulado -> AttributeError -> rama except -> 500
    r = api.get("/data/procedimiento")

    assert r.status_code == 500
    assert "callproc" in r.json()["detail"]


# ----------------------------------------------------------- GET /users
def test_users_admin_lista_todos(api, bd):
    filas = [
        {
            "id_usuario": 1,
            "nombre": "UAT",
            "apellido": "Tester",
            "email": "uat@example.com",
            "rol": "administrador",
            "is_active": 1,
        },
        {
            "id_usuario": 2,
            "nombre": "Vet",
            "apellido": "Prueba",
            "email": "vet@example.com",
            "rol": "veterinario",
            "is_active": 1,
        },
    ]
    bd.responder(re.compile(r"FROM usuarios\s*$"), filas)

    r = api.get("/users")

    assert r.status_code == 200
    assert r.json() == filas


def test_users_requiere_rol_administrador(api, bd):
    bd.usuario["rol"] = "veterinario"

    r = api.get("/users")

    assert r.status_code == 403
    assert "administrador" in r.json()["detail"]


# ------------------------------------------------------- GET /api/stats
def test_stats_admin_globales(api, bd):
    bd.responder("COUNT(", _total_stats)

    r = api.get("/api/stats")

    assert r.status_code == 200
    assert r.json() == {
        "clientes": 11,
        "mascotas": 12,
        "citas": 21,
        "citas_pendientes": 20,
        "citas_hoy": 17,
        "citas_mes": 16,
        "citas_realizadas": 18,
        "citas_canceladas": 19,
        "servicios": 14,
        "usuarios": 15,
    }
    # El admin cuenta sin filtro de usuario
    assert bd.queries("FROM clientes WHERE id_usuario") == []


def test_stats_vet_solo_lo_suyo(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 7
    bd.responder("COUNT(", _total_stats)

    r = api.get("/api/stats")

    assert r.status_code == 200, r.text
    assert r.json() == {
        "clientes": 11,
        "mascotas": 13,  # se sobrescribe con COUNT(DISTINCT mascotas del vet)
        "citas": 21,
        "citas_pendientes": 20,
        "citas_hoy": 17,
        "citas_mes": 16,
        "citas_realizadas": 18,
        "citas_canceladas": 19,
        "servicios": 14,
        "usuarios": 15,
    }
    sql, params = bd.queries("FROM clientes WHERE id_usuario")[0]
    assert params == (7,)
    vet_sqls = bd.queries("id_usuario_vet = %s")
    assert vet_sqls
    assert all(p == (7,) for _, p in vet_sqls)


def test_stats_usuario_solo_lo_que_el_creo(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.usuario["id_usuario"] = 42
    bd.responder("COUNT(", _total_stats)

    r = api.get("/api/stats")

    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo == {
        "clientes": 11,
        "mascotas": 12,
        "citas": 21,
        "citas_pendientes": 20,
        "citas_hoy": 17,
        "servicios": 14,
        "usuarios": 15,
    }
    # La rama "usuario normal" no calcula mes/realizadas/canceladas
    assert "citas_mes" not in cuerpo
    assert "citas_realizadas" not in cuerpo
    assert "citas_canceladas" not in cuerpo
    sql, params = bd.queries("FROM citas WHERE id_usuario = %s")[0]
    assert params == (42,)


def test_stats_fallo_de_bd_devuelve_500(api, bd):
    bd.responder("COUNT(", _fallo)

    r = api.get("/api/stats")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# -------------------------------------------------- GET /api/notificaciones
def test_notificaciones_lista(api, bd):
    filas = [
        {
            "id_notificacion": 1,
            "titulo": "Cita hoy",
            "mensaje": "Firulais a las 10",
            "tipo": "info",
            "leida": 0,
            "enlace": "/api/citas/1",
            "fecha": "2026-12-11 09:00",
        }
    ]
    bd.responder("FROM notificaciones", filas)

    r = api.get("/api/notificaciones")

    assert r.status_code == 200
    assert r.json() == {"success": True, "data": filas}
    sql, params = bd.queries("FROM notificaciones")[0]
    assert params == (1,)
    assert "LIMIT 50" in sql


def test_notificaciones_fallo_de_bd_devuelve_500(api, bd):
    bd.responder("FROM notificaciones", _fallo)

    r = api.get("/api/notificaciones")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ------------------------------------------ GET /api/notificaciones/no-leidas
def test_notificaciones_no_leidas(api, bd):
    bd.responder("leida = FALSE", {"total": 3})

    r = api.get("/api/notificaciones/no-leidas")

    assert r.status_code == 200
    assert r.json() == {"success": True, "total": 3}
    sql, params = bd.queries("leida = FALSE")[0]
    assert params == (1,)


def test_notificaciones_no_leidas_fallo_de_bd(api, bd):
    bd.responder("leida = FALSE", _fallo)

    r = api.get("/api/notificaciones/no-leidas")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ----------------------------------------------- PUT/DELETE notificaciones
def test_marcar_notificacion_leida(api, bd):
    r = api.put("/api/notificaciones/3/leer")

    assert r.status_code == 200
    assert "leida" in r.json()["message"].lower()
    sql, params = bd.queries("UPDATE notificaciones SET leida = TRUE WHERE id_notificacion")[0]
    assert params == (3, 1)
    bd.conexion.commit.assert_called()


def test_marcar_todas_leidas(api, bd):
    r = api.put("/api/notificaciones/leer-todas")

    assert r.status_code == 200
    assert "Todas" in r.json()["message"]
    sql, params = bd.queries("UPDATE notificaciones SET leida = TRUE WHERE id_usuario")[0]
    assert params == (1,)
    bd.conexion.commit.assert_called()


def test_eliminar_notificacion(api, bd):
    r = api.delete("/api/notificaciones/7")

    assert r.status_code == 200
    assert r.json()["message"] == "Notificacion eliminada"
    sql, params = bd.queries("DELETE FROM notificaciones")[0]
    assert params == (7, 1)
    bd.conexion.commit.assert_called()


@pytest.mark.parametrize(
    "metodo,url",
    [
        ("put", "/api/notificaciones/3/leer"),
        ("put", "/api/notificaciones/leer-todas"),
        ("delete", "/api/notificaciones/3"),
    ],
)
def test_notificaciones_fallo_de_commit(api, bd, metodo, url):
    bd.conexion.commit.side_effect = Exception("fallo de commit")

    r = getattr(api, metodo)(url)

    assert r.status_code == 500
    assert "fallo de commit" in r.json()["detail"]


# ------------------------------------------------------- GET /api/usuarios/{id}/foto
def test_foto_get_codifica_en_base64(api, bd):
    bd.responder(
        "SELECT foto_perfil FROM usuarios WHERE id_usuario",
        {"foto_perfil": b"imagen-binaria"},
    )

    r = api.get("/api/usuarios/9/foto")

    assert r.status_code == 200
    assert r.json()["foto"] == base64.b64encode(b"imagen-binaria").decode("utf-8")
    assert bd.queries("SELECT foto_perfil")[0][1] == (9,)


@pytest.mark.parametrize(
    "fila",
    [None, {"foto_perfil": None}],
    ids=["sin_fila", "foto_nula"],
)
def test_foto_get_ausente_devuelve_none(api, bd, fila):
    bd.responder("SELECT foto_perfil FROM usuarios WHERE id_usuario", fila)

    r = api.get("/api/usuarios/9/foto")

    assert r.status_code == 200
    assert r.json() == {"foto": None}


def test_foto_get_fallo_de_bd(api, bd):
    bd.responder("SELECT foto_perfil", _fallo)

    r = api.get("/api/usuarios/1/foto")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ------------------------------------------------------- PUT /api/usuarios/{id}/foto
def test_foto_put_guarda_base64(api, bd):
    esperado = base64.b64encode(b"nueva-imagen").decode("utf-8")

    r = api.put("/api/usuarios/1/foto", json={"foto": esperado})

    assert r.status_code == 200
    assert r.json()["message"] == "Foto de perfil actualizada"
    sql, params = bd.queries("UPDATE usuarios SET foto_perfil = %s")[0]
    assert params == (b"nueva-imagen", 1)
    bd.conexion.commit.assert_called()


def test_foto_put_vacia_guarda_null(api, bd):
    r = api.put("/api/usuarios/1/foto", json={"foto": ""})

    assert r.status_code == 200
    sql, params = bd.queries("UPDATE usuarios SET foto_perfil = %s")[0]
    assert params == (None, 1)


def test_foto_put_prohibido_si_no_es_suya(api, bd):
    bd.usuario["rol"] = "veterinario"

    r = api.put("/api/usuarios/99/foto", json={"foto": ""})

    assert r.status_code == 403
    assert r.json()["detail"] == "Sin permisos"


def test_foto_put_requiere_campo_foto(api, bd):
    r = api.put("/api/usuarios/1/foto", json={})

    assert r.status_code == 400
    assert "foto" in r.json()["detail"]
    assert bd.queries("UPDATE usuarios SET foto_perfil") == []


def test_foto_put_base64_invalido_hace_rollback(api, bd):
    r = api.put("/api/usuarios/1/foto", json={"foto": "AAAAA"})

    assert r.status_code == 500
    bd.conexion.rollback.assert_called()


# ---------------------------------------------------- DELETE /api/usuarios/{id}/foto
def test_foto_delete(api, bd):
    r = api.delete("/api/usuarios/1/foto")

    assert r.status_code == 200
    assert r.json()["message"] == "Foto eliminada"
    sql, params = bd.queries("SET foto_perfil = NULL")[0]
    assert params == (1,)
    bd.conexion.commit.assert_called()


def test_foto_delete_prohibido_si_no_es_suya(api, bd):
    bd.usuario["rol"] = "recepcionista"

    r = api.delete("/api/usuarios/99/foto")

    assert r.status_code == 403
    assert r.json()["detail"] == "Sin permisos"


def test_foto_delete_fallo_de_commit(api, bd):
    bd.conexion.commit.side_effect = Exception("fallo de commit")

    r = api.delete("/api/usuarios/1/foto")

    assert r.status_code == 500
    assert "fallo de commit" in r.json()["detail"]
    bd.conexion.rollback.assert_called()


# --------------------------------------------------------- GET /api/medicamentos
@pytest.mark.parametrize("rol", ["administrador", "veterinario", "recepcionista"])
def test_medicamentos_catalogo_para_personal(api, bd, rol):
    bd.usuario["rol"] = rol
    filas = [{"id_medicamento": 1, "nombre": "Amoxicilina", "stock": 5}]
    bd.responder("FROM medicamentos WHERE stock > 0", filas)

    r = api.get("/api/medicamentos")

    assert r.status_code == 200
    assert r.json() == filas


def test_medicamentos_catalogo_prohibido_para_usuario(api, bd):
    bd.usuario["rol"] = "usuario"

    r = api.get("/api/medicamentos")

    assert r.status_code == 403
    assert r.json()["detail"] == "Sin permisos"


def test_medicamentos_catalogo_fallo_de_bd(api, bd):
    bd.responder("FROM medicamentos WHERE stock > 0", _fallo)

    r = api.get("/api/medicamentos")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ------------------------------------------------- GET /api/admin/medicamentos
def test_admin_lista_todos_los_medicamentos(api, bd):
    filas = [
        {"id_medicamento": 1, "nombre": "Amoxicilina", "stock": 5},
        {"id_medicamento": 2, "nombre": "Ibuprofeno", "stock": 0},
    ]
    bd.responder("FROM medicamentos ORDER BY nombre", filas)

    r = api.get("/api/admin/medicamentos")

    assert r.status_code == 200
    # El listado de admin no filtra por stock
    assert r.json() == filas
    sql = bd.queries("FROM medicamentos ORDER BY nombre")[0][0]
    assert "stock > 0" not in sql


def test_admin_lista_medicamentos_prohibido(api, bd):
    bd.usuario["rol"] = "veterinario"

    r = api.get("/api/admin/medicamentos")

    assert r.status_code == 403


def test_admin_lista_medicamentos_fallo_de_bd(api, bd):
    bd.responder("FROM medicamentos ORDER BY nombre", _fallo)

    r = api.get("/api/admin/medicamentos")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ------------------------------------------- POST/PUT/DELETE /api/admin/medicamentos
def test_admin_crea_medicamento(api, bd):
    r = api.post(
        "/api/admin/medicamentos",
        json={"nombre": "Amoxicilina", "precio": 12.5, "stock": 3},
    )

    assert r.status_code == 201
    assert r.json() == {"message": "Medicamento creado", "id": 1}
    sql, params = bd.queries("INSERT INTO medicamentos")[0]
    assert params == ("Amoxicilina", "", "", 12.5, 3)
    bd.conexion.commit.assert_called()


def test_admin_crea_medicamento_sin_nombre(api, bd):
    r = api.post("/api/admin/medicamentos", json={"precio": 10})

    assert r.status_code == 400
    assert r.json()["detail"] == "Campo requerido: nombre"
    assert bd.queries("INSERT INTO medicamentos") == []


def test_admin_crea_medicamento_precio_vacio(api, bd):
    r = api.post("/api/admin/medicamentos", json={"nombre": "X", "precio": ""})

    assert r.status_code == 400
    assert r.json()["detail"] == "Campo requerido: precio"
    assert bd.queries("INSERT INTO medicamentos") == []


def test_admin_crea_medicamento_fallo_de_commit(api, bd):
    bd.conexion.commit.side_effect = Exception("fallo de commit")

    r = api.post("/api/admin/medicamentos", json={"nombre": "X", "precio": 1})

    assert r.status_code == 500
    assert "fallo de commit" in r.json()["detail"]
    bd.conexion.rollback.assert_called()


def test_admin_actualiza_medicamento(api, bd):
    bd.responder(
        "SELECT id_medicamento FROM medicamentos WHERE id_medicamento",
        {"id_medicamento": 4},
    )

    r = api.put(
        "/api/admin/medicamentos/4",
        json={"nombre": "Ibuprofeno", "precio": 9},
    )

    assert r.status_code == 200
    assert r.json()["message"] == "Medicamento actualizado"
    sql, params = bd.queries("UPDATE medicamentos SET")[0]
    assert "nombre = %s" in sql
    assert "precio = %s" in sql
    assert params == ["Ibuprofeno", 9, 4]
    bd.conexion.commit.assert_called()


def test_admin_actualiza_medicamento_inexistente(api, bd):
    bd.responder("SELECT id_medicamento FROM medicamentos WHERE id_medicamento", None)

    r = api.put("/api/admin/medicamentos/99", json={"nombre": "X"})

    assert r.status_code == 404
    assert r.json()["detail"] == "Medicamento no encontrado"
    assert bd.queries("UPDATE medicamentos SET") == []


def test_admin_actualiza_medicamento_sin_campos(api, bd):
    bd.responder(
        "SELECT id_medicamento FROM medicamentos WHERE id_medicamento",
        {"id_medicamento": 4},
    )

    r = api.put("/api/admin/medicamentos/4", json={})

    assert r.status_code == 400
    assert r.json()["detail"] == "Sin campos para actualizar"
    assert bd.queries("UPDATE medicamentos SET") == []


def test_admin_actualiza_medicamento_fallo_de_commit(api, bd):
    bd.responder(
        "SELECT id_medicamento FROM medicamentos WHERE id_medicamento",
        {"id_medicamento": 4},
    )
    bd.conexion.commit.side_effect = Exception("fallo de commit")

    r = api.put("/api/admin/medicamentos/4", json={"nombre": "X"})

    assert r.status_code == 500
    assert "fallo de commit" in r.json()["detail"]
    bd.conexion.rollback.assert_called()


def test_admin_elimina_medicamento(api, bd):
    r = api.delete("/api/admin/medicamentos/4")

    assert r.status_code == 200
    assert r.json()["message"] == "Medicamento eliminado"
    sql, params = bd.queries("DELETE FROM medicamentos")[0]
    assert params == (4,)
    bd.conexion.commit.assert_called()


def test_admin_elimina_medicamento_inexistente(api, bd):
    bd.conexion.cursor.return_value.rowcount = 0

    r = api.delete("/api/admin/medicamentos/99")

    assert r.status_code == 404
    assert r.json()["detail"] == "Medicamento no encontrado"


def test_admin_elimina_medicamento_fallo_de_commit(api, bd):
    bd.conexion.commit.side_effect = Exception("fallo de commit")

    r = api.delete("/api/admin/medicamentos/4")

    assert r.status_code == 500
    assert "fallo de commit" in r.json()["detail"]
    bd.conexion.rollback.assert_called()


@pytest.mark.parametrize(
    "metodo,url,kwargs",
    [
        ("get", "/api/admin/medicamentos", {}),
        (
            "post",
            "/api/admin/medicamentos",
            {"json": {"nombre": "X", "precio": 1}},
        ),
        ("put", "/api/admin/medicamentos/4", {"json": {"nombre": "X"}}),
        ("delete", "/api/admin/medicamentos/4", {}),
    ],
)
def test_admin_medicamentos_prohibido_si_no_es_admin(api, bd, metodo, url, kwargs):
    bd.usuario["rol"] = "recepcionista"

    r = getattr(api, metodo)(url, **kwargs)

    assert r.status_code == 403
    assert r.json()["detail"] == "Sin permisos"
    assert bd.queries("medicamentos") == []


# --------------------------------------- Sin conexión a BD (500 en el endpoint)
@pytest.mark.parametrize(
    "metodo,url,kwargs",
    [
        ("get", "/data/vista", {}),
        ("get", "/data/procedimiento", {}),
        ("get", "/users", {}),
        ("get", "/api/stats", {}),
        ("get", "/api/notificaciones", {}),
        ("get", "/api/notificaciones/no-leidas", {}),
        ("put", "/api/notificaciones/3/leer", {}),
        ("put", "/api/notificaciones/leer-todas", {}),
        ("delete", "/api/notificaciones/3", {}),
        ("get", "/api/usuarios/1/foto", {}),
        ("put", "/api/usuarios/1/foto", {"json": {"foto": ""}}),
        ("delete", "/api/usuarios/1/foto", {}),
        ("get", "/api/medicamentos", {}),
        ("get", "/api/admin/medicamentos", {}),
        ("post", "/api/admin/medicamentos", {"json": {"nombre": "X", "precio": 1}}),
        ("put", "/api/admin/medicamentos/4", {"json": {"nombre": "X"}}),
        ("delete", "/api/admin/medicamentos/4", {}),
    ],
)
def test_endpoint_sin_conexion_devuelve_500(api, monkeypatch, metodo, url, kwargs):
    """La autenticación sigue funcionando (bd.conexion) pero el endpoint no."""
    import app.main as main_module

    monkeypatch.setattr(main_module, "get_db_connection", lambda: None)

    r = getattr(api, metodo)(url, **kwargs)

    assert r.status_code == 500
    assert "Error" in r.json()["detail"]
