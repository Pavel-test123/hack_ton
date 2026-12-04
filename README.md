# DocFlow Agent

ИИ-агент для внутреннего документооборота Правительства Калининградской области.

Проект закрывает три сценария:

1. **Парсинг и поиск документов** — загрузка правовых актов с официальных источников, хранение PDF, извлечение текста, OCR сканов, полнотекстовый поиск.
2. **Генерация проектов актов** — четыре профиля актов, JSON по шаблону, проверка, PDF/DOCX-вёрстка и доработка по инструкции.
3. **Проверка PDF-документа** — оценка файла, поиск противоречий внутри документа и сверка с законодательством, отчёт и рекомендации.

Третий сценарий — основной для текущего этапа. Для него есть отдельный минимальный веб-интерфейс.

---

## Быстрый старт на Windows

Требования:

- Windows 10/11;
- Python 3.12+;
- PowerShell.

### 1. Установить зависимости

```powershell
cd C:\path\to\docflow-agent
python -m venv .venv
.\.venv\Scripts\pip install -r requirements-dev.txt
```

### 2. Запустить приложение

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run_local.ps1
```

Скрипт сам:

- поднимает встроенный PostgreSQL на `127.0.0.1:5434`;
- создаёт базу `docflow_fts`;
- применяет Alembic-миграции;
- запускает API на `http://127.0.0.1:8000`.

Если PowerShell блокирует скрипт, используй именно команду с `-ExecutionPolicy Bypass` выше.

### 3. Открыть интерфейсы

| Что | Адрес |
|---|---|
| Документы | http://127.0.0.1:8000/ |
| Генерация проектов | http://127.0.0.1:8000/api/v1/drafts/ui |
| Проверка PDF | http://127.0.0.1:8000/api/v1/checks/ui |
| Swagger | http://127.0.0.1:8000/docs |
| Health | http://127.0.0.1:8000/health |

Токен по умолчанию:

```text
dev-token
```

В интерфейсе токен вводится в поле «API-токен» в правом верхнем углу.

---

## Запуск через Docker

```bash
cd docflow-agent
docker compose --env-file env/postgres.env up -d --build
```

Адреса те же: `http://localhost:8000`.

Для Docker нужны файлы:

- `env/docflow-agent.env` — скопировать из `env/docflow-agent.env.example`;
- `env/llm.env` — создать по примеру, если нужен LLM.

Эти файлы не коммитятся, потому что могут содержать секреты.

---

## Все эндпоинты

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/health` | Проверка, что приложение живо |
| GET | `/ready` | Проверка подключения к БД |
| GET | `/api/v1/documents` | Список документов с фильтрами и страницами |
| GET | `/api/v1/documents/stats` | Сводная статистика по документам |
| GET | `/api/v1/documents/{id}` | Карточка документа с текстом |
| POST | `/api/v1/documents/{id}/ask` | Вопрос ИИ-агенту по документу |
| PATCH | `/api/v1/documents/{id}/text` | Исправить текст и сбросить анализ |
| POST | `/api/v1/documents/sync` | Запустить синхронизацию с источниками |
| POST | `/api/v1/documents/analyze-pending` | Проанализировать документы без анализа |
| POST | `/api/v1/documents/{id}/analyze` | Пересчитать важность и сводку |
| GET | `/api/v1/search` | Полнотекстовый поиск |
| GET | `/api/v1/drafts/templates` | Четыре профиля проектов актов |
| POST | `/api/v1/drafts` | Сгенерировать проект акта |
| WS | `/api/v1/drafts/ws` | Генерация и доработка с прогрессом |
| POST | `/api/v1/drafts/example` | Распознать пример PDF/DOCX/TXT |
| GET | `/api/v1/drafts` | Список проектов |
| GET | `/api/v1/drafts/{id}` | Проект: JSON + ссылка на PDF |
| PATCH | `/api/v1/drafts/{id}` | Доработать проект по инструкции |
| POST | `/api/v1/drafts/{id}/answers` | Ответить на `missing_fields` |
| GET | `/api/v1/drafts/{id}/pdf` | Скачать PDF проекта |
| GET | `/api/v1/drafts/{id}/docx` | Скачать Word-версию проекта |
| GET | `/api/v1/drafts/{id}/press-releases` | Пресс-релизы по проекту |
| POST | `/api/v1/drafts/{id}/press-releases` | Сгенерировать пресс-релиз |
| GET | `/api/v1/drafts/ui` | Минимальный UI генерации |
| GET | `/api/v1/documents/{id}/notes` | Заметки к документу |
| POST | `/api/v1/documents/{id}/notes` | Создать заметку к документу |
| PATCH | `/api/v1/documents/{id}/notes/{note_id}` | Изменить текст или статус заметки |
| DELETE | `/api/v1/documents/{id}/notes/{note_id}` | Удалить заметку |
| GET | `/api/v1/documents/notes/ui` | UI заметок к документам |
| GET | `/api/v1/checks` | История проверок с фильтрами |
| POST | `/api/v1/checks` | Загрузить PDF и получить отчёт проверки |
| WS | `/api/v1/checks/ws` | Проверка PDF с прогрессом в реальном времени |
| GET | `/api/v1/checks/{id}` | Получить отчёт проверки |
| POST | `/api/v1/checks/{id}/fix` | Получить план правок от ИИ |
| POST | `/api/v1/checks/{id}/fix/apply` | Скачать исправленную версию в DOCX |
| PATCH | `/api/v1/checks/{id}/approval` | Подтвердить или отклонить проверку |
| GET | `/api/v1/checks/{id}/json` | Скачать отчёт проверки в JSON |
| GET | `/api/v1/checks/ui` | Минимальный UI проверки PDF |

---

## Аутентификация

Все API-эндпоинты, кроме `/health`, `/ready` и UI-страниц, требуют токен.

Заголовок:

```http
X-API-Token: dev-token
```

Или:

```http
Authorization: Bearer dev-token
```

Локально `run_local.ps1` выставляет:

```text
API_TOKEN=dev-token
```

В production токен задаётся через `API_TOKEN` в `env/docflow-agent.env`.
Отдельного входа и регистрации нет — только API-токен.

Ошибки приходят в виде:

```json
{
  "code": "document_not_found",
  "message": "Документ не найден"
}
```

Основные коды:

| HTTP | `code` | Когда |
|---|---|---|
| 401 | `unauthorized` | Неверный или отсутствующий токен |
| 404 | `document_not_found` | Нет документа |
| 404 | `draft_not_found` | Нет проекта |
| 404 | `review_not_found` | Нет отчёта проверки |
| 415 | `unsupported_document_format` | Загружен не PDF |
| 422 | `document_parse_error` | PDF пустой или повреждён |

---

## Документы

### Список документов

```http
GET /api/v1/documents?limit=20&offset=0
```

Фильтры:

| Параметр | Значение |
|---|---|
| `limit` | 1–200, по умолчанию 20 |
| `offset` | Смещение |
| `source` | `pravo.gov.ru`, `government.ru` |
| `region` | Регион |
| `importance` | `critical`, `important`, `informational` |
| `importance_type` | `strategic`, `normative`, `financial`, `social`, `organizational`, `personnel`, `operational`, `informational`, `technical`, `other` |
| `q` | Поиск по названию, номеру, органу и сводкам |
| `authority` | Часть названия органа |
| `analysis_status` | `pending`, `done`, `failed` |
| `date_from`, `date_to` | Диапазон даты публикации (`YYYY-MM-DD`) |

Пример:

```bash
curl "http://127.0.0.1:8000/api/v1/documents?limit=20&importance=critical" \
  -H "X-API-Token: dev-token"
```

Ответ:

```json
{
  "items": [
    {
      "id": "uuid",
      "source": "pravo.gov.ru",
      "external_id": "3900202606050001",
      "doc_type": "Указ",
      "title": "...",
      "number": "50-у",
      "document_date": "2026-06-05",
      "publish_date": "2026-06-05",
      "authority": "Губернатор Калининградской области",
      "region": "Калининградская область",
      "needs_ocr": false,
      "importance": "critical",
      "importance_score": 92,
      "summary": "...",
      "analysis_status": "done",
      "created_at": "...",
      "updated_at": "..."
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

### Карточка документа

```http
GET /api/v1/documents/{document_id}
```

Отличается от элемента списка полями:

- `text` — извлечённый текст;
- `raw_meta` — сырые метаданные источника.

```bash
curl "http://127.0.0.1:8000/api/v1/documents/{document_id}" \
  -H "X-API-Token: dev-token"
```

### Исправить текст

```http
PATCH /api/v1/documents/{document_id}/text
Content-Type: application/json
```

```json
{
  "text": "Исправленный текст документа"
}
```

После сохранения `needs_ocr` сбрасывается, а `analysis_status` становится
`pending`: документ можно переанализировать. В интерфейсе документов есть
кнопка «Редактировать текст».

### Заметки к документу

Заметка может быть ко всему документу или к выделенному фрагменту
распознанного текста.

```http
GET /api/v1/documents/{document_id}/notes
```

Параметры: `status` (`open`, `resolved`), `limit` (1–500), `offset`.

Создать заметку ко всему документу:

```http
POST /api/v1/documents/{document_id}/notes
Content-Type: application/json
```

```json
{
  "text": "Проверить сроки вступления в силу"
}
```

Создать заметку к фрагменту:

```json
{
  "text": "Уточнить периодичность отчётности",
  "quote": "Отчёт предоставляется ежеквартально"
}
```

Если переданы `start_offset` и `end_offset`, сервер проверит, что `quote`
совпадает с текстом по этим смещениям. Если передана только `quote`, сервер
сам найдёт её в тексте и вернёт смещения.

Ответ:

```json
{
  "id": "uuid",
  "document_id": "uuid",
  "author": "api-user",
  "text": "Уточнить периодичность отчётности",
  "quote": "Отчёт предоставляется ежеквартально",
  "start_offset": 120,
  "end_offset": 161,
  "page": null,
  "status": "open",
  "created_at": "...",
  "updated_at": "..."
}
```

Изменить текст или статус:

```http
PATCH /api/v1/documents/{document_id}/notes/{note_id}
Content-Type: application/json
```

```json
{
  "status": "resolved"
}
```

Удалить:

```http
DELETE /api/v1/documents/{document_id}/notes/{note_id}
```

UI для проверки заметок:

```text
http://127.0.0.1:8000/api/v1/documents/notes/ui
```

### Синхронизация

```http
POST /api/v1/documents/sync
```

Забирает новые документы из:

- `publication.pravo.gov.ru`, блок `region39` — Калининградская область;
- `publication.pravo.gov.ru`, блок `government` — федеральные акты;
- `government.ru/docs/` + RSS.

Ответ:

```json
{
  "started_at": "...",
  "finished_at": "...",
  "scanned": 9,
  "created": 0,
  "updated": 0,
  "skipped": 9,
  "failed": 0,
  "errors": []
}
```

```bash
curl -X POST http://127.0.0.1:8000/api/v1/documents/sync \
  -H "X-API-Token: dev-token"
```

### Анализ важности и сводки

Один документ:

```http
POST /api/v1/documents/{document_id}/analyze
```

Все документы без анализа:

```http
POST /api/v1/documents/analyze-pending?limit=100
```

Принудительный пересчёт всех документов (например, после изменения правил
важности):

```http
POST /api/v1/documents/analyze-pending?limit=500&force=true
```

Ответ пакетного анализа:

```json
{
  "started_at": "...",
  "finished_at": "...",
  "processed": 10,
  "analyzed": 10,
  "failed": 0,
  "skipped": 0,
  "errors": []
}
```

Для каждого документа определяется:

- `importance`: `critical`, `important`, `informational`;
- `importance_score`: 0–100;
- `importance_type`;
- `importance_reason`;
- `short_summary`;
- `detailed_summary`.

Без LLM работает детерминированный алгоритм. С `LLM_ENABLED=true` и ключом — LLM с fallback.

### Вопрос ИИ-агенту по документу

На главной странице у каждой карточки есть кнопка «Спросить ИИ». Агент отвечает
только по выбранному документу: заголовку, реквизитам и извлечённому тексту.
Можно задавать уточняющие вопросы подряд — история диалога передаётся в LLM.

```http
POST /api/v1/documents/{document_id}/ask
Content-Type: application/json
```

```json
{
  "question": "Какие сроки вступления в силу?",
  "history": [
    {"role": "user", "content": "О чём этот документ?"},
    {"role": "assistant", "content": "Документ устанавливает порядок субсидий."}
  ]
}
```

Ответ:

```json
{
  "document_id": "uuid",
  "document_title": "О порядке предоставления субсидий",
  "question": "Какие сроки вступления в силу?",
  "answer": "Документ вступает в силу с 1 января 2027 года.",
  "method": "llm",
  "quotes": ["Постановление вступает в силу с 1 января 2027 года."],
  "suggested_questions": ["Кого касаются субсидии?", "Какой объём финансирования?"]
}
```

Правила:

- агент не выдумывает факты: если ответа нет в тексте, он так и говорит;
- цитаты в `quotes` проверяются на дословное присутствие в документе;
- `method: "llm"` — ответила языковая модель;
- `method: "extractive"` — LLM выключена или недоступна, ответ собран из
  наиболее релевантных фрагментов текста;
- история ограничена 12 сообщениями, вопрос — 1000 символами;
- для сканов без текста агент отвечает по реквизитам и предлагает открыть PDF.

---

## Поиск

```http
GET /api/v1/search?q=жильё&limit=20
```

Параметры:

- `q` — строка от 2 до 500 символов;
- `limit` — 1–100.

Пример:

```bash
curl "http://127.0.0.1:8000/api/v1/search?q=делопроизводство&limit=10" \
  -H "X-API-Token: dev-token"
```

Ответ:

```json
{
  "query": "делопроизводство",
  "total": 2,
  "items": []
}
```

Поиск идёт по названию, номеру, органу, тексту и сводкам.

---

## Генерация проектов актов

Поддерживаются четыре профиля:

| `document_type` | Что это |
|---|---|
| `government_resolution` | Постановление Правительства области |
| `government_order` | Распоряжение Правительства области |
| `governor_decree` | Указ Губернатора |
| `governor_order` | Распоряжение Губернатора |

### Профили и обязательные поля

```http
GET /api/v1/drafts/templates
```

Ответ:

```json
[
  {
    "document_type": "government_resolution",
    "label": "Постановление Правительства Калининградской области",
    "issuer": "Правительство Калининградской области",
    "printed_kind": "ПОСТАНОВЛЕНИЕ",
    "operative_formula": "Правительство Калининградской области постановляет:",
    "number_suffix": "-п",
    "required_fields": [
      "title",
      "clauses",
      "legal_bases",
      "signature_block",
      "executor"
    ]
  }
]
```

### Создать проект

```http
POST /api/v1/drafts
Content-Type: application/json
```

Минимальный запрос:

```json
{
  "document_type": "government_resolution",
  "preamble": "В соответствии с Бюджетным кодексом Российской Федерации",
  "body": "1. Утвердить порядок предоставления субсидий на жильё.",
  "conclusion": "Настоящее постановление вступает в силу со дня опубликования.",
  "executor_name": "Иванов Иван Иванович",
  "executor_phone": "+7 (4012) 00-00-00",
  "signer_position": "Губернатор Калининградской области",
  "signer_name": "И.И. Иванов"
}
```

`preamble`, `body` и `conclusion` — обязательные части документа.

Дополнительные поля:

- `draft_year`;
- `deadline`;
- `title`;
- `executor_department`;
- `attachments_note`;
- `example_text` — текст примера документа, который LLM использует только как образец стиля и структуры.

Каталог проверенных правовых оснований (`infrastructure/rules/legal_basis_acts.json`)
содержит 119 актов: федеральные законы и кодексы, законы и постановления
Калининградской области, решения Городского Совета депутатов Калининграда,
включая областной и городской бюджеты. В промпт LLM передаются только top-20
найденных актов и не более 16 000 символов текста проекта, поэтому рост
каталога не переполняет контекст.

### Пример документа

```http
POST /api/v1/drafts/example
Content-Type: multipart/form-data
```

```bash
curl -X POST http://127.0.0.1:8000/api/v1/drafts/example \
  -H "X-API-Token: dev-token" \
  -F "file=@example.docx"
```

Поддерживаются PDF, DOCX, TXT и MD. Ответ содержит `filename`, `text` и `chars`.
Полученный текст можно передать в поле `example_text` при создании проекта.

### Пример запроса

```bash
curl -X POST http://127.0.0.1:8000/api/v1/drafts \
  -H "X-API-Token: dev-token" \
  -H "Content-Type: application/json" \
  -d '{
    "document_type": "government_resolution",
    "preamble": "В соответствии с Бюджетным кодексом Российской Федерации",
    "body": "1. Утвердить порядок предоставления субсидий на жильё.",
    "conclusion": "Настоящее постановление вступает в силу со дня опубликования.",
    "executor_name": "Иванов Иван Иванович",
    "executor_phone": "+7 (4012) 00-00-00",
    "signer_position": "Губернатор Калининградской области",
    "signer_name": "И.И. Иванов"
  }'
```

Ответ `DraftRead`:

```json
{
  "id": "uuid",
  "document_type": "government_resolution",
  "status": "needs_input",
  "version": 1,
  "title": "...",
  "issuer": "Правительство Калининградской области",
  "payload": {
    "stage": "draft",
    "document_date": null,
    "registration_number": null,
    "place": "Калининград",
    "clauses": [],
    "missing_fields": [],
    "review_flags": []
  },
  "pdf_url": "/api/v1/drafts/{id}/pdf",
  "docx_url": "/api/v1/drafts/{id}/docx",
  "created_at": "...",
  "updated_at": "..."
}
```

Важно:

- `stage` всегда `draft`;
- `document_date` и `registration_number` всегда `null`;
- `place` — `Калининград`;
- неизвестные значения не выдумываются, а попадают в `missing_fields`;
- `review_flags` всегда содержит `LEGAL_REVIEW_REQUIRED`.

Для генерации нужны `LLM_ENABLED=true` и `LLM_API_KEY`. Без них вернётся ошибка генерации.

### Список проектов

```http
GET /api/v1/drafts?limit=20&offset=0
```

Фильтры:

- `document_type`;
- `status`;
- `limit`, `offset`.

### Получить проект

```http
GET /api/v1/drafts/{draft_id}
```

### Доработать по инструкции

```http
PATCH /api/v1/drafts/{draft_id}
Content-Type: application/json
```

```json
{
  "instruction": "Заменить срок исполнения на 30 дней и добавить пункт о контроле"
}
```

LLM обновляет JSON, версия увеличивается, PDF пересобирается.

### Ответить на вопросы

```http
POST /api/v1/drafts/{draft_id}/answers
Content-Type: application/json
```

```json
{
  "answers": {
    "/title": "Об утверждении порядка предоставления субсидий",
    "/clauses/0/text": "Утвердить порядок согласно приложению.",
    "/executor": "Петров Пётр Петрович, +7 (4012) 11-22-33"
  }
}
```

Ключи — JSON Pointer из `missing_fields`.

### Скачать PDF

```http
GET /api/v1/drafts/{draft_id}/pdf
```

```bash
curl "http://127.0.0.1:8000/api/v1/drafts/{draft_id}/pdf" \
  -H "X-API-Token: dev-token" \
  -o draft.pdf
```

### Скачать Word

```http
GET /api/v1/drafts/{draft_id}/docx
```

```bash
curl "http://127.0.0.1:8000/api/v1/drafts/{draft_id}/docx" \
  -H "X-API-Token: dev-token" \
  -o draft.docx
```

DOCX собирается из того же `DraftDocument`, что и PDF: те же реквизиты,
пункты, подпись, исполнитель и приложения. Формат редактируемый, с теми же
полями A4 и Times New Roman 14 pt.

### Пресс-релиз по проекту

```http
POST /api/v1/drafts/{draft_id}/press-releases
Content-Type: application/json
```

```json
{
  "tone": "official",
  "instruction": "Сделать акцент на поддержке бизнеса"
}
```

Тона: `official` и `social`. Релиз хранится отдельно от юридического JSON;
если проект доработан, старый релиз помечается `is_stale`.

### UI генерации

```text
http://127.0.0.1:8000/api/v1/drafts/ui
```

---

## Метрики и health

```http
GET /health
```

```json
{"status": "ok"}
```

```http
GET /ready
```

Проверяет БД:

```json
{"status": "ready"}
```

---

## Проверка PDF: как пользоваться

1. Открыть http://127.0.0.1:8000/api/v1/checks/ui
2. Ввести токен `dev-token`.
3. Выбрать PDF-файл.
4. Нажать «Проверить».
5. Дождаться отчёта.

На экране будет:

- статус проверки;
- структурированная сводка по документу в шаблоне парсера;
- общий score и подоценки;
- тип акта и качество парсинга;
- находки с фильтром по severity;
- цитаты, страницы и ссылки на нормы;
- рекомендации;
- кнопка «Исправить с ИИ» и список правок «было / предлагается»;
- кнопка «Скачать исправленную версию (.docx)»;
- границы проверки;
- кнопка «Скачать JSON».

### Что происходит внутри

```text
PDF
→ извлечение текста по страницам
→ OCR, если текстовый слой отсутствует или нечитаем
→ оценка качества парсинга
→ определение типа акта
→ нормализация в ActDocument
→ проверка структуры и реквизитов
→ проверка по requirements.json
→ лексическая проверка
→ поиск внутренних противоречий
→ проверка внешних ссылок
→ поиск по локальной базе документов
→ смысловая сверка с корпусом норм
→ score и рекомендации
→ структурированная сводка по документу
→ ReviewReport
```

Если PDF не распознан, возвращается статус `blocked` и проверки по тексту не запускаются.

---

## API проверки PDF

### WebSocket-прогресс

```text
ws://127.0.0.1:8000/api/v1/checks/ws?token=dev-token&filename=document.pdf
```

1. Подключиться к WebSocket.
2. Отправить PDF одним бинарным сообщением.
3. Получать события:

```json
{"stage": "start", "percent": 0, "message": "Загрузка PDF"}
{"stage": "parsed", "percent": 25, "message": "PDF распознан"}
{"stage": "structure", "percent": 40, "message": "Проверка структуры"}
{"stage": "references", "percent": 80, "message": "Проверка ссылок"}
{"stage": "local_documents", "percent": 85, "message": "Поиск по локальной базе"}
{"stage": "done", "percent": 100, "message": "Проверка завершена", "report": {}}
```

При ошибке:

```json
{"stage": "error", "percent": 100, "message": "Текст ошибки", "error": "Текст ошибки"}
```

Токен передаётся query-параметром, потому что браузерный WebSocket не умеет произвольные заголовки. После `done` отчёт сохраняется в PostgreSQL, и его можно получить через `GET /api/v1/checks/{review_id}`. Отчёт переживает перезапуск приложения.

UI использует WebSocket автоматически. Если WebSocket недоступен, фронт откатывается на обычный `POST /api/v1/checks`.

### Загрузить PDF

```bash
curl -X POST http://127.0.0.1:8000/api/v1/checks \
  -H "X-API-Token: dev-token" \
  -F "file=@document.pdf"
```

PowerShell:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/v1/checks `
  -H "X-API-Token: dev-token" `
  -F "file=@document.pdf"
```

### Получить отчёт

```bash
curl http://127.0.0.1:8000/api/v1/checks/{review_id} \
  -H "X-API-Token: dev-token"
```

### Скачать JSON

```bash
curl http://127.0.0.1:8000/api/v1/checks/{review_id}/json \
  -H "X-API-Token: dev-token" \
  -o review.json
```

### Исправить с ИИ

```http
POST /api/v1/checks/{review_id}/fix
Content-Type: application/json
```

```json
{"instruction": "Сделай формулировки короче и официальнее"}
```

Ответ — план правок: для каждой правки возвращаются `original`,
`suggested`, `explanation` и `requires_legal_review`. Если ИИ не может
безопасно предложить текст, `suggested` остаётся `null`. В UI такой вариант
можно вписать вручную в поле под находкой и затем скачать DOCX.

### Скачать исправленную версию

```http
POST /api/v1/checks/{review_id}/fix/apply
Content-Type: application/json
```

```json
{
  "items": [
    {
      "id": "FIX-001",
      "title": "Единый срок отчётности",
      "original": "Отчёт предоставляется ежеквартально.",
      "suggested": "Отчёт предоставляется ежемесячно.",
      "requires_legal_review": true
    }
  ]
}
```

Ответ — `application/vnd.openxmlformats-officedocument.wordprocessingml.document`.
В DOCX попадают текст оригинала с применёнными правками и журнал правок.
Для скачивания нужен сохранённый оригинал PDF: новые проверки сохраняют его
автоматически, старые проверки нужно загрузить повторно.

### История проверок

```http
GET /api/v1/checks?limit=20&offset=0&status=needs_work&approval=pending
```

Ответ содержит `items`, `total`, `limit`, `offset` и `retention_days`.
В UI проверки история показывается отдельным блоком с фильтрами по решению.

### Подтвердить или отклонить

```http
PATCH /api/v1/checks/{review_id}/approval
Content-Type: application/json
```

```json
{
  "status": "approved",
  "comment": "Проверено юристом"
}
```

Допустимые статусы: `pending`, `approved`, `rejected`. Сохраняются автор
решения и время.

### Срок хранения

Отчёты проверок и сгенерированные черновики автоматически удаляются по
расписанию. Настройки:

```text
RETENTION_ENABLED=true
REVIEW_RETENTION_DAYS=90
DRAFT_RETENTION_DAYS=90
RETENTION_CHECK_INTERVAL_SECONDS=86400
```

Вместе с черновиком удаляется его PDF-файл.

### Структура `ReviewReport`

```json
{
  "schema_version": "0.1.0",
  "review_id": "uuid",
  "created_at": "2026-12-03T12:00:00Z",
  "status": "blocked | needs_work | ready_for_review",
  "summary": "...",
  "document_summary": {
    "short_summary": "...",
    "detailed_summary": "## О документе\n...\n\n## Суть\n...",
    "sections": [
      {"key": "about", "title": "О документе", "text": "..."},
      {"key": "essence", "title": "Суть", "text": "..."},
      {"key": "affected", "title": "Кого касается", "text": "..."},
      {"key": "terms_and_amounts", "title": "Сроки и суммы", "text": "..."},
      {
        "key": "attention",
        "title": "На что обратить внимание",
        "text": "..."
      }
    ],
    "method": "heuristic"
  },
  "document": {
    "document_type": "government_resolution",
    "type_confidence": 0.94,
    "metadata": {},
    "parse_quality": {},
    "units_total": 12
  },
  "scores": {
    "overall": 74,
    "structure": 30,
    "completeness": 60,
    "language": 100,
    "consistency": 100,
    "external_compliance": 100
  },
  "counts": {
    "critical": 0,
    "major": 7,
    "minor": 0,
    "info": 2,
    "total": 9
  },
  "findings": [],
  "references": [],
  "local_documents": [],
  "recommendations": [],
  "coverage": {}
}
```

### Сводка по документу

В отчёте есть `document_summary` — та же структура, что используется в модуле
парсера:

- `short_summary` — 1–2 предложения;
- `detailed_summary` — текст с разделами `##`;
- `sections` — те же разделы структурой для фронта;
- `method` — `heuristic` или `llm`.

Разделы фиксированные:

```text
## О документе
## Суть
## Кого касается
## Сроки и суммы
## На что обратить внимание
```

Сводка строится после проверок, чтобы в «На что обратить внимание» попали
находки и ограничения распознавания. Сейчас используется детерминированный
режим `heuristic`; структура готова к подключению LLM без изменения контракта.

### Рекомендации

Одинаковые рекомендации не дублируются. Они группируются по действию:

- `finding_ids` — все находки, которые привели к рекомендации;
- `targets` — все места в документе;
- `target` — те же места одной строкой для обратной совместимости.

Если один и тот же совет относится к нескольким пунктам, в отчёте будет одна рекомендация, а не несколько одинаковых.

Находки с `severity: "info"` в рекомендации не попадают. Они остаются в списке `findings`, но не создают действий: это информационные пометки, а не задачи.

Текст рекомендаций переписывает LLM:
- `action` — что сделать, человеческим деловым языком;
- `rationale` — почему это важно и на что обратить внимание.

Если LLM недоступна или вернула невалидный JSON, остаётся технический текст `RecommendationBuilder`. Структура рекомендации при этом не меняется: `id`, `priority`, `targets`, `finding_ids` сохраняются.

### Важные поля находки

```json
{
  "id": "K-001",
  "category": "internal_contradiction",
  "type": "date_conflict",
  "severity": "critical",
  "title": "Разные даты вступления в силу",
  "evidence": [
    {
      "source": "document",
      "unit_id": "unit-1",
      "page_from": 2,
      "quote": "...",
      "path": "/clauses/0"
    },
    {
      "source": "external_act",
      "act_title": "...",
      "act_number": "61",
      "act_article": "п. 5",
      "act_date": "2017-02-16",
      "act_edition": null,
      "source_url": null,
      "quote": "..."
    }
  ],
  "explanation": "...",
  "recommendation": "...",
  "confidence": 0.9,
  "requires_legal_review": true
}
```

Правило проекта: **нет цитаты и места — нет находки**.

### Ссылки на документы

В `ReviewReport` есть отдельный список `references` — все внешние акты, на которые ссылается проверяемый документ.

Каждая ссылка проверяется на `publication.pravo.gov.ru`. Дополнительно
выполняется поиск по локальной базе `documents`: по номеру и дате, а если
реквизитов не хватает — по названию. Локальные совпадения попадают в
`local_matches` ссылки, но не подменяют официальную проверку портала.
Если на портале акт не найден, а в локальной базе найден, добавляется
информационная находка `REFERENCE_LOCAL_ONLY`.

Отдельно `local_documents` содержит до трёх похожих актов из локальной базы,
найденных по названию проверяемого документа. Это подсказка для юриста, а не
юридическое заключение.

Дополнительно ссылки отправляются в LLM одним batch-запросом. LLM возвращает статус, актуальность, редакцию и источник, но только в формате строгого JSON.

Пример:

```json
{
  "id": "REF-001",
  "act_type": "Федеральный закон",
  "number": "149-ФЗ",
  "date": "2006-07-27",
  "date_text": "27 июля 2006 года",
  "title": "Об информации, информационных технологиях и о защите информации",
  "issuer": null,
  "found_in_registry": true,
  "status": "active",
  "actual": true,
  "edition": "ред. от 08.08.2024",
  "notes": "Найдено на publication.pravo.gov.ru. Статус подтверждён источником.",
  "official_url": "https://publication.pravo.gov.ru/document/0001200607270014",
  "official_url_kind": "publication",
  "source": "publication.pravo.gov.ru",
  "source_type": "official",
  "confidence": 0.95,
  "unit_id": "unit-12",
  "path": "/preamble",
  "page_from": 1,
  "quote": "...",
  "local_matches": [
    {
      "document_id": "uuid",
      "external_id": "3900200607270014",
      "source": "pravo.gov.ru",
      "doc_type": "Федеральный закон",
      "title": "Об информации, информационных технологиях и о защите информации",
      "number": "149-ФЗ",
      "document_date": "2006-07-27",
      "publish_date": "2006-07-27",
      "authority": "Государственная Дума",
      "region": null,
      "url": "https://publication.pravo.gov.ru/document/0001200607270014",
      "match_kind": "number",
      "score": 1.0
    }
  ]
}
```

Поля:

- `found_in_registry` — историческое имя; означает «найдено на внешнем источнике»;
- `status` — `active`, `repealed` или `unknown`;
- `actual` — `true`, `false` или `null`;
- `edition` — редакция, если подтверждена;
- `source_type` — `official`, `commercial`, `llm_inference` или `none`;
- `confidence` — уверенность 0–1;
- `official_url` — карточка документа, если найден, иначе официальный поиск;
- `local_matches` — совпадения в локальной базе `documents` (номер, дата, название).

### Batch-обогащение через LLM

```text
все уникальные ссылки
→ внешний lookup на publication.pravo.gov.ru
→ один batch-запрос в LLM
→ JSON со статусом, актуальностью, редакцией и источником
→ merger: данные источника важнее ответа LLM
```

Правила:

- LLM не должна выдумывать URL;
- `source_url` принимается только из переданного batch;
- если статус взят из знаний модели, ставится `source_type: "llm_inference"` и `confidence` не выше `0.7`;
- если источник не подтверждает статус — `unknown`;
- если редакция неизвестна — `edition: null`, `actual: null`;
- результат не является юридическим заключением.

Важно: `publication.pravo.gov.ru` не содержит все исторические акты. Для старых законов (например, 1993, 2006, 2009) портал может вернуть 0 результатов. В этом случае LLM может дать предположение с `source_type: "llm_inference"`, но оно требует проверки по другому официальному источнику.

Extractor извлекает:

- полные ссылки вида «акт от даты № номер»;
- неполные ссылки вида «Федеральный закон «...»» без даты и номера.

Повторные упоминания одного и того же акта схлопываются в одну запись. Для неполной ссылки проверка выдаёт `REFERENCE_INCOMPLETE`.

Если акт не найден на портале, в отчёте будет:

```text
не найдено
На publication.pravo.gov.ru не найдено.
Проверить по другому официальному источнику.
```

При этом LLM всё равно может вернуть предполагаемый статус — он будет помечен как `llm_inference` и не будет считаться подтверждённым.

В UI есть блок «Ссылки на документы» с отметкой «найдено / не найдено», статусом, актуальностью, источником и ссылкой на официальный ресурс.

---

## Минимальный фронт

Фронт — обычная статика без сборки. Живёт здесь:

```text
src/docflow_agent/static/
├── review.html   # экран проверки PDF
├── review.js     # загрузка PDF и рендер отчёта
├── review.css    # стили экрана
├── index.html    # список документов и ИИ-чат по документу
├── app.js
├── drafts.html   # экран генерации проектов
├── drafts.js
└── styles.css    # общие стили
```

Стек:

- чистый HTML;
- CSS;
- vanilla JavaScript;
- `fetch`;
- без npm, React и сборки.

### Как менять фронт

1. Отредактировать файлы в `src/docflow_agent/static/`.
2. Перезапустить API или просто обновить страницу — статика отдаётся напрямую.
3. Проверить в браузере:
   - http://127.0.0.1:8000/api/v1/checks/ui
   - http://127.0.0.1:8000/

### Как фронт общается с API

Загрузка:

```js
const formData = new FormData();
formData.append("file", file);

const response = await fetch("/api/v1/checks", {
  method: "POST",
  headers: { "X-API-Token": token },
  body: formData,
});

const report = await response.json();
```

Токен хранится в `localStorage` под ключом `docflow_token`.

### Что нельзя ломать

- `POST /api/v1/checks` принимает multipart-поле `file`;
- токен передаётся в `X-API-Token`;
- отчёт рендерится из `ReviewReport`, без дополнительных запросов;
- severity: `critical`, `major`, `minor`, `info`;
- статусы: `blocked`, `needs_work`, `ready_for_review`.

---

## Архитектура

```text
src/
├── main.py
└── docflow_agent/
    ├── api/            # FastAPI-роутеры
    ├── core/           # конфиг, DI, исключения, планировщик
    ├── domain/         # бизнес-логика и use cases
    ├── infrastructure/ # БД, LLM, парсинг, правила, хранилище
    ├── schemas/        # Pydantic-схемы
    └── static/         # минимальный фронт
```

Слои:

- **API** — только HTTP, валидация входа и вызов use case.
- **Domain** — проверки, скоринг, рекомендации, правила.
- **Infrastructure** — PDF/OCR, LLM, PostgreSQL, JSON-каталоги.
- **Schemas** — контракты между слоями и API.

DI — Dishka. Бизнес-логика не создаёт инфраструктурные объекты руками.

---

## Основные проверки

### Структура и реквизиты

Коды находок:

```text
TYPE_NOT_DETECTED
KIND_MISMATCH
ISSUER_MISMATCH
TITLE_MISSING
TITLE_TRAILING_PERIOD
PLACE_MISMATCH
CLAUSES_MISSING
CLAUSE_NUMBER_GAP
CLAUSE_NUMBER_DUPLICATE
SUBCLAUSE_WITHOUT_PARENT
ATTACHMENT_MISSING
INTERNAL_REFERENCE_MISSING
SIGNATURE_MISSING
EXECUTOR_NOT_FOUND
```

### Требования `requirements.json`

Проверяются R01–R16. Часть требований автоматическая, часть — `manual`:

- R01–R04, R06, R07, R08, R09 — автоматически или полуавтоматически;
- R05, R10–R16 — вручную: правовые основания, сроки, согласование, вёрстка.

Workflow и вёрстка не считаются текстовыми ошибками документа.

### Лексика

```text
TYPO_SUSPECTED
GRAMMAR_SUSPECTED
STYLE_VAGUE
TERMINOLOGY_INCONSISTENT
ABBREVIATION_WITHOUT_DEFINITION
OCR_ARTIFACT
QUOTES_UNBALANCED
PARENTHESES_UNBALANCED
```

Для OCR-документов шумные срабатывания помечаются как `OCR_ARTIFACT` и не роняют языковую оценку.

### Внутренние противоречия

```text
DEADLINE_CONFLICT
PERIODICITY_CONFLICT
VALUE_CONFLICT
DATE_CONFLICT
MODALITY_CONFLICT
DEFINITION_CONFLICT
```

Сначала генерируются кандидаты по формальным признакам, затем LLM-судья проверяет пару утверждений. Если LLM недоступна, работает эвристический fallback.

### Внешние ссылки

```text
REFERENCE_NOT_FOUND       info
REFERENCE_NOT_VERIFIED    info
REFERENCE_INCOMPLETE      minor
```

Проверка идёт через API `publication.pravo.gov.ru`:

- `Number` + `NumberSearchType=0` — точный номер;
- `DocumentDateFrom` / `DocumentDateTo` — дата;
- `Name` — название.

Если документ найден — в отчёт попадает официальная карточка:

```text
https://publication.pravo.gov.ru/document/{eoNumber}
```

Если не найден:

```text
На publication.pravo.gov.ru не найдено.
Ссылка на официальный поиск.
```

Статус и актуальность дополнительно запрашиваются у LLM одним batch-запросом. Ответ LLM имеет `source_type`:

- `official` — подтверждено официальным источником;
- `commercial` — коммерческой правовой базой;
- `llm_inference` — предположение модели, требует проверки;
- `none` — источник не указан.

LLM не может подставить произвольный URL: `source_url` принимается только из переданного batch. Если статус не подтверждён — `unknown`.

### Смысловая сверка

Корпус норм лежит в:

```text
src/docflow_agent/infrastructure/rules/norm_corpus.json
```

Корпус v0 — небольшой набор норм постановления № 61. Это не вся правовая система. Результат формулируется как «возможное противоречие» и требует проверки юристом.

---

## Конфигурация

Основные настройки — в `env/docflow-agent.env.example`.

Ключевые переменные:

```env
API_TOKEN=change-me
DATABASE_URL=postgresql+asyncpg://docflow:docflow@localhost:5434/docflow_fts
OCR_ENABLED=true
OCR_LANG=rus+eng
OCR_DPI=200
OCR_MAX_PAGES=0
LLM_ENABLED=false
LLM_BASE_URL=https://api.deepseek.com
LLM_API_KEY=change-me
LLM_MODEL=deepseek-flash
QA_MAX_TEXT_CHARS=60000
```

Для локального запуска `run_local.ps1` сам выставляет `API_TOKEN=dev-token` и параметры PostgreSQL.

LLM нужна для:

- генерации проектов актов;
- LLM-судей по противоречиям;
- смысловой сверки с внешними нормами.

Без LLM проект работает в эвристическом режиме.

---

## Тесты

```powershell
cd C:\path\to\docflow-agent
.\.venv\Scripts\python -m pytest -q
```

Линтер:

```powershell
.\.venv\Scripts\python -m ruff check src tests
```

Ожидаемый результат текущей версии:

```text
339 passed
ruff: All checks passed
```

---

## Ограничения текущей версии

- корпус внешней сверки v0 маленький;
- автоправки документа не выполняются, только рекомендации;
- LLM-судьи не являются юридическим заключением;
- OCR может ошибаться на плохих сканах;
- нет авторизации ролей, только общий API-токен.

---

## Частые проблемы

### PowerShell не запускает `run_local.ps1`

Используй:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run_local.ps1
```

### Порт 8000 занят

Найти процесс:

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen
```

Остановить:

```powershell
Stop-Process -Id <PID> -Force
```

### `python-multipart` не установлен

```powershell
.\.venv\Scripts\pip install "python-multipart>=0.0.9,<1.0"
```

### OCR не работает

Проверить:

```powershell
.\.venv\Scripts\python -c "import pytesseract; print(pytesseract.get_tesseract_version())"
```

На Windows также используется встроенный Windows OCR.

### Git `&` в cmd.exe

Если ты в `cmd.exe`, не используй PowerShell-синтаксис:

```bat
"C:\Program Files\Git\cmd\git.exe" push -u origin main
```

---

## Для разработчика или агента

Перед изменениями прочитай `AGENT.md` — там зафиксированы структура проекта, правила слоёв, DI, тестирования и ограничения.

Коротко:

- не менять top-level структуру без согласования;
- один класс — один файл;
- Pydantic вместо dataclass;
- без `Protocol` и абстрактных портов;
- все публичные функции и методы с type hints;
- бизнес-логика не создаёт инфраструктуру;
- каждый сценарий проверять тестами.

Быстрая проверка после изменений:

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m ruff check src tests
```

---

## Лицензия и статус

Учебный/хакатонный проект. Не является официальным юридическим сервисом и не заменяет проверку специалистом.
