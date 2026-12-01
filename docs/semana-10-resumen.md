# Semana 10 — Resumen de trabajo (opcional)

Proyecto: Vet Manager

Fecha: 2026-12-01

## Hecho

- **Subsección §5.10 "Instalación automatizada" añadida al `plan-implantacion.md`** con la estructura del entregable S10: tabla de herramientas, prerrequisitos del nodo de control, variables, comandos de ejecución, evidencia y tabla de "qué sigue siendo manual".
- **Carpeta `infra/` creada en el repositorio** con todo lo que pide el entregable:
  - `infra/cloud-init/user-data.yaml` — primer arranque: usuario `ubuntu` solo con llave, SSH endurecido (`PermitRootLogin no`, `PasswordAuthentication no`, `disable_root`), `python3`, `unattended-upgrades` y recarga de SSH. **Validado con `cloud-init schema` → "Valid schema".**
  - `infra/ansible/instalar-vet-manager.yml` — playbook idempotente de **17 tareas** que cubre §5.2 (paquetes, Docker, carpeta `/opt/vet-manager` 2770, clonado del código, archivos de despliegue, plantillas, imágenes solo si faltan, `compose up -d --wait`) y §7.1/§7.2 (grupo `despliegue`, UFW 22/80/443 con `deny` por defecto), con handler `--force-recreate` y **prueba de humo automática al final** (`post_tasks` contra `https://{{ dominio }}` con `SMOKE_INSECURE`/`SMOKE_CURL_OPTS`).
  - `infra/ansible/inventario.ini` — sin IPs reales (host de laboratorio por nombre y marcador `<ip-servidor>` para producción).
  - `infra/ansible/group_vars/vetmanager/vars.yml` — versión, dominio, `tls_interno` y las referencias a los secretos.
  - `infra/ansible/group_vars/vetmanager/vault.yml.example` — plantilla con instrucciones: copiar, completar, `ansible-vault encrypt`; **`vault.yml` está en `.gitignore` y la contraseña del vault no vive en el repositorio**.
  - `infra/ansible/plantillas/env.j2` y `plantillas/Caddyfile.j2` — generan el `.env` (0640 root:despliegue, sin secretos visibles) y el Caddyfile con `tls internal` opcional, en lugar de "copiar y editar" (que rompería la idempotencia).
  - `infra/opentofu/main.tf` — los 4 servicios de `deploy/compose.prod.yaml` como código (red, volumen MySQL con los mismos initdb, backend con healthcheck y `wait`, frontend, Caddy con `deploy/Caddyfile.local`), secretos por `TF_VAR_*` y `sensitive = true`.
  - `infra/.gitignore` — excluye llaves, `vault.yml`, contraseña del vault y estado de OpenTofu.
- **Corrección detectada y aplicada:** `deploy/compose.prod.yaml` no pasaba `DOMINIO` al contenedor `caddy`, por lo que el `{$DOMINIO}` del `deploy/Caddyfile` quedaba vacío en un despliegue real; se añadió `environment: DOMINIO: ${DOMINIO:-}`.
- **Validación estática en verde (2026-12-01, WSL Ubuntu):** `cloud-init schema` → "Valid schema"; sintaxis YAML correcta en los 5 archivos (`instalar-vet-manager.yml`, `vars.yml`, `vault.yml.example`, `user-data.yaml`, `deploy/compose.prod.yaml`); estructura del playbook verificada (17 tareas, 1 handler, 2 post_tasks); **`ansible-playbook --syntax-check` en verde** con `ansible-core` + `community.general` instalados para la prueba (el chequeo detectó y corrigió un FQCN mal escrito: `ansible.meta` → `ansible.builtin.meta`); **sin secretos reales en `infra/`** (búsqueda de los valores filtrados históricos → 0 coincidencias).

## Verificación y pendiente

- **Pendiente único:** la **ejecución real sobre un servidor limpio** (VM Multipass o Ubuntu servida con el `user-data` de arriba) para capturar el `PLAY RECAP` de la primera ejecución (instalación + prueba de humo en verde) y el de la **segunda ejecución con `changed=0`**, que es la prueba de idempotencia exigida en el checklist de la semana. La evidencia se pega entonces en la §5.10.
- La contraseña del vault y la llave SSH se entregan por canal aparte (quien instala las recibe del responsable, nunca del repositorio).

## Evidencia local disponible

- `docs/plan-implantacion.md` §5.10 y `infra/` completa en el repositorio (10 archivos).
- Salida de `cloud-init schema --config-file infra/cloud-init/user-data.yaml` → `Valid schema infra/cloud-init/user-data.yaml`.
- Salida del validador YAML/estructura (5 archivos OK, 17 tareas, sin secretos).
- `deploy/compose.prod.yaml` corregido (variable `DOMINIO` del servicio `caddy`).
