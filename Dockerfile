FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 CAMPUSOPS_DEPLOYMENT_MODE=docker-local \
    CAMPUSOPS_DATA_DIR=/app/backend/data CAMPUSOPS_BACKUP_DIR=/app/backups
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && \
    groupadd --gid 10001 campusops && useradd --uid 10001 --gid 10001 --no-create-home campusops
COPY --chown=10001:10001 . /app
RUN mkdir -p /app/backend/data /app/backups && chown -R campusops:campusops /app/backend/data /app/backups
USER 10001:10001
EXPOSE 8001
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/api/health',timeout=3).read()" || exit 1
CMD ["uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "8001", "--no-access-log"]
