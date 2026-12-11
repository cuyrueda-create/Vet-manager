"""Cobertura de los endpoints CRUD de citas de `backend/app/main.py`.

Cubre POST /api/citas, POST /api/citas/recordatorios, PUT /api/citas/{id}
y DELETE /api/citas/{id}: validación de datos, permisos por rol, conflictos
de horario, errores de BD y las notificaciones/correos posteriores.
"""
from types import SimpleNamespace

import mysql.connector

import app.main as main_module


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
class _ThreadSincrono:
    """Sustituye a threading.Thread: ejecuta el objetivo en el mismo hilo."""

    def __init__(self, target=None, args=(), kwargs=None, daemon=None, **_extra):
        self._target = target
        self._args = args
        self._kwargs = kwargs or {}

    def start(self):
        if self._target:
            self._target(*self._args, **self._kwargs)


def _hilos_sincronos(monkeypatch):
    """Los correos salen por hilo; aquí corren de forma determinista."""
    monkeypatch.setattr(main_module, "threading", SimpleNamespace(Thread=_ThreadSincrono))


def _lanza(excepcion):
    """Regla de BD que hace fallar la consulta (para los errores 400/500)."""
    def _f(sql, params):
        raise excepcion
    return _f


def _payload(**extra):
    data = {"id_mascota": 10, "id_servicio": 3, "fecha": "2026-12-20", "hora": "10:30"}
    data.update(extra)
    return data


def _fila_cita_completa(**extras):
    """Fila que devuelve el SELECT final de POST /api/citas (para el ticket)."""
    fila = {
        "id_cita": 5,
        "fecha": "2026-12-20",
        "hora": "10:30:00",
        "notas": "traer carnet",
        "mascota_nombre": "Firula",
        "mascota_especie": "perro",
        "servicio_nombre": "Vacunación",
        "servicio_precio": 150.5,
        "vet_nombre": "Vera",
        "vet_apellido": "Gómez",
        "consultorio": None,
    }
    fila.update(extras)
    return fila


def _fila_post_update(**extras):
    """Fila del SELECT de notificaciones de PUT /api/citas/{id}."""
    fila = {
        "id_usuario": 50,
        "id_usuario_vet": 99,
        "fecha": "2026-12-20",
        "hora": "10:30:00",
        "estado": "programada",
        "mascota_nombre": "Firula",
        "servicio_nombre": "Vacunación",
        "vet_nombre": "Vera",
        "vet_apellido": "Gómez",
    }
    fila.update(extras)
    return fila


def _fila_recordatorio(**extras):
    """Fila del SELECT de POST /api/citas/recordatorios."""
    fila = {
        "fecha": "2026-12-12",
        "hora": "09:00:00",
        "notas": "traer carnet",
        "mascota_nombre": "Firula",
        "mascota_especie": "perro",
        "servicio_nombre": "Vacunación",
        "vet_email": "vet@vet.test",
        "vet_nombre": "Vera",
        "vet_apellido": "Gómez",
        "consultorio": None,
        "cliente_email": "dueno@vet.test",
        "cliente_nombre": "Ana",
        "cliente_apellido": "Pérez",
    }
    fila.update(extras)
    return fila


def _registrar_notificaciones_completas(bd):
    """Escenario de éxito con vet, recepcionistas y cliente notificados."""
    bd.responder("WHERE rol = 'recepcionista'", [{"id_usuario": 8}])
    bd.responder("FROM mascotas WHERE id_mascota", {"nombre": "Firula"})
    bd.responder(
        "INNER JOIN mascotas m ON m.id_cliente",
        {"id_usuario": 9, "nombre": "Ana", "apellido": "Pérez"},
    )
    bd.responder("FROM servicios WHERE id_servicio", {"nombre": "Vacunación"})
    bd.responder(
        "cl.email, cl.nombre, cl.apellido",
        {"email": "dueno@vet.test", "nombre": "Ana", "apellido": "Pérez"},
    )


# ===========================================================================
# POST /api/citas
# ===========================================================================
def test_post_cita_crea_cita_ok(api, bd):
    r = api.post("/api/citas", json=_payload())

    assert r.status_code == 201
    body = r.json()
    assert body["message"] == "Cita creada exitosamente"
    assert body["id_cita"] == 1
    assert body["ticket"] is None  # sin datos del ticket -> sin correo

    # Sin id_usuario_vet explícito, el admin se asigna a sí mismo.
    sql, params = bd.queries("INSERT INTO citas")[0]
    assert "'programada'" in sql
    assert params == (10, 1, 3, None, "2026-12-20", "10:30", 1, None)

    # Se ejecuta el chequeo de doble reserva con la ventana de 30 minutos.
    assert bd.queries("AS conflictos")[0][1] == (1, "2026-12-20", "2026-12-20", "10:30")
    assert bd.queries("INSERT INTO notificaciones") == []


def test_post_cita_con_notificaciones_y_correos(api, bd, monkeypatch):
    _hilos_sincronos(monkeypatch)
    monkeypatch.setitem(main_module.EMAIL_CONFIG, "user", "noreply@vet.test")
    enviados = []
    monkeypatch.setattr(
        main_module,
        "send_cita_email",
        lambda *a, **k: enviados.append(a) or True,
    )

    _registrar_notificaciones_completas(bd)
    bd.responder("WHERE c.id_cita = %s", _fila_cita_completa())

    r = api.post("/api/citas", json=_payload(id_usuario_vet=7, id_consultorio=2))

    assert r.status_code == 201
    ticket = r.json()["ticket"]
    assert ticket["id_cita"] == 5
    assert ticket["fecha"] == "2026-12-20"
    assert ticket["hora"] == "10:30"
    assert ticket["mascota_nombre"] == "Firula"
    assert ticket["servicio_precio"] == 150.5

    sql, params = bd.queries("INSERT INTO citas")[0]
    assert params[1] == 7 and params[3] == 2  # vet elegido y consultorio guardado

    # Vet (7), recepcionista (8) y cliente (9) reciben notificación.
    notifs = bd.queries("INSERT INTO notificaciones")
    assert len(notifs) == 3
    assert {n[1][0] for n in notifs} == {7, 8, 9}

    # Correo al creador (admin), al veterinario asignado y al dueño.
    assert len(enviados) == 3
    assert {a[0] for a in enviados} == {"uat@example.com", "dueno@vet.test"}


def test_post_cita_conflicto_de_veterinario(api, bd):
    bd.responder("AS conflictos", {"conflictos": 1})

    r = api.post("/api/citas", json=_payload())

    assert r.status_code == 409
    assert "ventana de 30 minutos" in r.json()["detail"]
    assert bd.queries("INSERT INTO citas") == []


def test_post_cita_campos_requeridos(api, bd):
    sin_hora = _payload()
    del sin_hora["hora"]
    r1 = api.post("/api/citas", json=sin_hora)
    assert r1.status_code == 400
    assert r1.json()["detail"] == "Campo requerido: hora"

    r2 = api.post("/api/citas", json=_payload(fecha=""))
    assert r2.status_code == 400
    assert r2.json()["detail"] == "Campo requerido: fecha"

    assert bd.queries("INSERT INTO citas") == []


def test_post_cita_sin_veterinarios_disponibles(api, bd):
    bd.usuario["rol"] = "recepcionista"

    r = api.post("/api/citas", json=_payload())

    assert r.status_code == 400
    assert r.json()["detail"] == "No hay veterinarios disponibles"
    assert bd.queries("WHERE rol = 'veterinario'")  # se buscó el primer vet activo


def test_post_cita_recepcionista_asigna_primer_vet(api, bd):
    bd.usuario["rol"] = "recepcionista"
    bd.responder("WHERE rol = 'veterinario'", {"id_usuario": 7})

    r = api.post("/api/citas", json=_payload())

    assert r.status_code == 201
    assert bd.queries("INSERT INTO citas")[0][1][1] == 7


def test_post_cita_ticket_sin_datos_opcionales(api, bd, monkeypatch):
    """Sin vet ni servicio: los nombres por defecto y los correos desactivados."""
    monkeypatch.setitem(main_module.EMAIL_CONFIG, "user", "")
    bd.usuario["email"] = ""
    bd.responder("SELECT nombre, apellido FROM usuarios WHERE id_usuario", None)
    bd.responder("FROM servicios WHERE id_servicio", None)
    bd.responder(
        "INNER JOIN mascotas m ON m.id_cliente",
        {"id_usuario": 9, "nombre": "Ana", "apellido": "Pérez"},
    )
    bd.responder("WHERE c.id_cita = %s", _fila_cita_completa(hora=None, servicio_precio=0))

    r = api.post("/api/citas", json=_payload(id_usuario_vet=7))

    assert r.status_code == 201
    ticket = r.json()["ticket"]
    assert ticket["hora"] == ""
    assert ticket["servicio_precio"] == 0

    # Solo el cliente: sin datos del vet no se notifica al veterinario.
    notifs = bd.queries("INSERT INTO notificaciones")
    assert len(notifs) == 1
    assert notifs[0][1][0] == 9
    # Sin email no arranca ningún hilo de correo.
    assert bd.queries("SELECT email, nombre, apellido FROM usuarios")


def test_post_cita_sin_conexion(api, bd, monkeypatch):
    # Solo cae la conexión del endpoint; la de autenticación sigue viva.
    monkeypatch.setattr(main_module, "get_db_connection", lambda: None)

    r = api.post("/api/citas", json=_payload())

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexión"


def test_post_cita_error_mysql_1452(api, bd):
    bd.responder(
        "AS conflictos",
        _lanza(mysql.connector.Error(msg="foreign key", errno=1452)),
    )

    r = api.post("/api/citas", json=_payload())

    assert r.status_code == 400
    assert "Datos inválidos" in r.json()["detail"]


def test_post_cita_error_mysql_generico(api, bd):
    bd.responder(
        "AS conflictos",
        _lanza(mysql.connector.Error(msg="clave duplicada", errno=1062)),
    )

    r = api.post("/api/citas", json=_payload())

    assert r.status_code == 400
    assert r.json()["detail"] == "Error en la base de datos: clave duplicada"


def test_post_cita_error_interno(api, bd):
    bd.responder("AS conflictos", _lanza(ValueError("boom")))

    r = api.post("/api/citas", json=_payload())

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]


def test_post_cita_fallo_al_notificar_al_vet(api, bd, monkeypatch):
    """El fallo al guardar la notificación del vet no rompe la creación."""
    monkeypatch.setitem(main_module.EMAIL_CONFIG, "user", "")
    bd.responder("WHERE rol = 'recepcionista'", [{"id_usuario": 8}])
    bd.responder(
        "INNER JOIN mascotas m ON m.id_cliente",
        {"id_usuario": 9, "nombre": "Ana", "apellido": "Pérez"},
    )
    bd.responder("WHERE c.id_cita = %s", _fila_cita_completa())

    # El 2º commit es el de la notificación del veterinario (línea 3036).
    llamadas = {"n": 0}

    def commit():
        llamadas["n"] += 1
        if llamadas["n"] == 2:
            raise RuntimeError("fallo commit vet")

    bd.conexion.commit.side_effect = commit

    r = api.post("/api/citas", json=_payload(id_usuario_vet=7))

    assert r.status_code == 201
    # El error se traga y el resto de notificaciones sigue registrándose.
    notifs = bd.queries("INSERT INTO notificaciones")
    assert {n[1][0] for n in notifs} == {7, 8, 9}
    assert llamadas["n"] >= 3


def test_post_cita_fallo_al_notificar_recepcionistas(api, bd):
    bd.responder("WHERE rol = 'recepcionista'", _lanza(RuntimeError("fallo reps")))
    bd.responder(
        "INNER JOIN mascotas m ON m.id_cliente",
        {"id_usuario": 9, "nombre": "Ana", "apellido": "Pérez"},
    )
    bd.responder("WHERE c.id_cita = %s", _fila_cita_completa())

    r = api.post("/api/citas", json=_payload(id_usuario_vet=7))

    assert r.status_code == 201
    # Se aborta el bloque de recepcionistas (y con él el de cliente, que
    # depende de `mascota_nombre`), pero la cita se crea igualmente.
    assert [n[1][0] for n in bd.queries("INSERT INTO notificaciones")] == [7]
    assert r.json()["ticket"]["mascota_nombre"] == "Firula"


def test_post_cita_fallo_al_notificar_al_cliente(api, bd, monkeypatch):
    monkeypatch.setitem(main_module.EMAIL_CONFIG, "user", "")
    bd.responder(
        "INNER JOIN mascotas m ON m.id_cliente",
        _lanza(RuntimeError("fallo cliente")),
    )
    bd.responder("WHERE c.id_cita = %s", _fila_cita_completa())

    r = api.post("/api/citas", json=_payload(id_usuario_vet=7))

    assert r.status_code == 201
    # Solo la notificación del vet: la del cliente falla y se traga.
    assert [n[1][0] for n in bd.queries("INSERT INTO notificaciones")] == [7]
    assert r.json()["ticket"]["id_cita"] == 5  # el flujo continúa tras el fallo


# ===========================================================================
# POST /api/citas/recordatorios
# ===========================================================================
def test_recordatorios_envia_correos(api, bd, monkeypatch):
    monkeypatch.setitem(main_module.EMAIL_CONFIG, "user", "noreply@vet.test")
    llamadas = []
    monkeypatch.setattr(
        main_module,
        "send_recordatorio_email",
        lambda *a, **k: llamadas.append(a) or True,
    )
    bd.responder("CURDATE()", [_fila_recordatorio()])

    r = api.post("/api/citas/recordatorios")

    assert r.status_code == 200
    assert r.json()["message"] == (
        "Se enviaron 1 recordatorios de 1 citas programadas para mañana"
    )
    assert len(llamadas) == 1
    to, nombre, apellido, ticket = llamadas[0]
    assert (to, nombre, apellido) == ("dueno@vet.test", "Ana", "Pérez")
    assert ticket["id_cita"] == 0
    assert ticket["hora"] == "09:00"
    assert ticket["mascota_nombre"] == "Firula"
    assert ticket["vet_nombre"] == "Vera"


def test_recordatorios_sin_citas(api, bd):
    r = api.post("/api/citas/recordatorios")

    assert r.status_code == 200
    assert r.json()["message"] == (
        "Se enviaron 0 recordatorios de 0 citas programadas para mañana"
    )


def test_recordatorios_omite_citas_sin_email_de_cliente(api, bd, monkeypatch):
    monkeypatch.setitem(main_module.EMAIL_CONFIG, "user", "noreply@vet.test")
    llamadas = []
    monkeypatch.setattr(
        main_module,
        "send_recordatorio_email",
        lambda *a, **k: llamadas.append(a) or True,
    )
    bd.responder("CURDATE()", [_fila_recordatorio(cliente_email=None)])

    r = api.post("/api/citas/recordatorios")

    assert r.status_code == 200
    assert "Se enviaron 0 recordatorios de 1 citas" in r.json()["message"]
    assert llamadas == []


def test_recordatorios_no_envia_sin_correo_configurado(api, bd, monkeypatch):
    monkeypatch.setitem(main_module.EMAIL_CONFIG, "user", "")
    llamadas = []
    monkeypatch.setattr(
        main_module,
        "send_recordatorio_email",
        lambda *a, **k: llamadas.append(a) or True,
    )
    bd.responder("CURDATE()", [_fila_recordatorio()])

    r = api.post("/api/citas/recordatorios")

    assert r.status_code == 200
    assert "Se enviaron 0 recordatorios de 1 citas" in r.json()["message"]
    assert llamadas == []


def test_recordatorios_requiere_admin(api, bd):
    bd.usuario["rol"] = "recepcionista"

    r = api.post("/api/citas/recordatorios")

    assert r.status_code == 403
    assert r.json()["detail"] == "Se requieren permisos de administrador"
    assert bd.queries("CURDATE()") == []


def test_recordatorios_sin_conexion(api, bd, monkeypatch):
    monkeypatch.setattr(main_module, "get_db_connection", lambda: None)

    r = api.post("/api/citas/recordatorios")

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexión"


def test_recordatorios_error_de_bd(api, bd):
    bd.responder("CURDATE()", _lanza(RuntimeError("fallo recordatorios")))

    r = api.post("/api/citas/recordatorios")

    assert r.status_code == 500
    assert "fallo recordatorios" in r.json()["detail"]


# ===========================================================================
# PUT /api/citas/{cita_id}
# ===========================================================================
def test_put_cita_no_encontrada(api, bd):
    r = api.put("/api/citas/99", json={"estado": "cancelada"})

    assert r.status_code == 404
    assert r.json()["detail"] == "Cita no encontrada"


def test_put_cita_vet_sin_permisos(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 1
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        {"id_cita": 5, "id_usuario": 50, "id_usuario_vet": 99},
    )

    r = api.put("/api/citas/5", json={"estado": "cancelada"})

    assert r.status_code == 403
    assert r.json()["detail"] == "No tienes permisos sobre esta cita"
    assert bd.queries("UPDATE citas SET") == []


def test_put_cita_recepcionista_sin_permisos(api, bd):
    bd.usuario["rol"] = "recepcionista"
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        {"id_cita": 5, "id_usuario": 50, "id_usuario_vet": 99},
    )

    r = api.put("/api/citas/5", json={"estado": "cancelada"})

    assert r.status_code == 403
    assert r.json()["detail"] == "No tienes permisos sobre esta cita"


def test_put_cita_veterinario_asignado_la_actualiza(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 1
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        {"id_cita": 5, "id_usuario": 50, "id_usuario_vet": 1},
    )
    bd.responder("INNER JOIN mascotas m ON c.id_mascota", _fila_post_update(id_usuario_vet=1))

    r = api.put("/api/citas/5", json={"estado": "completada"})

    assert r.status_code == 200
    assert r.json()["message"] == "Cita actualizada exitosamente"
    sql, params = bd.queries("UPDATE citas SET")[0]
    assert "estado = %s" in sql
    assert params == ["completada", 5]
    # Sin fecha/hora no se comprueba doble reserva.
    assert bd.queries("AS conflictos") == []
    # El vet es el propio usuario: no se notifica a nadie.
    assert bd.queries("INSERT INTO notificaciones") == []


def test_put_cita_admin_actualiza_con_notificaciones(api, bd):
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        {"id_cita": 5, "id_usuario": 50, "id_usuario_vet": 99},
    )
    bd.responder(
        "SELECT fecha, hora, id_usuario_vet FROM citas",
        {"fecha": "2026-12-20", "hora": "10:30:00", "id_usuario_vet": 99},
    )
    bd.responder("AS conflictos", {"conflictos": 0})
    bd.responder("INNER JOIN mascotas m ON c.id_mascota", _fila_post_update())
    bd.responder("WHERE rol = 'recepcionista'", [{"id_usuario": 8}])
    bd.responder("WHERE ma.id_mascota = (SELECT", {"id_usuario": 9})

    r = api.put(
        "/api/citas/5",
        json={"fecha": "2026-12-25", "hora": "09:00", "id_servicio": 4},
    )

    assert r.status_code == 200
    sql, params = bd.queries("UPDATE citas SET")[0]
    assert "fecha = %s" in sql and "hora = %s" in sql and "id_servicio = %s" in sql
    assert params == ["2026-12-25", "09:00", 4, 5]

    # Chequeo de conflicto con los valores nuevos.
    assert bd.queries("AS conflictos")[0][1] == (
        99, "2026-12-25", "2026-12-25", "09:00", 5,
    )

    # Vet (99), recepcionista (8) y cliente (9) notificados.
    notifs = bd.queries("INSERT INTO notificaciones")
    assert len(notifs) == 3
    assert {n[1][0] for n in notifs} == {99, 8, 9}


def test_put_cita_conflicto_de_veterinario(api, bd):
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        {"id_cita": 5, "id_usuario": 50, "id_usuario_vet": 99},
    )
    bd.responder(
        "SELECT fecha, hora, id_usuario_vet FROM citas",
        {"fecha": "2026-12-20", "hora": "10:30:00", "id_usuario_vet": 99},
    )
    bd.responder("AS conflictos", {"conflictos": 2})

    r = api.put("/api/citas/5", json={"fecha": "2026-12-25", "hora": "09:00"})

    assert r.status_code == 409
    assert "ventana de 30 minutos" in r.json()["detail"]
    assert bd.queries("UPDATE citas SET") == []


def test_put_cita_sin_campos_para_actualizar(api, bd):
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        {"id_cita": 5, "id_usuario": 1, "id_usuario_vet": 99},
    )

    r = api.put("/api/citas/5", json={})

    assert r.status_code == 400
    assert r.json()["detail"] == "No hay campos para actualizar"
    assert bd.queries("UPDATE citas SET") == []


def test_put_cita_cambia_vet_y_conserva_horario_actual(api, bd):
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        {"id_cita": 5, "id_usuario": 50, "id_usuario_vet": 99},
    )
    bd.responder(
        "SELECT fecha, hora, id_usuario_vet FROM citas",
        {"fecha": "2026-12-20", "hora": "10:30:00", "id_usuario_vet": 99},
    )
    bd.responder("AS conflictos", {"conflictos": 0})
    bd.responder(
        "INNER JOIN mascotas m ON c.id_mascota", _fila_post_update(id_usuario_vet=1)
    )

    r = api.put("/api/citas/5", json={"notas": "control", "id_usuario_vet": 7})

    assert r.status_code == 200
    sql, params = bd.queries("UPDATE citas SET")[0]
    assert "notas = %s" in sql
    assert "id_usuario_vet = %s" not in sql  # el vet no es un campo editable
    assert params == ["control", 5]

    # El chequeo usa el vet nuevo y la fecha/hora actuales de la cita.
    assert bd.queries("AS conflictos")[0][1] == (
        7, "2026-12-20", "2026-12-20", "10:30:00", 5,
    )
    assert bd.queries("INSERT INTO notificaciones") == []


def test_put_cita_usuario_normal_que_la_creo(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        {"id_cita": 5, "id_usuario": 1, "id_usuario_vet": 99},
    )
    # Sin regla de notificaciones: el SELECT posterior no devuelve fila.

    r = api.put("/api/citas/5", json={"notas": "ok"})

    assert r.status_code == 200
    assert bd.queries("UPDATE citas SET")[0][1] == ["ok", 5]
    assert bd.queries("INSERT INTO notificaciones") == []


def test_put_cita_sin_conexion(api, bd, monkeypatch):
    monkeypatch.setattr(main_module, "get_db_connection", lambda: None)

    r = api.put("/api/citas/5", json={"estado": "cancelada"})

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexión"


def test_put_cita_error_interno(api, bd):
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        _lanza(RuntimeError("fallo put")),
    )

    r = api.put("/api/citas/5", json={"estado": "cancelada"})

    assert r.status_code == 500
    assert "fallo put" in r.json()["detail"]


def test_put_cita_fallo_en_las_notificaciones(api, bd):
    """El fallo al montar las notificaciones no deshace la actualización."""
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        {"id_cita": 5, "id_usuario": 50, "id_usuario_vet": 99},
    )
    bd.responder(
        "INNER JOIN mascotas m ON c.id_mascota",
        _lanza(RuntimeError("fallo notif put")),
    )

    r = api.put("/api/citas/5", json={"estado": "cancelada"})

    assert r.status_code == 200
    assert r.json()["message"] == "Cita actualizada exitosamente"
    assert bd.queries("UPDATE citas SET")  # el UPDATE sí llegó a ejecutarse
    assert bd.queries("INSERT INTO notificaciones") == []


# ===========================================================================
# DELETE /api/citas/{cita_id}
# ===========================================================================
def test_delete_cita_no_encontrada(api, bd):
    r = api.delete("/api/citas/99")

    assert r.status_code == 404
    assert r.json()["detail"] == "Cita no encontrada"


def test_delete_cita_solo_admin(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        {"id_cita": 5, "id_usuario": 1, "id_usuario_vet": 1},
    )

    r = api.delete("/api/citas/5")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo el administrador puede eliminar citas"
    assert bd.queries("DELETE FROM citas") == []


def test_delete_cita_ok_completo(api, bd):
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        {"id_cita": 5, "id_usuario": 50, "id_usuario_vet": 99},
    )
    bd.responder(
        "INNER JOIN mascotas m ON c.id_mascota",
        {
            "fecha": "2026-12-20",
            "hora": "10:30:00",
            "id_usuario_vet": 99,
            "id_usuario": 50,
            "mascota_nombre": "Firula",
            "vet_nombre": "Vera",
            "vet_apellido": "Gómez",
        },
    )
    bd.responder("WHERE rol = 'recepcionista'", [{"id_usuario": 8}])
    bd.responder("WHERE ma.nombre = %s", {"id_usuario": 9})

    r = api.delete("/api/citas/5")

    assert r.status_code == 200
    assert r.json()["message"] == "Cita eliminada exitosamente"

    # Se limpian agenda, historial y facturas antes de borrar la cita.
    assert bd.queries("DELETE FROM agenda")[0][1] == (5,)
    assert bd.queries("UPDATE historial_clinico")[0][1] == (5,)
    assert bd.queries("UPDATE facturas")[0][1] == (5,)
    assert bd.queries("DELETE FROM citas")[0][1] == (5,)

    # Vet (99), recepcionista (8) y cliente (9) notificados.
    notifs = bd.queries("INSERT INTO notificaciones")
    assert len(notifs) == 3
    assert {n[1][0] for n in notifs} == {99, 8, 9}


def test_delete_cita_ok_sin_notificaciones(api, bd):
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        {"id_cita": 5, "id_usuario": 50, "id_usuario_vet": 1},
    )
    bd.responder(
        "INNER JOIN mascotas m ON c.id_mascota",
        {
            "fecha": "2026-12-20",
            "hora": "10:30:00",
            "id_usuario_vet": 1,  # el propio admin: no se notifica al vet
            "id_usuario": 50,
            "mascota_nombre": "Firula",
            "vet_nombre": "Vera",
            "vet_apellido": "Gómez",
        },
    )

    r = api.delete("/api/citas/5")

    assert r.status_code == 200
    assert bd.queries("DELETE FROM citas")
    assert bd.queries("INSERT INTO notificaciones") == []


def test_delete_cita_sin_datos_para_notificar(api, bd):
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        {"id_cita": 5, "id_usuario": 50, "id_usuario_vet": 99},
    )
    bd.responder("INNER JOIN mascotas m ON c.id_mascota", None)

    r = api.delete("/api/citas/5")

    assert r.status_code == 200
    # Aunque no haya datos de la cita, se borra igualmente.
    assert bd.queries("DELETE FROM citas")[0][1] == (5,)
    assert bd.queries("INSERT INTO notificaciones") == []


def test_delete_cita_sin_conexion(api, bd, monkeypatch):
    monkeypatch.setattr(main_module, "get_db_connection", lambda: None)

    r = api.delete("/api/citas/5")

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexión"


def test_delete_cita_error_interno(api, bd):
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        _lanza(RuntimeError("fallo delete")),
    )

    r = api.delete("/api/citas/5")

    assert r.status_code == 500
    assert "fallo delete" in r.json()["detail"]


def test_delete_cita_fallo_en_las_notificaciones(api, bd):
    """El fallo al notificar no impide eliminar la cita."""
    bd.responder(
        "SELECT id_cita, id_usuario, id_usuario_vet FROM citas",
        {"id_cita": 5, "id_usuario": 50, "id_usuario_vet": 99},
    )
    bd.responder(
        "INNER JOIN mascotas m ON c.id_mascota",
        {
            "fecha": "2026-12-20",
            "hora": "10:30:00",
            "id_usuario_vet": 99,
            "id_usuario": 50,
            "mascota_nombre": "Firula",
            "vet_nombre": "Vera",
            "vet_apellido": "Gómez",
        },
    )
    bd.responder("WHERE rol = 'recepcionista'", _lanza(RuntimeError("fallo reps")))

    r = api.delete("/api/citas/5")

    assert r.status_code == 200
    assert r.json()["message"] == "Cita eliminada exitosamente"
    assert bd.queries("DELETE FROM citas")[0][1] == (5,)
    # Se notificó al vet antes de que el bloque de recepcionistas fallara.
    assert [n[1][0] for n in bd.queries("INSERT INTO notificaciones")] == [99]
