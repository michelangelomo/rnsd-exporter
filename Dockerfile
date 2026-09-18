FROM python:3.12-alpine

ENV HOME=/home/rnsd \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN addgroup -S rnsd && adduser -S rnsd -G rnsd -h /home/rnsd \
    && mkdir -p /home/rnsd/.reticulum && chown -R rnsd:rnsd /home/rnsd

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY exporter.py entrypoint.sh ./
RUN chmod +x entrypoint.sh

USER rnsd

EXPOSE 9123

CMD ["./entrypoint.sh"]