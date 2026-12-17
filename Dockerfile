FROM python:3.12-slim

LABEL maintainer="Mikhail Ignatov <ai-mikhail.pro@yandex.ru>"
LABEL description="TechDocRAG — AI-ассистент для инженеров производственных предприятий"

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PIP_NO_CACHE_DIR=1
ENV PIP_DISABLE_PIP_VERSION_CHECK=1
ENV PIP_ROOT_USER_ACTION=ignore

WORKDIR /app

# Системные зависимости
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Зависимости Python
COPY requirements-docker.txt requirements.txt
RUN pip install --upgrade pip && \
    pip install -r requirements.txt

# Код проекта
COPY . .

# Создаём папки
RUN mkdir -p knowledge_base/chroma_db \
         knowledge_base/documents

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]