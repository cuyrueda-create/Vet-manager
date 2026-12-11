# Plan de aseguramiento de calidad

**Sistema:** Vet Manager  
**Versión del documento:** 1.0  
**Fecha:** 11 de diciembre de 2026  
**Responsable técnico:** Luis Felipe Rueda Cuy  
**Estado:** prácticas y herramientas documentadas; los 16 casos manuales de la ronda interna fueron aprobados por el responsable del proyecto el 11/12/2026.

## 1. Propósito

Definir controles repetibles para comprobar que Vet Manager conserva sus funciones, permisos, integridad de datos y capacidad de despliegue. Este plan cubre backend, frontend, base de datos, infraestructura y documentación. SonarCloud forma parte de los controles de código, pero no reemplaza las pruebas funcionales ni la aceptación de usuarios.

## 2. Criterios del equipo

1. Cada cambio debe revisarse con el alcance y los criterios de aceptación del módulo.
2. Los defectos se registran con pasos reproducibles, resultado esperado y real, severidad, responsable y estado.
3. Ningún secreto, credencial o dato real de paciente se incluye en código, pruebas, capturas o artefactos públicos.
4. Los cambios de esquema deben tener migración versionada y una ruta de respaldo/recuperación compatible.
5. Las rutas y operaciones sensibles deben validar rol en backend; ocultar una opción en frontend no cuenta como autorización.
6. Las evidencias deben indicar fecha, versión/commit, entorno y alcance ejecutado.

## 3. Herramientas y controles

| Control | Herramienta/configuración del proyecto | Evidencia esperada |
|---|---|---|
| Pruebas automatizadas del backend | Pytest y pytest-cov (`backend/pytest.ini`, `backend/requirements-dev.txt`) | Job de CI exitoso y salida de pruebas/cobertura. |
| Análisis estático y Quality Gate | SonarCloud (`sonar-project.properties`, `.github/workflows/sonarcloud.yml`) | Enlace del análisis, commit, estado del Gate y métricas. |
| Integración continua | GitHub Actions; prueba backend precede al análisis SonarCloud | Ejecución verde asociada al commit o release evaluado. |
| Construcción web | `pnpm run build` en frontend | Build completado sin errores. |
| Verificación de despliegue | `scripts/smoke-test.sh <URL>` | 6/6 comprobaciones y código de salida 0. |
| Aceptación funcional y de seguridad | Guía [`uat.md`](uat.md) | Resultado por caso, evidencia y decisión del cliente. |
| Recuperación de datos | Scripts `respaldar.sh` / `restaurar.sh` y conciliación | Checksum, manifiesto, conteos y smoke test. |

SonarCloud clasifica `backend/tests` como pruebas y consume `backend/coverage.xml`. La configuración excluye dependencias generadas y evita contar frontend/móvil en la cobertura Python; esos archivos siguen dentro del análisis de incidencias estáticas según la configuración del proyecto.

## 4. Métricas y criterios de aceptación

| Métrica | Criterio para cerrar un cambio/release | Fuente |
|---|---|---|
| Pruebas automatizadas | 100 % de las pruebas ejecutadas pasan; fallos explicados y corregidos o registrados | Pytest/CI. |
| Cobertura de código nuevo | Al menos 80 % según el umbral configurado para el Quality Gate | SonarCloud. |
| Incidencias nuevas en el análisis | 0 incidencias nuevas sin triage; las aceptadas deben tener justificación registrada | SonarCloud. |
| Duplicación de código nuevo | 0 % en los análisis citados como evidencia; investigar cualquier aumento | SonarCloud. |
| Build de frontend | Termina correctamente para la versión evaluada | `pnpm run build` / CI. |
| Smoke test | 6 de 6 comprobaciones pasan en el despliegue evaluado | `scripts/smoke-test.sh`. |
| Integridad del respaldo/restauración | Checksum e integridad correctos; conciliación completa de tablas y conteos; revisión Alembic compatible | Scripts y registro de simulacro. |
| Aceptación manual | Todos los casos críticos de UAT ejecutados sin defectos bloqueantes o mayores; decisión firmada | `docs/uat.md` y acta de entrega. |

Un Quality Gate verde no demuestra que los flujos manuales estén aceptados ni que el entorno productivo esté libre de defectos.

## 5. Ciclo de revisión

### Por cada cambio

1. Describir el cambio y sus criterios de aceptación.
2. Revisar permisos, validación de datos, mensajes de error y posibles datos sensibles.
3. Ejecutar las pruebas automatizadas afectadas y la construcción correspondiente.
4. Revisar el análisis SonarCloud y resolver o justificar incidencias nuevas.
5. Registrar evidencias y defectos. No declarar aprobado un caso manual que no se ejecutó.

### Antes de una entrega o despliegue

1. Verificar CI, versión/commit, build y Quality Gate.
2. Ejecutar el smoke test contra el entorno destino.
3. Confirmar un respaldo recuperable antes de una actualización con cambios de datos.
4. Completar los casos de UAT de cliente, personal y seguridad.
5. Preparar un resumen de defectos cerrados, abiertos y riesgos aceptados.

### Seguimiento

- Revisar incidencias de SonarCloud y CI por cada pull request y release.
- Revisar restauración de respaldo al menos mensualmente, según la política propuesta en el plan de implantación.
- Actualizar la documentación cuando cambien pantallas, variables, migraciones o responsabilidades.

## 6. Responsables

| Responsabilidad | Asignación |
|---|---|
| Mantener el plan, revisar evidencias técnicas y consolidar defectos | Luis Felipe Rueda Cuy, responsable técnico reportado para el proyecto. |
| Revisión académica del documento | Miryam Malpica Rocia, instructora SENA asignada como revisora; esta asignación no afirma que ya haya aprobado el plan. |
| Ejecutar pruebas funcionales de aceptación | Usuario representante de la clínica y equipo técnico, según la guía UAT. |
| Autorizar aceptación y uso productivo | Responsable autorizado por la clínica; no se registra aprobación en este documento. |

## 7. Límites y pendientes conocidos

- La guía UAT registra los 16 casos manuales como aprobados por el responsable del proyecto. Esta ronda interna se hizo con datos de demostración y no representa una firma de entrega del cliente.
- La cobertura global del proyecto no debe inferirse del umbral de cobertura de código nuevo.
- El artefacto local `backend/coverage.xml` puede estar desactualizado frente a la CI. Antes de usarlo como evidencia de una entrega, generar y adjuntar el artefacto del mismo commit evaluado.
- El análisis estático ayuda a encontrar patrones; no certifica seguridad, cumplimiento legal ni ausencia de defectos.
