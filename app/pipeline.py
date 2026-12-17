"""
Pipeline: обработка вопросов инженеров с RAG.
"""

import logging
import json
import re
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field
from app.knowledge_base import KnowledgeBase
from app.llm_client import YandexGPTClient


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class QuestionRequest(BaseModel):
    """Запрос на обработку вопроса."""
    question: str
    mode: str = "hybrid"


class QuestionResponse(BaseModel):
    """Ответ на вопрос."""
    answer: str
    sources: list
    confidence: float
    mode: str


RAG_PROMPT = """Ты — технический ассистент на производственном предприятии.
Отвечай на вопросы инженеров ТОЛЬКО на основе предоставленной технической документации.

=== ВАЖНЫЕ ПРАВИЛА ===
1. Внимательно читай ЗАГОЛОВОК РАЗДЕЛА каждого чанка — он указывает контекст.
2. Если вопрос про СИЗ для конкретного вида работ (сварка, высота, химикаты) — 
   используй ТОЛЬКО раздел "Обязательные СИЗ" из safety_regulations.md.
3. НЕ путай СИЗ для разных видов работ! СИЗ для сварки ≠ СИЗ для насоса.
4. Если в документации нет ответа — так и скажи.

=== ПРИМЕРЫ ПРАВИЛЬНЫХ ОТВЕТОВ ===

Вопрос: "Какие СИЗ нужны для сварочных работ?"
Правильный ответ: "Для сварочных работ обязательны: сварочная маска, краги, спецодежда из огнестойкой ткани, ботинки с металлическим подноском."
Источник: safety_regulations.md → раздел "Обязательные СИЗ"

Вопрос: "Какие СИЗ нужны при обслуживании насоса?"
Правильный ответ: "При обслуживании насоса Н-101 обязательны: каска, очки, перчатки х/б, х/б костюм, ботинки с подноском, нитриловые перчатки."
Источник: pump_n101_manual.md → раздел "Средства индивидуальной защиты"

=== ТЕХНИЧЕСКАЯ ДОКУМЕНТАЦИЯ ===
{context}

=== ВОПРОС ИНЖЕНЕРА ===
{question}

=== ЗАДАЧА ===
Дай точный ответ на вопрос. Используй только факты из документации.
Сначала определи, к какому виду работ относится вопрос, потом найди соответствующий раздел.

Формат ответа:
Ответ: [твой ответ]
Источники: [названия документов через запятую]
Уверенность: [0.0-1.0]
"""


class Pipeline:
    """Пайплайн обработки вопросов с RAG."""

    def __init__(
        self,
        kb_directory: str = "knowledge_base/chroma_db",
        llm_client: Optional[YandexGPTClient] = None
    ):
        self.kb = KnowledgeBase(persist_directory=kb_directory)
        self.llm_client = llm_client or YandexGPTClient()

        logger.info(f"🔧 Pipeline инициализирован")
        logger.info(f"   Чанков в БЗ: {self.kb.collection.count()}")

    def process(self, question: str, mode: str = "hybrid") -> Dict[str, Any]:
        """Обрабатывает вопрос инженера."""
        logger.info(f"❓ Вопрос: {question[:50]}...")

        # 1. Поиск контекста в БЗ
        docs = self.kb.smart_search(query=question, n_results=8, mode=mode)

        if not docs:
            return {
                "answer": "В базе знаний нет документов по этому вопросу.",
                "sources": [],
                "confidence": 0.0,
                "mode": mode
            }

        # 2. Формирование контекста из найденных чанков
        context_parts = []
        sources = []

        for doc in docs:
            source = doc["metadata"].get("source", "unknown")
            category = doc["metadata"].get("category", "unknown")
            section = doc["metadata"].get("section", "")
            text = doc["text"][:1500]

            if section:
                context_parts.append(f"[{source} → раздел \"{section}\"]:\n{text}")
            else:
                context_parts.append(f"[{source}] (категория: {category}):\n{text}")

            # Собираем уникальные источники
            if source not in sources:
                sources.append(source)

        context = "\n\n---\n\n".join(context_parts)

        # 3. Формирование промпта
        prompt = RAG_PROMPT.format(context=context, question=question)

        # 4. Вызов LLM
        try:
            llm_response = self.llm_client.generate(
                prompt=prompt,
                system_prompt="Ты — технический ассистент на производстве. Отвечай точно и по делу.",
                temperature=0.2,
                max_tokens=500
            )
        except Exception as e:
            logger.error(f"❌ Ошибка LLM: {e}")
            llm_response = f"Ошибка при обращении к LLM: {e}"

        # 5. Парсинг ответа
        answer, _, confidence = self._parse_response(llm_response)

        return {
            "answer": answer,
            "sources": sources,
            "confidence": confidence,
            "mode": mode
        }

    def _parse_response(self, response: str) -> tuple:
        """Парсит ответ LLM (упрощённый, без зависимости от docs)."""
        answer = response.strip()
        confidence = 0.8

        # Извлекаем ответ (если есть маркер "Ответ:")
        answer_match = re.search(
            r"Ответ:\s*(.+?)(?=Источники:|Уверенность:|$)",
            response,
            re.DOTALL
        )
        if answer_match:
            answer = answer_match.group(1).strip()

        # Извлекаем уверенность (если есть маркер "Уверенность:")
        conf_match = re.search(r"Уверенность:\s*([0-9.]+)", response)
        if conf_match:
            try:
                confidence = float(conf_match.group(1))
            except ValueError:
                pass

        return answer, [], confidence


def main():
    """Демонстрация работы пайплайна."""
    print("🏭 Демонстрация RAG на технической документации завода")
    print("=" * 70)

    questions = [
        "Какой момент затяжки болтов М16 на насосе Н-101?",
        "Какие СИЗ нужны для сварочных работ?",
        "Что делать при аварии на насосе?",
        "Какой ГОСТ на сварку трубопроводов?"
    ]

    pipeline = Pipeline()

    for i, question in enumerate(questions, 1):
        print(f"\n{'─'*70}")
        print(f"❓ Вопрос #{i}: {question}")
        print(f"{'─'*70}")

        result = pipeline.process(question)

        print(f"\n✅ Ответ: {result['answer'][:200]}")
        print(f"📚 Источники: {', '.join(result['sources'])}")
        print(f"🎯 Уверенность: {result['confidence']:.2f}")


if __name__ == "__main__":
    main()