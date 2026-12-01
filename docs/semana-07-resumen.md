# Semana 07 — Resumen de trabajo

Proyecto: Vet Manager

Fecha de preparación: 2026-11-04

Actualización: 2026-12-01 (cierre del resumen)

## Hecho

- Completé la sección 8 del `plan-implantacion.md` (pipeline de despliegue y monitoreo): tabla de workflows, reglas de protección propuestas para `main` y las etiquetas, secretos y variables del pipeline, evidencia de ejecución, procedimiento de despliegue y rollback (nube y servidor) y tabla de monitores.
- **CI en verde con el orden correcto:** `.github/workflows/sonarcloud.yml` con el job `tests` (instalar → `pytest --cov`) **antes** del job `sonarcloud` (`needs: tests`), para que el scan nunca vea cobertura 0 %. Corregido el 2026-11-18 (antes el scan corría sin pruebas y el Quality Gate estaba en ERROR).
- **Quality Gate en OK (2026-11-19):** análisis del commit `005938c` con `new_coverage 100.0 %`, 0 issues nuevas, duplicados 0.0 %, hotspots revisados 100 %. Commits que lo cerraron: `e1d2117` (calidad + tests), `3c01287` (`backend/tests/**` en `sonar.exclusions`) y `005938c` (versiones fijas en los `pip install`).
- **Etiquetas `v1.0.0` y `v1.1.0` pusheadas** al remoto (`git ls-remote --tags` las confirma) junto con el historial de commits.
- **Procedimiento de despliegue y rollback documentado con los comandos exactos** (§8.4): respaldo previo → `docker load` → cambiar `APP_VERSION` → `up -d --wait` → humo 6/6; rollback repitiendo los últimos pasos con la versión anterior. Clasificación de migraciones compatibles hacia atrás (solo aditivas; destructivas en dos versiones con expand/contract).
- **Monitoreo real (2026-11-19):** servicio `uptime-kuma` en `deploy/compose.prod.yaml` con la UI solo en loopback, y **monitores creados vía API**: ID 2 (HTTP `http://backend:5000/health` cada 60 s, 2 reintentos) e ID 3 (push «Respaldo diario»). Latidos registrados en `kuma.db` con `status=1`.
- **Latido del respaldo integrado en `scripts/respaldar.sh`:** envía `KUMA_PUSH_URL` al terminar (`status=up`) y desde un `trap ERR` envía `status=down` si falla. Ejecución verificada: `Latido a Uptime Kuma: OK (heartbeat monitor 3 → status=1)`.

## Verificación y pendiente

- **Entrega continua pendiente:** falta el workflow de release que construya y publique las imágenes a GHCR en el evento etiqueta `vX.Y.Z` y el secreto `RENDER_DEPLOY_HOOK_URL` (ambiente `produccion`) para el despliegue automático en Render; hasta entonces el despliegue en nube es manual desde el blueprint (§8.2, §8.4).
- **Canal de alertas pendiente:** no existe todavía el canal de mensajería del equipo ni el horario de atención formal (§8.5); la propuesta es horas hábiles con P1 24 h.
- **Evidencia de alerta pendiente:** falta capturar una alerta real de Uptime Kuma y su recuperación (se dispara con el runbook `docs/runbooks/salud-en-rojo.md`).
- Las reglas de protección de rama/etiquetas están **propuestas** en el plan; su configuración en GitHub es una acción del usuario.

## Evidencia local disponible

- `.github/workflows/sonarcloud.yml` (job `tests` con `needs` hacia el scan) y `sonar-project.properties`.
- `docs/plan-implantacion.md` §8: tabla de evidencia con los commits, el análisis de SonarCloud y los monitores.
- `deploy/compose.prod.yaml` (servicio `uptime-kuma`, UI en loopback) y `scripts/respaldar.sh` (latido con `KUMA_PUSH_URL`).
- `kuma.db` con los monitores 2 y 3 en `status=1`.
