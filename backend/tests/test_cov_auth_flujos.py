"""Cobertura de autenticación y correos de app/main.py (tramos 698-2010).

Objetivo de líneas:
- POST /auth/register, /auth/register/user, /auth/register/admin
- PUT/GET /auth/me, POST /auth/change-password, /auth/login (ramas sin cubrir)
- /auth/request-reset, /auth/confirm-email, /auth/verify-code,
  /auth/resend-code, /auth/resend-confirmation, /auth/reset-password
- helpers de correo: send_reset_email, send_confirmation_email,
  send_invoice_email, decode_token, validate_password_strength,
  validate_corporate_email
- POST /auth/bootstrap-admin

Usa la BD simulada de tests/conftest.py (fixtures `api` y `bd`). Ningún
test abre red: los envíos SMTP se sustituyen por MagicMock.
"""
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import jwt
import pytest
from fastapi import HTTPException

import app.main as main_module

SMTP_ON = {
    "host": "smtp.test", "port": 587,
    "user": "noreply@test.com", "password": "secreto", "from": "noreply@test.com",
}
SMTP_OFF = {"host": "smtp.test", "port": 587, "user": "", "password": "", "from": ""}

CLAVE_ADMIN = "CLAVE-TEST-MAESTRA"


def _explota(sql, params=None):
    """Regla de BD que simula un fallo inesperado de MySQL."""
    raise RuntimeError("fallo simulado de base de datos")


def _datos_registro(**extra):
    datos = {
        "nombre": "Ana", "apellido": "Pérez", "email": "ana@test.com",
        "telefono": "+571234", "direccion": "Calle 1",
        "contraseña": "ClaveSegura123!",
    }
    datos.update(extra)
    return datos


def _datos_admin(**extra):
    datos = {
        "nombre": "Admin", "apellido": "Principal", "email": "admin@veterinaria.co",
        "contraseña": "ClaveSegura123!", "clave_admin": CLAVE_ADMIN,
    }
    datos.update(extra)
    return datos


def _datos_admin_crea(**extra):
    datos = {
        "nombre": "Admin", "email": "admin@veterinaria.co",
        "contraseña": "ClaveSegura123!", "nombre_negocio": "Vet Clinic",
    }
    datos.update(extra)
    return datos


def _smtp_falso():
    """Devuelve (clase SMTP, instancia del servidor) para parchear smtplib."""
    clase = MagicMock()
    instancia = clase.return_value.__enter__.return_value
    return clase, instancia


# ===========================================================================
# POST /auth/bootstrap-admin
# ===========================================================================

def test_bootstrap_admin_sin_bd(api, bd, monkeypatch):
    monkeypatch.setattr(main_module, "ADMIN_CREATE_KEY", CLAVE_ADMIN)
    bd.conexion = None

    r = api.post("/auth/bootstrap-admin", json=_datos_admin())

    assert r.status_code == 500
    assert "Error de conexión a base de datos" in r.json()["detail"]


def test_bootstrap_admin_email_duplicado(api, bd, monkeypatch):
    monkeypatch.setattr(main_module, "ADMIN_CREATE_KEY", CLAVE_ADMIN)
    bd.responder("COUNT(*) AS total", {"total": 0})
    bd.responder("WHERE email = %s", {"id_usuario": 4})

    r = api.post("/auth/bootstrap-admin", json=_datos_admin())

    assert r.status_code == 400
    assert r.json()["detail"] == "El email ya está registrado"
    assert bd.queries("INSERT INTO usuarios") == []


def test_bootstrap_admin_fallo_inesperado(api, bd, monkeypatch):
    monkeypatch.setattr(main_module, "ADMIN_CREATE_KEY", CLAVE_ADMIN)
    bd.responder("COUNT(*) AS total", {"total": 0})
    bd.responder("WHERE email = %s", _explota)

    r = api.post("/auth/bootstrap-admin", json=_datos_admin())

    assert r.status_code == 500
    assert "Error al crear administrador" in r.json()["detail"]
    assert bd.queries("INSERT INTO usuarios") == []


# ===========================================================================
# POST /auth/register
# ===========================================================================

def test_register_sin_bd(api, bd):
    bd.conexion = None

    r = api.post("/auth/register", json=_datos_registro())

    assert r.status_code == 500
    assert "Error de conexión a base de datos" in r.json()["detail"]


def test_register_rechaza_email_duplicado(api, bd):
    bd.responder("WHERE email = %s", {"id_usuario": 8})

    r = api.post("/auth/register", json=_datos_registro())

    assert r.status_code == 400
    assert r.json()["detail"] == "El email ya está registrado"
    assert bd.queries("INSERT INTO usuarios") == []


def test_register_rechaza_contrasena_corta(api, bd):
    r = api.post("/auth/register", json=_datos_registro(contraseña="corta"))

    assert r.status_code == 400
    assert "al menos 8 caracteres" in r.json()["detail"]
    assert bd.queries("INSERT INTO usuarios") == []


def test_register_sin_smtp_activa_la_cuenta(api, bd, monkeypatch):
    monkeypatch.setattr(main_module, "EMAIL_CONFIG", dict(SMTP_OFF))

    r = api.post("/auth/register", json=_datos_registro())

    assert r.status_code == 201
    assert "activada" in r.json()["message"]
    assert r.json()["user_id"] == 1
    activaciones = bd.queries("confirm_token = NULL")
    assert len(activaciones) == 1
    assert "is_active = TRUE" in activaciones[0][0]


def test_register_con_smtp_notifica_admins_y_envia_correo(api, bd, monkeypatch):
    monkeypatch.setattr(main_module, "EMAIL_CONFIG", dict(SMTP_ON))
    capturado = {}

    def _correo(**kwargs):
        capturado.update(kwargs)
        return True

    monkeypatch.setattr(main_module, "send_confirmation_email", _correo)
    bd.responder("AND is_active = 1", [{"id_usuario": 3}, {"id_usuario": 4}])

    r = api.post("/auth/register", json=_datos_registro())

    assert r.status_code == 201
    assert "Revisa tu correo" in r.json()["message"]
    assert r.json()["user_id"] == 1
    assert capturado["to_email"] == "ana@test.com"
    assert len(capturado["confirm_token"]) > 20
    notificaciones = bd.queries("INSERT INTO notificaciones")
    assert len(notificaciones) == 2
    assert notificaciones[0][1][0] == 3


def test_register_sigue_si_falla_la_notificacion_y_el_correo(api, bd, monkeypatch):
    """La notificación a admins y el correo no bloquean el registro (1319, 1333)."""
    monkeypatch.setattr(main_module, "EMAIL_CONFIG", dict(SMTP_ON))
    monkeypatch.setattr(main_module, "send_confirmation_email", lambda **kw: False)
    bd.responder("AND is_active = 1", _explota)

    r = api.post("/auth/register", json=_datos_registro())

    assert r.status_code == 201
    assert "Revisa tu correo" in r.json()["message"]
    assert bd.queries("INSERT INTO notificaciones") == []


def test_register_fallo_inesperado_devuelve_500(api, bd):
    bd.responder("WHERE email = %s", _explota)

    r = api.post("/auth/register", json=_datos_registro())

    assert r.status_code == 500
    assert "Error al registrar usuario" in r.json()["detail"]
    assert "fallo simulado" in r.json()["detail"]


# ===========================================================================
# POST /auth/register/user
# ===========================================================================

def test_register_user_sin_bd(api, bd):
    bd.conexion = None

    r = api.post("/auth/register/user", json=_datos_registro())

    assert r.status_code == 500
    assert "Error de conexión a base de datos" in r.json()["detail"]


def test_register_user_rechaza_email_duplicado(api, bd):
    bd.responder("WHERE email = %s", {"id_usuario": 8})

    r = api.post("/auth/register/user", json=_datos_registro())

    assert r.status_code == 400
    assert r.json()["detail"] == "El email ya está registrado"
    assert bd.queries("INSERT INTO usuarios") == []


def test_register_user_personal_notifica_a_los_admins(api, bd):
    bd.responder("AND is_active = 1", [{"id_usuario": 9}])

    r = api.post("/auth/register/user", json=_datos_registro(rol="recepcionista"))

    assert r.status_code == 201
    body = r.json()
    assert body["requires_approval"] is True
    assert body["rol"] == "recepcionista"
    assert "Solicitud de recepcionista" in body["message"]
    notificaciones = bd.queries("INSERT INTO notificaciones")
    assert len(notificaciones) == 1
    assert "Solicitud de personal pendiente" in notificaciones[0][1]
    solicitud = bd.queries("INSERT INTO usuarios")
    assert len(solicitud) == 1
    assert "recepcionista" in solicitud[0][1]


def test_register_user_personal_sigue_si_falla_la_notificacion(api, bd):
    bd.responder("AND is_active = 1", _explota)

    r = api.post("/auth/register/user", json=_datos_registro(rol="veterinario"))

    assert r.status_code == 201
    assert r.json()["requires_approval"] is True
    assert r.json()["rol"] == "veterinario"


def test_register_user_fallo_inesperado_devuelve_500(api, bd):
    bd.responder("WHERE email = %s", _explota)

    r = api.post("/auth/register/user", json=_datos_registro())

    assert r.status_code == 500
    assert "Error al registrar usuario" in r.json()["detail"]
    assert "fallo simulado" in r.json()["detail"]


# ===========================================================================
# POST /auth/register/admin
# ===========================================================================

def test_register_admin_sin_bd(api, bd):
    bd.conexion = None

    r = api.post("/auth/register/admin", json=_datos_admin_crea())

    assert r.status_code == 500
    assert "Error de conexión a base de datos" in r.json()["detail"]


def test_register_admin_rechaza_contrasena_debil(api, bd):
    r = api.post("/auth/register/admin", json=_datos_admin_crea(contraseña="corta"))

    assert r.status_code == 400
    assert "al menos 8 caracteres" in r.json()["detail"]
    assert bd.queries("INSERT INTO usuarios") == []


def test_register_admin_rechaza_email_no_corporativo(api, bd):
    r = api.post(
        "/auth/register/admin",
        json=_datos_admin_crea(email="user!name@example.com"),
    )

    assert r.status_code == 400
    assert "formato válido" in r.json()["detail"]
    assert bd.queries("INSERT INTO usuarios") == []


def test_register_admin_rechaza_email_duplicado(api, bd):
    bd.responder("WHERE email = %s", {"id_usuario": 3})

    r = api.post("/auth/register/admin", json=_datos_admin_crea())

    assert r.status_code == 400
    assert r.json()["detail"] == "El email ya está registrado"
    assert bd.queries("INSERT INTO usuarios") == []


def test_register_admin_registra_la_solicitud(api, bd):
    r = api.post("/auth/register/admin", json=_datos_admin_crea())

    assert r.status_code == 201
    body = r.json()
    assert "Solicitud de administrador" in body["message"]
    assert body["user_id"] == 1
    inserts = bd.queries("INSERT INTO usuarios")
    assert len(inserts) == 1
    assert "'administrador'" in inserts[0][0]


def test_register_admin_fallo_inesperado_devuelve_500(api, bd):
    bd.responder("WHERE email = %s", _explota)

    r = api.post("/auth/register/admin", json=_datos_admin_crea())

    assert r.status_code == 500
    assert "Error al registrar administrador" in r.json()["detail"]
    assert "fallo simulado" in r.json()["detail"]


# ===========================================================================
# POST /auth/login (ramas sin cubrir dentro del tramo)
# ===========================================================================

def test_login_sin_bd(api, bd):
    bd.conexion = None

    r = api.post("/auth/login", json={"email": "ana@test.com", "contraseña": "ClaveSegura123!"})

    assert r.status_code == 500
    assert "Error de conexión a base de datos" in r.json()["detail"]


def test_login_cuenta_inactiva(api, bd):
    hash_ok = main_module.get_password_hash("ClaveSegura123!")
    bd.responder(
        "contrasea, rol, tipo_documento",
        {"contrasea": hash_ok, "is_active": 0, "confirm_token": None},
    )

    r = api.post("/auth/login", json={"email": "ana@test.com", "contraseña": "ClaveSegura123!"})

    assert r.status_code == 403
    assert "pendiente de aprobación" in r.json()["detail"]


def test_login_email_sin_confirmar(api, bd):
    hash_ok = main_module.get_password_hash("ClaveSegura123!")
    bd.responder(
        "contrasea, rol, tipo_documento",
        {"contrasea": hash_ok, "is_active": 1, "confirm_token": "token-pendiente"},
    )

    r = api.post("/auth/login", json={"email": "ana@test.com", "contraseña": "ClaveSegura123!"})

    assert r.status_code == 403
    assert "confirmar tu correo" in r.json()["detail"]


def test_login_fallo_inesperado_devuelve_500(api, bd):
    bd.responder("contrasea, rol, tipo_documento", _explota)

    r = api.post("/auth/login", json={"email": "ana@test.com", "contraseña": "ClaveSegura123!"})

    assert r.status_code == 500
    assert "Error al iniciar sesión" in r.json()["detail"]


# ===========================================================================
# GET /auth/me
# ===========================================================================

def test_get_me_devuelve_el_perfil(api, bd):
    r = api.get("/auth/me")

    assert r.status_code == 200
    body = r.json()
    assert body["id_usuario"] == 1
    assert body["rol"] == "administrador"
    assert body["email"] == "uat@example.com"


def test_get_me_usuario_inexistente_404(api, bd):
    # Solo la consulta final del endpoint contiene "direccion_negocio"; la de
    # autenticación no, así que el guard sigue viendo al usuario de prueba.
    bd.responder("direccion_negocio", None)

    r = api.get("/auth/me")

    assert r.status_code == 404
    assert r.json()["detail"] == "Usuario no encontrado"


def test_get_me_fallo_inesperado_devuelve_500(api, bd):
    bd.responder("direccion_negocio", _explota)

    r = api.get("/auth/me")

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


def test_get_me_sin_bd(api, monkeypatch):
    monkeypatch.setattr(main_module, "get_db_connection", lambda: None)

    r = api.get("/auth/me")

    assert r.status_code == 500
    assert "Error de conexión a base de datos" in r.json()["detail"]


# ===========================================================================
# PUT /auth/me
# ===========================================================================

def test_update_me_sin_campos_no_toca_la_bd(api, bd):
    r = api.put("/auth/me", json={})

    assert r.status_code == 200
    body = r.json()
    assert "No se enviaron campos" in body["message"]
    assert body["user"]["id_usuario"] == 1
    assert bd.queries("UPDATE usuarios") == []


def test_update_me_actualiza_todos_los_campos(api, bd):
    r = api.put("/auth/me", json={
        "nombre": "Nuevo", "apellido": "Apellido", "email": "nuevo@test.com",
        "telefono": "3001234567", "direccion": "Cra 1 # 2-3",
        "tipo_documento": "NIT", "numero_documento": "9001234567",
        "nombre_negocio": "Vet Clinic", "direccion_negocio": "Cra 4 # 5-6",
        "especialidad": "Cirugía", "anos_experiencia": 7,
    })

    assert r.status_code == 200
    body = r.json()
    assert body["message"] == "Perfil actualizado exitosamente"
    assert body["user"]["nombre"] == "UAT"
    actualizaciones = bd.queries("UPDATE usuarios SET")
    assert len(actualizaciones) == 1
    sql, params = actualizaciones[0]
    assert "anos_experiencia = %s" in sql
    assert "direccion_negocio = %s" in sql
    assert 7 in params
    assert params[-1] == 1  # WHERE id_usuario = %s con el usuario de la sesión


def test_update_me_rechaza_email_de_otro_usuario(api, bd):
    bd.responder("email = %s AND id_usuario", {"id_usuario": 2})

    r = api.put("/auth/me", json={"email": "ocupado@test.com"})

    assert r.status_code == 400
    assert "Email ya registrado" in r.json()["detail"]
    assert bd.queries("UPDATE usuarios") == []


def test_update_me_fallo_inesperado_devuelve_500(api, bd):
    bd.responder("email = %s AND id_usuario", _explota)

    r = api.put("/auth/me", json={"email": "nuevo@test.com"})

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


def test_update_me_sin_bd(api, monkeypatch):
    monkeypatch.setattr(main_module, "get_db_connection", lambda: None)

    r = api.put("/auth/me", json={"nombre": "Nuevo"})

    assert r.status_code == 500
    assert "Error de conexión a base de datos" in r.json()["detail"]


# ===========================================================================
# POST /auth/change-password
# ===========================================================================

def test_change_password_contrasena_nueva_corta(api):
    r = api.post("/auth/change-password", json={
        "contraseña_actual": "ClaveSegura123!", "nueva_contraseña": "corta",
    })

    assert r.status_code == 400
    assert "al menos 8 caracteres" in r.json()["detail"]


def test_change_password_sin_bd(api, monkeypatch):
    monkeypatch.setattr(main_module, "get_db_connection", lambda: None)

    r = api.post("/auth/change-password", json={
        "contraseña_actual": "ClaveSegura123!", "nueva_contraseña": "NuevaClave123!",
    })

    assert r.status_code == 500
    assert "Error de conexión a base de datos" in r.json()["detail"]


def test_change_password_actual_incorrecta(api, bd):
    hash_otra = main_module.get_password_hash("OtraClave123!")
    bd.responder("SELECT contrasea FROM usuarios", {"contrasea": hash_otra})

    r = api.post("/auth/change-password", json={
        "contraseña_actual": "ClaveSegura123!", "nueva_contraseña": "NuevaClave123!",
    })

    assert r.status_code == 400
    assert "La contraseña actual es incorrecta" in r.json()["detail"]
    assert bd.queries("UPDATE usuarios SET contrasea") == []


def test_change_password_sin_fila_de_usuario(api, bd):
    bd.responder("SELECT contrasea FROM usuarios", None)

    r = api.post("/auth/change-password", json={
        "contraseña_actual": "ClaveSegura123!", "nueva_contraseña": "NuevaClave123!",
    })

    assert r.status_code == 400
    assert "La contraseña actual es incorrecta" in r.json()["detail"]


def test_change_password_actualiza_la_contraseña(api, bd):
    hash_ok = main_module.get_password_hash("ClaveSegura123!")
    bd.responder("SELECT contrasea FROM usuarios", {"contrasea": hash_ok})

    r = api.post("/auth/change-password", json={
        "contraseña_actual": "ClaveSegura123!", "nueva_contraseña": "NuevaClave123!",
    })

    assert r.status_code == 200
    assert r.json()["message"] == "Contraseña actualizada exitosamente"
    cambios = bd.queries("UPDATE usuarios SET contrasea")
    assert len(cambios) == 1
    assert cambios[0][1][1] == 1  # id_usuario de la sesión


def test_change_password_fallo_inesperado_devuelve_500(api, bd):
    bd.responder("SELECT contrasea FROM usuarios", _explota)

    r = api.post("/auth/change-password", json={
        "contraseña_actual": "ClaveSegura123!", "nueva_contraseña": "NuevaClave123!",
    })

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ===========================================================================
# POST /auth/request-reset
# ===========================================================================

def test_request_reset_sin_bd(api, bd):
    bd.conexion = None

    r = api.post("/auth/request-reset", json={"email": "ana@test.com"})

    assert r.status_code == 500
    assert "Error de conexión a base de datos" in r.json()["detail"]


def test_request_reset_guarda_token_y_envia_correo(api, bd, monkeypatch):
    monkeypatch.setattr(main_module, "EMAIL_CONFIG", dict(SMTP_ON))
    capturado = {}

    def _correo(**kwargs):
        capturado.update(kwargs)
        return True

    monkeypatch.setattr(main_module, "send_reset_email", _correo)
    bd.responder("apellido, email FROM usuarios", {
        "id_usuario": 5, "nombre": "Ana", "apellido": "Pérez", "email": "ana@test.com",
    })

    r = api.post("/auth/request-reset", json={"email": "ana@test.com"})

    assert r.status_code == 200
    assert "Si el correo está registrado" in r.json()["message"]
    assert "token" not in r.json()["message"].lower()
    assert capturado["to_email"] == "ana@test.com"
    assert len(capturado["reset_token"]) > 20
    guardados = bd.queries("SET reset_token = %s")
    assert len(guardados) == 1
    assert guardados[0][1][2] == 5  # id_usuario del destinatario


def test_request_reset_fallo_inesperado_devuelve_500(api, bd):
    bd.responder("apellido, email FROM usuarios", _explota)

    r = api.post("/auth/request-reset", json={"email": "ana@test.com"})

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ===========================================================================
# POST /auth/confirm-email
# ===========================================================================

def test_confirm_email_sin_bd(api, bd):
    bd.conexion = None

    r = api.post("/auth/confirm-email", json={"token": "tok"})

    assert r.status_code == 500
    assert "Error de conexión" in r.json()["detail"]


def test_confirm_email_token_invalido(api, bd):
    # Sin reglas la consulta por confirm_token no encuentra fila (bd.uno = None).
    r = api.post("/auth/confirm-email", json={"token": "no-existe"})

    assert r.status_code == 400
    assert r.json()["detail"] == "Token inválido o expirado"


def test_confirm_email_token_sin_caducidad(api, bd):
    bd.responder("WHERE confirm_token = %s", {
        "id_usuario": 9, "confirm_token_expires": None, "reset_token_expires": None,
    })

    r = api.post("/auth/confirm-email", json={"token": "tok-antiguo"})

    assert r.status_code == 400
    assert r.json()["detail"] == "Token inválido o expirado"


def test_confirm_email_usa_caducidad_de_reset_como_compatibilidad(api, bd):
    futuro = datetime.utcnow() + timedelta(hours=1)  # NOSONAR: DATETIME naive
    bd.responder("WHERE confirm_token = %s", {
        "id_usuario": 9, "confirm_token_expires": None, "reset_token_expires": futuro,
    })

    r = api.post("/auth/confirm-email", json={"token": "tok"})

    assert r.status_code == 200
    assert "confirmada" in r.json()["message"]
    activaciones = bd.queries("confirm_token = NULL")
    assert len(activaciones) == 1
    assert "is_active = TRUE" in activaciones[0][0]


def test_confirm_email_fallo_inesperado_devuelve_500(api, bd):
    bd.responder("WHERE confirm_token = %s", _explota)

    r = api.post("/auth/confirm-email", json={"token": "tok"})

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ===========================================================================
# POST /auth/verify-code
# ===========================================================================

def test_verify_code_sin_bd(api, bd):
    bd.conexion = None

    r = api.post("/auth/verify-code", json={"email": "ana@test.com", "codigo": "123456"})

    assert r.status_code == 500
    assert "Error de conexión" in r.json()["detail"]


def test_verify_code_cuenta_ya_verificada(api, bd):
    bd.responder("codigo_verificacion = %s", {
        "id_usuario": 7, "nombre": "Ana", "apellido": "Pérez", "email": "ana@test.com",
        "rol": "usuario", "tipo_documento": None, "numero_documento": None,
        "codigo_expires": datetime.utcnow() + timedelta(minutes=5),  # NOSONAR
        "is_active": 1,
    })

    r = api.post("/auth/verify-code", json={"email": "ana@test.com", "codigo": "123456"})

    assert r.status_code == 400
    assert "ya está verificada" in r.json()["detail"]
    assert bd.queries("is_active = TRUE") == []


def test_verify_code_fallo_inesperado_devuelve_500(api, bd):
    bd.responder("codigo_verificacion = %s", _explota)

    r = api.post("/auth/verify-code", json={"email": "ana@test.com", "codigo": "123456"})

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ===========================================================================
# POST /auth/resend-code
# ===========================================================================

def test_resend_code_sin_bd(api, bd):
    bd.conexion = None

    r = api.post("/auth/resend-code", json={"email": "ana@test.com"})

    assert r.status_code == 500
    assert "Error de conexión" in r.json()["detail"]


def test_resend_code_cuenta_inexistente_respuesta_generica(api, bd):
    # Sin reglas la consulta con is_active = FALSE no encuentra fila.
    r = api.post("/auth/resend-code", json={"email": "nadie@test.com"})

    assert r.status_code == 200
    assert "código nuevo" in r.json()["message"]
    assert bd.queries("SET codigo_verificacion = %s") == []


# ===========================================================================
# POST /auth/resend-confirmation
# ===========================================================================

def test_resend_confirmation_sin_bd(api, bd):
    bd.conexion = None

    r = api.post("/auth/resend-confirmation", json={"email": "ana@test.com"})

    assert r.status_code == 500
    assert "Error de conexión" in r.json()["detail"]


def test_resend_confirmation_cuenta_inexistente_respuesta_generica(api, bd):
    r = api.post("/auth/resend-confirmation", json={"email": "nadie@test.com"})

    assert r.status_code == 200
    assert "recibirás un correo" in r.json()["message"]
    assert bd.queries("SET confirm_token = %s") == []


def test_resend_confirmation_regenera_token_y_envia(api, bd, monkeypatch):
    monkeypatch.setattr(main_module, "EMAIL_CONFIG", dict(SMTP_ON))
    capturas = []
    monkeypatch.setattr(
        main_module, "send_confirmation_email",
        lambda *args: capturas.append(args) or True,
    )
    bd.responder("confirm_token IS NOT NULL", {
        "id_usuario": 9, "nombre": "Ana", "apellido": "Pérez", "email": "ana@test.com",
    })

    r = api.post("/auth/resend-confirmation", json={"email": "ana@test.com"})

    assert r.status_code == 200
    assert "recibirás un correo" in r.json()["message"]
    assert len(capturas) == 1
    args = capturas[0]
    assert args[0] == "ana@test.com"
    assert args[1] == "Ana"
    assert args[2] == "Pérez"
    assert len(args[3]) > 20
    guardados = bd.queries("SET confirm_token = %s")
    assert len(guardados) == 1


def test_resend_confirmation_sigue_si_falla_el_envio(api, bd, monkeypatch):
    monkeypatch.setattr(main_module, "EMAIL_CONFIG", dict(SMTP_ON))

    def _falla(*args, **kwargs):
        raise RuntimeError("SMTP caído")

    monkeypatch.setattr(main_module, "send_confirmation_email", _falla)
    bd.responder("confirm_token IS NOT NULL", {
        "id_usuario": 9, "nombre": "Ana", "apellido": "Pérez", "email": "ana@test.com",
    })

    r = api.post("/auth/resend-confirmation", json={"email": "ana@test.com"})

    assert r.status_code == 200
    assert "recibirás un correo" in r.json()["message"]
    assert len(bd.queries("SET confirm_token = %s")) == 1


# ===========================================================================
# POST /auth/reset-password
# ===========================================================================

def test_reset_password_sin_bd(api, bd):
    bd.conexion = None

    r = api.post("/auth/reset-password", json={"token": "tok", "new_password": "NuevaClave123!"})

    assert r.status_code == 500
    assert "Error de conexión" in r.json()["detail"]


def test_reset_password_token_invalido(api, bd):
    # Sin reglas la consulta por reset_token no encuentra fila.
    r = api.post("/auth/reset-password", json={"token": "no-existe", "new_password": "NuevaClave123!"})

    assert r.status_code == 400
    assert r.json()["detail"] == "Token inválido o expirado"
    assert bd.queries("UPDATE usuarios SET contrasea") == []


def test_reset_password_cambia_la_contraseña(api, bd):
    bd.responder("WHERE reset_token = %s", {
        "id_usuario": 5, "reset_token_expires": datetime.utcnow() + timedelta(hours=1),  # NOSONAR
    })

    r = api.post("/auth/reset-password", json={"token": "tok", "new_password": "NuevaClave123!"})

    assert r.status_code == 200
    assert r.json()["message"] == "Contraseña actualizada exitosamente"
    cambios = bd.queries("UPDATE usuarios SET contrasea")
    assert len(cambios) == 1
    assert "reset_token = NULL" in cambios[0][0]
    assert cambios[0][1][1] == 5


def test_reset_password_fallo_inesperado_devuelve_500(api, bd):
    bd.responder("WHERE reset_token = %s", _explota)

    r = api.post("/auth/reset-password", json={"token": "tok", "new_password": "NuevaClave123!"})

    assert r.status_code == 500
    assert "fallo simulado" in r.json()["detail"]


# ===========================================================================
# Validadores y decode_token (funciones sueltas)
# ===========================================================================

def test_validate_password_strength_rechaza_cada_debilidad():
    casos = [
        ("Corta1!", "al menos 8 caracteres"),
        ("minuscula1!", "una letra mayúscula"),
        ("MAYUSCULA1!", "una letra minúscula"),
        ("SinNumero!", "un número"),
        ("SinSimbolo1", "un símbolo"),
    ]
    for password, esperado in casos:
        with pytest.raises(HTTPException) as exc:
            main_module.validate_password_strength(password)
        assert exc.value.status_code == 400
        assert esperado in exc.value.detail


def test_validate_password_strength_acepta_password_fuerte():
    assert main_module.validate_password_strength("ClaveSegura123!") is None


def test_validate_corporate_email_ramas():
    assert main_module.validate_corporate_email("admin@veterinaria.co") is None

    with pytest.raises(HTTPException) as exc:
        main_module.validate_corporate_email("sin-arroba")
    assert exc.value.status_code == 400
    assert "formato válido" in exc.value.detail


def test_decode_token_acepta_token_valido():
    token = main_module.create_access_token({"id": 42, "rol": "usuario"})
    payload = main_module.decode_token(token)
    assert payload["id"] == 42
    assert payload["rol"] == "usuario"


def test_decode_token_devuelve_none_si_es_invalido_o_caducado():
    assert main_module.decode_token("esto-no-es-un-jwt") is None

    caducado = jwt.encode(
        {"id": 1, "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        main_module.SECRET_KEY,
        algorithm=main_module.ALGORITHM,
    )
    assert main_module.decode_token(caducado) is None


# ===========================================================================
# Helpers de correo (sin red: smtplib.SMTP sustituido)
# ===========================================================================

def test_send_reset_email_envia_por_smtp(monkeypatch):
    monkeypatch.setattr(main_module, "EMAIL_CONFIG", dict(SMTP_ON))
    clase, instancia = _smtp_falso()
    monkeypatch.setattr(main_module.smtplib, "SMTP", clase)

    assert main_module.send_reset_email("ana@test.com", "Ana", "Pérez", "TOKEN123") is True

    clase.assert_called_once()
    assert clase.call_args.args[0] == "smtp.test"
    assert clase.call_args.args[1] == 587
    instancia.starttls.assert_called_once()
    instancia.login.assert_called_once_with("noreply@test.com", "secreto")
    mensaje = instancia.send_message.call_args.args[0]
    assert mensaje["To"] == "ana@test.com"
    assert "Recuperacion" in mensaje["Subject"]


def test_send_reset_email_falla_sin_lanzar(monkeypatch):
    monkeypatch.setattr(main_module, "EMAIL_CONFIG", dict(SMTP_ON))

    def _sin_red(*args, **kwargs):
        raise OSError("sin red")

    monkeypatch.setattr(main_module.smtplib, "SMTP", _sin_red)

    assert main_module.send_reset_email("ana@test.com", "Ana", "Pérez", "TOKEN123") is False


def test_send_confirmation_email_envia_por_smtp(monkeypatch):
    monkeypatch.setattr(main_module, "EMAIL_CONFIG", dict(SMTP_ON))
    clase, instancia = _smtp_falso()
    monkeypatch.setattr(main_module.smtplib, "SMTP", clase)

    assert main_module.send_confirmation_email(
        "ana@test.com", "Ana", "Pérez", "TOKEN123"
    ) is True

    clase.assert_called_once()
    instancia.starttls.assert_called_once()
    mensaje = instancia.send_message.call_args.args[0]
    assert mensaje["To"] == "ana@test.com"
    assert "Confirma tu cuenta" in mensaje["Subject"]


def test_send_confirmation_email_falla_en_el_login(monkeypatch):
    monkeypatch.setattr(main_module, "EMAIL_CONFIG", dict(SMTP_ON))
    clase, instancia = _smtp_falso()
    instancia.login.side_effect = OSError("auth rechazada")
    monkeypatch.setattr(main_module.smtplib, "SMTP", clase)

    assert main_module.send_confirmation_email(
        "ana@test.com", "Ana", "Pérez", "TOKEN123"
    ) is False


FACTURA = {
    "numero": "F-001",
    "fecha": "2026-12-01 10:00:00",
    "fecha_vencimiento": "2026-12-15 23:59:59",
    "subtotal": 10000.0,
    "iva": 1900.0,
    "total": 11900.0,
    "detalles": [
        {"descripcion": "Consulta", "cantidad": 1,
         "precio_unitario": 10000.0, "subtotal": 10000.0},
        {"descripcion": "Vacuna", "cantidad": 2,
         "precio_unitario": 500.0, "subtotal": 1000.0},
    ],
}


def test_send_invoice_email_con_vencimiento_parseado(monkeypatch):
    monkeypatch.setattr(main_module, "EMAIL_CONFIG", dict(SMTP_ON))
    clase, instancia = _smtp_falso()
    monkeypatch.setattr(main_module.smtplib, "SMTP", clase)

    assert main_module.send_invoice_email(
        "cliente@test.com", "Luna", "Gómez", dict(FACTURA)
    ) is True

    clase.assert_called_once()
    mensaje = instancia.send_message.call_args.args[0]
    assert mensaje["To"] == "cliente@test.com"
    assert mensaje["Subject"] == "Factura F-001 - Vet Manager"
    cuerpo = mensaje.get_payload()[1].get_payload(decode=True).decode("utf-8")
    assert "F-001" in cuerpo
    assert "15/12/2026" in cuerpo  # fecha formateada dd/mm/yyyy


def test_send_invoice_email_sin_fecha_de_vencimiento(monkeypatch):
    monkeypatch.setattr(main_module, "EMAIL_CONFIG", dict(SMTP_ON))
    clase, instancia = _smtp_falso()
    monkeypatch.setattr(main_module.smtplib, "SMTP", clase)

    factura = dict(FACTURA)
    factura.pop("fecha_vencimiento")

    assert main_module.send_invoice_email(
        "cliente@test.com", "Luna", "Gómez", factura
    ) is True

    mensaje = instancia.send_message.call_args.args[0]
    cuerpo = mensaje.get_payload()[1].get_payload(decode=True).decode("utf-8")
    assert "F-001" in cuerpo
    assert "No definida" not in cuerpo
    assert "Fecha limite de pago" not in cuerpo


def test_send_invoice_email_tolera_fechas_raras(monkeypatch):
    monkeypatch.setattr(main_module, "EMAIL_CONFIG", dict(SMTP_ON))
    clase, instancia = _smtp_falso()
    monkeypatch.setattr(main_module.smtplib, "SMTP", clase)

    # Formato no parseable: el try/except la deja tal cual.
    factura_rara = dict(FACTURA)
    factura_rara["fecha_vencimiento"] = "15/12/2026"
    assert main_module.send_invoice_email(
        "cliente@test.com", "Luna", "Gómez", factura_rara
    ) is True

    # Objeto no string: se omite la conversión (isinstance == False).
    factura_objeto = dict(FACTURA)
    factura_objeto["fecha_vencimiento"] = datetime(2026, 12, 15, 23, 59, 59)
    assert main_module.send_invoice_email(
        "cliente@test.com", "Luna", "Gómez", factura_objeto
    ) is True

    assert instancia.send_message.call_count == 2


def test_send_invoice_email_falla_sin_lanzar(monkeypatch):
    monkeypatch.setattr(main_module, "EMAIL_CONFIG", dict(SMTP_ON))

    def _sin_red(*args, **kwargs):
        raise OSError("sin red")

    monkeypatch.setattr(main_module.smtplib, "SMTP", _sin_red)

    assert main_module.send_invoice_email(
        "cliente@test.com", "Luna", "Gómez", dict(FACTURA)
    ) is False
