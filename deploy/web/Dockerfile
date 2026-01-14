FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app/Web

COPY app/Web/requirements.txt /app/Web/requirements.txt
RUN pip install --no-cache-dir -r /app/Web/requirements.txt

COPY app/Web/ /app/Web/
RUN mkdir -p /app/Web/logs

CMD ["python", "-u", "main.py"]
