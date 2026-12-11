# Informe final de verificación de calidad

**Sistema:** Vet Manager  
**Versión del informe:** 1.0  
**Fecha de elaboración:** 11 de diciembre de 2026  
**Responsable de consolidación:** Luis Felipe Rueda Cuy  
**Resultado:** verificación técnica documentada; el responsable del proyecto aprobó las pruebas manuales de esta ronda interna. La ronda se ejecutó sin participación del cliente y no representa una firma de entrega externa.

## 1. Alcance

Este informe consolida la evidencia del repositorio para backend, frontend, análisis estático, despliegue, pruebas de humo y recuperación de datos. No se ejecutaron pruebas nuevas para redactarlo. El 11/12/2026, el responsable del proyecto informó que ejecutó los 16 casos manuales de UAT y todos pasaron; no se adjuntaron capturas individuales, entorno exacto ni hora de ejecución. La decisión formal del cliente se mantiene separada.

## 2. Resumen de resultados

| Área | Evidencia disponible | Resultado | Estado |
|---|---|---|---|
| Pruebas automatizadas backend | `docs/plan-implantacion.md` registra 99 pruebas en verde el 27/11/2026; `docs/uat.md` documenta una ejecución de CI del tag `v1.1.1` el 01/12/2026 y los casos F-01 a F-05 en verde | Aprobado para el alcance automatizado documentado | Histórico; verificar la ejecución asociada al commit final de entrega. |
| Análisis estático | SonarCloud Quality Gate OK; el plan registra 0 incidencias abiertas el 27/11 y un análisis del 19/11 con 100 % de cobertura en código nuevo y 0 incidencias nuevas | Aprobado en los análisis citados | Histórico; adjuntar resultado del commit final si hubo cambios posteriores. |
| Cobertura global | El plan registra 90,3 % el 24/11/2026 | Evidencia de cobertura para esa revisión | No extrapolar al estado actual sin artefacto de CI del commit final. |
| Construcción frontend | El plan registra build correcto en revisiones anteriores | Aprobado en la revisión documentada | No se repitió para este informe. |
| Despliegue y humo | Plan registra despliegue Render/Aiven y smoke test 6/6; UAT incluye CI exitosa para tag `v1.1.1` | Aprobado en los entornos y fechas registradas | Verificar URL/versión del entorno al presentar. |
| Respaldo y restauración | Ensayo 18/11: 20 tablas, 110 filas conciliadas; ensayo de migración 01/12: 22 tablas, 157 filas y API 200 según el plan | Aprobado en los ensayos descritos | No demuestra todavía copia externa cifrada ni aceptación de producción. |
| UAT manual (ronda interna del equipo) | 16/16 casos C-01 a C-06, P-01 a P-07 y S-01 a S-03 aprobados por Luis Felipe Rueda Cuy el 11/12/2026, según `docs/uat.md` | Aprobada; cero defectos observados en esta ronda | El cliente no participó; este resultado no es una firma de entrega externa. |
| Simulacro cruzado y acta de entrega | El plan deja pendiente el observador externo, registro firmado y acta | Pendiente | Completar antes de declarar aceptación final. |

## 3. Defectos y hallazgos

La guía UAT registra **cero defectos observados** en la ejecución automatizada y en los casos manuales que el responsable del proyecto reportó como aprobados. Los resultados manuales se basan en su confirmación; no incluyen capturas individuales ni firma del cliente.

| ID | Hallazgo | Severidad | Estado/acción |
|---|---|---|---|
| QA-01 | La ronda documentada es una validación interna del proyecto, no una aceptación externa | Aclaración de alcance | Presentar las pruebas como aprobadas por el responsable técnico; usar el acta de entrega si se solicita aceptación externa. |
| QA-02 | Hay métricas de cobertura históricas en documentos y un `backend/coverage.xml` local que no debe asumirse como evidencia vigente | Menor documental | Adjuntar cobertura de CI generada para el commit final. |
| QA-03 | Estrategia de copia externa cifrada, retención semanal y ejecución programada necesitan configuración/aceptación del entorno final | Mayor operativo | Completar los pendientes de `docs/estrategia-respaldos-migracion.md` antes de operar con datos reales. |

Los hallazgos QA-01 y QA-03 no son defectos de código confirmados; QA-01 aclara el alcance interno de la UAT y QA-03 describe operaciones de respaldo aún por configurar en producción.

## 4. Interpretación de cobertura y SonarCloud

- El **80 %** configurado corresponde al umbral de cobertura del **código nuevo** del Quality Gate; no es la cobertura global.
- El **100 %** documentado corresponde a una revisión de código nuevo del 19/11/2026.
- El **90,3 %** documentado corresponde a una revisión global del 24/11/2026.
- Para la presentación final se debe adjuntar el artefacto `coverage.xml` y el resultado de SonarCloud del mismo commit que se entrega. No usar valores históricos como si fueran un análisis recién ejecutado.

## 5. Decisión y acciones antes de cierre

**Decisión técnica:** CI, pruebas automatizadas, análisis estático, despliegue, humo y recuperación de datos tienen resultados aprobados en las revisiones citadas; además, el responsable reportó los 16 casos manuales aprobados.  
**Decisión de aceptación:** esta ronda interna se aprueba con los 16 casos reportados en verde. No equivale a una aceptación de cliente.

| Prioridad | Acción requerida | Evidencia para cerrar |
|---|---|---|
| 1 | Conservar evidencia de los casos manuales reportados y entorno/versión utilizados, si la institución exige soporte documental | Registro/capturas de UAT asociadas a los 16 casos; no se adjuntaron en este corte. |
| 2 | Registrar, corregir y volver a probar cualquier hallazgo futuro | Tabla de defectos con severidad, responsable y estado; no se reportaron defectos en esta ejecución. |
| 3 | Generar CI, cobertura y SonarCloud para el commit final | URL/run, commit, artefactos y Quality Gate. |
| 4 | Confirmar las copias externas cifradas, retención y restauración del entorno final | Manifiesto/checksum, conciliación y aprobación del responsable. |
| 5 | Completar simulacro cruzado y acta | Registro firmado por observador y acta de entrega; es un gate separado de la UAT funcional. |

## 6. Fuentes de evidencia

- [Guía de UAT](uat.md).
- [Plan de implantación](plan-implantacion.md), en especial las secciones de respaldo, pipeline/calidad, monitoreo y aceptación.
- [Configuración de SonarCloud](../sonar-project.properties) y workflow [SonarCloud Analysis](../.github/workflows/sonarcloud.yml).
- Scripts [`respaldar.sh`](../scripts/respaldar.sh), [`restaurar.sh`](../scripts/restaurar.sh) y [`smoke-test.sh`](../scripts/smoke-test.sh).
- [Registro del simulacro cruzado](registro-simulacro.md), pendiente de completar con observador y firmas.
