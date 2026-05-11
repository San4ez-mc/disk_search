# Drive AI Assistant — Технічне завдання v2.0

> Система семантичного пошуку та управління Google Drive через Telegram-бота  
> Версія: 2.0 | Травень 2025  
> Зміни v2.0: додано Web UI, docker-compose, реальні ціни ukraine.com.ua, pgvector замість OpenSearch

---

## Зміст

1. [Загальний опис](#1-загальний-опис)
2. [Архітектура MVC](#2-архітектура-mvc)
3. [Локальний запуск](#3-локальний-запуск)
4. [Web UI](#4-web-ui)
5. [Функціональні модулі](#5-функціональні-модулі)
6. [MCP Сервер](#6-mcp-сервер)
7. [Модель даних](#7-модель-даних)
8. [Безпека](#8-безпека)
9. [Масштабування](#9-масштабування)
10. [План розробки](#10-план-розробки)
11. [Технологічний стек](#11-технологічний-стек)

---

## 1. Загальний опис

Drive AI Assistant — система автоматизації роботи з Google Drive з трьома інтегрованими компонентами:
- **Google Apps Script** — читає файли з Drive, записує новий контент
- **Telegram-бот** — основний інтерфейс користувача
- **Python FastAPI бекенд** — бізнес-логіка, AI, векторний пошук

### 1.1 Дві ключові проблеми які вирішує система

**Проблема 1 — Семантичний пошук:**
Пошук не за ключовими словами, а за змістом. Запит у Telegram → бот знаходить конкретний документ і дає посилання + цитату з релевантного місця.

**Проблема 2 — Швидке додавання контенту:**
Текст, голос або файл → AI класифікує тип і зміст → пропонує папку і документ на Drive → одне підтвердження від користувача → збережено і проіндексовано.

### 1.2 Поза скоупом v1 (заплановано на v2)

- Автоматичне переміщення файлів з хаосу в структуру (структура задається в v1, фізичне переміщення — в v2)
- Публічний Google Workspace Add-on (маркетплейс)
- Мобільний застосунок

### 1.3 Інфраструктура — реальні ціни ukraine.com.ua (перевірено травень 2025)

| Компонент | Тариф | Ціна/міс | Примітка |
|---|---|---|---|
| VPS (Python бекенд) | ukraine.com.ua VPS | ~€10–12 | Для MVP; при зростанні → Бізнес 2G за €21.44 |
| PostgreSQL + pgvector | ukraine.com.ua PostgreSQL 10GB, 1GB RAM | €2.28 | pgvector вбудований — OpenSearch не потрібен |
| Redis | ukraine.com.ua Redis | ~€3–5 | Опціонально для MVP; можна замінити job-таблицею в Postgres |
| Claude API | claude-sonnet-4 (~100 запитів/день) | ~$5–8 | Пошук + класифікація |
| OpenAI Embeddings | text-embedding-3-small | ~$0.50 | Разова індексація 500 файлів + нові |
| OpenAI Whisper | ~10 хв голосу/день | ~$1–2 | $0.006/хв |
| **РАЗОМ MVP** | | **~$22–32/міс** | В бюджеті $10–50 |
| РАЗОМ з клієнтами (Бізнес 2G) | | ~$38–48/міс | При 5–10 workspace |

> **Важливо:** Бізнес-хостинг (€21.44/міс) потрібен лише якщо треба Python + Supervisor на shared. На VPS (€10–12) налаштовуємо Python самостійно — гнучкіше і дешевше для старту.

---

## 2. Архітектура MVC

| Рівень MVC | Компонент | Відповідальність |
|---|---|---|
| Model | PostgreSQL + pgvector | Метадані файлів, чанки, вектори, workspace, privacy-мітки, шаблони структури, логи запитів |
| Model | Redis | Черги фонових задач (індексація, whisper), кеш embeddings |
| View | Web UI (окремий сайт) | Dashboard, індексація, структура Drive, аналітика запитів, команда, налаштування |
| View | Telegram Bot | Пошук, додавання контенту (текст/голос/файл), нотифікації |
| Controller | FastAPI (Python) | Бізнес-логіка, оркестрація AI, управління потоком даних, MCP сервер |
| Controller | Google Apps Script | Читання файлів з Drive, запис нового контенту, міст між Drive і бекендом |

### 2.1 Структура директорій бекенду

```
app/
  models/
    workspace.py       # Workspace, User, UserRole
    file.py            # DriveFile, Chunk
    template.py        # FolderTemplate
    query_log.py       # QueryLog (аналітика)
    index_job.py       # IndexJob

  controllers/
    auth.py            # Google OAuth, JWT
    search.py          # POST /api/search
    ingest.py          # POST /api/ingest (текст/голос/файл)
    index.py           # POST /api/index/start, /status, /chunks
    workspace.py       # CRUD workspace, члени команди
    structure.py       # GET/POST /api/structure/template
    analytics.py       # GET /api/analytics/queries
    mcp.py             # GET /mcp/sse (MCP сервер)

  services/
    embedding_service.py   # OpenAI embeddings
    search_service.py      # pgvector cosine similarity
    drive_service.py       # Google Drive API
    classify_service.py    # Claude класифікація контенту
    whisper_service.py     # OpenAI Whisper транскрипція
    notify_service.py      # Telegram нотифікації
    chunk_service.py       # розбиття тексту на чанки

  views/
    telegram_views.py  # формат повідомлень бота
    api_views.py       # Pydantic схеми відповідей

  core/
    config.py          # Settings (pydantic-settings, .env)
    security.py        # JWT, OAuth
    database.py        # async SQLAlchemy engine
    dependencies.py    # FastAPI DI

  mcp/
    server.py          # SSE endpoint, реєстрація tools
    tools.py           # реалізація MCP tools

telegram_bot/
  handlers/
    search.py          # текстовий запит → пошук
    ingest.py          # додавання контенту
    voice.py           # голосові повідомлення
    file.py            # завантажені файли
  bot.py               # ініціалізація, webhook

apps_script/
  Code.gs              # Controller: роутинг, OAuth, BASE_URL
  DriveReader.gs       # Model: читання файлів з Drive
  IndexManager.gs      # Controller: процес індексації, батчинг
  StructureManager.gs  # Controller: дерево папок, шаблон
  Sidebar.html         # View: UI індексації
  Settings.html        # View: налаштування workspace

web/                   # окремий сайт
  index.html           # Landing + документація
  app/
    dashboard.html
    index-page.html
    structure.html
    analytics.html
    team.html
    settings.html
  js/
    api.js             # fetch-обгортки до бекенду
    auth.js            # Google OAuth flow
    ui.js              # спільні компоненти

docker-compose.yml
.env.example
requirements.txt
Dockerfile
```

---

## 3. Локальний запуск

Вся система запускається локально одною командою через Docker Compose. Telegram бот — опціонально через ngrok. Web UI — localhost:3000.

### 3.1 docker-compose.yml

```yaml
version: '3.9'

services:

  api:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./app:/app/app          # hot reload
    environment:
      DATABASE_URL: postgresql+asyncpg://user:pass@postgres:5432/driveai
      REDIS_URL: redis://redis:6379/0
      CLAUDE_API_KEY: ${CLAUDE_API_KEY}
      OPENAI_API_KEY: ${OPENAI_API_KEY}
      GOOGLE_CLIENT_ID: ${GOOGLE_CLIENT_ID}
      GOOGLE_CLIENT_SECRET: ${GOOGLE_CLIENT_SECRET}
      GOOGLE_REDIRECT_URI: ${GOOGLE_REDIRECT_URI}
      JWT_SECRET: ${JWT_SECRET}
      TELEGRAM_BOT_TOKEN: ${TELEGRAM_BOT_TOKEN}
      APP_BASE_URL: http://localhost:8000
    depends_on:
      - postgres
      - redis
    command: uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

  postgres:
    image: pgvector/pgvector:pg16
    ports:
      - "5432:5432"
    environment:
      POSTGRES_USER: user
      POSTGRES_PASSWORD: pass
      POSTGRES_DB: driveai
    volumes:
      - pgdata:/var/lib/postgresql/data

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

  web:
    image: nginx:alpine
    ports:
      - "3000:80"
    volumes:
      - ./web:/usr/share/nginx/html:ro

volumes:
  pgdata:
```

### 3.2 Dockerfile

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 3.3 .env.example

```env
# AI
CLAUDE_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...

# Google OAuth
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=http://localhost:8000/api/auth/callback

# Auth
JWT_SECRET=super-secret-change-in-production

# Telegram
TELEGRAM_BOT_TOKEN=...
TELEGRAM_WEBHOOK_URL=   # порожньо для polling локально

# App
APP_BASE_URL=http://localhost:8000
FRONTEND_URL=http://localhost:3000
```

### 3.4 Команди запуску

```bash
# 1. Клонувати репо і заповнити .env
cp .env.example .env
# заповнити ключі

# 2. Запустити всі сервіси
docker compose up -d

# 3. Накатити міграції
docker compose exec api alembic upgrade head

# 4. Відкрити
# Web UI:   http://localhost:3000
# API docs: http://localhost:8000/docs
# API:      http://localhost:8000/api

# 5. Опціонально — Telegram через ngrok
ngrok http 8000
# скопіювати URL → встановити webhook:
# https://api.telegram.org/bot{TOKEN}/setWebhook?url={NGROK_URL}/telegram/webhook
```

### 3.5 Apps Script локально

Apps Script не запускається локально — живе в Google. Для розробки:
- `web/index.html` — звичайний HTML що звертається до `localhost:8000`
- Apps Script Editor у браузері — для тестування `DriveReader` і `IndexManager`
- При деплої на продакшн — міняємо тільки `BASE_URL` в `Code.gs`

---

## 4. Web UI

Окремий статичний сайт (HTML + Alpine.js або Next.js). Розміщується на тому ж VPS через nginx. Містить 6 розділів + публічна landing сторінка.

### 4.1 Розділи і права доступу

| Розділ | URL | Доступ | Що містить |
|---|---|---|---|
| Landing / Docs | `/` | Публічно | Опис системи, інструкція зі встановлення Apps Script, FAQ |
| Dashboard | `/app` | Всі авторизовані | Метрики, останні запити, статус індексації, швидкі дії |
| Індексація | `/app/index` | Editor, Admin | Прогрес, таблиця файлів з privacy-тоглами, кнопка запуску |
| Структура Drive | `/app/structure` | Editor, Admin | Поточне дерево Drive + редактор шаблону структури |
| Аналітика запитів | `/app/analytics` | Editor, Admin | Таблиця запитів, оцінки, фільтри, блок "без результату" |
| Команда | `/app/team` | Admin | Список учасників, ролі, запрошення по email |
| Налаштування | `/app/settings` | Admin | Google Drive OAuth, Telegram бот, MCP токен, Apps Script |

### 4.2 Dashboard

**Метрики (4 картки):**
- Файлів проіндексовано / всього на Drive
- Чанків у векторній базі
- Запитів сьогодні + середній час відповіді (сек)
- Запитів без результату (підсвічуються жовтим)

**Два блоки нижче:**
- Останні запити — список з оцінкою (👍/👎), назвою знайденого файлу, часом
- Швидкі дії — кнопки: Переіндексувати, Переглянути структуру, Аналітика

### 4.3 Індексація

- Прогрес-бар: "Оброблено X з Y файлів (Z%)"
- Таблиця файлів: назва | папка | тип | тогл "Індексувати"
- Файли з вимкненим тоглом → `privacy_excluded = true` в БД → ніколи не потрапляють в AI API
- Налаштування privacy зберігаються між сесіями (в PostgreSQL)
- Кнопки: "Запустити індексацію", "Зупинити"
- Статус оновлюється через polling GET `/api/index/status` кожні 3 сек

### 4.4 Структура Drive

Два панелі поруч:

**Лівий — Поточна структура:**
- Живе дерево папок з Google Drive (через Apps Script або Drive API)
- Кешується на 1 годину (щоб не перевантажувати Drive API)
- Папки де є файли "не на місці" підсвічуються
- Натиск на папку → список файлів

**Правий — Шаблон структури:**
- Ідеальна структура яку задає Admin
- Редагується: drag & drop дерево або текстовий редактор
- Зберігається як JSON в таблиці `folder_templates`
- По шаблону класифікатор розуміє куди класти нові документи при додаванні через бота
- Інформер внизу: "17 файлів не відповідають шаблону" + кнопка перегляду

> Фізичне переміщення файлів — заплановано на v2.

### 4.5 Аналітика запитів

**3 метрики:**
- Запитів за 7 днів
- % корисних відповідей (thumbs up від загальної кількості з оцінкою)
- Кількість без результату

**Таблиця всіх запитів:**
- Колонки: текст запиту | знайдений документ | оцінка (👍/👎/—) | дата/час
- Пошук по тексту запиту
- Фільтр: діапазон дат, тільки без результату, тільки негативні

**Блок "Запити без результату":**
- Окремий список з кнопкою "Вирішити"
- Підказка при кліку: документ не проіндексований / треба додати контент

Оцінки збираються через Telegram: після кожної відповіді бот показує `[👍 Корисно] [👎 Не те]`.

### 4.6 Команда — ролі та права

| Роль | Пошук (бот) | Додавання контенту | Індексація | Структура | Аналітика | Команда / Налаштування |
|---|---|---|---|---|---|---|
| Admin | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Editor | ✓ | ✓ | ✓ | Перегляд | ✓ | — |
| Viewer | ✓ | — | — | — | — | — |

Запрошення по email → лист з посиланням → Google OAuth → роль згідно запрошення. Перший зареєстрований в workspace → автоматично Admin.

### 4.7 Налаштування (4 картки)

- **Google Drive** — статус підключення OAuth, email, кнопка перепідключення
- **Telegram бот** — статус, username бота, налаштування
- **MCP конектор** — workspace токен (маскований), кнопка копіювати, інструкція підключення до Claude Desktop
- **Apps Script** — кнопка "Інструкція зі встановлення" (посилання на landing)

### 4.8 Авторизація

**MVP:** Google OAuth як єдиний метод входу.

Флоу:
1. "Увійти через Google" → Google OAuth consent
2. Бекенд отримує code → обмінює на access_token + refresh_token
3. Зберігає токени в PostgreSQL (encrypted)
4. Видає JWT (httpOnly cookie, 7 днів)
5. Перший вхід → автоматично створюється workspace з роллю Admin

---

## 5. Функціональні модулі

### 5.1 Модуль індексації

**Тригер:** кнопка у Web UI або команда `/index` в боті.

**Алгоритм:**
1. Apps Script рекурсивно сканує обрану папку → список файлів (id, назва, тип, шлях, дата зміни)
2. Web UI показує таблицю з privacy-тоглами. Налаштування → PostgreSQL (`file_privacy`)
3. Apps Script читає текст дозволених файлів (Google Docs Export API) → відправляє батчами на `POST /api/index/chunks`
4. Бекенд ділить на чанки (500 токенів, перекриття 50 токенів) → OpenAI embeddings → зберігає в pgvector
5. По завершенні → Telegram: `"✅ Індексація завершена. 347 файлів, 2840 чанків"`

**Підтримувані формати:**
- Google Docs → Docs API export as `text/plain`
- Google Sheets → заголовки + перші 500 рядків
- PDF → `pdfplumber`
- DOCX → `python-docx`
- TXT, MD → пряме читання

**Обмеження Apps Script і вирішення:**
- Ліміт 6 хв виконання → батчинг файлів по 10, продовження через тригери
- Квота Drive API 10 req/сек → затримка між батчами, exponential backoff
- Немає SSE/WebSocket → polling статусу кожні 3 сек з Web UI

### 5.2 Модуль семантичного пошуку

**Алгоритм:**
1. Запит (текст або транскрибований голос) → OpenAI `text-embedding-3-small` → вектор
2. pgvector cosine similarity → топ-5 найближчих чанків (`WHERE workspace_id = $current`)
3. Топ-5 чанків + оригінальний запит → Claude API (claude-sonnet-4)
4. Claude формує відповідь: короткий висновок, посилання на документ, цитата
5. Результат зберігається в `query_logs`
6. Бот показує відповідь + `[👍 Корисно] [👎 Не те] [Показати більше]`

**Формат відповіді бота:**
```
Знайдено в: [Кейси по консалтингу Q3](https://docs.google.com/...)
Розділ: Email-маркетинг › Rozetka
───────────────────────────────────
Конверсія підвищена з 1.2% до 3.4% завдяки
сегментації аудиторії та A/B тестуванню теми.

[👍 Корисно]  [👎 Не те]  [Показати більше]
```

### 5.3 Модуль додавання контенту

**Режим 1 — Текст:**
```
Користувач: "Зробили кейс з Rozetka, email-конверсія з 1.2% до 3.4%"
  ↓
Claude класифікує: тип=кейс, клієнт=Rozetka, тема=email-маркетинг
  ↓
Бот: "📂 Кейс | Rozetka | Email-маркетинг
      Додати в: Кейси/Email-маркетинг/Кейси по консалтингу?"
  ↓
Кнопки: [✅ Так] [📁 Інша папка] [✏️ Редагувати]
  ↓
Apps Script дописує в Google Doc → новий чанк індексується
```

**Режим 2 — Голос:**
```
Telegram .ogg файл
  ↓
Бекенд → Whisper API → текст (укр. мова)
  ↓
Бот: "🎤 Розпізнано: [текст]" + [✏️ Виправити]
  ↓
Далі — той самий флоу що й для тексту
```

**Режим 3 — Файл (PDF/DOCX/TXT):**
```
Файл → бекенд парсить текст
  ↓
Claude класифікує
  ↓
Якщо тип = "зберегти на Drive" → завантажити у відповідну папку через Drive API
  ↓
Файл індексується після збереження
```

### 5.4 Модуль структури (v1)

**Функції в v1:**
- Відображення поточного дерева Drive (через Apps Script, кеш 1 год)
- Редактор шаблону — Admin задає "ідеальну" структуру, зберігається як JSON в `folder_templates`
- Шаблон використовується класифікатором при додаванні контенту — щоб запропонувати правильну папку
- Інформер: скільки файлів не відповідає шаблону (без автоматичного переміщення)

**Переміщення файлів — v2.**

---

## 6. MCP Сервер

MCP (Model Context Protocol) дозволяє підключити Claude Desktop або будь-який MCP-клієнт до пошуку по Drive без Telegram бота.

### 6.1 MCP Tools

| Tool | Опис | Параметри |
|---|---|---|
| `search_drive` | Семантичний пошук по документах | `query: str, top_k: int = 5, workspace_id: str` |
| `get_document` | Повний текст документа | `file_id: str, workspace_id: str` |
| `list_files` | Список файлів у папці | `folder_path: str, workspace_id: str` |
| `add_note` | Додати текст до документа | `content: str, target_doc_id: str, workspace_id: str` |
| `classify_content` | Класифікувати текст, запропонувати місце | `content: str, workspace_id: str` |
| `get_structure` | Структура папок Drive | `workspace_id: str` |
| `reindex_file` | Переіндексувати конкретний файл | `file_id: str, workspace_id: str` |

### 6.2 Технічна реалізація

- Протокол: MCP over HTTP (SSE transport)
- Endpoint: `https://yourdomain.ua/mcp/sse`
- Авторизація: Bearer token (workspace-специфічний `mcp_token`)
- Бібліотека: `mcp` Python SDK (`pip install mcp`)
- Rate limiting: 100 req/хв на workspace

### 6.3 Підключення до Claude Desktop

```json
{
  "mcpServers": {
    "drive-ai": {
      "type": "sse",
      "url": "https://yourdomain.ua/mcp/sse",
      "headers": {
        "Authorization": "Bearer YOUR_WORKSPACE_TOKEN"
      }
    }
  }
}
```

Після підключення в Claude Desktop з'являються інструменти `drive-ai`. Запит "знайди мої кейси по ритейлу" автоматично викликає `search_drive`.

---

## 7. Модель даних

### 7.1 PostgreSQL — таблиці

```sql
-- Workspace (акаунт користувача або компанії)
CREATE TABLE workspaces (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  google_email TEXT,
  telegram_chat_id BIGINT,
  mcp_token TEXT UNIQUE NOT NULL DEFAULT gen_random_uuid()::text,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Користувачі
CREATE TABLE users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
  email TEXT NOT NULL,
  google_id TEXT UNIQUE,
  role TEXT NOT NULL CHECK (role IN ('admin', 'editor', 'viewer')),
  google_access_token TEXT,   -- encrypted
  google_refresh_token TEXT,  -- encrypted
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Файли з Drive
CREATE TABLE drive_files (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
  drive_file_id TEXT NOT NULL,
  name TEXT NOT NULL,
  mime_type TEXT,
  folder_path TEXT,
  privacy_excluded BOOLEAN DEFAULT false,
  indexed_at TIMESTAMPTZ,
  drive_modified_at TIMESTAMPTZ,
  UNIQUE(workspace_id, drive_file_id)
);

-- Чанки з векторами
CREATE TABLE chunks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  file_id UUID REFERENCES drive_files(id) ON DELETE CASCADE,
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
  content TEXT NOT NULL,
  chunk_index INTEGER NOT NULL,
  tokens_count INTEGER,
  embedding vector(1536)  -- pgvector
);

-- Шаблони структури папок
CREATE TABLE folder_templates (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
  template_json JSONB NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- Лог запитів (аналітика)
CREATE TABLE query_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
  user_id UUID REFERENCES users(id),
  query_text TEXT NOT NULL,
  result_file_id UUID REFERENCES drive_files(id),
  result_snippet TEXT,
  rating TEXT CHECK (rating IN ('up', 'down', NULL)),
  response_time_ms INTEGER,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Задачі індексації
CREATE TABLE index_jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
  status TEXT NOT NULL CHECK (status IN ('pending', 'running', 'done', 'failed')),
  files_total INTEGER DEFAULT 0,
  files_done INTEGER DEFAULT 0,
  errors_json JSONB DEFAULT '[]',
  started_at TIMESTAMPTZ,
  finished_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ DEFAULT now()
);
```

### 7.2 pgvector — індекс і пошуковий запит

```sql
-- Активація розширення
CREATE EXTENSION IF NOT EXISTS vector;

-- HNSW індекс (найшвидший для cosine similarity)
CREATE INDEX chunks_embedding_idx ON chunks
  USING hnsw (embedding vector_cosine_ops)
  WITH (m = 16, ef_construction = 64);

-- Пошуковий запит
SELECT
  c.content,
  f.name,
  f.drive_file_id,
  f.folder_path,
  1 - (c.embedding <=> $1::vector) AS similarity
FROM chunks c
JOIN drive_files f ON c.file_id = f.id
WHERE c.workspace_id = $2
  AND f.privacy_excluded = false
ORDER BY c.embedding <=> $1::vector
LIMIT 5;
-- $1 = embedding вектор запиту (1536 float)
-- $2 = workspace_id (UUID)
```

### 7.3 Folder template — структура JSON

```json
{
  "version": 1,
  "root": {
    "name": "My Drive",
    "children": [
      {
        "name": "Кейси",
        "description": "Всі клієнтські кейси",
        "content_types": ["case_study"],
        "children": [
          { "name": "Email-маркетинг", "content_types": ["case_study"] },
          { "name": "SMM", "content_types": ["case_study"] },
          { "name": "SEO", "content_types": ["case_study"] }
        ]
      },
      {
        "name": "Шаблони",
        "description": "Шаблони документів",
        "content_types": ["template"],
        "children": [
          { "name": "КП", "content_types": ["template"] },
          { "name": "Договори", "content_types": ["template"] }
        ]
      },
      {
        "name": "Клієнти",
        "description": "Матеріали по клієнтах",
        "content_types": ["client_material"],
        "children": []
      },
      {
        "name": "Юридичні",
        "description": "Контракти, NDA",
        "content_types": ["contract", "nda"],
        "children": [
          { "name": "2024", "content_types": ["contract"] },
          { "name": "2025", "content_types": ["contract"] }
        ]
      },
      {
        "name": "Внутрішнє",
        "description": "Внутрішні документи команди",
        "content_types": ["internal"],
        "children": []
      }
    ]
  }
}
```

---

## 8. Безпека

| Аспект | Рішення |
|---|---|
| Авторизація бота | Telegram `chat_id` прив'язаний до workspace. Незареєстровані → `/start` з інструкцією |
| Google OAuth | OAuth 2.0 з refresh token. Токени зберігаються encrypted (pgcrypto) |
| Privacy-мітки | `privacy_excluded=true` → вміст ніколи не йде в AI API, тільки назва видима в UI |
| JWT | httpOnly cookie, expiry 7 днів. Refresh token: 30 днів. CSRF protection |
| MCP авторизація | Bearer token (workspace-специфічний). Rate limiting: 100 req/хв на workspace |
| HTTPS | Обов'язковий SSL (Let's Encrypt). Всі API тільки HTTPS |
| API ключі | `.env` файл, ніколи в коді. Ротація через UI налаштувань |
| Логування | Запити логуються без повного контенту документів |
| Multi-tenant | Всі запити `WHERE workspace_id = $current`. Row Level Security в PostgreSQL |

---

## 9. Масштабування

### 9.1 Multi-tenant

- PostgreSQL: всі таблиці мають `workspace_id` + Row Level Security
- pgvector: один індекс з фільтром `workspace_id` — ізоляція між клієнтами
- MCP: кожен workspace має унікальний `mcp_token`
- Telegram: один бот, `chat_id → workspace_id` mapping
- Apps Script: кожен клієнт встановлює окремий екземпляр з `workspace_token`

### 9.2 Стратегія зростання інфраструктури

| Стадія | Умова | Інфраструктура | Ціна/міс |
|---|---|---|---|
| MVP | 1 workspace, ~500 файлів | VPS ukraine.com.ua + PostgreSQL 10GB | ~$22–32 |
| Ранній ріст | 5–10 workspace | Бізнес 2G ukraine.com.ua + PostgreSQL 20GB + Redis | ~$45–55 |
| Масштаб | 20+ workspace | Бізнес 4G + PostgreSQL 40GB + Redis | ~$80–100 |
| Enterprise | 50+ workspace або Drive 10k+ файлів | VPS кластер або Hetzner/AWS | індивідуально |

---

## 10. План розробки

| Фаза | Що входить | Термін |
|---|---|---|
| Phase 1 — MVP core | Docker Compose, FastAPI каркас, PostgreSQL схема + pgvector, базова індексація Google Docs, семантичний пошук у Telegram (тільки текст) | 2–3 тижні |
| Phase 2 — Web UI | Окремий сайт: Dashboard, Індексація з privacy-тоглами, Налаштування (OAuth + Telegram). Авторизація Google | 2 тижні |
| Phase 3 — Контент | Голосові повідомлення (Whisper), додавання файлів, класифікація і збереження в Drive, аналітика запитів | 2 тижні |
| Phase 4 — Структура + Команда | Перегляд структури Drive, редактор шаблону, розділ Команда (ролі, запрошення) | 1–2 тижні |
| Phase 5 — MCP + Deploy | MCP сервер (SSE), деплой на ukraine.com.ua VPS, SSL, CI/CD (GitHub Actions) | 1–2 тижні |
| Phase 6 — Multi-tenant | Workspace ізоляція, онбординг, адмін-панель для супер-адміна | 2 тижні |

---

## 11. Технологічний стек

| Шар | Технологія | Версія | Обґрунтування |
|---|---|---|---|
| Бекенд | Python + FastAPI | 3.11 / 0.110+ | Async, зрілі AI-бібліотеки, підтримка на ukraine.com.ua |
| ORM | SQLAlchemy (async) + Alembic | 2.0 / 1.13 | Async підтримка, міграції |
| База даних | PostgreSQL + pgvector | 16 / 0.7+ | pgvector вбудований у ukraine.com.ua — окремий векторний сервіс не потрібен |
| Кеш / черги | Redis + redis-py | 7 / 5.0 | Черги індексації, кеш embeddings, rate limiting |
| AI: розуміння | Anthropic Claude API | claude-sonnet-4 | Пошук, класифікація контенту, формування відповідей |
| AI: вектори | OpenAI Embeddings | text-embedding-3-small | Мультимовна підтримка (укр), $0.02/1М токенів |
| AI: голос | OpenAI Whisper API | whisper-1 | Найкраща якість для укр. мови, $0.006/хв |
| Drive | Google Apps Script + Drive API | v3 | Нативна інтеграція |
| Telegram | python-telegram-bot | 21.x | Async, inline кнопки, голосові |
| MCP | mcp Python SDK | latest | Офіційний SDK Anthropic, SSE transport |
| Web UI | HTML + Alpine.js | 3.x | Легкий, без збірки для MVP; або Next.js для продакшн |
| Контейнери | Docker + Docker Compose | latest | Однакове середовище локально і на сервері |
| CI/CD | GitHub Actions | — | Auto-deploy на VPS при push до main |
| Веб-сервер | nginx | alpine | Роздача статики Web UI, reverse proxy до FastAPI |

### requirements.txt (основні залежності)

```
fastapi==0.110.0
uvicorn[standard]==0.29.0
sqlalchemy[asyncio]==2.0.29
asyncpg==0.29.0
alembic==1.13.1
pgvector==0.2.5
redis==5.0.3
anthropic==0.25.0
openai==1.20.0
python-telegram-bot==21.1.1
google-auth==2.29.0
google-auth-oauthlib==1.2.0
google-api-python-client==2.124.0
pdfplumber==0.11.0
python-docx==1.1.0
pydantic-settings==2.2.1
python-jose[cryptography]==3.3.0
mcp==0.9.0
```

---

*Drive AI Assistant — ТЗ v2.0 | Готово до передачі розробнику*
