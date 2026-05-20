# Drive AI Backend

Локальний каркас бекенду, Web UI, Apps Script та MCP-шару згідно з `DriveAI_Backend_ТЗ_v3.0.md`.

## Локальний запуск

1. Скопіюй `.env.example` у `.env` та заповни ключі.
2. Запусти Docker Compose:

```bash
docker compose up -d
```

3. Виконай міграції, коли вони будуть додані:

```bash
docker compose exec api alembic upgrade head
```

## Що вже є

- FastAPI застосунок з основними маршрутами.
- Структура для моделей, сервісів, MCP та Apps Script.
- Статичний web-каркас для майбутнього dashboard.
