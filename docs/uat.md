# ✅ Guía de UAT — Pruebas de aceptación del usuario (Semana 9)

**Sistema:** Vet Manager v1.1.0 · **Ejecutor de las pruebas manuales:** Luis Felipe
Rueda Cuy, responsable del proyecto según su confirmación · **Evidencia registrada:**
autorreporte del ejecutor el 11/12/2026. La aprobación formal del cliente se registra
por separado y no se infiere de estas pruebas.

## Criterios de salida (aceptación)

- Prueba de humo 6/6 (`scripts/smoke-test.sh`).
- Ningún caso de esta guía con defecto bloqueante o mayor.
- Restauración conciliada 20/20 tablas (§3.5).
- Sin secretos en el repositorio y CI en verde (GitHub Actions + Quality
  Gate de SonarCloud en OK).

## Condiciones de la ejecución

| Campo | Valor |
|---|---|
| Fecha y hora | **2026-12-01, 20:15:04–20:15:50 UTC** (bloque A, automatizado) |
| Entorno (URL) | Bloque A: GitHub Actions `ubuntu-latest` (rama `main`, tag `v1.1.1`); pruebas manuales: entorno/URL exactos no informados por el ejecutor |
| Versión (`GET /health` → `version`) | Código de `v1.1.1` (backend `1.1.0` en las imágenes del release) |
| Datos de prueba | Cliente "UAT Cliente", mascota "UAT Mascota" |
| Participantes (cliente / equipo) | Bloque A: CI (automático). Bloques B–D: Luis Felipe Rueda Cuy reporta haberlos ejecutado; participación del cliente no reportada |

> No usar datos reales de pacientes ni correos reales. Los resultados manuales
> se registran según la confirmación del ejecutor. No se adjuntaron capturas
> individuales ni un registro horario de esa ejecución.

## Evidencia del bloque A (automatizado)

| Campo | Valor |
|---|---|
| Workflow | `Release — imágenes de versión en GHCR` (run **#1**) |
| Job | `Pruebas del backend` → **success** (pytest sin fallos: un solo test en rojo habría fallado el job) |
| Run | https://github.com/cuyrueda-create/Vet-manager/actions/runs/46735544093 |
| Disparador | `push` de la etiqueta `v1.1.1` (2026-12-01T20:15:00Z) |
| Resultado | **5/5 casos F-01…F-05 en verde**; job completado en 46 s |

## Casos de aceptación

### A. Acceso (automatizados en `backend/tests/`)

| ID | Caso | Pasos | Esperado | Resultado |
|---|---|---|---|---|
| F-01 | Login con credenciales válidas | `POST /auth/login` con usuario de prueba | 200 + `access_token` bearer + datos del usuario | ✅ automático: `test_login_funcional.py` |
| F-02 | Login con contraseña incorrecta | Igual, clave errónea | 401 `Credenciales inválidas`, sin token | ✅ automático: `test_login_funcional.py` |
| F-03 | Health sin base de datos | Detener `mysql`, `GET /health` | `"database":"unhealthy"` | ✅ automático: `test_health_sin_base_de_datos` |
| F-04 | CORS: origen desconocido | `GET /health` con `Origin` malicioso | Sin `access-control-allow-origin` | ✅ automático |
| F-05 | Política de contraseñas | Registro/clave débil | 400 con mensaje de fortaleza | ✅ automático: 6 casos |

### B. Flujo del cliente (manual)

| ID | Caso | Pasos | Esperado | Resultado |
|---|---|---|---|:--:|
| C-01 | Registro y confirmación | Registro con correo → clic en enlace | Cuenta activa; sin confirmar no deja entrar | ✅ Aprobado según reporte del ejecutor (11/12/2026) |
| C-02 | Recuperar contraseña | `/recuperar-password` → enlace → clave nueva | Login con la clave nueva | ✅ Aprobado según reporte del ejecutor (11/12/2026) |
| C-03 | Registrar mascota | Mis mascotas → *Nueva mascota* | Aparece en la lista | ✅ Aprobado según reporte del ejecutor (11/12/2026) |
| C-04 | Agendar cita | Nueva cita → mascota → horario | Cita `programada` visible en Mis citas | ✅ Aprobado según reporte del ejecutor (11/12/2026) |
| C-05 | Cancelar cita | Mis citas → cancelar | Estado `cancelada` | ✅ Aprobado según reporte del ejecutor (11/12/2026) |
| C-06 | Ver factura y PDF | Mis facturas → abrir → PDF | PDF descarga con IVA 19% correcto | ✅ Aprobado según reporte del ejecutor (11/12/2026) |

### C. Flujo del personal (manual)

| ID | Caso | Pasos | Esperado | Resultado |
|---|---|---|---|:--:|
| P-01 | Registrar cliente | Recepción → Clientes → nuevo | Cliente creado; correo duplicado rechazado | ✅ Aprobado según reporte del ejecutor (11/12/2026) |
| P-02 | Crear cita por teléfono | Nueva cita → cliente → mascota → veterinario | Cita creada en la agenda del vet | ✅ Aprobado según reporte del ejecutor (11/12/2026) |
| P-03 | Atender cita (veterinario) | Mis citas → Consulta → diagnóstico + medicamento | Consulta guardada, historial actualizado | ✅ Aprobado según reporte del ejecutor (11/12/2026) |
| P-04 | Cambiar estados de cita | programada → en_proceso → realizada | Estados visibles para el cliente | ✅ Aprobado según reporte del ejecutor (11/12/2026) |
| P-05 | Facturar y cobrar | Factura → emitir → pagar | Estado `pagada`; PDF y correo | ✅ Aprobado según reporte del ejecutor (11/12/2026) |
| P-06 | Aprobar usuario nuevo | Admin → Usuarios → aprobar | El usuario ya puede iniciar sesión | ✅ Aprobado según reporte del ejecutor (11/12/2026) |
| P-07 | Reportes por rol | Admin/Vet/Recepción → Reportes | Solo datos de su rol/área | ✅ Aprobado según reporte del ejecutor (11/12/2026) |

### D. Seguridad (manual, 3 casos)

| ID | Caso | Pasos | Esperado | Resultado |
|---|---|---|---|:--:|
| S-01 | Aislamiento por usuario | Login como cliente A, pedir dato de cliente B (cambia el id en la URL) | 403/404, sin fuga | ✅ Aprobado según reporte del ejecutor (11/12/2026) |
| S-02 | Ruta de rol equivocado | Cliente abre `/admin/usuarios` | Redirige; sin datos de admin | ✅ Aprobado según reporte del ejecutor (11/12/2026) |
| S-03 | Token inválido | Pegar token basura en `Authorization` | 401 | ✅ Aprobado según reporte del ejecutor (11/12/2026) |

## Registro de defectos

| # | Caso | Severidad (bloqueante/mayor/menor/cosmético) | Descripción y pasos | Estado |
|---|---|---|---|---|
| — | — | — | **Cero defectos observados según reporte del ejecutor en los bloques A–D.** Bloque A: 5/5 casos en CI (run #1, 2026-12-01). Bloques B–D: 16/16 pruebas manuales reportadas como aprobadas el 11/12/2026; no se adjuntaron capturas individuales. Si aparece un hallazgo posterior, agregarlo como `D-01`, `D-02`, … con severidad y evidencia. | Cerrado según resultados reportados; sin firma de aceptación del cliente |

> **Cómo registrar un defecto:** copia la fila anterior, ponle el siguiente
> número correlativo (`D-01`, `D-02`, …), el ID del caso afectado (`C-01`,
> `P-03`, `S-02`…), la severidad (bloqueante / mayor / menor / cosmético),
> los pasos exactos para reproducirlo con el resultado esperado vs. real, y el
> estado (`abierto` → `en corrección` → `verificado` → `cerrado`). Adjunta la
> captura o el mensaje de error en el mismo commit o en el issue de GitHub.

## Decisión final

| Campo | Valor |
|---|---|
| Defectos 0/bloqueantes · mayores · menores · cosméticos | **0 / 0 / 0 / 0 observados** según pruebas automatizadas y manuales reportadas (bloques A–D). |
| ¿Se cumplen los criterios de salida? | **Pruebas aprobadas según reporte del ejecutor.** Humo 6/6, restauración histórica conciliada 20/20, CI/SonarCloud en verde y 16/16 casos manuales reportados aprobados. |
| **Decisión de esta ejecución UAT** | Aprobada por Luis Felipe Rueda Cuy, responsable del proyecto (confirmación del 11/12/2026); el cliente no participó en esta ronda. |
| Participación/firmas del cliente | No aplica a esta ronda interna de pruebas con datos de demostración. |
| Responsable técnico / ejecutor | Luis Felipe Rueda Cuy — ejecución reportada el 11/12/2026. |
