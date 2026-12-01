# Nodo de control de Ansible: desde aquí se configura el servidor por SSH (misma idea que el
# laboratorio del bootcamp). Trae ansible-core y openssh-client; los archivos de infra/ansible
# entran montados en /trabajo (ver ../compose.yaml) y entrada.sh los copia a /raiz con permisos
# correctos antes de ejecutar (el montaje de Windows los muestra como 0777 y ssh rechazaría).
# S6471: corre como usuario "control" (no root): solo necesita SSH de salida y escribir en
# /raiz y en su home.
FROM python:3.13-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends openssh-client \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir --only-binary :all: "ansible==12.*" \
 && useradd --system --uid 10001 --user-group --create-home --shell /usr/sbin/nologin control \
 && install -d -o control -g control -m 700 /home/control/.ssh \
 && install -d -o control -g control -m 755 /raiz

COPY entrada.sh /entrada.sh
RUN chmod 755 /entrada.sh

ENV HOME=/home/control
USER 10001:10001
WORKDIR /raiz
ENTRYPOINT ["/entrada.sh"]
CMD ["sleep", "infinity"]
