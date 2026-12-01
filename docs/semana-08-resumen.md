# Semana 08 — Resumen de trabajo

Proyecto: Vet Manager

Fecha de preparación: 2026-11-04

Actualización: 2026-12-01 (cierre del resumen)

## Hecho

- Completé la sección 9 del `plan-implantacion.md` (mantenimiento, soporte y capacitación): calendario de mantenimiento con tipo, frecuencia, modo automático/manual, responsable y si requiere ventana; tabla de fin de soporte con **fuente y fecha de consulta** para Ubuntu, MySQL, Python y Node.js; política de actualizaciones por tipo de cambio; niveles de soporte N0–N3 con responsables y horarios; matriz de prioridades P1–P4 con tiempos de primera respuesta; y tabla de capacitación por público con objetivo observable, sesión, materiales y forma de evaluación.
- **Ventana de mantenimiento propuesta:** domingos 02:00–04:00 (hora local) con aviso a los usuarios 48 h antes, máximo 2 h (coincide con la ventana de la §5).
- **Primera auditoría de dependencias ejecutada (2026-11-19)** con decisión por hallazgo:
  - `pnpm audit` (frontend): **0 vulnerabilidades**.
  - `pip-audit`: 18 vulnerabilidades en 4 paquetes → `python-jose` **eliminado** (nadie lo importa; la app usa PyJWT), `ecdsa` desaparece con él, `pip` y `setuptools` actualizados en el Dockerfile; después de la remediación: **"No known vulnerabilities found"**.
  - `trivy image`: hallazgo residual de `setuptools` explicado como **falso positivo** (el paquete vulnerable no está en la imagen; `pip list` muestra 84.1.0 y `package_index.py` no existe en ningún punto de la imagen).
- **Dependabot retirado el 2026-11-19** (abrió 8 PRs y ramas `dependabot/*` no deseadas): se eliminó `.github/dependabot.yml` (PR #24) y se deshabilitaron las *security updates*; la política de parches usa ahora `pip-audit` / `pnpm audit` **manuales** con el flujo rama `develop` → CI en verde → PR a `main` → versión de parche.
- **Runbooks creados:** `docs/runbooks/salud-en-rojo.md` (monitor "Salud" en rojo) y `docs/runbooks/respaldo-fallido.md` (latido de respaldo ausente), enlazados desde la tabla §9.2.
- **Ayudas en línea creadas:** `docs/guia-rapida.md` y `docs/faq.md`, enlazadas desde la sección "Ayudas en línea" del README, con versión 1.1.0.
- **Niveles de servicio y canal de reporte documentados**, con la nota de que los tiempos son una propuesta que se acuerdan con el cliente en el acta de la semana 9.
- **Canal único de reporte creado (2026-12-01):** plantilla de formulario [`reporte.yml`](../.github/ISSUE_TEMPLATE/reporte.yml) con prioridad P1–P4, ambiente, pasos de reproducción y comprobaciones previas; **enlazado desde la sección "Ayudas en línea" del README** y descrito en la §9.2 del plan.
- **Calendario de capacitación con fechas (2026-12-01):** 3 sesiones fechadas en la §9.3 — martes **2026-12-08** (usuarios finales, 60 min, presencial), jueves **2026-12-10** (soporte N1, 30 min, videollamada) y viernes **2026-12-11** (operación N2, 90 min, taller), con reserva de repaso (2026-12-07) y sesión de refuerzo (2026-12-14); la confirmación con el cliente queda para el acta §10.

## Verificación y pendiente

- **Confirmación de las fechas con el cliente:** el calendario está propuesto con fechas concretas; la firma/confirmación es parte del acta de la semana 9.
- **"Probado por" pendiente:** runbooks, guía rápida y FAQ quedan marcados como pendientes de prueba por otro rol (gate de la semana 9: simulacro con observador externo).
- La ejecución calendárica de las tareas preventivas (parches diarios, restauración de prueba mensual, rotación trimestral de secretos) comienza con la puesta en producción real.

## Evidencia local disponible

- `docs/plan-implantacion.md` §9: calendario, fin de soporte con fuentes, política, auditoría completa con remediaciones, soporte, runbooks, capacitación (con fechas) y ayudas.
- `.github/ISSUE_TEMPLATE/reporte.yml` (canal único de reporte) enlazado en el README §"Ayudas en línea".
- `docs/runbooks/salud-en-rojo.md`, `docs/runbooks/respaldo-fallido.md`, `docs/guia-rapida.md`, `docs/faq.md`.
- Commits de remediación en `main` (eliminación de `python-jose`, versiones fijas de `pip`/`setuptools`/`wheel`) y el PR #24 de retirada de Dependabot.
