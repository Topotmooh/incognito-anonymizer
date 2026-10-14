# Incognito on-premise образ (спринт 5d.2, продакшен).
FROM python:3.12-slim

# Non-root пользователь: требование продакшена и ИБ клиента
RUN useradd --create-home --shell /usr/sbin/nologin anonlex
WORKDIR /app

COPY pyproject.toml README.md ./
COPY src/ src/
RUN pip install --no-cache-dir -e ".[server,pdf]" && rm -rf /root/.cache

COPY server/ server/
RUN mkdir -p /app/server/data && chown -R anonlex:anonlex /app

USER anonlex
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz')" || exit 1

CMD ["python", "-m", "uvicorn", "server.main:app", "--host", "0.0.0.0", "--port", "8000"]