"""
FastAPI приложение для RAG на технической документации завода.
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.pipeline import Pipeline, QuestionRequest, QuestionResponse


app = FastAPI(
    title="TechDocRAG — AI-ассистент для инженеров",
    description="Отвечает на вопросы по регламентам, ГОСТам, инструкциям производственного предприятия",
    version="1.0.0"
)

pipeline = Pipeline()


@app.get("/")
def root():
    """Корневой endpoint."""
    return {
        "service": "TechDocRAG",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs"
    }


@app.get("/health")
def health():
    """Проверка здоровья."""
    return {"status": "healthy"}


@app.post("/ask", response_model=QuestionResponse)
def ask_question(request: QuestionRequest):
    """Задать вопрос техническому ассистенту."""
    try:
        result = pipeline.process(request.question, mode=request.mode)
        return QuestionResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/stats")
def stats():
    """Статистика базы знаний."""
    return pipeline.kb.get_stats()


@app.get("/search")
def search_docs(query: str, mode: str = "hybrid_rerank", n_results: int = 3):
    """Прямой поиск в базе знаний (без LLM)."""
    docs = pipeline.kb.smart_search(query=query, n_results=n_results, mode=mode)
    return {"query": query, "mode": mode, "results": docs}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)