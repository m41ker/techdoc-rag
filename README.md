# 🏭 TechDocRAG

**AI-ассистент для инженеров производственных предприятий**

Отвечает на вопросы по регламентам, ГОСТам, инструкциям за секунды.

![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green)
![Docker](https://img.shields.io/badge/Docker-ready-blue)
![RAG](https://img.shields.io/badge/RAG-ChromaDB-orange)
![LLM](https://img.shields.io/badge/LLM-YandexGPT-red)

---

## 🎯 Что решает

Инженеры на производстве тратят **часы** на поиск информации в регламентах, ГОСТах, инструкциях по оборудованию. TechDocRAG находит нужный ответ за **2 секунды** с указанием источника.

### Примеры вопросов:
- "Какой момент затяжки болтов М16 на насосе Н-101?"
- "Какие СИЗ нужны для сварочных работ?"
- "Что делать при аварии на насосе?"
- "Какой ГОСТ на сварку трубопроводов?"

---

## 🧠 Архитектура

    Вопрос инженера → RAG-поиск в ChromaDB → YandexGPT → Ответ со ссылкой на источник

### 4 режима поиска:

| Режим | Метод | Когда использовать |
|-------|-------|--------------------|
| **simple** | Векторный поиск | Быстрый базовый поиск |
| **hybrid** | Поиск по категориям | Структурированная БЗ |
| **rerank** | Вектор + cross-encoder | Максимальная точность |
| **hybrid_rerank** | Гибрид + rerank | **Production** |

> 💡 Reranker опционален. Без него система работает в режиме hybrid search (graceful degradation).

---

## 🚀 Быстрый старт

### Локальный запуск

    # 1. Создать venv
    python -m venv venv
    venv\Scripts\activate

    # 2. Установить зависимости
    pip install -r requirements.txt

    # 3. Настроить ключи API
    cp .env.example .env
    # Заполнить YANDEX_API_KEY и YANDEX_FOLDER_ID

    # 4. Загрузить документы
    python scripts/ingest_documents.py

    # 5. Запустить API
    python -m uvicorn app.main:app --reload

Открой: http://localhost:8000/docs

### Docker

    docker compose up -d

---

## 📡 API

### POST /ask

Запрос:

    {
      "question": "Какой момент затяжки болтов М16?",
      "mode": "hybrid_rerank"
    }

Ответ:

    {
      "answer": "Момент затяжки болтов М16 класса прочности 8.8 составляет 200 Н·м...",
      "sources": ["pump_n101_manual.md"],
      "confidence": 0.85,
      "mode": "hybrid_rerank"
    }

### Другие endpoint'ы

| Метод | Путь | Описание |
|-------|------|----------|
| GET | / | Статус сервиса |
| GET | /health | Healthcheck |
| POST | /ask | Задать вопрос |
| GET | /stats | Статистика БЗ |
| GET | /search | Прямой поиск (без LLM) |

---

## 📁 Структура базы знаний

    knowledge_base/documents/
    ├── safety_regulations.md      # Охрана труда
    ├── pump_n101_manual.md        # Инструкции по оборудованию
    ├── gost_welding_5264.md       # ГОСТ на сварку
    └── emergency_procedures.md    # Аварийные процедуры

Категории автоопределяются по имени файла.

---

## 🛠️ Технологии

| Компонент | Технология |
|-----------|------------|
| Язык | Python 3.12 |
| API | FastAPI + Uvicorn |
| Валидация | Pydantic v2 |
| Векторная БД | ChromaDB |
| LLM | YandexGPT (yandexgpt-lite) |
| Reranker | sentence-transformers (опционально) |
| Деплой | Docker + Docker Compose |

---

## 🎓 Ключевые решения

### Graceful degradation
Система не падает при отсутствии компонентов:
- Нет sentence-transformers → работает без reranking
- Сетевая ошибка LLM → retry с backoff
- Нет данных в БЗ → честный ответ "не знаю"

### Защита от галлюцинаций
1. Промпт — явная инструкция "не выдумывай"
2. Pydantic — строгая валидация схемы
3. Источники — каждый ответ со ссылкой на документ

---

## 📊 Метрики

| Метрика | Значение |
|---------|----------|
| Время ответа | ~2 сек |
| Режимов поиска | 4 |
| Graceful degradation | ✅ |
| Docker-ready | ✅ |

---

## 👤 Автор

**Mikhail Ignatov** — AI-инженер, автоматизация бизнес-процессов

- 📧 Email: ai-mikhail.pro@yandex.ru
- 💼 GitHub: [github.com/M41ker](https://github.com/M41ker)

---

## 📝 Лицензия

MIT