#!/bin/sh
# Entrada del nodo de control: los archivos de infra/ansible llegan montados desde Windows con
# permisos 0777 y ssh rechaza una llave privada "abierta a todos". Copiamos el trabajo al
# sistema de archivos del contenedor con permisos normales y ejecutamos desde ahí.
# El contenedor corre como "control" (no root): no puede borrar /raiz de su raíz, así que
# limpiamos solo su contenido (que es nuestro).
set -e
mkdir -p /raiz
find /raiz -mindepth 1 -delete 2>/dev/null || rm -rf /raiz/*
cp -r /trabajo/. /raiz/
chmod 600 /raiz/llaves/lab /raiz/llaves/vault-pass 2>/dev/null || true
cd /raiz
exec "$@"
