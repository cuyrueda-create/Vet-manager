# Semana 10 — Resumen de trabajo (opcional)

Proyecto: Vet Manager

Fecha: 2026-12-01

## Hecho

- **Subsección §5.10 "Instalación automatizada" añadida al `plan-implantacion.md`** con la estructura del entregable S10: tabla de herramientas, prerrequisitos del nodo de control, variables, comandos de ejecución, evidencia y tabla de "qué sigue siendo manual".
- **Carpeta `infra/` creada en el repositorio** con todo lo que pide el entregable:
  - `infra/cloud-init/user-data.yaml` — primer arranque: usuario `ubuntu` solo con llave, SSH endurecido (`PermitRootLogin no`, `PasswordAuthentication no`, `disable_root`), `python3`, `unattended-upgrades` y recarga de SSH. **Validado con `cloud-init schema` → "Valid schema".**
  - `infra/ansible/instalar-vet-manager.yml` — playbook idempotente de **18 tareas + 2 handlers** que cubre §5.2 (paquetes, Docker, carpeta `/opt/vet-manager` 2770, clonado del código, archivos de despliegue, plantillas, imágenes solo si faltan, `compose up -d --wait`), §7.1/§7.2 (grupo `despliegue`, UFW 22/80/443 con `deny` por defecto y **endurecimiento SSH: `PermitRootLogin no`, `PasswordAuthentication no`, `KbdInteractiveAuthentication no`** con handler `Recargar SSH`), handler `--force-recreate` y **prueba de humo automática al final** (`post_tasks` contra `https://{{ dominio }}` con `SMOKE_INSECURE`/`SMOKE_CURL_OPTS`).
  - `infra/ansible/inventario.ini` — sin IPs reales (host de laboratorio por nombre y marcador `<ip-servidor>` para producción).
  - `infra/ansible/group_vars/vetmanager/vars.yml` — versión, dominio, `tls_interno` y las referencias a los secretos.
  - `infra/ansible/group_vars/vetmanager/vault.yml.example` — plantilla con instrucciones: copiar, completar, `ansible-vault encrypt`; **`vault.yml` está en `.gitignore` y la contraseña del vault no vive en el repositorio**.
  - `infra/ansible/plantillas/env.j2` y `plantillas/Caddyfile.j2` — generan el `.env` (0640 root:despliegue, sin secretos visibles) y el Caddyfile con `tls internal` opcional, en lugar de "copiar y editar" (que rompería la idempotencia).
  - `infra/opentofu/main.tf` — los 4 servicios de `deploy/compose.prod.yaml` como código (red, volumen MySQL con los mismos initdb, backend con healthcheck y `wait`, frontend, Caddy con `deploy/Caddyfile.local`), secretos por `TF_VAR_*` y `sensitive = true`.
  - `infra/.gitignore` — excluye llaves, `vault.yml`, contraseña del vault y estado de OpenTofu.
- **Corrección detectada y aplicada:** `deploy/compose.prod.yaml` no pasaba `DOMINIO` al contenedor `caddy`, por lo que el `{$DOMINIO}` del `deploy/Caddyfile` quedaba vacío en un despliegue real; se añadió `environment: DOMINIO: ${DOMINIO:-}`.
- **Validación estática en verde (2026-12-01, WSL Ubuntu):** `cloud-init schema` → "Valid schema"; sintaxis YAML correcta en los 5 archivos (`instalar-vet-manager.yml`, `vars.yml`, `vault.yml.example`, `user-data.yaml`, `deploy/compose.prod.yaml`); estructura del playbook verificada (17 tareas, 1 handler, 2 post_tasks); **`ansible-playbook --syntax-check` en verde** con `ansible-core` + `community.general` instalados para la prueba (el chequeo detectó y corrigió un FQCN mal escrito: `ansible.meta` → `ansible.builtin.meta`); **sin secretos reales en `infra/`** (búsqueda de los valores filtrados históricos → 0 coincidencias).

## Ejecución real (laboratorio `infra/laboratorio/`) — 2026-12-01

Se montó un laboratorio con el `user-data` de `infra/cloud-init`: servidor Ubuntu 24.04 (contenedor `vet-lab-s10-servidor-1`, SSH por llave) + nodo de control Ansible (contenedor `control`), con Caddy publicando el 8443 en el equipo (`vet-manager.test`). El playbook **clona `main`**, así que todos los fixes se commitearon antes de ejecutar. **5 ejecuciones:**

| # | Ejecución | `PLAY RECAP` | Qué demostró |
|---|---|---|---|
| 1 | Instalación desde cero | `ok=18 changed=15 failed=1` | Instaló todo (paquetes → Docker → UFW → código → imágenes → servicios); la humo dio **4/6**: `GET /` sin respuesta porque el frontend aún arrancaba (corepack descarga `pnpm` al iniciar). Diagnóstico: Caddy→frontend respondía 200 cuando ya estaba listo → fallo de *timing* |
| 2 | Con el fix (`b969dc2`: `healthcheck` en el servicio `frontend`) | `ok=18 changed=4 failed=0` | **`TODAS LAS PRUEBAS PASARON (0 fallos)`** — humo 6/6 a través del proxy |
| 3 | Repetición | **`ok=18 changed=0 failed=0`** | Idempotencia (objetivo de la semana) |
| 4 | Con la tarea SSH nueva (`94e8987`) | `ok=19 changed=3 failed=0` | El endurecimiento SSH entra como tarea idempotente + handler `Recargar SSH`; humo 6/6 |
| 5 | **Ejecución final** | **`ok=18 changed=0 failed=0`** | **`changed=0` con humo 6/6 y `EXIT=0`** |

```text
TASK [Resultado de la prueba de humo] ******************************************
ok: [servidor] => {
    "msg": "RESULTADO: TODAS LAS PRUEBAS PASARON (0 fallos)"
}

PLAY RECAP *********************************************************************
servidor                   : ok=18   changed=0    unreachable=0    failed=0    skipped=0    rescued=0    ignored=0
```

**Fixes reales derivados de la ejecución** (commiteados en `develop` y `main`):
- `b969dc2` — `healthcheck` en el frontend del `compose.prod.yaml` (causa raíz del fallo de la humo: sin healthcheck, `up -d --wait` daba por listo un contenedor que aún no escuchaba).
- `94e8987` — tarea `Endurecer SSH` + handler `Recargar SSH` en el playbook (§7.2 ahora es código).

**Evidencia complementaria de seguridad (§7.2, `evidencia-seguridad.ps1`):** UFW `active` con `deny` por defecto y solo 22/80/443; config SSH `PermitRootLogin no`/`PasswordAuthentication no`; intento de login por contraseña → `Permission denied (publickey)`; barrido desde el nodo de control: 22/80/443 **abiertos**, **3306/5000/8081 cerrados**; `authorized_keys` con `600`.

## Verificación y pendiente

- **Semana 10 cerrada:** ejecución real con `changed=0` conseguida (tabla anterior); la evidencia está en la §5.10 del plan.
- La contraseña del vault y la llave SSH se entregan por canal aparte (quien instala las recibe del responsable, nunca del repositorio).

## Evidencia local disponible

- `docs/plan-implantacion.md` §5.10 y `infra/` completa en el repositorio (10 archivos).
- Salida de `cloud-init schema --config-file infra/cloud-init/user-data.yaml` → `Valid schema infra/cloud-init/user-data.yaml`.
- Salida del validador YAML/estructura (5 archivos OK, 17 tareas, sin secretos).
- `deploy/compose.prod.yaml` corregido (variable `DOMINIO` del servicio `caddy`).
