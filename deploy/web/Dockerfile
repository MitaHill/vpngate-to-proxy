FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app/Router

COPY app/Router/requirements.web.txt /app/Router/requirements.web.txt
RUN pip install --no-cache-dir -r /app/Router/requirements.web.txt

COPY app/Router/ /app/Router/
RUN mkdir -p /app/Router/logs/web

CMD ["python", "-u", "-m", "src_Router.WebServer.web_main"]
