# Vet Manager — Frontend (Web)

Aplicación **React 19 + Vite + React Router 7** del sistema de gestión
veterinaria. Muestra los paneles por rol (cliente, veterinario, recepción,
admin) y consume la API del backend FastAPI.

## Requisitos

- Node.js **20.19+** con Corepack habilitado (`corepack enable`).
- `pnpm@10.30.3` (lo fija `package.json`; no hace falta instalarlo a mano).
- Backend corriendo en `http://localhost:5000` (ver `../README.md`).

## Instalación

```bash
cd frontend
corepack pnpm install
```

## Configuración

Copia la plantilla de variables y ajusta los valores:

```bash
cp .env.example .env
```

| Variable | Descripción |
|----------|-------------|
| `VITE_API_URL` | URL base de la API. Local: `http://localhost:5000`; con Caddy en producción: `/` |
| `VITE_APP_NAME` | Nombre visible de la aplicación |
| `VITE_CONTACT_*` | Email, teléfono y ubicación mostrados en la interfaz |

> Todo lo prefijado con `VITE_` queda **empaquetado en el navegador**: no
> pongas secretos ahí. `.env` está en `.gitignore` y nunca se sube al repo.

## Ejecución

```bash
corepack pnpm dev        # desarrollo: http://localhost:5173
corepack pnpm build      # producción: genera dist/
corepack pnpm preview    # sirve dist/ localmente
corepack pnpm lint       # ESLint (react-hooks + react-refresh)
```

En desarrollo, Vite hace proxy de la API según `VITE_API_URL`; en
producción, Caddy enruta `/api/*` al backend y el resto al bundle (ver
`../docs/despliegue-render.md`).

## Estructura

```
frontend/
├── src/
│   ├── pages/        # vistas por rol (rutas protegidas)
│   ├── components/   # componentes reutilizables
│   ├── config/       # cliente axios y constantes de la API
│   └── main.jsx      # punto de entrada y router
├── public/           # estáticos
├── index.html
├── vite.config.js    # plugin React, proxy y build
├── Dockerfile        # imagen del servicio vet-manager-web
└── .env.example      # plantilla de variables (sin secretos)
```

## Documentación relacionada

| Documento | Enlace |
|---|---|
| Guía rápida de uso | [`../docs/guia-rapida.md`](../docs/guia-rapida.md) |
| Preguntas frecuentes (FAQ) | [`../docs/faq.md`](../docs/faq.md) |
| Despliegue en Render | [`../docs/despliegue-render.md`](../docs/despliegue-render.md) |
| Plan de implantación | [`../docs/plan-implantacion.md`](../docs/plan-implantacion.md) |
