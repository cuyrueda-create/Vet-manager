# Laboratorio de la semana 10 (§5.10): levanta un servidor Ubuntu "recién creado" y deja el
# servidor listo para que Ansible lo configure por SSH.
#
# Uso (desde la raíz del repo):
#   pwsh infra/laboratorio/arrancar.ps1
#
# Qué hace:
#   1. Genera la llave SSH del nodo de control en infra/llaves/lab (si no existe; gitignored).
#   2. docker compose up -d --build  (servidor Ubuntu con systemd/SSH + nodo de control).
#   3. Espera a que el SSH del servidor responda y le pone la llave pública.
#
# Después (el comando completo está también en §5.10 del plan):
#   docker compose -f infra/laboratorio/compose.yaml run --rm control ansible-playbook `
#     -i inventario.ini instalar-vet-manager.yml --vault-password-file llaves/vault-pass
# Los mensajes de progreso de docker van por stderr: EAP "Stop" los convertiría en error
# (NativeCommandError en PS 5.1); comprobamos $LASTEXITCODE a mano.
$ErrorActionPreference = "Continue"

$laboratorio = $PSScriptRoot                       # infra\laboratorio
$infra       = Split-Path -Parent $laboratorio     # infra\
$llaves      = Join-Path $infra "llaves"
$compose     = Join-Path $laboratorio "compose.yaml"

# 1. Llave SSH del nodo de control (no existe: se crea)
New-Item -ItemType Directory -Force -Path $llaves | Out-Null
$key = Join-Path $llaves "lab"
if (-not (Test-Path $key)) {
    ssh-keygen -t ed25519 -N '""' -C "ansible@control" -f $key | Out-Null
    Write-Output "Llave creada: $key"
}

# 2. Servidor + nodo de control
docker compose -f $compose up -d --build
if ($LASTEXITCODE -ne 0) { throw "docker compose up falló" }

# 3. Esperar a que el SSH del servidor responda y entregarle la llave pública
Write-Output "Esperando a que sshd del servidor arranque..."
$ok = $false
for ($i = 0; $i -lt 60; $i++) {
    docker compose -f $compose run --rm --no-deps control `
        ssh-keyscan -T 3 servidor 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { $ok = $true; break }
    Start-Sleep -Seconds 3
}
if (-not $ok) { throw "El SSH del servidor no respondió en 3 minutos" }

$pub = (Get-Content "$key.pub" -Raw).Trim()
$pub | docker compose -f $compose exec -T servidor bash -c @'
install -d -m 700 -o ubuntu -g ubuntu /home/ubuntu/.ssh
cat > /home/ubuntu/.ssh/authorized_keys
chown ubuntu:ubuntu /home/ubuntu/.ssh/authorized_keys
chmod 600 /home/ubuntu/.ssh/authorized_keys
'@
if ($LASTEXITCODE -ne 0) { throw "No se pudo instalar la llave pública en el servidor" }

# Comprobación real: el nodo de control entra por SSH y ejecuta un comando
$ok = docker compose -f $compose run --rm --no-deps control `
    ssh -i llaves/lab -o StrictHostKeyChecking=accept-new -o ConnectTimeout=5 ubuntu@servidor hostname
if ($LASTEXITCODE -ne 0) { throw "El SSH con la llave no funciona desde el nodo de control" }

Write-Output "LAB-OK: servidor listo. Prueba con:"
Write-Output "  docker compose -f $compose run --rm control ssh -o StrictHostKeyChecking=accept-new ubuntu@servidor hostname"
