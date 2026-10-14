FROM python:3.12-slim

WORKDIR /app

# Копируем зависимости и устанавливаем
COPY pyproject.toml .
RUN pip install --no-cache-dir fastapi uvicorn python-multipart

# Копируем код
COPY src/ src/
COPY server/ server/

# Устанавливаем anonlex
RUN pip install --no-cache-dir -e .

EXPOSE 8000

CMD ["uvicorn", "server.main:app", "--host", "0.0.0.0", "--port", "8000"]