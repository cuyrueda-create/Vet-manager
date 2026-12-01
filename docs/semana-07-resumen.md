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

- **Entrega continua:** workflow `release.yml` creado y **probado en real** — etiqueta `v1.1.1` → [run #1](https://github.com/cuyrueda-create/Vet-manager/actions/runs/46735544093) **success** (job `Pruebas del backend` 46 s + job `Construir y publicar imágenes` publicando `vet-manager-backend/frontend:1.1.1` en GHCR). **Pendiente externo:** el secreto `RENDER_DEPLOY_HOOK_URL` para el despliegue automático en Render (hasta entonces es manual desde el blueprint, §8.2/§8.4).
- **Canal de alertas pendiente:** no existe todavía el canal de mensajería del equipo ni el horario de atención formal (§8.5); la propuesta es horas hábiles con P1 24 h (lo crea el cliente).
- **Evidencia de alerta capturada (2026-12-01):** experimento real `alerta-kuma.ps1` — se paró el backend y el monitor 2 pasó de `status=1` (up) a **`status=0` (down, 2 reintentos agotados)** y volvió a `status=1` al recuperar el servicio; ciclo up → down → up leído en `kuma.db` (§8.5).
- Las reglas de protección de rama/etiquetas están **propuestas** en el plan; su configuración en GitHub es una acción del usuario.

## Evidencia local disponible

- `.github/workflows/sonarcloud.yml` (job `tests` con `needs` hacia el scan) y `sonar-project.properties`.
- `.github/workflows/release.yml` y el [run #1 del release `v1.1.1`](https://github.com/cuyrueda-create/Vet-manager/actions/runs/46735544093) en verde (2026-12-01).
- `docs/plan-implantacion.md` §8: tabla de evidencia con los commits, el análisis de SonarCloud, el release y los monitores.
- `deploy/compose.prod.yaml` (servicio `uptime-kuma`, UI en loopback) y `scripts/respaldar.sh` (latido con `KUMA_PUSH_URL`).
- `kuma.db` con los monitores 2 y 3 en `status=1` y el ciclo de alerta real (up → down → up) de 2026-12-01.
