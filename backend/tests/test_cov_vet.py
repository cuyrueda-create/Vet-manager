"""Cobertura de los endpoints del veterinario en app/main.py.

Tramo 2311-2579:  GET/POST /api/vet/mascotas, /api/vet/historial,
                  /api/vet/citas-hoy, /api/vet/consulta.
Tramo 4799-5126:  medicamentos del historial, veterinario de la mascota,
                  medicamentos de la mascota, veterinarios disponibles,
                  disponibilidad y horarios.
"""
from datetime import date, datetime, time, timedelta


def _explota(sql, params):
    """Regla de BD que simula un fallo de MySQL (fetchone/fetchall)."""
    raise RuntimeError("boom")


_CITA_OK = {
    "id_cita": 9,
    "id_mascota": 5,
    "id_usuario_vet": 1,
    "fecha": "2026-12-11",
    "hora": "09:00",
    "estado": "programada",
    "mascota_nombre": "Firu",
    "servicio_nombre": "Consulta",
    "vet_nombre": "Ana",
    "vet_apellido": "Perez",
}


# ------------------------------------------------------- GET /api/vet/mascotas
def test_vet_mascotas_lista_las_que_atendio(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 7
    bd.responder("from mascotas m", [
        {"id_mascota": 1, "nombre": "Firu", "especie": "Perro", "cliente_nombre": "Ana"}
    ])

    r = api.get("/api/vet/mascotas")

    assert r.status_code == 200
    assert r.json()[0]["nombre"] == "Firu"
    sql, params = bd.queries("from mascotas m")[0]
    assert "WHERE c.id_usuario_vet = %s" in sql
    assert "DISTINCT" in sql
    assert params == (7,)


def test_vet_mascotas_rol_administrador_da_403(api, bd):
    # require_veterinario deja pasar al admin, pero la ruta exige rol veterinario.
    r = api.get("/api/vet/mascotas")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo los veterinarios pueden usar esta ruta"
    assert bd.queries("from mascotas m") == []


def test_vet_mascotas_sin_conexion(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.conexion = None

    r = api.get("/api/vet/mascotas")

    assert r.status_code == 500


def test_vet_mascotas_error_bd(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("from mascotas m", _explota)

    r = api.get("/api/vet/mascotas")

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]


# ------------------------------------------- GET /api/vet/historial/{mascota_id}
def test_vet_historial_ok(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("from mascotas where id_mascota", {"id_mascota": 5, "nombre": "Firu"})
    bd.responder("count(*) as total", {"total": 1})
    bd.responder("historial_clinico h", [
        {"id_historial": 1, "diagnostico": "gripe", "fecha": "2026-12-01 10:00",
         "cita_fecha": date(2026, 12, 1)},
        {"id_historial": 2, "diagnostico": "control", "fecha": "2026-11-01 09:00",
         "cita_fecha": None},
    ])

    r = api.get("/api/vet/historial/5")

    assert r.status_code == 200
    body = r.json()
    assert body["mascota"] == {"id_mascota": 5, "nombre": "Firu"}
    assert len(body["historial"]) == 2
    # cita_fecha se convierte a str; sin cita se queda en None.
    assert body["historial"][0]["cita_fecha"] == "2026-12-01"
    assert body["historial"][1]["cita_fecha"] is None
    assert bd.queries("count(*) as total")[0][1] == (5, 1)


def test_vet_historial_mascota_inexistente_404(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("from mascotas where id_mascota", None)

    r = api.get("/api/vet/historial/999")

    assert r.status_code == 404
    assert r.json()["detail"] == "Mascota no encontrada"
    assert bd.queries("count(*) as total") == []


def test_vet_historial_sin_citas_con_la_mascota_403(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("from mascotas where id_mascota", {"id_mascota": 5, "nombre": "Firu"})
    bd.responder("count(*) as total", {"total": 0})

    r = api.get("/api/vet/historial/5")

    assert r.status_code == 403
    assert r.json()["detail"] == "No tienes citas con esta mascota"
    assert bd.queries("historial_clinico h") == []


def test_vet_historial_rol_administrador_da_403(api, bd):
    r = api.get("/api/vet/historial/5")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo los veterinarios pueden usar esta ruta"
    assert bd.queries("from mascotas where id_mascota") == []


def test_vet_historial_sin_conexion(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.conexion = None

    r = api.get("/api/vet/historial/5")

    assert r.status_code == 500


def test_vet_historial_error_bd(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("from mascotas where id_mascota", _explota)

    r = api.get("/api/vet/historial/5")

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]


# --------------------------------------------- POST /api/vet/historial (201)
def test_crear_historial_ok(api, bd):
    bd.usuario["rol"] = "veterinario"
    data = {"id_mascota": 5, "diagnostico": "  gripe  ", "tratamiento": "reposo",
            "observaciones": "ok", "id_cita": 3}

    r = api.post("/api/vet/historial", json=data)

    assert r.status_code == 201
    body = r.json()
    assert body["message"] == "Historial clínico registrado"
    assert body["id_historial"] == 1
    sql, params = bd.queries("insert into historial_clinico")[0]
    assert "INSERT INTO historial_clinico" in sql
    # diagnóstico/tratamiento recortados; el usuario logueado va en id_usuario
    assert params == (5, 1, 3, "gripe", "reposo", "ok")
    assert bd.conexion.commit.called


def test_crear_historial_sin_id_mascota_400(api, bd):
    bd.usuario["rol"] = "veterinario"

    r = api.post("/api/vet/historial", json={"diagnostico": "gripe"})

    assert r.status_code == 400
    assert r.json()["detail"] == "id_mascota es requerido"
    assert bd.queries("insert into historial_clinico") == []


def test_crear_historial_sin_diagnostico_ni_tratamiento_400(api, bd):
    bd.usuario["rol"] = "veterinario"

    r = api.post("/api/vet/historial", json={"id_mascota": 5, "diagnostico": "   "})

    assert r.status_code == 400
    assert r.json()["detail"] == "Debes ingresar al menos diagnóstico o tratamiento"
    assert bd.queries("insert into historial_clinico") == []


def test_crear_historial_rol_administrador_da_403(api, bd):
    r = api.post("/api/vet/historial", json={"id_mascota": 5, "diagnostico": "gripe"})

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo los veterinarios pueden usar esta ruta"
    assert bd.queries("insert into historial_clinico") == []


def test_crear_historial_error_bd_hace_rollback(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.conexion.commit.side_effect = RuntimeError("commit roto")

    r = api.post("/api/vet/historial", json={"id_mascota": 5, "diagnostico": "gripe"})

    assert r.status_code == 500
    assert "commit roto" in r.json()["detail"]
    assert bd.conexion.rollback.called


def test_crear_historial_sin_conexion(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.conexion = None

    r = api.post("/api/vet/historial", json={"id_mascota": 5, "diagnostico": "gripe"})

    assert r.status_code == 500


# --------------------------------------------------- GET /api/vet/citas-hoy
def test_citas_hoy_ok(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("c.fecha = curdate()", [
        {"id_cita": 1, "hora": "09:00", "estado": "programada", "mascota_nombre": "Firu"}
    ])

    r = api.get("/api/vet/citas-hoy")

    assert r.status_code == 200
    assert r.json()[0]["mascota_nombre"] == "Firu"
    sql, params = bd.queries("c.fecha = curdate()")[0]
    assert "WHERE c.id_usuario_vet = %s" in sql
    assert "c.fecha = CURDATE()" in sql
    assert params == (1,)


def test_citas_hoy_rol_administrador_da_403(api, bd):
    r = api.get("/api/vet/citas-hoy")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo los veterinarios pueden usar esta ruta"
    assert bd.queries("c.fecha = curdate()") == []


def test_citas_hoy_sin_conexion(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.conexion = None

    r = api.get("/api/vet/citas-hoy")

    assert r.status_code == 500


def test_citas_hoy_error_bd(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("c.fecha = curdate()", _explota)

    r = api.get("/api/vet/citas-hoy")

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]


# ------------------------------------------------ POST /api/vet/consulta (201)
def test_consulta_completa_ok(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("where c.id_cita = %s", dict(_CITA_OK))
    bd.responder("from clientes cl", {"id_usuario": 42, "nombre": "Lucia", "apellido": "Gomez"})
    bd.responder("recepcionista", [{"id_usuario": 1}, {"id_usuario": 77}])
    data = {
        "id_cita": 9,
        "signos_vitales": "38.5C",
        "peso": "12.5",
        "diagnostico": "  gastroenteritis  ",
        "tratamiento": "suero",
        "observaciones": "nada",
        "medicamentos": [
            {"id_medicamento": 3, "dosis": "1ml"},
            {"nombre_personalizado": "Jarabe", "dosis": "2ml"},
            {"dosis": "sin nombre"},
        ],
    }

    r = api.post("/api/vet/consulta", json=data)

    assert r.status_code == 201
    body = r.json()
    assert body["estado"] == "realizada"
    assert body["id_historial"] == 1
    assert "exitosamente" in body["message"]

    hist = bd.queries("insert into historial_clinico")[0][1]
    assert hist[0] == 5 and hist[1] == 1 and hist[2] == 9
    assert hist[3] == "gastroenteritis"  # recortado
    assert hist[6] == "38.5C"
    assert hist[7] == 12.5

    # 2 medicamentos: el tercero sin id ni nombre se descarta
    meds = bd.queries("insert into medicamentos_asignados")
    assert len(meds) == 2
    assert meds[0][1][1] == 3 and meds[0][1][-1] == "catalogo"
    assert meds[1][1][1] is None and meds[1][1][6] == "Jarabe"
    assert meds[1][1][-1] == "personalizado"

    assert bd.queries("update citas set estado = 'realizada'")[0][1] == (9,)

    # notificación al cliente (42) y al recepcionista 77 (el 1 es el vet logueado)
    notis = bd.queries("insert into notificaciones")
    assert len(notis) == 2
    assert notis[0][1][0] == 42
    assert "gastroenteritis" in notis[0][1][2]
    assert notis[1][1][0] == 77
    assert "Firu" in notis[1][1][2]


def test_consulta_ok_sin_cliente_ni_medicamentos(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("where c.id_cita = %s", dict(_CITA_OK))
    bd.responder("from clientes cl", None)
    bd.responder("recepcionista", [])

    r = api.post("/api/vet/consulta", json={"id_cita": 9, "diagnostico": "gripe"})

    assert r.status_code == 201
    assert bd.queries("insert into notificaciones") == []
    assert bd.queries("insert into medicamentos_asignados") == []


def test_consulta_notificaciones_fallan_no_rompe(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("where c.id_cita = %s", dict(_CITA_OK))
    bd.responder("recepcionista", _explota)

    r = api.post("/api/vet/consulta", json={"id_cita": 9, "diagnostico": "gripe"})

    assert r.status_code == 201
    assert bd.conexion.commit.called


def test_consulta_sin_id_cita_400(api, bd):
    bd.usuario["rol"] = "veterinario"

    r = api.post("/api/vet/consulta", json={})

    assert r.status_code == 400
    assert r.json()["detail"] == "id_cita es requerido"
    assert bd.queries("where c.id_cita = %s") == []


def test_consulta_cita_inexistente_404(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("where c.id_cita = %s", None)

    r = api.post("/api/vet/consulta", json={"id_cita": 9, "diagnostico": "gripe"})

    assert r.status_code == 404
    assert r.json()["detail"] == "Cita no encontrada"


def test_consulta_cita_de_otro_vet_403(api, bd):
    bd.usuario["rol"] = "veterinario"
    otra = dict(_CITA_OK, id_usuario_vet=999)
    bd.responder("where c.id_cita = %s", otra)

    r = api.post("/api/vet/consulta", json={"id_cita": 9, "diagnostico": "gripe"})

    assert r.status_code == 403
    assert r.json()["detail"] == "Esta cita no está asignada a ti"
    assert bd.queries("insert into historial_clinico") == []


def test_consulta_cita_ya_realizada_400(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("where c.id_cita = %s", dict(_CITA_OK, estado="realizada"))

    r = api.post("/api/vet/consulta", json={"id_cita": 9, "diagnostico": "gripe"})

    assert r.status_code == 400
    assert r.json()["detail"] == "Esta cita ya fue atendida"
    assert bd.queries("insert into historial_clinico") == []


def test_consulta_sin_diagnostico_400(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("where c.id_cita = %s", dict(_CITA_OK))

    r = api.post("/api/vet/consulta", json={"id_cita": 9, "tratamiento": "suero"})

    assert r.status_code == 400
    assert r.json()["detail"] == "El diagnóstico es obligatorio"
    assert bd.queries("insert into historial_clinico") == []


def test_consulta_rol_administrador_da_403(api, bd):
    r = api.post("/api/vet/consulta", json={"id_cita": 9, "diagnostico": "gripe"})

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo los veterinarios pueden usar esta ruta"
    assert bd.queries("where c.id_cita = %s") == []


def test_consulta_error_bd_hace_rollback(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("where c.id_cita = %s", _explota)

    r = api.post("/api/vet/consulta", json={"id_cita": 9, "diagnostico": "gripe"})

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]
    assert bd.conexion.rollback.called


def test_consulta_sin_conexion(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.conexion = None

    r = api.post("/api/vet/consulta", json={"id_cita": 9, "diagnostico": "gripe"})

    assert r.status_code == 500


# ------------------------------- GET /api/vet/historial/{id}/medicamentos
def test_medicamentos_del_historial_ok(api, bd):
    bd.responder("where ma.id_historial", [
        {"id_asignacion": 1, "dosis": "1ml", "medicamento_nombre": "Amoxicilina"}
    ])

    r = api.get("/api/vet/historial/3/medicamentos")

    assert r.status_code == 200
    assert r.json()[0]["medicamento_nombre"] == "Amoxicilina"
    assert bd.queries("where ma.id_historial")[0][1] == (3,)


def test_medicamentos_del_historial_sin_conexion(api, bd):
    bd.conexion = None

    r = api.get("/api/vet/historial/3/medicamentos")

    assert r.status_code == 500


def test_medicamentos_del_historial_error_bd(api, bd):
    bd.responder("where ma.id_historial", _explota)

    r = api.get("/api/vet/historial/3/medicamentos")

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]


# ------------------------------ POST /api/vet/historial/{id}/medicamentos (201)
def test_asignar_medicamento_de_catalogo_ok(api, bd):
    bd.responder("select id_historial from historial_clinico", {"id_historial": 3})

    r = api.post("/api/vet/historial/3/medicamentos",
                 json={"id_medicamento": 7, "dosis": "5ml", "frecuencia": "cada 8h"})

    assert r.status_code == 201
    body = r.json()
    assert body["id_asignacion"] == 1
    assert "exitosamente" in body["message"]
    sql, params = bd.queries("insert into medicamentos_asignados")[0]
    assert "INSERT INTO medicamentos_asignados" in sql
    assert params[0] == 3 and params[1] == 7 and params[2] == "5ml"
    assert params[6] is None
    assert params[-1] == "catalogo"
    assert bd.conexion.commit.called


def test_asignar_medicamento_personalizado_ok(api, bd):
    bd.responder("select id_historial from historial_clinico", {"id_historial": 3})

    r = api.post("/api/vet/historial/3/medicamentos",
                 json={"nombre_personalizado": "Jarabe casero", "dosis": "2ml"})

    assert r.status_code == 201
    params = bd.queries("insert into medicamentos_asignados")[0][1]
    assert params[1] is None
    assert params[6] == "Jarabe casero"
    assert params[-1] == "personalizado"


def test_asignar_medicamento_sin_dosis_400(api, bd):
    r = api.post("/api/vet/historial/3/medicamentos", json={"id_medicamento": 7})

    assert r.status_code == 400
    assert r.json()["detail"] == "Campo requerido: dosis"
    assert bd.queries("insert into medicamentos_asignados") == []


def test_asignar_medicamento_sin_id_ni_nombre_400(api, bd):
    r = api.post("/api/vet/historial/3/medicamentos", json={"dosis": "1ml"})

    assert r.status_code == 400
    assert r.json()["detail"] == "Debe proporcionar id_medicamento o nombre_personalizado"
    assert bd.queries("insert into medicamentos_asignados") == []


def test_asignar_medicamento_historial_inexistente_404(api, bd):
    bd.responder("select id_historial from historial_clinico", None)

    r = api.post("/api/vet/historial/999/medicamentos",
                 json={"id_medicamento": 7, "dosis": "5ml"})

    assert r.status_code == 404
    assert r.json()["detail"] == "Historial clinico no encontrado"
    assert bd.queries("insert into medicamentos_asignados") == []


def test_asignar_medicamento_rol_sin_permisos_403(api, bd):
    bd.usuario["rol"] = "cliente"

    r = api.post("/api/vet/historial/3/medicamentos",
                 json={"id_medicamento": 7, "dosis": "5ml"})

    assert r.status_code == 403
    assert r.json()["detail"] == "Sin permisos para asignar medicamentos"
    assert bd.queries("select id_historial from historial_clinico") == []


def test_asignar_medicamento_error_bd_hace_rollback(api, bd):
    bd.responder("select id_historial from historial_clinico", _explota)

    r = api.post("/api/vet/historial/3/medicamentos",
                 json={"id_medicamento": 7, "dosis": "5ml"})

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]
    assert bd.conexion.rollback.called


def test_asignar_medicamento_sin_conexion(api, bd):
    bd.conexion = None

    r = api.post("/api/vet/historial/3/medicamentos",
                 json={"id_medicamento": 7, "dosis": "5ml"})

    assert r.status_code == 500


# ------------------------ DELETE /api/vet/historial/medicamentos/{asignacion_id}
def test_eliminar_medicamento_asignado_ok(api, bd):
    r = api.delete("/api/vet/historial/medicamentos/9")

    assert r.status_code == 200
    assert r.json()["message"] == "Medicamento eliminado"
    sql, params = bd.queries("delete from medicamentos_asignados")[0]
    assert "DELETE FROM medicamentos_asignados" in sql
    assert params == (9,)
    assert bd.conexion.commit.called


def test_eliminar_medicamento_rol_sin_permisos_403(api, bd):
    bd.usuario["rol"] = "cliente"

    r = api.delete("/api/vet/historial/medicamentos/9")

    assert r.status_code == 403
    assert r.json()["detail"] == "Sin permisos para eliminar medicamentos"
    assert bd.queries("delete from medicamentos_asignados") == []


def test_eliminar_medicamento_error_bd_hace_rollback(api, bd):
    bd.conexion.commit.side_effect = RuntimeError("commit roto")

    r = api.delete("/api/vet/historial/medicamentos/9")

    assert r.status_code == 500
    assert "commit roto" in r.json()["detail"]
    assert bd.conexion.rollback.called


def test_eliminar_medicamento_sin_conexion(api, bd):
    bd.conexion = None

    r = api.delete("/api/vet/historial/medicamentos/9")

    assert r.status_code == 500


# ------------------------------------------- GET /api/mascotas/{id}/veterinario
def test_veterinario_de_la_mascota_ok(api, bd):
    bd.responder("where c.id_mascota", {
        "id_usuario": 4, "nombre": "Ana", "apellido": "Perez",
        "ultima_cita": "2026-12-01", "motivo": "control anual",
    })

    r = api.get("/api/mascotas/5/veterinario")

    assert r.status_code == 200
    body = r.json()
    assert body["id_usuario"] == 4
    assert body["motivo"] == "control anual"
    sql, params = bd.queries("where c.id_mascota")[0]
    assert "LIMIT 1" in sql
    assert params == (5,)


def test_veterinario_de_la_mascota_sin_citas(api, bd):
    bd.responder("where c.id_mascota", None)

    r = api.get("/api/mascotas/5/veterinario")

    assert r.status_code == 200
    assert r.json() is None


def test_veterinario_de_la_mascota_error_bd(api, bd):
    bd.responder("where c.id_mascota", _explota)

    r = api.get("/api/mascotas/5/veterinario")

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]


def test_veterinario_de_la_mascota_sin_conexion(api, bd):
    bd.conexion = None

    r = api.get("/api/mascotas/5/veterinario")

    assert r.status_code == 500


# ------------------------------------------ GET /api/mascotas/{id}/medicamentos
def test_medicamentos_de_la_mascota_ok(api, bd):
    bd.responder("where h.id_mascota", [
        {"id_asignacion": 1, "precio": "15.50", "medicamento_nombre": "A"},
        {"id_asignacion": 2, "precio": None, "medicamento_nombre": "B"},
        {"id_asignacion": 3, "precio": 0, "medicamento_nombre": "C"},
    ])

    r = api.get("/api/mascotas/5/medicamentos")

    assert r.status_code == 200
    meds = r.json()
    assert meds[0]["precio"] == 15.5
    assert meds[1]["precio"] is None
    assert meds[2]["precio"] == 0
    assert bd.queries("where h.id_mascota")[0][1] == (5,)


def test_medicamentos_de_la_mascota_error_bd(api, bd):
    bd.responder("where h.id_mascota", _explota)

    r = api.get("/api/mascotas/5/medicamentos")

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]


def test_medicamentos_de_la_mascota_sin_conexion(api, bd):
    bd.conexion = None

    r = api.get("/api/mascotas/5/medicamentos")

    assert r.status_code == 500


# ------------------------------------------ GET /api/veterinarios/disponibles
def test_veterinarios_disponibles_ok(api, bd):
    bd.responder("where rol = 'veterinario'", [
        {"id_usuario": 2, "nombre": "Ana", "apellido": "Perez", "especialidad": "Medicina"}
    ])

    r = api.get("/api/veterinarios/disponibles")

    assert r.status_code == 200
    assert r.json()[0]["especialidad"] == "Medicina"
    sql = bd.queries("where rol = 'veterinario'")[0][0]
    assert "is_active = 1" in sql
    assert "ORDER BY nombre" in sql


def test_veterinarios_disponibles_rol_vet_da_403(api, bd):
    bd.usuario["rol"] = "veterinario"

    r = api.get("/api/veterinarios/disponibles")

    assert r.status_code == 403
    assert r.json()["detail"] == "Sin permisos"
    assert bd.queries("where rol = 'veterinario'") == []


def test_veterinarios_disponibles_error_bd(api, bd):
    bd.responder("where rol = 'veterinario'", _explota)

    r = api.get("/api/veterinarios/disponibles")

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]


def test_veterinarios_disponibles_sin_conexion(api, bd):
    bd.conexion = None

    r = api.get("/api/veterinarios/disponibles")

    assert r.status_code == 500


# ------------------------------------------------ GET /api/vet/disponibilidad
def test_disponibilidad_mezcla_de_estados(api, bd):
    fecha = "2027-01-04"
    vets = [
        {"id_usuario": 1, "nombre": "Ana", "apellido": "Perez", "especialidad": "Medicina",
         "hora_inicio": "09:00", "hora_fin": "10:00"},
        {"id_usuario": 2, "nombre": "Ben", "apellido": "Ruiz", "especialidad": "Cirugia",
         "hora_inicio": None, "hora_fin": None},
        {"id_usuario": 3, "nombre": "Car", "apellido": "Lopez", "especialidad": "Dermatologia",
         "hora_inicio": "11:00", "hora_fin": "12:00"},
        {"id_usuario": 4, "nombre": "Dai", "apellido": "Soto", "especialidad": "Oftalmologia",
         "hora_inicio": timedelta(hours=13), "hora_fin": timedelta(hours=14)},
        {"id_usuario": 5, "nombre": "Eva", "apellido": "Rios", "especialidad": "Cardiologia",
         "hora_inicio": time(15, 0), "hora_fin": time(16, 0)},
    ]
    bd.responder("veterinario_horarios vh", vets)
    bd.responder("estado in", [
        {"id_usuario_vet": 1, "hora": "09:00"},
        {"id_usuario_vet": 3, "hora": "11:00"},
        {"id_usuario_vet": 3, "hora": "11:30"},
    ])

    r = api.get("/api/vet/disponibilidad", params={"fecha": fecha})

    assert r.status_code == 200
    res = r.json()
    # vet 1: libre pese a una cita; vet 2: no trabaja; vet 3: jornada completa
    # ocupada; vets 4 y 5: sin citas (timedelta y time).
    assert [x["estado"] for x in res] == [
        "disponible", "no_trabaja", "ocupado", "disponible", "disponible"]
    assert [x["citas_existentes"] for x in res] == [1, 0, 2, 0, 0]
    assert res[0]["nombre"] == "Ana Perez"
    assert res[1]["hora_inicio"] is None and res[1]["hora_fin"] is None
    assert res[3]["hora_inicio"] == "13:00" and res[3]["hora_fin"] == "14:00"
    assert res[4]["hora_inicio"] == "15:00" and res[4]["hora_fin"] == "16:00"

    esperado = datetime.strptime(fecha, "%Y-%m-%d").weekday()
    assert bd.queries("veterinario_horarios vh")[0][1] == (esperado,)
    assert bd.queries("estado in")[0][1] == [fecha, 1, 2, 3, 4, 5]


def test_disponibilidad_sin_veterinarios(api, bd):
    bd.responder("veterinario_horarios vh", [])

    r = api.get("/api/vet/disponibilidad", params={"fecha": "2027-01-04"})

    assert r.status_code == 200
    assert r.json() == []
    # sin vets no se consulta la agenda de citas
    assert bd.queries("estado in") == []


def test_disponibilidad_fecha_invalida_400(api, bd):
    r = api.get("/api/vet/disponibilidad", params={"fecha": "ayer"})

    assert r.status_code == 400
    assert r.json()["detail"] == "Formato de fecha inválido. Use YYYY-MM-DD"
    assert bd.queries("veterinario_horarios vh") == []


def test_disponibilidad_error_bd(api, bd):
    bd.responder("veterinario_horarios vh", _explota)

    r = api.get("/api/vet/disponibilidad", params={"fecha": "2027-01-04"})

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]


def test_disponibilidad_sin_conexion(api, bd):
    bd.conexion = None

    r = api.get("/api/vet/disponibilidad", params={"fecha": "2027-01-04"})

    assert r.status_code == 500


# ------------------------------------------------------ GET /api/vet/horarios
def test_horarios_libre_y_ocupado(api, bd):
    fecha = "2027-01-04"
    bd.responder("from veterinario_horarios", {"hora_inicio": "09:00", "hora_fin": "11:00"})
    bd.responder("estado in", [{"hora": "09:30"}])

    r = api.get("/api/vet/horarios", params={"id_vet": 3, "fecha": fecha})

    assert r.status_code == 200
    body = r.json()
    assert body["trabaja"] is True
    assert body["hora_inicio"] == "09:00"
    assert body["hora_fin"] == "11:00"
    # 09:30 está ocupada; 09:00, 10:00 y 10:30 siguen libres
    assert [h["hora"] for h in body["horarios"]] == ["09:00", "10:00", "10:30"]
    assert all(h["estado"] == "disponible" for h in body["horarios"])
    esperado = datetime.strptime(fecha, "%Y-%m-%d").weekday()
    assert bd.queries("from veterinario_horarios")[0][1] == (3, esperado)


def test_horarios_hoy_descarta_los_pasados(api, bd):
    hoy = datetime.now().strftime("%Y-%m-%d")
    bd.responder("from veterinario_horarios", {"hora_inicio": "00:00", "hora_fin": "00:30"})

    r = api.get("/api/vet/horarios", params={"id_vet": 3, "fecha": hoy})

    assert r.status_code == 200
    body = r.json()
    assert body["trabaja"] is True
    # la única franja (00:00) ya pasó hoy
    assert body["horarios"] == []


def test_horarios_vet_no_trabaja(api, bd):
    bd.responder("from veterinario_horarios", None)

    r = api.get("/api/vet/horarios", params={"id_vet": 3, "fecha": "2027-01-04"})

    assert r.status_code == 200
    assert r.json() == {"trabaja": False, "horarios": []}
    assert bd.queries("estado in") == []


def test_horarios_fecha_invalida_400(api, bd):
    r = api.get("/api/vet/horarios", params={"id_vet": 3, "fecha": "2027-01-04x"})

    assert r.status_code == 400
    assert r.json()["detail"] == "Formato de fecha inválido. Use YYYY-MM-DD"
    assert bd.queries("from veterinario_horarios") == []


def test_horarios_error_bd(api, bd):
    bd.responder("from veterinario_horarios", _explota)

    r = api.get("/api/vet/horarios", params={"id_vet": 3, "fecha": "2027-01-04"})

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]


def test_horarios_sin_conexion(api, bd):
    bd.conexion = None

    r = api.get("/api/vet/horarios", params={"id_vet": 3, "fecha": "2027-01-04"})

    assert r.status_code == 500
