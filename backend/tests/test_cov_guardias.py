"""Cierre de cobertura: guardas de BD caída, `except` y casos borde.

Cubre las últimas líneas sin cubrir de `app/main.py` y `app/utils/email.py`:
las ramas `if not connection` de los endpoints (que solo se alcanzan cuando la
autenticación sigue viva y la conexión falla dentro del endpoint), los `except`
de error de BD y de notificación, y los fallos de envío de correo.
"""
import asyncio
import runpy
import sys
import types
from datetime import time
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException


def _explota(sql, params):
    """Regla de BD que simula un fallo de MySQL."""
    raise RuntimeError("boom")


def _sin_conexion_en_endpoint(monkeypatch):
    """La conexión falla DENTRO del endpoint; la autenticación sigue viva."""
    import app.main as main_module

    monkeypatch.setattr(main_module, "get_db_connection", lambda *a, **k: None)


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

_CITA_DATA = {
    "id_cita": 9,
    "mascota_nombre": "Firu",
    "servicio_nombre": "Consulta",
    "vet_nombre": "Ana",
    "vet_apellido": "Perez",
    "fecha": "2026-12-11",
    "hora": "09:00",
    "notas": "traer carnet",
}


# ------------------------------------------------------- utilidades de auth
def test_hash_de_contrasena_vacia_es_error():
    import app.main as main_module

    with pytest.raises(ValueError, match="vacía"):
        main_module.get_password_hash("")


def test_request_reset_reenvia_http_exception(api, bd):
    """El `except HTTPException: raise` del reset no debe tragarse el error."""
    def _http(sql, params):
        raise HTTPException(status_code=418, detail="soy una tetera")

    bd.responder("nombre, apellido, email from usuarios", _http)

    r = api.post("/auth/request-reset", json={"email": "uat@example.com"})

    assert r.status_code == 418
    assert r.json()["detail"] == "soy una tetera"


# ------------------------------------------------------------- GET /api/citas
def test_citas_conexion_caida_en_el_endpoint(api, bd, monkeypatch):
    _sin_conexion_en_endpoint(monkeypatch)

    r = api.get("/api/citas")

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexión"


def test_citas_error_de_bd(api, bd):
    bd.responder("from citas c", _explota)

    r = api.get("/api/citas")

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]


# ------------------------------------------- PUT /api/vet/citas/{id}/estado
def test_vet_estado_conexion_caida_en_el_endpoint(api, bd, monkeypatch):
    bd.usuario["rol"] = "veterinario"
    _sin_conexion_en_endpoint(monkeypatch)

    r = api.put("/api/vet/citas/5/estado", json={"estado": "cancelada"})

    assert r.status_code == 500


def test_vet_estado_error_de_bd_hace_rollback(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("select id_cita, id_usuario_vet, estado from citas", _explota)

    r = api.put("/api/vet/citas/5/estado", json={"estado": "cancelada"})

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]
    bd.conexion.rollback.assert_called_once()


# --------------------------------------------- guardas de los endpoints de vet
@pytest.mark.parametrize(
    "metodo, ruta, json",
    [
        ("get", "/api/vet/mascotas", None),
        ("get", "/api/vet/historial/1", None),
        ("post", "/api/vet/historial", {"id_mascota": 1, "diagnostico": "gripe"}),
        ("get", "/api/vet/citas-hoy", None),
        ("post", "/api/vet/consulta", {"id_cita": 9}),
    ],
)
def test_vet_conexion_caida_en_el_endpoint(api, bd, monkeypatch, metodo, ruta, json):
    bd.usuario["rol"] = "veterinario"
    _sin_conexion_en_endpoint(monkeypatch)

    r = getattr(api, metodo)(ruta, **({"json": json} if json else {}))

    assert r.status_code == 500


@pytest.mark.parametrize(
    "metodo, ruta, json, params",
    [
        ("get", "/api/vet/historial/1/medicamentos", None, None),
        ("post", "/api/vet/historial/1/medicamentos", {"dosis": "1ml", "nombre_personalizado": "Jarabe"}, None),
        ("delete", "/api/vet/historial/medicamentos/1", None, None),
        ("get", "/api/mascotas/1/veterinario", None, None),
        ("get", "/api/mascotas/1/medicamentos", None, None),
        ("get", "/api/veterinarios/disponibles", None, None),
        ("get", "/api/vet/disponibilidad", None, {"fecha": "2027-01-04"}),
        ("get", "/api/vet/horarios", None, {"id_vet": 3, "fecha": "2027-01-04"}),
    ],
)
def test_historial_y_mascotas_conexion_caida(api, bd, monkeypatch, metodo, ruta, json, params):
    _sin_conexion_en_endpoint(monkeypatch)

    kwargs = {}
    if json:
        kwargs["json"] = json
    if params:
        kwargs["params"] = params
    r = getattr(api, metodo)(ruta, **kwargs)

    assert r.status_code == 500


def test_medicamentos_del_historial_rechaza_rol_sin_permiso():
    """Guarda interna: se llama directo porque `require_staff` la filtra antes."""
    import app.main as main_module

    with pytest.raises(HTTPException) as exc:
        asyncio.run(main_module.get_medicamentos_historial(1, {"rol": "usuario"}))

    assert exc.value.status_code == 403


# ------------------------------------------------- POST /api/vet/consulta
def test_consulta_notificacion_al_cliente_falla_sin_romper(api, bd, monkeypatch):
    bd.usuario["rol"] = "veterinario"
    bd.responder("where c.id_cita = %s", dict(_CITA_OK))
    bd.responder("from clientes cl", {"id_usuario": 42, "nombre": "Lucia", "apellido": "Gomez"})
    bd.responder("recepcionista", [])

    cursor = bd.conexion.cursor.return_value
    original = cursor.execute

    def execute(sql, params=None):
        if "'consulta', '/usuario/mis-citas'" in str(sql):
            raise RuntimeError("tabla notificaciones caída")
        return original(sql, params)

    monkeypatch.setattr(cursor, "execute", execute)

    r = api.post("/api/vet/consulta", json={"id_cita": 9, "diagnostico": "gripe"})

    assert r.status_code == 201
    assert bd.queries("insert into notificaciones") == []


# ------------------------------------------------------- GET /api/vet/horarios
def test_horarios_con_columnas_time(api, bd):
    """MySQL puede devolver TIME como objeto `datetime.time`."""
    bd.responder("from veterinario_horarios", {"hora_inicio": time(9, 0), "hora_fin": time(10, 0)})
    bd.responder("estado in", [])

    r = api.get("/api/vet/horarios", params={"id_vet": 3, "fecha": "2027-01-04"})

    assert r.status_code == 200
    body = r.json()
    assert body["hora_inicio"] == "09:00"
    assert body["hora_fin"] == "10:00"
    assert [h["hora"] for h in body["horarios"]] == ["09:00", "09:30"]


# ------------------------------------------------------- correos (app.utils.email)
def test_codigo_verificacion_falla_por_api_de_brevo(monkeypatch):
    from app.utils import email as email_mod

    monkeypatch.setenv("BREVO_API_KEY", "clave-falsa")

    def _sin_red(*args, **kwargs):
        raise RuntimeError("sin red")

    monkeypatch.setattr(email_mod.urllib.request, "urlopen", _sin_red)

    assert email_mod.send_verification_code_email("a@b.com", "Ana", "Perez", "123456") is False


@pytest.mark.parametrize(
    "funcion, args",
    [
        ("send_reset_email", ("a@b.com", "Ana", "Perez", "token-de-prueba")),
        ("send_cita_email", ("a@b.com", "Ana", "Perez", dict(_CITA_DATA))),
        ("send_recordatorio_email", ("a@b.com", "Ana", "Perez", dict(_CITA_DATA))),
    ],
)
def test_correos_smtp_caido_devuelven_false(monkeypatch, funcion, args):
    from app.utils import email as email_mod

    def _smtp_caido(*args_, **kwargs_):
        raise RuntimeError("smtp no disponible")

    monkeypatch.setattr(email_mod.smtplib, "SMTP", _smtp_caido)

    assert getattr(email_mod, funcion)(*args) is False


# -------------------------------------------------------- punto de entrada
def test_punto_de_entrada_no_arranca_uvicorn(monkeypatch, capsys):
    """El bloque `if __name__ == "__main__"` se ejecuta sin lanzar el servidor."""
    falso = types.ModuleType("uvicorn")
    falso.run = MagicMock()
    monkeypatch.setitem(sys.modules, "uvicorn", falso)

    runpy.run_module("app.main", run_name="__main__")

    falso.run.assert_called_once()
    salida = capsys.readouterr().out
    assert "Vet Manager API" in salida


# ---------------------------------------------------- migración línea base
def test_migracion_0001_es_una_linea_base():
    """La revisión 0001 solo marca el punto de partida de Alembic."""
    import importlib.util
    from pathlib import Path

    ruta = (
        Path(__file__).resolve().parents[1]
        / "migrations"
        / "versions"
        / "0001_legacy_schema_baseline.py"
    )
    spec = importlib.util.spec_from_file_location("mig_0001", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)

    assert modulo.revision == "0001_legacy_schema_baseline"
    assert modulo.down_revision is None
    assert modulo.upgrade() is None
    assert modulo.downgrade() is None
