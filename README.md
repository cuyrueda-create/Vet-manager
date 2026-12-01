# 🐾 Vet Manager

Sistema de gestión veterinaria full-stack: portal web para clientes, panel de administración, módulos para veterinarios y recepcionistas, y app móvil (Expo/React Native).

## 📁 Estructura del proyecto

```
Vet-manager/
├── backend/     # API REST con FastAPI (Python 3.11) + MySQL
├── frontend/    # Web con React 19 + Vite + React Router
├── mobile/      # App móvil con Expo / React Native
├── database/    # Esquema SQL y migraciones
└── docker-compose.yml
```

## 🧰 Stack tecnológico

| Capa | Tecnologías |
|------|-------------|
| Backend | FastAPI, Uvicorn, Pydantic, PyJWT, passlib (pbkdf2_sha256), fpdf2, mysql-connector-python |
| Frontend | React 19, Vite 8, React Router 7, Axios, CSS propio |
| Móvil | Expo 54, React Native 0.81, React Navigation, Axios, AsyncStorage |
| Base de datos | MySQL 8.0 |
| Infraestructura | Docker / Docker Compose, SMTP (Gmail) para correos |

## ✨ Funcionalidades

- **Autenticación y seguridad**: registro con confirmación de correo, login con JWT, recuperación y cambio de contraseña, validación de fortaleza de contraseña, hashing pbkdf2_sha256.
- **4 roles con paneles separados**: `administrador`, `veterinario`, `recepcionista` y `usuario` (cliente), con rutas protegidas (`RoleGuard`) en web y móvil.
- **Gestión de clientes y mascotas**: CRUD completo, fichas de mascotas, historial clínico y perfil de cliente.
- **Citas**: creación, edición, cancelación, estados (`programada`, `en_proceso`, `realizada`, `cancelada`), disponibilidad y horarios de veterinarios, recordatorios.
- **Atención clínica veterinaria**: consulta, registro de diagnósticos, historial clínico y prescripción de medicamentos con dosis/frecuencia.
- **Facturación**: facturas con detalle, subtotal, IVA 19% y total, estados (emitida, pagada, pendiente, anulada), generación de **PDF**, envío por correo y pago.
- **Inventario y medicamentos**: administración de medicamentos e inventario.
- **Notificaciones**: notificaciones dirigidas por usuario en la app y correos automáticos (citas, facturas, registros, recordatorios).
- **Reportes por rol**: financieros, de personal, clientes e inventario (admin); atenciones, diagnósticos y seguimiento (veterinario); caja, citas y pendientes (recepción).
- **Aislamiento por usuario**: cada usuario solo ve sus propios datos.

## 🤝 Flujo de contribución

Para proponer cambios, crea una rama basada en `develop` y trabaja en ella. No hagas cambios directamente en `main` ni en `develop`.

```bash
git switch develop
git pull --ff-only
git switch -c tipo/descripcion-del-cambio
```

Al terminar, guarda y publica tu rama:

```bash
git add ruta/del/archivo
git commit -m "tipo: describe el cambio"
git push -u origin tipo/descripcion-del-cambio
```

Revisa los archivos preparados con `git status` y no publiques archivos `.env`, contraseñas ni tokens.

Después, abre un Pull Request desde tu rama hacia `develop` para que otra persona revise el cambio antes de integrarlo.

## 🚀 Puesta en marcha (Docker)

Requisitos: [Docker](https://www.docker.com/) y Docker Compose.

```bash
docker compose up --build
```

Servicios:

| Servicio | URL / Puerto |
|----------|--------------|
| Frontend y API por Caddy | https://localhost:8443 o https://vet-manager.test:8443 |
| API Docs (Swagger) | https://localhost:8443/docs |
| MySQL (solo loopback) | localhost:3307 (base de datos `vet_manager`) |

Caddy usa un certificado local `tls internal`. Para el navegador, agrega `127.0.0.1 vet-manager.test` al archivo hosts y confía la CA local de Caddy. Para una prueba con `curl`, exporta esa CA con `docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt /tmp/caddy-local-root.crt` y ejecuta `curl --cacert /tmp/caddy-local-root.crt --resolve vet-manager.test:8443:127.0.0.1 https://vet-manager.test:8443/`.

La base de datos se inicializa automáticamente con `backend/database/schema.sql` y el backend ejecuta sus migraciones al arrancar. Caddy enruta las rutas de API al backend y las demás al frontend; MySQL y el backend no se publican como puertos de Internet.

### Migraciones de base de datos

Alembic lleva el registro de versiones para las nuevas migraciones del esquema MySQL. Durante esta transición, las migraciones SQL existentes del arranque siguen ejecutándose antes de Alembic; el baseline inicial no modifica tablas. Para crear una revisión manual:

```bash
docker compose exec backend alembic revision -m "describe el cambio"
docker compose exec backend alembic upgrade head
docker compose exec backend alembic current
```

El proyecto aún no tiene modelos SQLAlchemy, así que no uses `--autogenerate`; escribe las operaciones de cada revisión manualmente. Alembic no hace respaldos: para crear una copia usa `bash scripts/respaldar.sh`.

Para desarrollo web y móvil se requiere Node.js 20.19+ y Corepack. Cada proyecto fija `pnpm@10.30.3` en su `package.json`.
Habilita los shims de Corepack una vez por entorno con `corepack enable` para que las herramientas hijas, como Expo, también usen esa versión.

### Móvil

```bash
cd mobile
corepack pnpm install
corepack pnpm start        # Expo Dev Server
corepack pnpm android      # o corepack pnpm ios
```

Configura la IP de tu máquina en `mobile/src/config/api.js` (`baseURL`) para que el dispositivo acceda al backend.

## 🛠 Ejecución sin Docker

**Backend** (Python 3.11+):

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 5000
```

**Frontend** (Node 20+):

```bash
cd frontend
corepack pnpm install
corepack pnpm dev         # http://localhost:5173
```

**Base de datos**: levanta MySQL 8 y ejecuta `backend/database/schema.sql`.

## ⚙️ Variables de entorno

**Backend** (`backend/.env`):

| Variable | Descripción |
|----------|-------------|
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | Conexión a MySQL |
| `SECRET_KEY` | Clave para firmar los tokens JWT |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USER`, `EMAIL_PASSWORD` | SMTP para correos |

**Frontend** (`frontend/.env`):

| Variable | Descripción |
|----------|-------------|
| `VITE_API_URL` | URL base de la API (ej. `http://localhost:5000`) |
| `VITE_APP_NAME`, `VITE_CONTACT_*` | Datos de la interfaz |

**Docker Compose** usa además `ADMIN_CREATE_KEY` para la creación de administradores.

## 🗄 Base de datos

Tablas principales (`backend/database/schema.sql`): `usuarios`, `clientes`, `mascotas`, `citas`, `servicios`, `consultorio`, `historial_clinico`, `medicamentos`, `medicamentos_asignados`, `facturas`, `factura_detalle`, `notificaciones`, `inventario`, `insumos`, `proveedores`, `productos`, `reportes`, `agenda`.

Archivos disponibles:

- `backend/database/schema.sql` — esquema completo (usado por Docker).
- `database/schema_clean.sql` — versión limpia del esquema.
- `database/migration_tratamientos_personalizados.sql` — migración adicional.

## 📡 API

Documentación interactiva en `/docs` (Swagger UI) y `/redoc`. Algunos endpoints principales:

- `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `POST /auth/request-reset`, `POST /auth/confirm-email`
- `GET/POST/PUT/DELETE /api/citas`, `GET /api/citas` con filtros
- `GET/POST/DELETE /api/mascotas`, `GET/POST /api/clientes`
- `POST /api/facturas`, `GET /api/facturas/{id}/pdf`, `PUT /api/facturas/{id}/pagar`
- `GET/POST /api/notificaciones`, `PUT /api/notificaciones/{id}/leer`
- `GET/POST /api/reportes/*` — reportes por rol
- `/api/vet/*` — consulta, historial y disponibilidad del veterinario
- `/admin/usuarios` — gestión de usuarios (requiere rol administrador)

## 📱 Módulos por rol

| Rol | Web (`frontend/src/pages`) | Móvil (`mobile/src/screens`) |
|-----|----------------------------|------------------------------|
| Administrador | Dashboard, Usuarios, Equipo, Citas, Inventario, Medicamentos, Reportes, Bloc | `admin/` |
| Veterinario | Dashboard, Mis citas, Consulta, Historial, Medicamentos, Reportes | `veterinario/` |
| Recepcionista | Dashboard, Citas, Clientes, Mascotas, Facturas, Reportes | `recepcionista/` |
| Cliente | Mis citas, Nueva cita, Mis mascotas, Mis facturas | `usuario/` |

## 📖 Ayudas en línea (v1.1.0)

| Ayuda | Enlace |
|---|---|
| **Reportar un problema o mejora (canal único §9.2)** | [`Reporte para soporte`](https://github.com/cuyrueda-create/Vet-manager/issues/new?template=reporte.yml) |
| Guía rápida de uso | [`docs/guia-rapida.md`](docs/guia-rapida.md) |
| Preguntas frecuentes (FAQ) | [`docs/faq.md`](docs/faq.md) |
| Runbooks de operación | [`docs/runbooks/salud-en-rojo.md`](docs/runbooks/salud-en-rojo.md) · [`docs/runbooks/respaldo-fallido.md`](docs/runbooks/respaldo-fallido.md) |
| Guía de UAT (aceptación) | [`docs/uat.md`](docs/uat.md) |
| Plan de implantación (§1–§10) | [`docs/plan-implantacion.md`](docs/plan-implantacion.md) |

## 📄 Licencia

Proyecto privado. Ver `mobile/LICENSE` para la licencia del código base de la app móvil.
