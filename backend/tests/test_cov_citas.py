"""Cobertura de GET /api/citas y del cambio de estado del veterinario."""
import pytest


# ---------------------------------------------------------------- GET /api/citas
def test_citas_admin_recibe_todas(api, bd):
    bd.responder("FROM citas c", [{"id_cita": 1, "estado": "programada"}])

    r = api.get("/api/citas")

    assert r.status_code == 200
    assert r.json() == [{"id_cita": 1, "estado": "programada"}]
    sql = bd.queries("FROM citas c")[0][0]
    assert "ORDER BY c.fecha DESC" in sql
    assert "WHERE c.id_usuario" not in sql


def test_citas_vet_solo_las_suyas(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 7
    bd.responder("FROM citas c", [])

    r = api.get("/api/citas")

    assert r.status_code == 200
    sql, params = bd.queries("FROM citas c")[0]
    assert "c.id_usuario_vet = %s" in sql
    assert params == (7,)


def test_citas_cliente_solo_las_que_el_creo(api, bd):
    bd.usuario["rol"] = "usuario"
    bd.usuario["id_usuario"] = 42
    bd.responder("FROM citas c", [])

    r = api.get("/api/citas")

    assert r.status_code == 200
    sql, params = bd.queries("FROM citas c")[0]
    assert "WHERE c.id_usuario = %s" in sql
    assert "WHERE c.id_usuario_vet" not in sql
    assert params == (42,)


def test_citas_sin_conexion_responde_500(api, bd):
    # El fixture enlaza get_db_connection con `bd.conexion`; lo anulamos para
    # simular la caída de MySQL.
    bd.conexion = None

    r = api.get("/api/citas")

    assert r.status_code == 500


# ------------------------------------------- PUT /api/vet/citas/{id}/estado
def _cita(bd, estado="programada", vet=1):
    bd.responder(
        "SELECT id_cita, id_usuario_vet, estado FROM citas",
        {"id_cita": 5, "id_usuario_vet": vet, "estado": estado},
    )


def test_vet_cambia_el_estado_de_su_cita(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 1
    _cita(bd)

    r = api.put("/api/vet/citas/5/estado", json={"estado": "en_proceso"})

    assert r.status_code == 200
    assert "en_proceso" in r.json()["message"]
    updates = bd.queries("UPDATE citas SET")
    assert updates and "estado = %s" in updates[0][0]


def test_vet_puede_anadir_notas(api, bd):
    bd.usuario["rol"] = "veterinario"
    _cita(bd)

    r = api.put("/api/vet/citas/5/estado", json={"estado": "realizada", "notas": "ok"})

    assert r.status_code == 200
    sql, params = bd.queries("UPDATE citas SET")[0]
    assert "notas = %s" in sql
    assert params[-1] == 5


def test_vet_estado_repetido_no_escribe(api, bd):
    bd.usuario["rol"] = "veterinario"
    _cita(bd, estado="en_proceso")

    r = api.put("/api/vet/citas/5/estado", json={"estado": "en_proceso"})

    assert r.status_code == 200
    assert "ya tiene ese estado" in r.json()["message"]
    assert bd.queries("UPDATE citas SET") == []


def test_vet_no_puede_reabrir_una_cita_realizada(api, bd):
    bd.usuario["rol"] = "veterinario"
    _cita(bd, estado="realizada")

    r = api.put("/api/vet/citas/5/estado", json={"estado": "programada"})

    assert r.status_code == 400
    assert "realizada" in r.json()["detail"]


def test_vet_estado_invalido_responde_400(api, bd):
    bd.usuario["rol"] = "veterinario"
    _cita(bd)

    r = api.put("/api/vet/citas/5/estado", json={"estado": "volando"})

    assert r.status_code == 400
    assert r.json()["detail"] == "Estado inválido"


def test_vet_cita_inexistente_responde_404(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("SELECT id_cita, id_usuario_vet, estado FROM citas", None)

    r = api.put("/api/vet/citas/99/estado", json={"estado": "cancelada"})

    assert r.status_code == 404


def test_vet_no_toca_citas_de_otro(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.usuario["id_usuario"] = 1
    _cita(bd, vet=99)

    r = api.put("/api/vet/citas/5/estado", json={"estado": "cancelada"})

    assert r.status_code == 403


def test_admin_no_usa_la_ruta_de_vet(api, bd):
    """El admin pasa el guard de rol, pero la ruta exige ser veterinario."""
    _cita(bd)

    r = api.put("/api/vet/citas/5/estado", json={"estado": "cancelada"})

    assert r.status_code == 403


def test_vet_estado_sin_conexion(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.conexion = None

    r = api.put("/api/vet/citas/5/estado", json={"estado": "cancelada"})

    assert r.status_code == 500
