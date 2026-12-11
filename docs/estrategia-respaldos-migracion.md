# Estrategia de copias de seguridad y migración de datos

**Sistema:** Vet Manager  
**Versión del documento:** 1.0  
**Fecha:** 11 de diciembre de 2026  
**Responsable técnico:** Luis Felipe Rueda Cuy  
**Estado:** estrategia documentada; operación externa y aceptación del responsable de negocio pendientes.

## 1. Propósito y alcance

Definir cómo proteger y recuperar la base MySQL de Vet Manager y cómo moverla a otro entorno conservando su estructura y datos. La base puede contener datos personales de clientes y datos clínicos de mascotas; los archivos de respaldo se deben tratar como información sensible.

Esta estrategia complementa el [plan de implantación](plan-implantacion.md), los scripts [`respaldar.sh`](../scripts/respaldar.sh) y [`restaurar.sh`](../scripts/restaurar.sh), y los runbooks de [respaldo fallido](runbooks/respaldo-fallido.md) y [salud en rojo](runbooks/salud-en-rojo.md).

## 2. Datos protegidos

| Elemento | Método | Consideración |
|---|---|---|
| Esquema y datos de MySQL | Dump lógico con `mysqldump`, comprimido con gzip | Incluye rutinas, triggers y eventos. Contiene datos personales y clínicos. |
| Versión del esquema | Manifiesto `.manifest.txt` del respaldo | Registra fecha UTC, número de tablas y revisión Alembic cuando está disponible. |
| Configuración del servicio | Copia controlada de los archivos de despliegue | No incluir `.env`, claves, contraseñas ni tokens en Git ni en el dump. |
| Archivos cargados por usuarios | No se confirmó un volumen persistente de archivos en el Compose revisado | Antes de producción, el responsable técnico debe confirmar si la aplicación almacena archivos fuera de la base. |

El volumen Docker `mysql_data` no es una copia de seguridad independiente. No se deben copiar en caliente los archivos internos de MySQL como sustituto del dump.

## 3. Política de respaldo

| Control | Política propuesta | Estado comprobable |
|---|---|---|
| Frecuencia | Dump completo diario fuera del horario de atención | El script permite generar el dump; programar y verificar el cron del entorno operativo. |
| Retención | 7 diarios y 4 semanales | El script implementa limpieza por antigüedad con `RETENTION_DAYS` (por defecto, 7 días). La retención semanal requiere configuración adicional. |
| Copia local | Directorio `backups/mysql`, separado del volumen de datos, con permisos restringidos | El script aplica `umask 077`, directorio `700` y archivo `600`. |
| Copia externa | Ubicación independiente y fuera del servidor | Pendiente de configurar con el responsable de la infraestructura. |
| Cifrado | Cifrar antes de transferir o almacenar fuera del host; custodiar la clave fuera del repositorio | El dump generado por el script se comprime, pero no se cifra. No transferirlo sin cifrado. |
| Integridad | Ejecutar `gzip -t` y calcular SHA-256; conservar manifiesto | Implementado en `respaldar.sh`. |
| Alerta | Enviar latido a Uptime Kuma cuando `KUMA_PUSH_URL` esté configurada | Implementado de forma opcional; verificar la configuración en el host final. |
| Recuperación | Restaurar en una base nueva, conciliar tablas y filas, comprobar Alembic y ejecutar humo | Procedimiento automatizado parcialmente en `restaurar.sh`; la promoción a producción requiere decisión humana. |

### Objetivos de recuperación

- **RPO propuesto:** máximo 24 horas de datos. Depende de que el respaldo diario y su copia externa se ejecuten y verifiquen.
- **RTO propuesto:** máximo 4 horas. Es una meta inicial; no se presenta como tiempo garantizado porque se debe medir en el entorno de producción.
- MySQL no tiene recuperación a un punto en el tiempo (PITR) configurada en esta arquitectura.

Los objetivos y la retención deben ser aceptados por el responsable del negocio antes de operar con datos reales.

## 4. Operación del respaldo

1. Confirmar que la base está disponible y que el almacenamiento tiene espacio.
2. Ejecutar `bash scripts/respaldar.sh` desde el repositorio con Docker Compose disponible.
3. Confirmar en la salida la ruta del archivo, el SHA-256, la retención y el manifiesto.
4. Verificar que el archivo está presente y que `gzip -t` terminó correctamente.
5. Cifrarlo y copiarlo a la ubicación externa configurada. El script por sí solo no cifra ni realiza esa copia.
6. Confirmar el latido de monitoreo cuando `KUMA_PUSH_URL` esté habilitada.
7. Registrar fecha, operador, resultado, tamaño, checksum y ubicación de ambas copias.

## 5. Restauración ante incidente

1. Abrir un registro del incidente con hora, alcance y responsable que autoriza la recuperación.
2. Detener temporalmente las escrituras y conservar el volumen y los logs originales.
3. Seleccionar el último respaldo íntegro anterior al incidente; comprobar checksum, `gzip -t` y manifiesto.
4. Restaurar en una base separada con `bash scripts/restaurar.sh <archivo.sql.gz> <base_destino>`.
5. Conciliar el número de tablas y los conteos exactos de filas por tabla; validar `alembic_version`, claves y relaciones.
6. Verificar los flujos principales y ejecutar `scripts/smoke-test.sh https://<dominio>`.
7. Solo con aprobación del responsable, promover la base restaurada y reabrir escrituras.
8. Documentar tiempos, diferencias, decisión y acción preventiva.

No sobrescribir la base original durante la validación y no borrar el respaldo utilizado hasta cerrar el incidente.

## 6. Migración entre entornos

La migración prevista es un corte controlado de una base MySQL a otra. No se documentó un sistema legado que requiera sincronización por fases.

1. Ensayar primero en un destino separado y confirmar compatibilidad de MySQL, variables y revisión Alembic.
2. Acordar ventana de mantenimiento y detener las escrituras en el origen.
3. Crear un respaldo final, verificar su integridad y transferirlo cifrado.
4. Importar en la base destino sin abrir escrituras.
5. Comparar todas las tablas y conteos exactos por tabla; validar PK, FK, índices y revisión Alembic.
6. Apuntar temporalmente la API al destino y validar `/health`, login, clientes, mascotas, citas y consulta clínica.
7. Con aprobación del responsable, cambiar la conexión definitiva y habilitar escrituras.
8. Mantener el origen y el respaldo sin cambios hasta completar la aceptación. Si falla la validación, volver al origen intacto o restaurar en una base nueva.

## 7. Evidencia registrada

- **18/11/2026:** respaldo comprimido verificado con `gzip -t` y SHA-256; restauración local en base separada; conciliación de 20 tablas y 110 filas sin diferencias; tiempo documentado: respaldo menor de 5 s y restauración de 2 s. También se registró un simulacro de recuperación de una tabla.
- **01/12/2026:** el plan de implantación registra un ensayo de migración de extremo a extremo con 22 tablas y 157 filas, huellas idénticas y respuesta HTTP 200 contra el destino. También documenta un respaldo con checksum previo a la actualización de versión.

Estos ensayos prueban el procedimiento en los entornos descritos; no demuestran que ya exista una copia externa cifrada ni que se haya realizado el corte final de una cuenta productiva del cliente.

## 8. Pendientes antes de producción

- Definir y aprobar la ubicación externa, cifrado, responsable y custodia de la clave.
- Programar la ejecución diaria y demostrar una alerta por respaldo ausente o fallido.
- Implementar y comprobar la retención semanal además de los siete días que aplica hoy el script.
- Confirmar si hay archivos persistentes adicionales a la base MySQL.
- Medir el RPO/RTO con un simulacro cronometrado y obtener aceptación del negocio.
- Completar el registro del [simulacro cruzado](registro-simulacro.md) con observador y firmas.
