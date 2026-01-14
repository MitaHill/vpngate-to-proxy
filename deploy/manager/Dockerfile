FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app/Router

RUN apt-get update \
    && apt-get install -y --no-install-recommends shadowsocks-libev \
    && rm -rf /var/lib/apt/lists/*

COPY app/Router/requirements.txt /app/Router/requirements.txt
COPY app/Router/requirements.web.txt /app/Router/requirements.web.txt
RUN pip install --no-cache-dir -r /app/Router/requirements.txt \
    && pip install --no-cache-dir -r /app/Router/requirements.web.txt

COPY app/Router/ /app/Router/
RUN mkdir -p /app/Router/logs

CMD ["python", "-u", "main.py"]
