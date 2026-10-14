# 12. Развёртывание Incognito on-premise (для администратора клиента)

Требования: Docker 24+, 2 ГБ RAM, 10 ГБ диска. Время: ~15 минут.

## Установка
1. Распакуйте архив поставки в /opt/incognito.
2. `cp .env.server.example .env.server` и заполните SECRET_KEY и ADMIN_PASSWORD_HASH
   (значения генерирует админ; файл не покидает сервер и не коммитится).
3. `docker compose up -d --build`
4. Проверка: `curl http://127.0.0.1:8000/healthz` → {"status":"ok",...}
5. Откройте http://<адрес-сервера>:8000 и войдите под учётной записью администратора.

## Эксплуатация
- Журнал аудита: том Docker `audit-data` (SQLite). Резервная копия:
  `docker run --rm -v incognito_audit-data:/data -v $PWD:/backup alpine tar czf /backup/audit-backup.tar.gz -C / data`
- Логи: `docker compose logs -f anonlex`
- Обновление: новый архив поставки → `docker compose up -d --build` (журнал сохраняется в томе).
- TLS: терминируется на корпоративном reverse-proxy (nginx) перед портом 8000.
- Успехи и отказы видны в журнале аудита веб-интерфейса с кодами ошибок (ТЗ UC-4).

## Границы
- Скан-PDF и .docm не обрабатываются. Лимит файла 20 МБ (поднимается после perf-тестов, спринт 7).
- Для .doc на сервере должны стоять LibreOffice (рекомендуется) или MS Word.