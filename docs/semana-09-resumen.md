# Semana 09 — Resumen de trabajo

Proyecto: Vet Manager

Fecha de preparación: 2026-11-04

Actualización: 2026-12-01 (cierre del resumen)

## Hecho

- Completé la sección 10 del `plan-implantacion.md` (aceptación y entrega): **consolidación** con la tabla de estado de cada sección del plan (✅/🟡 con observación), **registro de cambios del plan** con todas las versiones v1.0 → v1.15, pruebas de aceptación, simulacro cruzado, acta de entrega y socialización.
- **Guía de UAT creada** (`docs/uat.md`): criterios de salida, condiciones de la ejecución, **16 casos de aceptación** en 4 grupos (A: acceso, 5 automatizados; B: flujo del cliente, 6 manuales; C: flujo del personal, 7 manuales; D: seguridad, 3 manuales), plantilla de registro de defectos y decisión final firmable.
- **Bloque A ejecutado y registrado con evidencia de CI (2026-12-01):** los 5 casos automatizados F-01…F-05 quedan en verde con el [run #1 del release `v1.1.1`](https://github.com/cuyrueda-create/Vet-manager/actions/runs/46735544093) (job `Pruebas del backend` → `success`, 20:15:04→20:15:50Z); la tabla "Evidencia del bloque A" de `docs/uat.md` lo documenta.
- **Acta de entrega creada** (`docs/acta-entrega.md`) como borrador sin firmas: datos del acta, alcance entregado por componente (API, web, móvil, infraestructura, calidad, respaldo, documentación, nube), niveles de servicio de la §9.2, transferencia de accesos por canal aparte, checklist de criterios de aceptación y tabla de firmas (cliente, responsable técnico, observador).
- **Registro del simulacro cruzado creado** (`docs/registro-simulacro.md`): plantilla para el observador con datos del simulacro, checklist de los 8 pasos de la §5.2, tabla de huellas obligatoria (20/20 tablas), resultado con desviaciones y firmas.
- Los materiales de la semana 9 se apoyan en lo ya cerrado: prueba de humo 6/6, restauración conciliada 20/20, CI en verde con Quality Gate OK y sin secretos en el repositorio (criterios de salida documentados en la UAT).

## Verificación y pendiente

- **Ejecución de la UAT pendiente del cliente:** los casos manuales (B, C, D) y la tabla de defectos/decisión se completan en la sesión con el cliente; los 5 casos automatizados ya están en verde.
- **Simulacro cruzado pendiente:** requiere a **otro equipo** que instale Vet Manager siguiendo solo la documentación (§5.2 + §6), con el registro firmado por el observador.
- **Acta pendiente de firma:** el borrador se completa con cliente, fecha y firmas en la sesión de aceptación.
- **Cronograma de capacitación propuesto con fechas** (§9.3: 2026-12-08, 2026-12-10 y 2026-12-11); pendiente de confirmación en la sesión con el cliente, junto con los tiempos de soporte P1–P4.
- Retroalimentación de la socialización: pendiente de la sesión.

## Evidencia local disponible

- `docs/plan-implantacion.md` §10 (10.1–10.5) con la tabla de consolidación y el registro de versiones.
- `docs/uat.md` (guía con 16 casos y criterios de salida), `docs/acta-entrega.md` (borrador) y `docs/registro-simulacro.md` (plantilla del observador).
- Evidencia previa que sustenta los criterios: §1.7 (requisitos), §3.5 (restauración), §4.5 (proxy), §5.2/§5.3 (humo local y nube), §8.3 (CI).
