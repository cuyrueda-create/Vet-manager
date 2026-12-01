# Vet Manager descrito como infraestructura con OpenTofu (semana 10, opcional).
# El "proveedor de nube" es el Docker de tu equipo: gratis y sin cuentas. Con otro proveedor
# (Render, un hipervisor, una nube) cambian los recursos, no el ciclo init/plan/apply/destroy.
#
# Uso:
#   export TF_VAR_mysql_root_password=...    # los secretos llegan por variables de entorno
#   export TF_VAR_mysql_password=...         # jamás en un archivo del repositorio
#   export TF_VAR_secret_key=...
#   export TF_VAR_admin_create_key=...
#   tofu init && tofu plan && tofu apply     # lee el plan antes de aplicar
#   tofu destroy
#
# Requisito: las imágenes vet-manager-backend/frontend:<app_version> deben existir ya en el
# equipo (se construyen con docker build o se cargan con docker load; ver §5.10 del plan).
# El Caddyfile es deploy/Caddyfile.local (localhost con certificado interno).

terraform {
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.6"
    }
  }
}

provider "docker" {}   # usa el Docker local (/var/run/docker.sock)

variable "app_version" {
  description = "Versión de las imágenes vet-manager a desplegar (deben existir en el equipo)"
  type        = string
  default     = "1.1.0"
}

variable "puerto_https" {
  description = "Puerto del equipo donde Caddy atiende (8443 en el lab para no chocar con el 443)"
  type        = number
  default     = 8443
}

variable "mysql_root_password" {
  description = "Contraseña root de MySQL: llega por TF_VAR_mysql_root_password, nunca en un archivo"
  type        = string
  sensitive   = true
}

variable "mysql_password" {
  description = "Contraseña del rol de la API (vet_app): TF_VAR_mysql_password"
  type        = string
  sensitive   = true
}

variable "secret_key" {
  description = "Firma JWT de la API: TF_VAR_secret_key"
  type        = string
  sensitive   = true
}

variable "admin_create_key" {
  description = "Clave maestra de creación de administradores: TF_VAR_admin_create_key"
  type        = string
  sensitive   = true
}

resource "docker_network" "red" {
  name = "vet-manager-tofu"
}

resource "docker_volume" "mysql_data" {
  name = "vet-manager-tofu-mysql-data"
}

resource "docker_image" "mysql" {
  name         = "mysql:8.0"
  keep_locally = true
}

resource "docker_image" "caddy" {
  name         = "caddy:2.10.2-alpine"
  keep_locally = true
}

resource "docker_image" "backend" {
  name         = "vet-manager-backend:${var.app_version}"
  keep_locally = true
}

resource "docker_image" "frontend" {
  name         = "vet-manager-frontend:${var.app_version}"
  keep_locally = true
}

resource "docker_container" "mysql" {
  name    = "vet-manager-tofu-mysql"
  image   = docker_image.mysql.image_id
  restart = "always"
  env = [
    "MYSQL_ROOT_PASSWORD=${var.mysql_root_password}",
    "MYSQL_DATABASE=vet_manager",
    "MYSQL_USER=vet_app",
    "MYSQL_PASSWORD=${var.mysql_password}",
    "MYSQL_OWNER_USER=vet_owner",
    "MYSQL_OWNER_PASSWORD=${var.mysql_password}",
  ]
  command = ["--character-set-server=utf8mb4", "--collation-server=utf8mb4_unicode_ci"]
  networks_advanced {
    name    = docker_network.red.name
    aliases = ["mysql"]
  }
  volumes {
    volume_name    = docker_volume.mysql_data.name
    container_path = "/var/lib/mysql"
  }
  # Esquema y roles del arranque (mismos archivos que deploy/compose.prod.yaml).
  volumes {
    host_path      = abspath("${path.module}/../../backend/database/schema.sql")
    container_path = "/docker-entrypoint-initdb.d/1-schema.sql"
    read_only      = true
  }
  volumes {
    host_path      = abspath("${path.module}/../../database/2-roles.sh")
    container_path = "/docker-entrypoint-initdb.d/2-roles.sh"
    read_only      = true
  }
  healthcheck {
    test         = ["CMD-SHELL", "mysqladmin ping -h localhost -u root -p$${MYSQL_ROOT_PASSWORD} || exit 1"]
    interval     = "10s"
    retries      = 10
    start_period = "40s"
  }
  wait = true   # no se da por creado hasta que su healthcheck pase
}

resource "docker_container" "backend" {
  name    = "vet-manager-tofu-backend"
  image   = docker_image.backend.image_id
  restart = "always"
  env = [
    "APP_VERSION=${var.app_version}",
    "APP_ENV=produccion",
    "DB_HOST=mysql",
    "DB_USER=vet_app",
    "DB_PASSWORD=${var.mysql_password}",
    "DB_NAME=vet_manager",
    "DB_PORT=3306",
    "SECRET_KEY=${var.secret_key}",
    "ADMIN_CREATE_KEY=${var.admin_create_key}",
    "CORS_ORIGINS=https://localhost:${var.puerto_https}",
  ]
  ports {
    internal = 5000
    external = 5000
    ip       = "127.0.0.1"
  }
  networks_advanced {
    name    = docker_network.red.name
    aliases = ["backend"]
  }
  healthcheck {
    test         = ["CMD-SHELL", "python -c \"import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=5).status == 200 else 1)\""]
    interval     = "15s"
    retries      = 5
    start_period = "60s"
  }
  wait       = true
  depends_on = [docker_container.mysql]
}

resource "docker_container" "frontend" {
  name    = "vet-manager-tofu-frontend"
  image   = docker_image.frontend.image_id
  restart = "always"
  networks_advanced {
    name    = docker_network.red.name
    aliases = ["frontend"]
  }
  depends_on = [docker_container.backend]
}

resource "docker_container" "caddy" {
  name    = "vet-manager-tofu-caddy"
  image   = docker_image.caddy.image_id
  restart = "unless-stopped"
  ports {
    internal = 80
    external = 8080
    ip       = "127.0.0.1"
  }
  ports {
    internal = 443
    external = var.puerto_https
    ip       = "127.0.0.1"
  }
  volumes {
    host_path      = abspath("${path.module}/../../deploy/Caddyfile.local")
    container_path = "/etc/caddy/Caddyfile"
    read_only      = true
  }
  networks_advanced {
    name = docker_network.red.name
  }
  depends_on = [docker_container.backend, docker_container.frontend]
}

output "url" {
  value = "https://localhost:${var.puerto_https}"
}
