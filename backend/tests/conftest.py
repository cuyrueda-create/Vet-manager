# Configuración común de las pruebas del backend.
# Las variables de entorno se definen ANTES de importar la aplicación porque
# app/core/config.py exige SECRET_KEY (falla cerrada si falta).
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("SECRET_KEY", "clave_de_prueba_no_para_produccion")
os.environ.setdefault("ADMIN_CREATE_KEY", "TEST-ADMIN-KEY")
# APP_VERSION/APP_ENV se FIJAN (no setdefault): la imagen Docker define
# APP_VERSION=dev y los tests de /health exigen un valor determinista.
os.environ["APP_VERSION"] = "test"
os.environ["APP_ENV"] = "test"
os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_PORT", "3307")
os.environ.setdefault("DB_NAME", "vet_manager_test")

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def conexion_falsa():
    """Falsa conexión a MySQL: devuelve un objeto con close()."""
    conn = MagicMock()
    return conn


@pytest.fixture()
def client(monkeypatch):
    """Cliente de prueba SIN arrancar el lifespan (no hay MySQL en CI).

    get_db_connection se reemplaza por una función que devuelve None, es decir,
    el escenario de "base de datos no disponible".
    """
    import app.main as main_module

    monkeypatch.setattr(main_module, "get_db_connection", lambda: None)
    return TestClient(main_module.app)


@pytest.fixture()
def client_con_bd(monkeypatch, conexion_falsa):
    """Cliente de prueba con una conexión a base de datos simulada."""
    import app.main as main_module

    monkeypatch.setattr(main_module, "get_db_connection", lambda: conexion_falsa)
    return TestClient(main_module.app)


# ---------------------------------------------------------------------------
# BD simulada con respuestas configurables + cliente autenticado.
#
# Uso típico:
#
#     def test_x(api, bd):
#         bd.responder("FROM citas", [{"id_cita": 1, "estado": "programada"}])
#         r = api.get("/api/citas")
#         assert r.status_code == 200
#
# Reglas: se evalúan de la más reciente a la más antigua y coinciden por
# subcadena (sin distinguir mayúsculas) o por regex si se pasa `re.compile`.
# El valor puede ser un objeto o una función `lambda sql, params: ...`.
# ---------------------------------------------------------------------------
USUARIO_PRUEBA = {
    "id_usuario": 1,
    "nombre": "UAT",
    "apellido": "Tester",
    "email": "uat@example.com",
    "rol": "administrador",
    "tipo_documento": "CC",
    "numero_documento": "1000000000",
    "is_active": 1,
}


class CursorSimulado:
    """Cursor que registra el SQL y responde según las reglas de la BD."""

    def __init__(self, bd):
        self._bd = bd
        self.lastrowid = 1
        self.rowcount = 1
        self.description = (("id",),)

    def execute(self, sql, params=None):
        self._bd.sql.append((sql, params))
        self._bd.ultimo_sql = sql
        return self.rowcount

    def executemany(self, sql, seq=None):
        self._bd.sql.append((sql, seq))
        self._bd.ultimo_sql = sql
        return self.rowcount

    def fetchone(self):
        valor = self._bd._resolver(self._bd.ultimo_sql)
        if isinstance(valor, (list, tuple)):
            return valor[0] if valor else None
        return valor

    def fetchall(self):
        valor = self._bd._resolver(self._bd.ultimo_sql)
        if valor is None:
            return []
        if isinstance(valor, (list, tuple)):
            return list(valor)
        return [valor]

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class BD:
    """Falsa conexión a MySQL compartida por la petición de prueba."""

    def __init__(self, usuario=None):
        self.usuario = dict(USUARIO_PRUEBA)
        if usuario:
            self.usuario.update(usuario)
        self.sql = []
        self.ultimo_sql = ""
        self.reglas = []
        self.uno = None
        self.todos = []
        self.conexion = MagicMock()
        self.conexion.cursor.return_value = CursorSimulado(self)

    def responder(self, patron, valor=None):
        """Añade una regla de respuesta (la más reciente gana)."""
        self.reglas.insert(0, (patron, valor))
        return self

    def queries(self, patron=None):
        """SQL registrados, opcionalmente filtrados por subcadena/regex."""
        return [
            (sql, params)
            for sql, params in self.sql
            if patron is None or _coincide(sql, patron)
        ]

    def _resolver(self, sql):
        for patron, valor in self.reglas:
            if _coincide(sql, patron):
                if callable(valor):
                    return valor(sql, self.ultimo_params)
                return valor
        if sql and "FROM usuarios WHERE id_usuario" in sql:
            return dict(self.usuario)
        return self.uno

    @property
    def ultimo_params(self):
        return self.sql[-1][1] if self.sql else None


def _coincide(sql, patron):
    import re

    if hasattr(patron, "search"):
        return bool(patron.search(sql or ""))
    return str(patron).lower() in (sql or "").lower()


@pytest.fixture()
def bd():
    return BD()


@pytest.fixture()
def api(monkeypatch, bd):
    """TestClient con sesión válida y BD simulada.

    El usuario lo define `bd.usuario` (rol por defecto `administrador`);
    cámbialo antes de la petición para probar otros roles. Todas las
    respuestas de BD salen de las reglas de `bd.responder(...)`.
    """
    import app.main as main_module
    from app.core import auth as auth_mod
    from app.core.security import create_access_token

    for modulo in (main_module, auth_mod):
        monkeypatch.setattr(modulo, "get_db_connection", lambda *a, **k: bd.conexion)

    try:
        from app.api.v1 import admin as admin_mod
        from app.api.v1 import clientes as clientes_mod

        for modulo in (admin_mod, clientes_mod):
            monkeypatch.setattr(modulo, "get_db_connection", lambda *a, **k: bd.conexion)
    except ImportError:  # pragma: no cover
        pass

    token = create_access_token({"id": bd.usuario["id_usuario"]})
    cliente = TestClient(main_module.app)
    cliente.headers.update({"Authorization": f"Bearer {token}"})
    return cliente
