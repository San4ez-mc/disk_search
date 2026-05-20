# Drive AI — ТЗ Бекенду та Apps Script v3.0

> Це ТЗ покриває ТІЛЬКИ серверну частину і Apps Script.  
> Telegram-інтерфейс — окремий бот у FINEKO Flows (Bot Drive AI Assistant).  
> Версія: 3.0 | Травень 2025

---

## Зміст

1. [Загальний опис](#1-загальний-опис)
2. [Архітектура](#2-архітектура)
3. [Локальний запуск](#3-локальний-запуск)
4. [API endpoints](#4-api-endpoints)
5. [Apps Script](#5-apps-script)
6. [Сервіси (бізнес-логіка)](#6-сервіси)
7. [Web UI](#7-web-ui)
8. [MCP Сервер](#8-mcp-сервер)
9. [Модель даних](#9-модель-даних)
10. [Безпека](#10-безпека)
11. [Масштабування](#11-масштабування)
12. [Технологічний стек](#12-технологічний-стек)

---

## 1. Загальний опис

Drive AI — бекенд + Web UI для семантичного пошуку і управління Google Drive.

**Що НЕ входить в цю систему:**
- Telegram бот — реалізований у FINEKO Flows (окреме ТЗ)
- Будь-яка логіка воронок чи сесій

**Що входить:**
- FastAPI бекенд з REST API (споживається FINEKO Flows і Web UI)
- Google Apps Script (читання/запис у Drive)
- Web UI (dashboard, індексація, структура, аналітика, команда)
- MCP сервер (для підключення Claude Desktop)
- PostgreSQL + pgvector (індекси, метадані, логи)

**Основний споживач API — FINEKO Flows бот.** Він стукає в `/api/search`, `/api/ingest`, `/api/ingest/confirm` і `/api/search/rate`. Все інше — Web UI і MCP.

---

## 2. Архітектура (MVC)

| Рівень | Компонент | Відповідальність |
|---|---|---|
| Model | PostgreSQL + pgvector | Метадані файлів, чанки, вектори, workspace, privacy, шаблони, логи запитів |
| Model | Redis | Черги індексації, кеш embeddings |
| View | Web UI (окремий сайт) | Dashboard, індексація, структура Drive, аналітика, команда, налаштування |
| View | JSON responses | Pydantic-схеми відповідей для FINEKO Flows і MCP |
| Controller | FastAPI (Python) | Вся бізнес-логіка, оркестрація AI, управління потоком |
| Controller | Google Apps Script | Читання файлів з Drive, запис нового контенту |

### 2.1 Структура директорій

```
app/
  models/
    workspace.py       # Workspace, User, UserRole
    file.py            # DriveFile, Chunk
    template.py        # FolderTemplate
    query_log.py       # QueryLog
    index_job.py       # IndexJob
    ingest_queue.py    # IngestQueue (pending підтверджень)

  controllers/
    auth.py            # Google OAuth, JWT
    search.py          # POST /api/search, POST /api/search/rate
    ingest.py          # POST /api/ingest, POST /api/ingest/confirm
    index.py           # POST /api/index/start, GET /api/index/status
    workspace.py       # CRUD workspace, члени команди
    structure.py       # GET/POST /api/structure/template, GET /api/structure/tree
    analytics.py       # GET /api/analytics/queries
    notify.py          # POST /api/notify (внутрішній — для надсилання TG нотифікацій)
    mcp.py             # GET /mcp/sse

  services/
    embedding_service.py   # OpenAI embeddings
    search_service.py      # pgvector cosine similarity + Claude формування відповіді
    drive_service.py       # Google Drive API
    classify_service.py    # Claude класифікація контенту
    whisper_service.py     # OpenAI Whisper (файл з Telegram → текст)
    notify_service.py      # Надсилання повідомлень напряму в Telegram Bot API
    chunk_service.py       # Розбиття тексту на чанки

  views/
    api_views.py       # Pydantic схеми всіх request/response
    telegram_notify.py # Форматування нотифікацій для Telegram

  core/
    config.py          # Settings (pydantic-settings, .env)
    security.py        # JWT, OAuth helpers
    database.py        # async SQLAlchemy engine
    dependencies.py    # FastAPI DI (get_db, get_current_user, get_workspace)

  mcp/
    server.py          # SSE endpoint
    tools.py           # Реалізація MCP tools

apps_script/
  Code.gs              # Роутинг, авторизація, BASE_URL
  DriveReader.gs       # Читання файлів, рекурсивний обхід папок
  IndexManager.gs      # Батчинг індексації, відправка на бекенд
  StructureManager.gs  # Дерево папок, порівняння з шаблоном
  DriveWriter.gs       # Запис нового контенту в Google Docs
  Sidebar.html         # UI індексації (вибір папки, privacy-тогли)
  Settings.html        # Налаштування workspace_token, BASE_URL

web/
  index.html           # Landing + документація + інструкція Apps Script
  app/
    dashboard.html
    index-page.html
    structure.html
    analytics.html
    team.html
    settings.html
  js/
    api.js             # fetch-обгортки
    auth.js            # Google OAuth flow
    ui.js              # спільні компоненти

docker-compose.yml
Dockerfile
.env.example
requirements.txt
alembic/             # міграції БД
```

---

## 3. Локальний запуск

### docker-compose.yml

```yaml
version: '3.9'

services:

  api:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./app:/app/app
    environment:
      DATABASE_URL: postgresql+asyncpg://user:pass@postgres:5432/driveai
      REDIS_URL: redis://redis:6379/0
      CLAUDE_API_KEY: ${CLAUDE_API_KEY}
      OPENAI_API_KEY: ${OPENAI_API_KEY}
      GOOGLE_CLIENT_ID: ${GOOGLE_CLIENT_ID}
      GOOGLE_CLIENT_SECRET: ${GOOGLE_CLIENT_SECRET}
      GOOGLE_REDIRECT_URI: http://localhost:8000/api/auth/callback
      JWT_SECRET: ${JWT_SECRET}
      APP_BASE_URL: http://localhost:8000
      FRONTEND_URL: http://localhost:3000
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

### Запуск

```bash
cp .env.example .env        # заповнити ключі
docker compose up -d
docker compose exec api alembic upgrade head

# Web UI:   http://localhost:3000
# API docs: http://localhost:8000/docs
```

---

## 4. API Endpoints

### 4.1 Auth

```
GET  /api/auth/google          → редірект на Google OAuth
GET  /api/auth/callback        → обмін code на токени, видача JWT cookie
POST /api/auth/logout          → очистка cookie
GET  /api/auth/me              → поточний user + workspace
```

### 4.2 Search (споживається FINEKO Flows)

```
POST /api/search
```
**Request:**
```json
{
  "query": "де мої кейси по email-маркетингу?",
  "top_k": 3
}
```
**Response (знайдено):**
```json
{
  "found": true,
  "query_log_id": "uuid",
  "file_name": "Кейси по консалтингу Q3",
  "file_url": "https://docs.google.com/document/d/...",
  "folder_path": "Кейси / Email-маркетинг",
  "answer": "Знайшов 3 релевантних записи по email-маркетингу...",
  "snippet": "Конверсія підвищена з 1.2% до 3.4% завдяки..."
}
```
**Response (не знайдено):**
```json
{ "found": false, "query_log_id": "uuid" }
```

```
POST /api/search/rate
```
```json
{ "query_log_id": "uuid", "rating": "up" | "down" }
```

### 4.3 Ingest (споживається FINEKO Flows)

```
POST /api/ingest
```
**Request (текст):**
```json
{ "type": "text", "content": "Зробили кейс з Rozetka..." }
```
**Request (голос або файл з Telegram):**
```json
{ "type": "voice", "telegram_file_id": "AgACAgIAAxk..." }
{ "type": "file",  "telegram_file_id": "BQACAgIAAxk..." }
```
**Response:**
```json
{
  "ingest_id": "uuid",
  "classified_as": "Кейс | Клієнт: Rozetka | Тема: Email-маркетинг",
  "suggested_folder": "Кейси / Email-маркетинг",
  "suggested_document": "Кейси по консалтингу",
  "suggested_doc_id": "google_doc_id",
  "transcription": "Зробили кейс з Rozetka..."
}
```

```
POST /api/ingest/confirm
```
```json
{
  "ingest_id": "uuid",
  "confirmed": true,
  "custom_folder": null
}
```
**Response:**
```json
{
  "file_name": "Кейси по консалтингу",
  "file_url": "https://docs.google.com/...",
  "folder_path": "Кейси / Email-маркетинг"
}
```

### 4.4 Index

```
POST /api/index/start          → запустити індексацію (body: {folder_id: ...})
GET  /api/index/status         → поточний стан IndexJob
POST /api/index/chunks         → (викликається з Apps Script) відправити батч чанків
POST /api/index/reindex/{file_id} → переіндексувати один файл
```

### 4.5 Structure

```
GET  /api/structure/tree       → поточне дерево папок Drive (кеш 1 год)
GET  /api/structure/template   → шаблон структури
POST /api/structure/template   → зберегти/оновити шаблон
GET  /api/structure/mismatches → файли що не відповідають шаблону
```

### 4.6 Analytics

```
GET  /api/analytics/queries    → лог запитів (query params: days, rating, search)
GET  /api/analytics/summary    → агреговані метрики (7 днів)
```

### 4.7 Workspace / Team

```
GET  /api/workspace            → поточний workspace
PUT  /api/workspace            → оновити налаштування
GET  /api/workspace/members    → список учасників
POST /api/workspace/invite     → запросити по email
PUT  /api/workspace/members/{id}/role → змінити роль
DELETE /api/workspace/members/{id}    → видалити учасника
GET  /api/workspace/mcp-token  → отримати MCP токен
POST /api/workspace/mcp-token  → регенерувати MCP токен
```

### 4.8 Notify (внутрішній)

```
POST /api/notify/telegram
```
```json
{
  "workspace_id": "uuid",
  "message": "✅ Індексація завершена. 347 файлів, 2840 чанків"
}
```
Бекенд сам стукає в Telegram Bot API з токеном бота (з env або workspace settings).

---

## 5. Apps Script

Apps Script — міст між Google Drive і бекендом. Не може бути webhook-сервером. Виконує короткі задачі за запитом.

### 5.1 Файли і ролі (MVC)

| Файл | Роль | Функції |
|---|---|---|
| `Code.gs` | Controller | Головний роутер, `BASE_URL`, `WORKSPACE_TOKEN`, авторизація |
| `DriveReader.gs` | Model | `listFilesRecursive(folderId)`, `exportFileAsText(fileId, mimeType)` |
| `IndexManager.gs` | Controller | `startIndexing(folderId)`, `sendBatchToBackend(chunks[])`, батчинг по 10 файлів |
| `StructureManager.gs` | Controller | `getFolderTree(folderId)`, `comparToTemplate(tree, template)` |
| `DriveWriter.gs` | Controller | `appendToDoc(docId, content)`, `createFileInFolder(folderId, name, content)`, `uploadFileToDrive(folderId, blob)` |
| `Sidebar.html` | View | UI вибору папки, таблиця файлів з privacy-тоглами, прогрес-бар |
| `Settings.html` | View | Введення `workspace_token`, `BASE_URL`, статус підключення |

### 5.2 Ключові функції

#### DriveReader.gs
```javascript
// Рекурсивний обхід папки
function listFilesRecursive(folderId) {
  // повертає масив {id, name, mimeType, folderPath, modifiedDate}
  // підтримує: Google Docs, Sheets, PDF, DOCX, TXT
}

// Отримати текст файлу
function exportFileAsText(fileId, mimeType) {
  // Google Docs → export as text/plain
  // Google Sheets → перші 500 рядків як CSV
  // PDF/DOCX → передати blob на бекенд для парсингу
}
```

#### IndexManager.gs
```javascript
// Запускається з Sidebar.html
function startIndexing(folderId, privacyExclusions) {
  // 1. listFilesRecursive
  // 2. фільтрує privacyExclusions
  // 3. батчі по 10 → exportFileAsText → POST /api/index/chunks
  // 4. якщо > 6 хв → зберігає стан в PropertiesService, продовжує по тригеру
}

// Відправити батч на бекенд
function sendBatchToBackend(files) {
  const url = getBaseUrl() + '/api/index/chunks';
  const payload = files.map(f => ({
    drive_file_id: f.id,
    name: f.name,
    mime_type: f.mimeType,
    folder_path: f.folderPath,
    content: f.textContent
  }));
  UrlFetchApp.fetch(url, {
    method: 'POST',
    contentType: 'application/json',
    headers: { 'Authorization': 'Bearer ' + getToken() },
    payload: JSON.stringify({ files: payload })
  });
}
```

#### DriveWriter.gs
```javascript
// Додати текст в кінець Google Doc
function appendToDoc(docId, content) {
  const doc = DocumentApp.openById(docId);
  const body = doc.getBody();
  body.appendParagraph(content);
  doc.saveAndClose();
}

// Створити новий файл у папці
function createFileInFolder(folderId, fileName, content) {
  const folder = DriveApp.getFolderById(folderId);
  folder.createFile(fileName + '.txt', content, MimeType.PLAIN_TEXT);
}
```

### 5.3 Обмеження і вирішення

| Обмеження | Вирішення |
|---|---|
| Ліміт виконання 6 хв | Батчинг по 10 файлів. Стан у `PropertiesService`. Продовження через `ScriptApp.newTrigger` |
| Квота Drive API 10 req/сек | `Utilities.sleep(100)` між запитами, exponential backoff |
| Немає SSE/WebSocket | Polling `GET /api/index/status` кожні 3 сек з Sidebar.html |
| Apps Script ≠ webhook | Webhook завжди на FastAPI бекенді |

### 5.4 Налаштування (Settings.html)

```
workspace_token → зберігається в PropertiesService.getUserProperties()
BASE_URL        → URL бекенду (локально: http://localhost:8000, продакшн: https://...)
```

---

## 6. Сервіси

### embedding_service.py
```python
async def get_embedding(text: str) -> list[float]:
    # OpenAI text-embedding-3-small
    # повертає вектор 1536 float
    # кешує в Redis (key=hash(text), ttl=7 днів)

async def get_embeddings_batch(texts: list[str]) -> list[list[float]]:
    # батч до 2048 рядків за раз
```

### search_service.py
```python
async def search(query: str, workspace_id: str, top_k: int = 5) -> SearchResult:
    # 1. get_embedding(query)
    # 2. pgvector cosine similarity (WHERE workspace_id = ...)
    # 3. топ-k чанків → Claude API
    # 4. Claude формує: answer, snippet
    # 5. Зберігає в query_logs
    # 6. Повертає SearchResult

# Claude prompt для формування відповіді:
SEARCH_PROMPT = """
Ти — асистент пошуку по документах Google Drive.

Знайдені фрагменти:
{chunks}

Запит користувача: {query}

Сформуй коротку (2-3 речення) відповідь українською мовою.
Посилайся на конкретні факти з фрагментів.
"""
```

### classify_service.py
```python
async def classify_content(content: str, workspace_id: str) -> ClassifyResult:
    # Завантажує folder_template для workspace
    # Claude визначає: тип (кейс/нотатка/шаблон/контракт/інше)
    # Claude пропонує папку і документ з урахуванням шаблону
    # Повертає ClassifyResult з suggested_folder, suggested_document

# Claude prompt:
CLASSIFY_PROMPT = """
Ти — класифікатор контенту для Google Drive.

Структура папок (шаблон):
{folder_template}

Контент для класифікації:
{content}

Визначи:
1. Тип контенту (case_study / note / template / contract / other)
2. Найбільш підходящу папку зі шаблону
3. Назву документа куди варто додати

Відповідай ТІЛЬКИ JSON:
{"type": "...", "folder_path": "...", "document_name": "...", "summary": "..."}
"""
```

### whisper_service.py
```python
async def transcribe_telegram_voice(telegram_file_id: str, bot_token: str) -> str:
    # 1. GET https://api.telegram.org/bot{token}/getFile?file_id={id}
    # 2. Завантажити .ogg файл
    # 3. Відправити в OpenAI Whisper API (language="uk")
    # 4. Повернути текст транскрипції
```

### notify_service.py
```python
async def send_telegram_message(workspace_id: str, text: str):
    # Отримує workspace.telegram_chat_id і bot_token
    # POST https://api.telegram.org/bot{token}/sendMessage
    # Використовується для нотифікацій про завершення індексації
```

### chunk_service.py
```python
def split_into_chunks(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    # Ділить текст на чанки по токенах
    # Перекриття 50 токенів між чанками (для контексту)
    # Використовує tiktoken для підрахунку токенів
```

---

## 7. Web UI

Окремий статичний сайт (HTML + Alpine.js). На тому ж VPS через nginx.

### 7.1 Розділи

| Розділ | URL | Доступ | Що містить |
|---|---|---|---|
| Landing | `/` | Публічно | Опис, інструкція зі встановлення Apps Script, FAQ |
| Dashboard | `/app` | Всі авторизовані | Метрики, останні запити, статус індексації |
| Індексація | `/app/index` | Editor, Admin | Прогрес, таблиця файлів з privacy-тоглами |
| Структура | `/app/structure` | Editor, Admin | Дерево Drive + редактор шаблону |
| Аналітика | `/app/analytics` | Editor, Admin | Всі запити, оцінки, "без результату" |
| Команда | `/app/team` | Admin | Учасники, ролі, запрошення |
| Налаштування | `/app/settings` | Admin | OAuth, MCP токен, Apps Script |

### 7.2 Dashboard — метрики

- Файлів проіндексовано / всього на Drive
- Чанків у pgvector
- Запитів сьогодні + середній час відповіді
- Запитів без результату (підсвічуються)

### 7.3 Індексація

- Прогрес-бар: `Оброблено X з Y файлів (Z%)`
- Таблиця: назва | папка | тип | тогл `Індексувати`
- `privacy_excluded = true` → вміст ніколи не йде в AI API
- Polling `GET /api/index/status` кожні 3 сек

### 7.4 Структура Drive

Два панелі:
- **Лівий** — живе дерево Drive (кеш 1 год). Підсвічує папки з проблемними файлами
- **Правий** — редактор шаблону. Drag & drop або текстовий редактор. `POST /api/structure/template`
- Інформер: `X файлів не відповідають шаблону`

### 7.5 Аналітика запитів

- Метрики: запитів за 7 днів, % корисних, без результату
- Таблиця: запит | документ | оцінка | час
- Пошук по тексту, фільтр по даті/оцінці
- Блок "Без результату" — окремий список з кнопкою "Вирішити"

### 7.6 Ролі

| Роль | Пошук (бот) | Додавання | Індексація | Структура | Аналітика | Команда |
|---|---|---|---|---|---|---|
| Admin | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Editor | ✓ | ✓ | ✓ | Перегляд | ✓ | — |
| Viewer | ✓ | — | — | — | — | — |

---

## 8. MCP Сервер

### 8.1 Tools

| Tool | Опис | Параметри |
|---|---|---|
| `search_drive` | Семантичний пошук | `query: str, top_k: int = 5` |
| `get_document` | Повний текст документа | `file_id: str` |
| `list_files` | Список файлів у папці | `folder_path: str` |
| `add_note` | Додати текст до документа | `content: str, target_doc_id: str` |
| `classify_content` | Класифікувати і запропонувати місце | `content: str` |
| `get_structure` | Структура папок Drive | — |
| `reindex_file` | Переіндексувати файл | `file_id: str` |

`workspace_id` береться автоматично з Bearer токена авторизації.

### 8.2 Підключення Claude Desktop

```json
{
  "mcpServers": {
    "drive-ai": {
      "type": "sse",
      "url": "https://yourdomain.ua/mcp/sse",
      "headers": {
        "Authorization": "Bearer YOUR_WORKSPACE_MCP_TOKEN"
      }
    }
  }
}
```

---

## 9. Модель даних

### 9.1 PostgreSQL схема

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE workspaces (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  google_email TEXT,
  telegram_chat_id BIGINT,
  telegram_bot_token TEXT,       -- для нотифікацій
  mcp_token TEXT UNIQUE NOT NULL DEFAULT gen_random_uuid()::text,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
  email TEXT NOT NULL,
  google_id TEXT UNIQUE,
  role TEXT NOT NULL CHECK (role IN ('admin', 'editor', 'viewer')),
  google_access_token TEXT,
  google_refresh_token TEXT,
  created_at TIMESTAMPTZ DEFAULT now()
);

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

CREATE TABLE chunks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  file_id UUID REFERENCES drive_files(id) ON DELETE CASCADE,
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
  content TEXT NOT NULL,
  chunk_index INTEGER NOT NULL,
  tokens_count INTEGER,
  embedding vector(1536)
);

CREATE TABLE folder_templates (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
  template_json JSONB NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE query_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
  query_text TEXT NOT NULL,
  result_file_id UUID REFERENCES drive_files(id),
  result_snippet TEXT,
  rating TEXT CHECK (rating IN ('up', 'down')),
  response_time_ms INTEGER,
  source TEXT DEFAULT 'telegram',  -- 'telegram' | 'mcp' | 'web'
  created_at TIMESTAMPTZ DEFAULT now()
);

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

CREATE TABLE ingest_queue (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
  content_type TEXT NOT NULL,     -- 'text' | 'voice' | 'file'
  raw_content TEXT,
  transcription TEXT,
  classified_as TEXT,
  suggested_folder TEXT,
  suggested_document TEXT,
  suggested_doc_id TEXT,
  status TEXT DEFAULT 'pending',  -- 'pending' | 'confirmed' | 'cancelled'
  created_at TIMESTAMPTZ DEFAULT now(),
  confirmed_at TIMESTAMPTZ
);

-- pgvector індекс
CREATE INDEX chunks_embedding_idx ON chunks
  USING hnsw (embedding vector_cosine_ops)
  WITH (m = 16, ef_construction = 64);

-- Пошуковий запит
SELECT c.content, f.name, f.drive_file_id, f.folder_path,
       1 - (c.embedding <=> $1::vector) AS similarity
FROM chunks c
JOIN drive_files f ON c.file_id = f.id
WHERE c.workspace_id = $2
  AND f.privacy_excluded = false
ORDER BY c.embedding <=> $1::vector
LIMIT 5;
```

---

## 10. Безпека

| Аспект | Рішення |
|---|---|
| FINEKO Flows авторизація | Bearer `workspace_token` в заголовку. Перевіряється в `dependencies.py` |
| Google OAuth | OAuth 2.0, refresh token encrypted (pgcrypto) |
| Privacy-мітки | `privacy_excluded=true` → контент ніколи не йде в AI API |
| JWT (Web UI) | httpOnly cookie, 7 днів. CSRF protection |
| MCP токен | Workspace-специфічний, ротація через Web UI. Rate limit 100 req/хв |
| HTTPS | Let's Encrypt. Тільки HTTPS в продакшні |
| Multi-tenant | `WHERE workspace_id = $current` у всіх запитах |
| Telegram токен | Зберігається в `workspaces.telegram_bot_token` (encrypted) |

---

## 11. Масштабування

### Multi-tenant

- Всі таблиці мають `workspace_id`
- pgvector: один індекс з фільтром `workspace_id`
- FINEKO Flows: кожен workspace має свій `DRIVE_AI_WORKSPACE_TOKEN`
- Apps Script: кожен клієнт встановлює окремий екземпляр

### Стадії зростання

| Стадія | Умова | Інфраструктура | Ціна/міс |
|---|---|---|---|
| MVP | 1 workspace | VPS ukraine.com.ua + PostgreSQL 10GB | ~$22–32 |
| Ріст | 5–10 workspace | Бізнес 2G + PostgreSQL 20GB + Redis | ~$45–55 |
| Масштаб | 20+ workspace | Бізнес 4G + PostgreSQL 40GB | ~$80–100 |

---

## 12. Технологічний стек

| Шар | Технологія | Версія |
|---|---|---|
| Бекенд | Python + FastAPI | 3.11 / 0.110+ |
| ORM | SQLAlchemy async + Alembic | 2.0 / 1.13 |
| БД | PostgreSQL + pgvector | 16 / 0.7+ |
| Кеш | Redis | 7 |
| AI: розуміння | Anthropic Claude API | claude-sonnet-4 |
| AI: вектори | OpenAI text-embedding-3-small | — |
| AI: голос | OpenAI Whisper API | whisper-1 |
| Drive | Google Apps Script + Drive API | v3 |
| MCP | mcp Python SDK | latest |
| Web UI | HTML + Alpine.js | 3.x |
| Контейнери | Docker + Compose | latest |
| Веб-сервер | nginx | alpine |

### requirements.txt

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
google-auth==2.29.0
google-auth-oauthlib==1.2.0
google-api-python-client==2.124.0
pdfplumber==0.11.0
python-docx==1.1.0
pydantic-settings==2.2.1
python-jose[cryptography]==3.3.0
mcp==0.9.0
tiktoken==0.6.0
httpx==0.27.0
```

---

*Drive AI Backend — ТЗ v3.0 | Готово до передачі розробнику*
