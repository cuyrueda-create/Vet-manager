# Backlog final y retrospectiva — Vet Manager

**Documento de sustentación · ADSO 228118 · Equipo: Luis Felipe Rueda Cuy y Danna Saray Villamil Prada · Corte de evidencia: 11 de diciembre de 2026**

Este informe consolida el backlog de cierre y la retrospectiva que se pueden
respaldar con la documentación revisada del proyecto. El historial disponible
describe principalmente las semanas 1–10 del cierre técnico de 2026; no incluye
actas ni registros de los trimestres I–VI. Para no presentar datos inventados,
esa limitación se declara expresamente en la sección 4.

## Resumen para la sustentación

> El plan de implantación tiene **7 de sus 10 secciones principales cerradas,
> equivalente al 70 %**. Las secciones 8, 9 y 10 están en curso: falta completar
> actividades de monitoreo y soporte, realizar el simulacro cruzado y recoger
> las firmas de entrega. El responsable del proyecto reportó aprobados los 16
> casos manuales de UAT. Presento el backlog de
> cierre y una retrospectiva organizada en siete hitos técnicos, reconstruida a
> partir de los resúmenes y evidencias del proyecto.

**Alcance de la cifra:** el 70 % corresponde al cierre de secciones del plan de
implantación. No significa que el criterio de retrospectiva de los siete
trimestres esté aprobado ni que el producto completo tenga 70 % de avance.

## 1. Criterio para reportar avance

- El porcentaje solo se asigna cuando hay una unidad comprobable (por ejemplo,
  casos ejecutados o pasos completados).
- El **0 % documentado** indica que todavía no hay evidencia registrada de cierre
  para esa tarea; no afirma que nadie haya trabajado en ella.
- Las actividades que dependen del cliente o de otro equipo se identifican con
  su estado y el paso necesario para cerrarlas.
- La lista refleja evidencia documental disponible al **11 de diciembre de 2026**;
  confirmar que no haya trabajo posterior fuera del repositorio.

## 2. Backlog de cierre

### Avance de implantación

El plan de implantación se organiza en diez secciones principales. La tabla de
consolidación del propio plan marca completas las secciones 1–7; las secciones
8–10 aún tienen actividades en curso.

| Secciones completamente cerradas | Secciones principales | Secciones en curso | Avance de secciones cerradas |
|---:|---:|---:|---:|
| 7 | 10 | 3 | **70 %** |

**Cálculo:** 7 secciones cerradas ÷ 10 secciones principales × 100 = **70 %**.
Cada sección tiene el mismo peso; las secciones con trabajo parcial se cuentan
como “en curso”, no como cerradas. Este porcentaje mide el cierre de las
secciones del plan de implantación (`docs/plan-implantacion.md`, §10.1); no es
la cobertura de SonarCloud ni un porcentaje global del producto o de los siete
trimestres.

| Sección del plan | Estado | Resumen |
|---|---|---|
| 1–7 | Cerradas | El plan de consolidación las marca completas. |
| 8. Pipeline y monitoreo | En curso | CI, análisis y monitoreo tienen evidencia; faltan el hook de Render y el canal de alertas del equipo. |
| 9. Mantenimiento, soporte y capacitación | En curso | Hay auditoría, runbooks, guía y FAQ; falta confirmar y registrar la capacitación y la validación por otro rol. |
| 10. Aceptación y entrega | En curso | Los casos automatizados están registrados y los 16 casos manuales fueron reportados aprobados por el responsable del proyecto; falta el simulacro cruzado y no se han recogido las firmas de aceptación. |

El registro de seguimiento siguiente contiene **9 de 9 acciones**, cada una con
porcentaje, estado al corte, justificación y siguiente paso. Un registro completo
no significa que todas las acciones ya se hayan ejecutado; los resultados se
declaran según la evidencia disponible y no se presentan actividades futuras
como terminadas. Estas acciones no se mezclan con el indicador de 7/10 secciones.

| ID | Trabajo / resultado esperado | Avance verificable | Estado y justificación | Evidencia / siguiente paso |
|---|---|---:|---|---|
| B-01 | Crear y presentar el tablero final con tareas, responsables, fechas y porcentaje completado | **90 % — estimación provisional del equipo** | El equipo había descrito el tablero como “casi terminado”. No se pudo verificar el conteo actual de tarjetas desde los archivos disponibles; por eso este valor no se presenta como una medición auditada. | Confirmar el porcentaje y las tarjetas pendientes directamente en [Trello](https://trello.com/b/PlOk40qT/vetmanager) antes de sustentar. |
| B-02 | Consolidar el backlog real de los siete trimestres, incluidos los objetivos no alcanzados | 0 % de reconstrucción histórica | **No reconstruido al corte:** la documentación revisada no contiene el backlog histórico de los trimestres I–VI | Incorporar actas o entregas históricas si el equipo las conserva; no asignar logros sin fuente |
| B-03 | Ejecutar los casos manuales de aceptación | **16/16 casos (100 %, según reporte del ejecutor)** | **Luis Felipe Rueda Cuy reporta haber aprobado los bloques B–D el 11/12/2026**; no se adjuntaron capturas individuales ni registro horario | Resultados asentados en `docs/uat.md`; obtener aceptación formal del cliente por separado |
| B-04 | Registrar defectos, su severidad, resolución o justificación, y decisión de aceptación | **4/4 bloques con resultado (100 %, según reporte disponible)** | Bloque A: 5/5 en CI; bloques B–D: 16/16 casos manuales reportados aprobados y cero defectos observados | Mantener el registro si aparece un hallazgo; la ronda interna se aprobó por el ejecutor y no representa una firma de cliente |
| B-05 | Realizar el simulacro cruzado de instalación con otro equipo | 0/8 pasos registrados (0 %) | **No ejecutado al corte:** está disponible la plantilla, sin resultados ni firmas de observador | Coordinar al equipo observador y registrar los ocho pasos en `docs/registro-simulacro.md` |
| B-06 | Completar y firmar el acta de entrega | **0/3 firmas realizadas (0 %)** | El acta requiere los datos reales de entrega y la firma de quienes participaron; no se atribuyen firmas a terceros | Completar `docs/acta-entrega.md` durante la entrega formal |
| B-07 | Confirmar con el cliente la capacitación y los acuerdos de soporte | 0 % confirmado | **No confirmado al corte:** el plan contiene fechas propuestas, no constancia de asistencia o aprobación | Registrar asistencia, acuerdos y retroalimentación en el acta |
| B-08 | Configurar el hook de despliegue automático y el canal de alertas del equipo | 0/2 elementos confirmados (0 %) | **No configurado al corte:** requiere el acceso al hook y que el cliente defina el canal de alertas | Registrar la configuración y su prueba cuando estén disponibles los accesos y la decisión |
| B-09 | Mantener evidencia vigente de despliegue, respaldos y calidad | 0 % de verificaciones actuales registradas | **Verificación actual no ejecutada en esta revisión:** existe evidencia histórica de humo, restauración, CI y SonarCloud | Adjuntar resultados actuales fechados de despliegue, respaldo y calidad |

### Trabajo completado con evidencia en el repositorio

La evidencia de estos entregables respalda el estado de las secciones cerradas:

| Trabajo | Avance documentado | Evidencia |
|---|---:|---|
| Plan de implantación técnico, configuración y procedimientos | 100 % de las secciones documentadas; algunas actividades de aceptación siguen abiertas | `docs/plan-implantacion.md` §10.1 marca completas las secciones 1–7; §8–9 tienen actividades abiertas |
| Copia de seguridad y restauración de prueba | 100 % de la prueba descrita | `docs/plan-implantacion.md` §3.5 y `scripts/respaldar.sh`, `scripts/restaurar.sh` |
| Despliegue y prueba de humo documentados | 100 % de las verificaciones históricas descritas; disponibilidad actual por confirmar | `docs/plan-implantacion.md` §5.2–§5.3 y `docs/semana-04-resumen.md` |
| CI y análisis estático configurados | Configuración presente; el resultado más reciente debe adjuntarse al informe de cierre | `.github/workflows/sonarcloud.yml`, `sonar-project.properties`, `docs/semana-07-resumen.md` |
| Instalación automatizada en laboratorio | 5 ejecuciones descritas; la última reporta `changed=0` y humo 6/6 | `docs/semana-10-resumen.md` y `docs/plan-implantacion.md` §5.10 |
| Pruebas automatizadas del bloque A de UAT | 5/5 casos reportados en verde en CI | `docs/uat.md` §“Evidencia del bloque A” |

> Los porcentajes anteriores son avances de entregables con evidencia, no una
> estimación del porcentaje total del producto ni del trabajo de los siete
> trimestres.

## 3. Retrospectiva disponible: cierre técnico documentado

Esta sección resume únicamente lo que se puede respaldar con los resúmenes de
semanas del repositorio. No sustituye la retrospectiva de los siete trimestres.

### Logros observables

- Se pasó de documentar requisitos e infraestructura a probar el stack integrado,
  el despliegue en nube y una instalación automatizada en laboratorio.
- La ejecución de pruebas y análisis estático se incorporó al flujo de CI; los
  resúmenes registran correcciones posteriores a los hallazgos.
- Se documentaron respaldo, restauración, monitoreo, runbooks y procedimientos de
  despliegue y rollback.
- El ensayo de instalación detectó que el frontend podía no estar listo cuando
  terminaba el arranque. Se añadió un healthcheck y la última ejecución reportada
  terminó sin cambios y con humo 6/6.

### Dificultades y decisiones registradas

- El primer simulacro automatizado de instalación reportó 4/6 pruebas de humo por
  una condición de tiempo de arranque. Se corrigió agregando el healthcheck del
  frontend y se repitió el proceso.
- La configuración de correo para nube requirió cambiar el envío SMTP por la API
  HTTPS de Brevo debido a las restricciones de puertos del proveedor.
- La automatización de despliegue y algunas decisiones de soporte dependen de
  accesos o acuerdos del cliente; su estado y requisito de cierre están anotados
  en el plan.
- La UAT manual, el simulacro cruzado y la firma del acta cuentan con sus
  respectivas plantillas; no se habían ejecutado o confirmado al corte.

### Mejoras para el siguiente ciclo

1. Mantener el backlog desde el inicio, con responsable, fecha, estado y evidencia
   por tarea; actualizarlo en cada revisión.
2. Reservar tiempo para UAT manual, simulacro cruzado y aceptación antes de la
   fecha de entrega.
3. Probar la instalación desde cero en un entorno independiente antes de cerrar
   cada cambio de infraestructura.
4. Separar en el tablero los entregables implementados de los que requieren
   validación del cliente o de un observador externo.

## 4. Registro retrospectivo en siete hitos

Este registro reúne siete etapas de trabajo que sí tienen evidencia en el
repositorio. Es una retrospectiva técnica del proyecto; las fuentes disponibles
no permiten afirmar a qué trimestre académico corresponde cada hito.

| Hito | Objetivo | Logros respaldados por evidencia | Dificultad o estado no cerrado | Aprendizaje para el equipo | Evidencia |
|---|---|---|---|---|---|
| 1. Requisitos y entorno | Definir la arquitectura y comprobar que el entorno pudiera ejecutar el sistema | Se documentaron componentes, requisitos de hardware y verificación automatizada del entorno; el resumen registra cuatro fallos provocados detectados por el script | Falta repetir la verificación en el servidor de producción definitivo | Definir requisitos medibles y probar tanto el camino correcto como los errores esperados | `docs/semana-01-resumen.md`; `docs/plan-implantacion.md` §1.7 |
| 2. Datos y recuperación | Preparar migración, respaldo y restauración de MySQL | Se implementaron scripts de respaldo/restauración y se registraron ensayos con conteos conciliados de tablas | El uso de una instancia externa depende de las credenciales del cliente; la copia externa requiere protección y control operativo | Un respaldo solo es útil si se prueba la restauración y se comprueba la integridad de los datos | `docs/semana-02-resumen.md`; `docs/plan-implantacion.md` §3 y §2.8 |
| 3. Integración y red | Conectar frontend, API, base de datos y proxy con controles de exposición | Se documentaron respuestas correctas de web y API detrás de Caddy, TLS local y puertos internos limitados a loopback | El certificado local no sustituye el certificado y dominio de producción | Verificar el sistema integrado desde el punto de entrada real y revisar qué puertos quedan accesibles | `docs/semana-03-resumen.md`; `docs/plan-implantacion.md` §4.5 |
| 4. Versiones y despliegue | Liberar versiones repetibles y comprobar instalación, actualización y rollback | Se registraron versiones, pruebas de humo 6/6 y despliegue web/API en nube | El despliegue automático requiere un hook externo que no está configurado al corte | Cada cambio de versión debe incluir respaldo, prueba de humo y un camino de reversión | `docs/semana-04-resumen.md`; `docs/plan-implantacion.md` §5 y §8.4 |
| 5. Configuración y seguridad | Separar variables por ambiente y limitar privilegios | Se documentaron variables de entorno, roles separados de base de datos, gestión de secretos y medidas de acceso | La operación final depende de accesos y configuración de cuentas externas | No guardar secretos en el repositorio y otorgar a cada componente solo los permisos que necesita | `docs/semana-05-resumen.md`; `docs/semana-06-resumen.md`; `docs/plan-implantacion.md` §6–7 |
| 6. Calidad y monitoreo | Automatizar controles y detectar fallos de servicio | Se configuraron pruebas y análisis estático en CI; los resúmenes registran Quality Gate aprobado y un ensayo de alerta arriba/abajo/recuperado | El canal de alertas del equipo y el reporte consolidado de defectos todavía requieren cierre | Integrar pruebas antes del análisis y probar también que las alertas se activen ante un fallo real | `docs/semana-07-resumen.md`; `docs/plan-implantacion.md` §8; `.github/workflows/sonarcloud.yml` |
| 7. Aceptación y automatización | Facilitar la transferencia y validar instalación y uso | Se prepararon UAT, acta y simulacro; la instalación automatizada en laboratorio terminó con humo 6/6 y `changed=0`; los bloques automatizado A y manuales B–D reportan resultados aprobados | El responsable reportó 16/16 pruebas manuales aprobadas el 11/12/2026; faltan el simulacro cruzado, capacitación confirmada y firmas de aceptación | Conservar evidencia de UAT, coordinar al observador externo y completar acta/capacitación | `docs/semana-08-resumen.md`–`docs/semana-10-resumen.md`; `docs/uat.md`; `docs/registro-simulacro.md`; `docs/plan-implantacion.md` §5.10 y §10 |

**Nota para la sustentación:** estos siete hitos permiten exponer la evolución
técnica con evidencia. No se deben presentar como correspondencia exacta con los
trimestres I–VII hasta validar esa cronología con el equipo o con los registros
académicos.

## 5. Datos de presentación

| Campo | Registro |
|---|---|
| Equipo | Luis Felipe Rueda Cuy y Danna Saray Villamil Prada |
| Fecha de corte | 11 de diciembre de 2026 |
| Material presentado | Backlog de cierre, avance de secciones y retrospectiva en siete hitos técnicos |
| Base de los resultados | Evidencia documental enlazada en este registro |
