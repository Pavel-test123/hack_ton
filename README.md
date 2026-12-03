# DocFlow Agent

ИИ-агент для внутреннего документооборота Правительства Калининградской области.

Проект закрывает три сценария:

1. **Парсинг и поиск документов** — загрузка правовых актов с официальных источников, хранение PDF, извлечение текста, OCR сканов, полнотекстовый поиск.
2. **Генерация проектов актов** — четыре профиля актов, JSON по шаблону, проверка, PDF-вёрстка и доработка по инструкции.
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
cd C:\Users\Bunshe\Desktop\Хакатон\docflow-agent
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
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
| Проверка PDF | http://127.0.0.1:8000/api/v1/checks/ui |
| Документы | http://127.0.0.1:8000/ |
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

## Проверка PDF: как пользоваться

1. Открыть http://127.0.0.1:8000/api/v1/checks/ui
2. Ввести токен `dev-token`.
3. Выбрать PDF-файл.
4. Нажать «Проверить».
5. Дождаться отчёта.

На экране будет:

- статус проверки;
- общий score и подоценки;
- тип акта и качество парсинга;
- находки с фильтром по severity;
- цитаты, страницы и ссылки на нормы;
- рекомендации;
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
→ смысловая сверка с корпусом норм
→ score и рекомендации
→ ReviewReport
```

Если PDF не распознан, возвращается статус `blocked` и проверки по тексту не запускаются.

---

## API проверки PDF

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

### Структура `ReviewReport`

```json
{
  "schema_version": "0.1.0",
  "review_id": "uuid",
  "created_at": "2026-12-03T12:00:00Z",
  "status": "blocked | needs_work | ready_for_review",
  "summary": "...",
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
  "recommendations": [],
  "coverage": {}
}
```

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

---

## Минимальный фронт

Фронт — обычная статика без сборки. Живёт здесь:

```text
src/docflow_agent/static/
├── review.html   # экран проверки PDF
├── review.js     # загрузка PDF и рендер отчёта
├── review.css    # стили экрана
├── index.html    # список документов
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
REFERENCE_NOT_FOUND
REFERENCE_REPEALED
REFERENCE_OUTDATED
REFERENCE_NOT_YET_ACTIVE
REFERENCE_DETAILS_MISMATCH
REFERENCE_INCOMPLETE
REFERENCE_NOT_VERIFIED
```

Реестр актов лежит в:

```text
src/docflow_agent/infrastructure/rules/acts.json
```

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
cd C:\Users\Bunshe\Desktop\Хакатон\docflow-agent
.\.venv\Scripts\python -m pytest -q
```

Линтер:

```powershell
.\.venv\Scripts\python -m ruff check src tests
```

Ожидаемый результат текущей версии:

```text
144 passed
ruff: All checks passed
```

---

## Ограничения текущей версии

- корпус внешней сверки v0 маленький;
- отчёты проверки хранятся in-memory и теряются после перезапуска;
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
