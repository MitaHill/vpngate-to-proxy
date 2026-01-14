FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app/Router/Web

COPY app/Router/Web/requirements.txt /app/Router/Web/requirements.txt
RUN pip install --no-cache-dir -r /app/Router/Web/requirements.txt

COPY app/Router/Web/ /app/Router/Web/
RUN mkdir -p /app/Router/Web/logs

CMD ["python", "-u", "main.py"]
