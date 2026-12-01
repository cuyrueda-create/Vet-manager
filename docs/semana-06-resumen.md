# Semana 06 — Resumen de trabajo

Proyecto: Vet Manager

Fecha de preparación: 2026-11-04

Actualización: 2026-12-01 (cierre del resumen)

## Hecho

- Completé la sección 7 del `plan-implantacion.md` (seguridad, usuarios y permisos): cuentas del sistema operativo con sus grupos y permisos `sudo`, archivos sensibles con dueño y modo (`/opt/vet-manager` 2770, `.env` 600, respaldos 700), política de firewall con la tabla de puertos y **evidencia de que la base no está expuesta** (desde la red `10.90.40.59` los puertos 3307/5000/5173/8443 responden False; desde loopback True, §4.5).
- **Roles reales de la base de datos (2026-11-19):** separación de privilegios implementada con `vet_owner` (DDL, solo arranque y migraciones), `vet_app` (solo `SELECT/INSERT/UPDATE/DELETE/EXECUTE`, todas las peticiones de la API) y `root` (solo `mysqldump` dentro del contenedor). Creados por `database/2-roles.sh`; dos conexiones separadas en el código (`DB_OWNER_CONFIG` únicamente en `migrate_*`, `hash_existing_passwords()` y `run_alembic_migrations()`).
- **6 pruebas de privilegios ejecutadas** sobre la BD de producción local: `vet_app` puede consultar y llamar `sp_citas_activas`, y recibe `CREATE/DROP/ALTER command denied`; `vet_owner` sí crea tablas.
- **Inventario de secretos** con rotación por secreto y **revisión del historial del repositorio** (`git grep`/`git log -S`): los secretos salieron del árbol actual (commit `50fa133`).
- Cierres funcionales posteriores documentados en §7.5–§7.8: guard `require_veterinario` en los 6 endpoints exclusivos, tokens de correo con caducidad real (reset 1 h, confirmación 24 h) y después **código de 6 dígitos** (10 min) vía Brevo API HTTPS porque Render bloquea los puertos SMTP, alta de roles con `POST /auth/bootstrap-admin` + aprobación de administrador, y cierre de control de acceso (footer solo para administradores, inventario con catálogo de medicamentos).
- **Plan de respaldo final (§3, reemplaza al de la semana 2):** política 3-2-1 con la 3ª copia marcada como pendiente, cron propuesto 03:00, retención 7 días, verificación `gzip -t` + SHA-256 en cada ejecución, **latido a Uptime Kuma** (éxito `status=up`, fallo `status=down` por `trap ERR`), procedimiento de restauración de desastre en 8 pasos y **restauración probada**: 20/20 tablas con `COUNT(*)` idéntico, PK 21/21, FK 26/26, UNIQUE 7/7, y simulacro con `DROP TABLE usuarios` recuperado con restricciones intactas.
- **`scripts/restaurar.sh` (2026-11-21):** verifica `gzip -t` y SHA-256, importa en una base destino nueva (nunca sobrescribe producción), compara tablas y valida `alembic_version` contra el manifiesto `.manifest.txt` que genera `respaldar.sh`. Ejecución real: `RESTAURACIÓN VERIFICADA` (22 tablas, `alembic_head=0002_confirm_token_expiry`).

## Verificación y pendiente

- **§7.2 ejecutado y verificado en servidor real (2026-12-01, laboratorio de la semana 10):** el playbook aplica UFW (`deny` por defecto, solo 22/80/443) y endurece SSH (`PermitRootLogin no`, `PasswordAuthentication no`, `KbdInteractiveAuthentication no`). Evidencia (`evidencia-seguridad.ps1`): UFW `Status: active`; intento de login por contraseña desde otro host → `Permission denied (publickey)`; barrido desde el nodo de control → 22/80/443 **abiertos**, **3306/5000/8081 cerrados**; `authorized_keys` `600`. Detalle completo en §7.2 del plan.
- **Rotación de secretos pendiente del usuario:** la app password de Gmail y las claves antiguas aparecieron en el historial de Git; se sacaron del árbol actual pero deben rotarse en Brevo/Google y limpiarse del historial (§7.4).
- **3ª copia de la regla 3-2-1** (fuera del sitio) pendiente de configurar (§3.1).
- Los objetivos RPO 24 h / RTO 4 h siguen como propuesta pendiente de aprobación del responsable del negocio.

## Evidencia local disponible

- `docs/plan-implantacion.md` §7 (7.1–7.8) y §3 "Plan de respaldo final".
- `database/2-roles.sh` (creación de roles en initdb) y las 6 pruebas de privilegios en §7.3.
- `scripts/respaldar.sh` (log real con SHA-256 y latido Kuma) y `scripts/restaurar.sh` (salida `RESTAURACIÓN VERIFICADA`).
- Respaldos reales en `backups/mysql/` y tabla completa de huellas 20/20 en §3.5.
