# Nodo de control de Ansible: desde aquí se configura el servidor por SSH (misma idea que el
# laboratorio del bootcamp). Trae ansible-core y openssh-client; los archivos de infra/ansible
# entran montados en /trabajo (ver ../compose.yaml) y entrada.sh los copia a /raiz con permisos
# correctos antes de ejecutar (el montaje de Windows los muestra como 0777 y ssh los rechazaría).
FROM python:3.13-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends openssh-client \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir "ansible==12.*"

COPY entrada.sh /entrada.sh
RUN chmod +x /entrada.sh

WORKDIR /raiz
ENTRYPOINT ["/entrada.sh"]
CMD ["sleep", "infinity"]
