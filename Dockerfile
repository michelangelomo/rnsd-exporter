FROM python:3.12-alpine

ENV HOME=/home/rnsd \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Fixed UID/GID so a Kubernetes securityContext (runAsUser, fsGroup) can match it.
# storage/ is created and chowned here, before the VOLUME instruction, so a fresh
# named volume starts out owned by rnsd. The config file is mounted read-only
# next to it; rnsd only writes below .reticulum/storage and .reticulum/interfaces.
RUN addgroup -S -g 1000 rnsd && adduser -S -u 1000 rnsd -G rnsd -h /home/rnsd \
    && mkdir -p /home/rnsd/.reticulum/storage /home/rnsd/.nomadnetwork/storage/pages /home/rnsd/.nomadnetwork/storage/files \
    && chown -R rnsd:rnsd /home/rnsd

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY exporter.py shared_instance_ready.py entrypoint.sh ./
RUN chmod +x entrypoint.sh

USER rnsd

# Transport identity, path table, known destinations and ratchets.
VOLUME ["/home/rnsd/.reticulum/storage"]
# NomadNet node identity, LXMF router state, pages and files.
VOLUME ["/home/rnsd/.nomadnetwork/storage"]

EXPOSE 9123

CMD ["./entrypoint.sh"]
