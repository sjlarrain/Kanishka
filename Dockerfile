FROM python:3.12-slim

WORKDIR /app

# Install gosu so entrypoint can chown volume then drop to appuser
RUN apt-get update && apt-get install -y --no-install-recommends gosu \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/
COPY tests/ ./tests/
COPY entrypoint.sh ./

RUN adduser --disabled-password --gecos "" appuser \
    && chown -R appuser /app \
    && chmod +x /app/entrypoint.sh

ENV DATA_DIR=/data
EXPOSE 8080

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
