# Semana 05 — Resumen de trabajo

Proyecto: Vet Manager

Fecha de preparación: 2026-11-04

Actualización: 2026-12-01 (cierre del resumen)

## Hecho

- Completé la sección 6 del `plan-implantacion.md` (configuración y verificación): inventario de configuración con las 9 variables del proyecto y su destino por ambiente (desarrollo, servidor, nube) con el comportamiento "si falta", tabla de los 5 servicios con imagen, dependencias, política de reinicio, healthcheck y rotación de logs, endpoint de salud documentado y lista de verificación posterior al despliegue.
- **Rotación de logs en producción (cerrado 2026-11-19):** el ancla `x-logging` de `deploy/compose.prod.yaml` (`json-file`, `max-size: 10m`, `max-file: 3`, ~30 MB por servicio antes de rotar) aplicada a los 5 servicios y verificada con `docker compose config --quiet` → exit 0.
- **Pruebas:** `scripts/smoke-test.sh` con sus 6 verificaciones documentadas; casos funcionales F-01 a F-05 automatizados en `backend/tests/` (login correcto/incorrecto sin enumerar usuarios, health sin base, CORS, política de contraseñas). La suite pasó de **51 pruebas** (2026-11-19) a **99 pruebas** (2026-11-27) según el avance de las semanas siguientes.
- **Salida de la prueba de humo:** 6/6 contra el servidor en cada paso del ciclo instalar → actualizar → rollback (2026-11-18, §5.2) y **6/6 contra la nube** el 2026-11-24 en `https://vet-manager-api.onrender.com` (§5.3).
- La configuración obligatoria vive en variables de entorno con plantillas (`.env.example`, `backend/.env.example`, `frontend/.env.example`, `deploy/env.prod.example`); ningún `.env` está rastreado (verificado con `git ls-files | grep env`). El proyecto no arranca si falta algo obligatorio y lo dice claramente (`:?` en Compose, `RuntimeError` en `config.py`).

## Verificación y pendiente

- **Migración §2.8 ensayada y cerrada (2026-12-01):** ejecución real de 7 pasos (congelar → volcar → instancia destino nueva con el mismo `initdb` → importar → **huellas idénticas: 22 tablas, 157 filas, PK 21/FK 26/UNIQUE 7, alembic `0002`** → API `1.1.1` levantada contra el destino con `GET /health` **200** → reapertura del origen con `200`). Detalle en §2.8. El único paso que queda es apuntar `DB_HOST` a la instancia **Aiven**, que depende de la cuenta del cliente.

## Evidencia local disponible

- `docs/plan-implantacion.md` §6: inventario de configuración, servicios, endpoint de salud, pruebas y checklist.
- `scripts/smoke-test.sh` (6 verificaciones, códigos de salida 0/1, soporte de CA propia y de `SMOKE_CURL_OPTS`).
- `backend/tests/`: 99 pruebas en verde (2026-11-27) y `deploy/compose.prod.yaml` con rotación de logs.
- Salida de humo en §5.2 (servidor) y §5.3 (nube).
