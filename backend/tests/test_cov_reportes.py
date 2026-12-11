# Tests de cobertura para los endpoints de REPORTES de app/main.py.
# Cubre: POST /api/reportes, GET /api/reportes y los reportes por rol
# (admin, veterinario, recepcionista): éxito, 403 por rol, 400, 500 sin
# conexión y 500 con error de BD.
import asyncio
from datetime import date

import pytest
from fastapi import HTTPException


# ---------------------------------------------------------------------------
# POST /api/reportes
# ---------------------------------------------------------------------------

def test_post_reporte_guarda_contenido(api, bd):
    bd.responder("insert into reportes", None)
    r = api.post("/api/reportes", json={"tipo": "inventario", "contenido": {"a": 1}})

    assert r.status_code == 201
    body = r.json()
    assert body["id_reporte"] == 1
    assert "generado" in body["message"]

    consultas = bd.queries("insert into reportes")
    assert len(consultas) == 1
    sql, params = consultas[0]
    assert params[0] == "inventario"
    assert params[1] == 1  # id del usuario autenticado
    assert '"a": 1' in params[2]  # contenido serializado en JSON


def test_post_reporte_sin_contenido_devuelve_400(api, bd):
    r = api.post("/api/reportes", json={"tipo": "x"})

    assert r.status_code == 400
    assert "contenido" in r.json()["detail"].lower()
    assert bd.queries("insert into reportes") == []


def test_post_reporte_sin_conexion_devuelve_500(api, bd):
    # Vía HTTP la dependencia get_current_user falla primero
    # ("Error de conexión a BD"); la guarda propia del endpoint se prueba
    # en test_generar_reporte_guarda_conexion_nula.
    bd.conexion = None
    r = api.post("/api/reportes", json={"tipo": "x", "contenido": {}})

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexión a BD"


def test_generar_reporte_guarda_conexion_nula(api, bd):
    """Llamada directa: cubre la guarda `if not connection` del endpoint,
    inalcanzable vía HTTP porque get_current_user devuelve 500 antes."""
    import app.main as main_module

    bd.conexion = None

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            main_module.generar_reporte(
                {"tipo": "x", "contenido": {}}, current_user=dict(bd.usuario)
            )
        )

    assert exc_info.value.status_code == 500
    assert exc_info.value.detail == "Error de conexión"


def test_post_reporte_error_commit_devuelve_500_y_hace_rollback(api, bd):
    bd.conexion.commit.side_effect = Exception("boom")

    r = api.post("/api/reportes", json={"tipo": "x", "contenido": {}})

    assert r.status_code == 500
    assert "boom" in r.json()["detail"]
    bd.conexion.rollback.assert_called()


# ---------------------------------------------------------------------------
# GET /api/reportes
# ---------------------------------------------------------------------------

def test_listar_reportes_como_admin_sin_filtro(api, bd):
    bd.responder("from reportes r", [
        {"id_reporte": 3, "tipo": "caja", "contenido": "{}"},
        {"id_reporte": 2, "tipo": "vet", "contenido": "{}"},
    ])

    r = api.get("/api/reportes")

    assert r.status_code == 200
    filas = r.json()
    assert len(filas) == 2
    assert filas[0]["id_reporte"] == 3

    consultas = bd.queries("from reportes r")
    assert len(consultas) == 1
    sql, params = consultas[0]
    assert "generado_por = %s" not in sql  # el admin ve todos
    assert params is None


def test_listar_reportes_como_no_admin_filtra_por_usuario(api, bd):
    bd.usuario["rol"] = "recepcionista"
    bd.responder("from reportes r", [{"id_reporte": 9, "tipo": "x", "contenido": "{}"}])

    r = api.get("/api/reportes")

    assert r.status_code == 200
    assert r.json()[0]["id_reporte"] == 9

    sql, params = bd.queries("from reportes r")[0]
    assert "WHERE r.generado_por = %s" in sql
    assert params == (1,)


def test_listar_reportes_sin_conexion_devuelve_500(api, bd):
    # Igual que en POST: la guarda del endpoint es inalcanzable vía HTTP
    # porque get_current_user falla primero.
    bd.conexion = None
    r = api.get("/api/reportes")

    assert r.status_code == 500
    assert r.json()["detail"] == "Error de conexión a BD"


def test_listar_reportes_guarda_conexion_nula(api, bd):
    """Llamada directa: cubre la guarda `if not connection` de GET /api/reportes."""
    import app.main as main_module

    bd.conexion = None

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(main_module.listar_reportes(current_user=dict(bd.usuario)))

    assert exc_info.value.status_code == 500
    assert exc_info.value.detail == "Error de conexión"


def test_listar_reporte_error_bd_devuelve_500(api, bd):
    def _falla(sql, params):
        raise RuntimeError("fallo SQL")

    bd.responder("from reportes r", _falla)

    r = api.get("/api/reportes")

    assert r.status_code == 500
    assert "fallo SQL" in r.json()["detail"]


# ---------------------------------------------------------------------------
# GET /api/reportes/admin/financiero
# ---------------------------------------------------------------------------

def test_financiero_admin_sin_fechas(api, bd):
    bd.responder("as total_ingresos", {"total_ingresos": 1500, "total_facturas": 7})
    bd.responder("group by f.estado", [
        {"metodo": "pagada", "cantidad": 6, "total": 1500},
    ])
    bd.responder("group by mes", [
        {"mes": "2026-12", "total": 900, "facturas": 4},
        {"mes": "2026-11", "total": 600, "facturas": 3},
    ])

    r = api.get("/api/reportes/admin/financiero")

    assert r.status_code == 200
    body = r.json()
    assert body["ingresos"] == {"total_ingresos": 1500, "total_facturas": 7}
    assert body["metodos_pago"][0]["total"] == 1500
    assert [m["mes"] for m in body["ingresos_por_mes"]] == ["2026-12", "2026-11"]

    # Sin fechas: ningún parámetro de rango.
    for _, params in bd.queries("from facturas f"):
        assert params == []


def test_financiero_admin_con_fechas(api, bd):
    bd.responder("as total_ingresos", {"total_ingresos": 0, "total_facturas": 0})
    bd.responder("group by f.estado", [])
    bd.responder("group by mes", [])

    r = api.get(
        "/api/reportes/admin/financiero",
        params={"fecha_inicio": "2026-01-01", "fecha_fin": "2026-01-31"},
    )

    assert r.status_code == 200
    esperado = ["2026-01-01", "2026-01-31 23:59:59"]
    sql_ingresos, params = bd.queries("as total_ingresos")[0]
    assert "WHERE f.fecha BETWEEN %s AND %s" in sql_ingresos
    assert params == esperado
    _, params_mes = bd.queries("group by mes")[0]
    assert params_mes == esperado


def test_financiero_no_admin_devuelve_403(api, bd):
    bd.usuario["rol"] = "veterinario"
    r = api.get("/api/reportes/admin/financiero")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo administradores"
    assert bd.queries("from facturas f") == []


# ---------------------------------------------------------------------------
# GET /api/reportes/admin/personal
# ---------------------------------------------------------------------------

def test_personal_admin_sin_fechas(api, bd):
    bd.responder("u.rol = 'veterinario'", [
        {"id_usuario": 4, "nombre": "Vet", "apellido": "Uno",
         "total_citas": 10, "realizadas": 6, "canceladas": 1, "pendientes": 3},
    ])
    bd.responder("u.rol = 'recepcionista'", [
        {"id_usuario": 5, "nombre": "Rep", "apellido": "Dos",
         "total_citas": 4, "realizadas": 4},
    ])

    r = api.get("/api/reportes/admin/personal")

    assert r.status_code == 200
    body = r.json()
    assert body["veterinarios"][0]["nombre"] == "Vet"
    assert body["veterinarios"][0]["realizadas"] == 6
    assert body["recepcionistas"][0]["id_usuario"] == 5

    for _, params in bd.queries("u.rol = 'veterinario'") + bd.queries("u.rol = 'recepcionista'"):
        assert params == []


def test_personal_admin_con_fechas(api, bd):
    bd.responder("u.rol = 'veterinario'", [])
    bd.responder("u.rol = 'recepcionista'", [])

    r = api.get(
        "/api/reportes/admin/personal",
        params={"fecha_inicio": "2026-03-01", "fecha_fin": "2026-03-31"},
    )

    assert r.status_code == 200
    esperado = ["2026-03-01", "2026-03-31"]
    sql_vets, params_vets = bd.queries("u.rol = 'veterinario'")[0]
    assert "c.fecha BETWEEN %s AND %s" in sql_vets
    assert params_vets == esperado
    assert bd.queries("u.rol = 'recepcionista'")[0][1] == esperado


def test_personal_no_admin_devuelve_403(api, bd):
    bd.usuario["rol"] = "recepcionista"
    r = api.get("/api/reportes/admin/personal")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo administradores"
    assert bd.queries("u.rol = 'veterinario'") == []


# ---------------------------------------------------------------------------
# GET /api/reportes/admin/clientes
# ---------------------------------------------------------------------------

def test_clientes_admin_ok(api, bd):
    bd.responder("nuevos_clientes", [
        {"mes": "2026-12", "nuevos_clientes": 5},
        {"mes": "2026-11", "nuevos_clientes": 2},
    ])
    bd.responder("sin especificar", [
        {"especie": "Perro", "total": 8},
        {"especie": "Gato", "total": 4},
    ])
    bd.responder("join citas ci", [
        {"cliente": "Ana Pérez", "total_citas": 9},
    ])
    bd.responder("as total from clientes", {"total": 42})

    r = api.get("/api/reportes/admin/clientes")

    assert r.status_code == 200
    body = r.json()
    assert body["total_clientes"] == 42
    assert body["nuevos_por_mes"][0] == {"mes": "2026-12", "nuevos_clientes": 5}
    assert body["mascotas_por_especie"][0]["especie"] == "Perro"
    assert body["top_clientes"][0]["total_citas"] == 9

    assert bd.queries("nuevos_clientes")[0][1] == []


def test_clientes_admin_con_fechas(api, bd):
    bd.responder("nuevos_clientes", [])
    bd.responder("sin especificar", [])
    bd.responder("join citas ci", [])
    bd.responder("as total from clientes", {"total": 0})

    r = api.get(
        "/api/reportes/admin/clientes",
        params={"fecha_inicio": "2026-05-01", "fecha_fin": "2026-05-31"},
    )

    assert r.status_code == 200
    sql, params = bd.queries("nuevos_clientes")[0]
    assert "WHERE created_at BETWEEN %s AND %s" in sql
    assert params == ["2026-05-01 00:00:00", "2026-05-31 23:59:59"]


def test_clientes_no_admin_devuelve_403(api, bd):
    bd.usuario["rol"] = "veterinario"
    r = api.get("/api/reportes/admin/clientes")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo administradores"
    assert bd.queries("nuevos_clientes") == []


# ---------------------------------------------------------------------------
# GET /api/reportes/admin/inventario
# ---------------------------------------------------------------------------

def test_inventario_admin_ok(api, bd):
    bd.responder("total_medicamentos", {"total_medicamentos": 30, "stock_total": 240})
    bd.responder("end as estado", [
        {"id_medicamento": 1, "nombre": "Amoxicilina", "stock": 3,
         "precio": 12.5, "estado": "critico"},
        {"id_medicamento": 2, "nombre": "Ibuprofeno", "stock": 25,
         "precio": 8.0, "estado": "normal"},
    ])
    bd.responder("factura_detalle", [
        {"nombre": "Amoxicilina", "id_medicamento": 1, "total_vendido": 40,
         "stock_actual": 3},
    ])

    r = api.get("/api/reportes/admin/inventario")

    assert r.status_code == 200
    body = r.json()
    assert body["resumen"] == {"total_medicamentos": 30, "stock_total": 240}
    assert body["medicamentos"][0]["estado"] == "critico"
    assert body["medicamentos"][1]["estado"] == "normal"
    assert body["consumo"][0]["total_vendido"] == 40

    # Sin parámetros de fecha: ninguna consulta lleva parámetros.
    consultas = bd.queries("from medicamentos")
    assert len(consultas) == 2
    for _, params in consultas:
        assert params is None


def test_inventario_no_admin_devuelve_403(api, bd):
    bd.usuario["rol"] = "recepcionista"
    r = api.get("/api/reportes/admin/inventario")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo administradores"
    assert bd.queries("total_medicamentos") == []


# ---------------------------------------------------------------------------
# GET /api/reportes/vet/atenciones
# ---------------------------------------------------------------------------

def test_atenciones_vet_sin_fechas(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("group by mes", [
        {"mes": "2026-12", "total": 8, "realizadas": 5},
    ])
    bd.responder("join mascotas m on c.id_mascota", [
        {"mascota": "Firulas", "cliente": "Ana Pérez",
         "fecha_hora": "2026-12-10 10:00:00", "notas": None, "estado": "realizada"},
    ])
    bd.responder("as total from citas c", {"total": 8})

    r = api.get("/api/reportes/vet/atenciones")

    assert r.status_code == 200
    body = r.json()
    assert body["total_atenciones"] == 8
    assert body["por_mes"][0]["realizadas"] == 5
    assert body["pacientes"][0]["mascota"] == "Firulas"

    # Siempre filtra por el veterinario autenticado.
    sql_total, params_total = bd.queries("as total from citas c")[0]
    assert "c.id_usuario_vet = %s" in sql_total
    assert params_total == [1]
    assert bd.queries("group by mes")[0][1] == [1]


def test_atenciones_vet_con_fechas(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("group by mes", [])
    bd.responder("join mascotas m on c.id_mascota", [])
    bd.responder("as total from citas c", {"total": 0})

    r = api.get(
        "/api/reportes/vet/atenciones",
        params={"fecha_inicio": "2026-06-01", "fecha_fin": "2026-06-30"},
    )

    assert r.status_code == 200
    _, params = bd.queries("as total from citas c")[0]
    assert params == [1, "2026-06-01", "2026-06-30"]


def test_atenciones_no_vet_devuelve_403(api, bd):
    r = api.get("/api/reportes/vet/atenciones")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo veterinarios"
    assert bd.queries("group by mes") == []


# ---------------------------------------------------------------------------
# GET /api/reportes/vet/diagnosticos
# ---------------------------------------------------------------------------

def test_diagnosticos_vet_sin_fechas(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("hc.diagnostico, count", [
        {"diagnostico": "Gastroenteritis", "veces": 6},
    ])
    bd.responder("hc.tratamiento, count", [
        {"tratamiento": "Suero oral", "veces": 6},
    ])

    r = api.get("/api/reportes/vet/diagnosticos")

    assert r.status_code == 200
    body = r.json()
    assert body["diagnosticos"][0] == {"diagnostico": "Gastroenteritis", "veces": 6}
    assert body["tratamientos"][0]["tratamiento"] == "Suero oral"

    assert bd.queries("hc.diagnostico, count")[0][1] == [1]
    assert bd.queries("hc.tratamiento, count")[0][1] == [1]


def test_diagnosticos_vet_con_fechas(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("hc.diagnostico, count", [])
    bd.responder("hc.tratamiento, count", [])

    r = api.get(
        "/api/reportes/vet/diagnosticos",
        params={"fecha_inicio": "2026-04-01", "fecha_fin": "2026-04-30"},
    )

    assert r.status_code == 200
    esperado = [1, "2026-04-01 00:00:00", "2026-04-30 23:59:59"]
    assert bd.queries("hc.diagnostico, count")[0][1] == esperado
    assert bd.queries("hc.tratamiento, count")[0][1] == esperado


def test_diagnosticos_no_vet_devuelve_403(api, bd):
    r = api.get("/api/reportes/vet/diagnosticos")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo veterinarios"
    assert bd.queries("hc.diagnostico, count") == []


# ---------------------------------------------------------------------------
# GET /api/reportes/vet/seguimiento
# ---------------------------------------------------------------------------

def test_seguimiento_vet_ok(api, bd):
    bd.usuario["rol"] = "veterinario"
    bd.responder("en_proceso", [
        {"id_cita": 1, "fecha_hora": "2026-12-12 09:00:00", "notas": "Revisión",
         "estado": "programada", "mascota": "Firulas", "cliente": "Ana Pérez"},
    ])
    bd.responder("estado = 'realizada'", [
        {"id_cita": 2, "fecha_hora": "2026-12-01 11:00:00", "notas": None,
         "estado": "realizada", "mascota": "Mishi", "cliente": "Luis Gómez"},
    ])
    bd.responder("medicamentos_asignados", [
        {"dosis": "500mg", "frecuencia": "c/8h", "duracion": "5 días",
         "instrucciones": "Con comida", "mascota": "Firulas",
         "cliente": "Ana Pérez", "medicamento": "Amoxicilina"},
    ])

    r = api.get("/api/reportes/vet/seguimiento")

    assert r.status_code == 200
    body = r.json()
    assert body["pendientes"][0]["estado"] == "programada"
    assert body["realizadas"][0]["id_cita"] == 2
    assert body["medicamentos"][0]["dosis"] == "500mg"

    assert bd.queries("en_proceso")[0][1] == (1,)
    assert bd.queries("estado = 'realizada'")[0][1] == (1,)
    assert bd.queries("medicamentos_asignados")[0][1] == (1,)


def test_seguimiento_no_vet_devuelve_403(api, bd):
    r = api.get("/api/reportes/vet/seguimiento")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo veterinarios"
    assert bd.queries("medicamentos_asignados") == []


# ---------------------------------------------------------------------------
# GET /api/reportes/recep/caja
# ---------------------------------------------------------------------------

def test_caja_recep_sin_fecha_usa_hoy(api, bd):
    bd.usuario["rol"] = "recepcionista"
    bd.responder("as total_cobrado", {"total_cobrado": 300, "facturas_pagadas": 2})
    bd.responder("group by f.estado", [
        {"metodo": "pagada", "cantidad": 2, "total": 300},
    ])
    bd.responder("join clientes cl on f.id_cliente", [
        {"id_factura": 10, "total": 200, "estado": "pagada",
         "cliente": "Ana Pérez", "hora": "09:30"},
    ])

    r = api.get("/api/reportes/recep/caja")

    assert r.status_code == 200
    body = r.json()
    assert body["fecha"] == str(date.today())
    assert body["resumen"] == {"total_cobrado": 300, "facturas_pagadas": 2}
    assert body["metodos_pago"][0]["cantidad"] == 2
    assert body["detalle"][0]["cliente"] == "Ana Pérez"

    for _, params in bd.queries("total_cobrado") + bd.queries("group by f.estado"):
        assert params == (str(date.today()),)


def test_caja_recep_con_fecha(api, bd):
    bd.usuario["rol"] = "recepcionista"
    bd.responder("as total_cobrado", {"total_cobrado": 0, "facturas_pagadas": 0})
    bd.responder("group by f.estado", [])
    bd.responder("join clientes cl on f.id_cliente", [])

    r = api.get("/api/reportes/recep/caja", params={"fecha": "2026-05-05"})

    assert r.status_code == 200
    body = r.json()
    assert body["fecha"] == "2026-05-05"
    assert body["detalle"] == []
    assert bd.queries("total_cobrado")[0][1] == ("2026-05-05",)


def test_caja_no_recep_devuelve_403(api, bd):
    r = api.get("/api/reportes/recep/caja")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo recepcionistas"
    assert bd.queries("total_cobrado") == []


# ---------------------------------------------------------------------------
# GET /api/reportes/recep/citas
# ---------------------------------------------------------------------------

def test_flujo_citas_recep_ok(api, bd):
    bd.usuario["rol"] = "recepcionista"
    bd.responder("group by c.estado", [
        {"estado": "programada", "cantidad": 2},
        {"estado": "realizada", "cantidad": 1},
    ])
    bd.responder("as veterinario", [
        {"id_cita": 7, "hora": "09:00", "estado": "programada", "notas": None,
         "mascota": "Firulas", "veterinario": "Dr. Vet Uno"},
    ])

    r = api.get("/api/reportes/recep/citas")

    assert r.status_code == 200
    body = r.json()
    assert body["fecha"] == str(date.today())
    assert body["estados"][0]["cantidad"] == 2
    assert body["total"] == 3  # suma de todas las cantidades
    assert body["detalle"][0]["veterinario"] == "Dr. Vet Uno"
    assert bd.queries("group by c.estado")[0][1] == (str(date.today()),)


def test_flujo_citas_recep_con_fecha(api, bd):
    bd.usuario["rol"] = "recepcionista"
    bd.responder("group by c.estado", [{"estado": "cancelada", "cantidad": 4}])
    bd.responder("as veterinario", [])

    r = api.get("/api/reportes/recep/citas", params={"fecha": "2026-07-07"})

    assert r.status_code == 200
    body = r.json()
    assert body["fecha"] == "2026-07-07"
    assert body["total"] == 4
    assert bd.queries("group by c.estado")[0][1] == ("2026-07-07",)


def test_flujo_citas_no_recep_devuelve_403(api, bd):
    r = api.get("/api/reportes/recep/citas")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo recepcionistas"
    assert bd.queries("group by c.estado") == []


# ---------------------------------------------------------------------------
# GET /api/reportes/recep/pendiente
# ---------------------------------------------------------------------------

def test_facturacion_pendiente_recep_ok(api, bd):
    bd.usuario["rol"] = "recepcionista"
    bd.responder("order by c.fecha desc", [
        {"id_cita": 11, "fecha": "2026-12-01 10:00", "notas": "Terminada",
         "mascota": "Firulas", "cliente": "Ana Pérez",
         "telefono": "3001112222", "email": "ana@example.com"},
    ])
    bd.responder("as total from citas c", {"total": 7})

    r = api.get("/api/reportes/recep/pendiente")

    assert r.status_code == 200
    body = r.json()
    assert body["total_pendientes"] == 7
    assert body["pendientes"][0]["id_cita"] == 11
    assert body["pendientes"][0]["telefono"] == "3001112222"

    # La consulta de detalle no lleva parámetros.
    assert bd.queries("order by c.fecha desc")[0][1] is None
    assert bd.queries("as total from citas c")[0][1] is None


def test_facturacion_pendiente_sin_filas(api, bd):
    bd.usuario["rol"] = "recepcionista"
    bd.responder("order by c.fecha desc", None)
    bd.responder("as total from citas c", {"total": 0})

    r = api.get("/api/reportes/recep/pendiente")

    assert r.status_code == 200
    body = r.json()
    assert body["pendientes"] == []
    assert body["total_pendientes"] == 0


def test_facturacion_pendiente_no_recep_devuelve_403(api, bd):
    r = api.get("/api/reportes/recep/pendiente")

    assert r.status_code == 403
    assert r.json()["detail"] == "Solo recepcionistas"
    assert bd.queries("as total from citas c") == []
