# Build context is ../projects/01-wallet, not the course root.
FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8080 \
    DB_PATH=/data/wallet.db
WORKDIR /app
COPY --chmod=0444 app.py schema.sql ./
RUN mkdir -p /data && chown 10001:10001 /data
USER 10001:10001
EXPOSE 8080
CMD ["python3", "app.py", "--serve"]
