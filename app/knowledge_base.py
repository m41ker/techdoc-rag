"""
Knowledge Base: векторная база знаний для технической документации завода.
Поддерживает чанкинг по разделам markdown, поиск по категориям,
опциональный reranking с graceful degradation.
"""

import logging
import re
from pathlib import Path
from typing import List, Dict, Any, Optional
import chromadb


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Максимальный размер чанка (символов). Секции больше — режутся по абзацам.
MAX_CHUNK_SIZE = 1200
# Минимальный размер чанка. Мелкие секции склеиваются с предыдущей.
MIN_CHUNK_SIZE = 150


def chunk_markdown(text: str, source_name: str) -> List[Dict[str, Any]]:
    """
    Разбивает markdown-документ на смысловые чанки по заголовкам.

    Логика:
    1. Режем по заголовкам ## и ###
    2. Каждая секция = отдельный чанк с названием раздела в метаданных
    3. Слишком большие секции дробятся по абзацам
    4. Слишком мелкие секции склеиваются с предыдущей
    """
    # 1. Разбиваем по заголовкам ## (уровень 2)
    # Ищем позиции всех заголовков уровня 2
    headers = list(re.finditer(r"^##\s+.+$", text, re.MULTILINE))

    if not headers:
        # Нет заголовков — режем по абзацам
        return _split_by_paragraphs(text, source_name, "Документ целиком")

    chunks = []

    # Вводная часть до первого заголовка
    intro = text[:headers[0].start()].strip()
    if len(intro) > MIN_CHUNK_SIZE:
        chunks.append({
            "text": intro,
            "section": "Введение"
        })

    # Секции между заголовками
    for i, match in enumerate(headers):
        start = match.start()
        end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        section_text = text[start:end].strip()
        section_title = match.group(0).lstrip("#").strip()

        if not section_text:
            continue

        # Если секция слишком большая — дробим по абзацам
        if len(section_text) > MAX_CHUNK_SIZE:
            sub_chunks = _split_by_paragraphs(section_text, source_name, section_title)
            for sc in sub_chunks:
                sc["section"] = f"{section_title} (часть {sc.get('part', 1)})"
                chunks.append(sc)
        else:
            chunks.append({
                "text": section_text,
                "section": section_title
            })

    # 2. Склеиваем мелкие чанки с предыдущими
    merged = []
    for chunk in chunks:
        if merged and len(chunk["text"]) < MIN_CHUNK_SIZE:
            merged[-1]["text"] += "\n\n" + chunk["text"]
        else:
            merged.append(chunk)

    # Присваиваем индексы
    for idx, chunk in enumerate(merged):
        chunk["chunk_index"] = idx

    logger.info(
        f"✂️ {source_name}: разбит на {len(merged)} чанков "
        f"(размеры: {[len(c['text']) for c in merged]})"
    )
    return merged


def _split_by_paragraphs(text: str, source_name: str, section: str) -> List[Dict[str, Any]]:
    """Режет текст по абзацам на блоки <= MAX_CHUNK_SIZE."""
    paragraphs = text.split("\n\n")
    chunks = []
    current = ""
    part = 1

    for para in paragraphs:
        if len(current) + len(para) > MAX_CHUNK_SIZE and current:
            chunks.append({"text": current.strip(), "section": section, "part": part})
            current = para
            part += 1
        else:
            current += "\n\n" + para

    if current.strip():
        chunks.append({"text": current.strip(), "section": section, "part": part})

    return chunks


class KnowledgeBase:
    """Векторная база знаний для технической документации."""

    def __init__(
        self,
        persist_directory: str = "knowledge_base/chroma_db",
        collection_name: str = "factory_docs"
    ):
        self.persist_directory = Path(persist_directory)
        self.persist_directory.parent.mkdir(parents=True, exist_ok=True)

        self.chroma_client = chromadb.PersistentClient(
            path=str(self.persist_directory)
        )

        self.collection = self.chroma_client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )

        # Кэш reranker (ленивая загрузка)
        self._reranker = None
        self._reranker_checked = False

        logger.info(f"📚 Knowledge Base инициализирована")
        logger.info(f"   Чанков в БД: {self.collection.count()}")

    def add_document(
        self,
        text: str,
        metadata: Dict[str, Any],
        doc_id: Optional[str] = None
    ) -> str:
        """Добавляет один чанк в базу знаний."""
        if not doc_id:
            doc_id = f"{metadata.get('source', 'unknown')}_{self.collection.count()}"

        self.collection.add(
            documents=[text],
            metadatas=[metadata],
            ids=[doc_id]
        )
        return doc_id

    def add_file_with_chunking(
        self,
        file_path: Path,
        category: str
    ) -> int:
        """
        Загружает файл с автоматическим чанкингом по разделам markdown.
        Возвращает количество добавленных чанков.
        """
        with open(file_path, "r", encoding="utf-8") as f:
            text = f.read()

        chunks = chunk_markdown(text, file_path.name)

        for chunk in chunks:
            metadata = {
                "source": file_path.name,
                "category": category,
                "section": chunk["section"],
                "chunk_index": chunk["chunk_index"],
                "file_path": str(file_path)
            }
            doc_id = f"{category}_{file_path.stem}_chunk_{chunk['chunk_index']}"
            self.add_document(chunk["text"], metadata, doc_id)

        return len(chunks)

    def search(
        self,
        query: str,
        n_results: int = 5,
        category: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Ищет чанки по запросу."""
        where = {"category": {"$eq": category}} if category else None

        results = self.collection.query(
            query_texts=[query],
            n_results=n_results,
            where=where
        )

        documents = []
        if results and results["documents"]:
            for i, doc_text in enumerate(results["documents"][0]):
                documents.append({
                    "text": doc_text,
                    "metadata": results["metadatas"][0][i],
                    "distance": results["distances"][0][i],
                    "id": results["ids"][0][i]
                })

        return documents

    def _get_reranker(self):
        """Ленивая загрузка cross-encoder модели (опционально)."""
        if self._reranker_checked and self._reranker is None:
            return None

        if self._reranker is None:
            try:
                from sentence_transformers import CrossEncoder  # type: ignore
                self._reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
                self._reranker_checked = True
                logger.info("✅ Reranker загружен")
            except ImportError:
                self._reranker_checked = True
                logger.warning("⚠️ sentence-transformers не установлен — reranking отключён")
                return None
            except Exception as e:
                self._reranker_checked = True
                logger.error(f"❌ Ошибка загрузки reranker: {e}")
                return None

        return self._reranker

    def rerank(
        self,
        query: str,
        documents: List[Dict[str, Any]],
        top_k: int = 3
    ) -> List[Dict[str, Any]]:
        """Reranking через cross-encoder (опционально)."""
        if not documents:
            return []

        reranker = self._get_reranker()
        if reranker is None:
            return documents[:top_k]

        pairs = [(query, doc["text"]) for doc in documents]
        scores = reranker.predict(pairs)

        for doc, score in zip(documents, scores):
            doc["rerank_score"] = float(score)

        documents.sort(key=lambda x: x.get("rerank_score", 0), reverse=True)
        return documents[:top_k]

    def hybrid_search(
        self,
        query: str,
        n_results: int = 5,
        categories: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Гибридный поиск по всем категориям."""
        if categories is None:
            categories = ["safety", "equipment", "gost", "emergency"]

        all_results = []
        for category in categories:
            docs = self.search(query=query, n_results=2, category=category)
            all_results.extend(docs)

        # Сортировка по расстоянию + удаление дубликатов
        all_results.sort(key=lambda x: x["distance"] if x["distance"] is not None else 1.0)
        seen_ids = set()
        unique = []
        for doc in all_results:
            if doc["id"] not in seen_ids:
                seen_ids.add(doc["id"])
                unique.append(doc)

        return unique[:n_results]

    def smart_search(
        self,
        query: str,
        n_results: int = 4,
        mode: str = "hybrid"
    ) -> List[Dict[str, Any]]:
        """Универсальный поиск с выбором режима."""
        if mode == "simple":
            return self.search(query=query, n_results=n_results)
        elif mode == "hybrid":
            return self.hybrid_search(query=query, n_results=n_results)
        elif mode == "rerank":
            docs = self.search(query=query, n_results=n_results * 2)
            return self.rerank(query=query, documents=docs, top_k=n_results)
        elif mode == "hybrid_rerank":
            candidates = self.hybrid_search(query=query, n_results=n_results * 2)
            reranker = self._get_reranker()
            if reranker is not None:
                return self.rerank(query=query, documents=candidates, top_k=n_results)
            return candidates[:n_results]
        else:
            raise ValueError(f"Неизвестный режим поиска: {mode}")

    def get_stats(self) -> Dict[str, Any]:
        """Статистика базы знаний."""
        return {
            "total_chunks": self.collection.count(),
            "collection_name": self.collection.name,
            "reranker_available": self._get_reranker() is not None
        }

    def clear(self):
        """Очищает базу знаний."""
        try:
            self.chroma_client.delete_collection(self.collection.name)
        except Exception:
            pass
        self.collection = self.chroma_client.create_collection(
            name=self.collection.name,
            metadata={"hnsw:space": "cosine"}
        )
        logger.info("🗑️ База знаний очищена")