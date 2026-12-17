"""
Загрузка технической документации в базу знаний с чанкингом.
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from app.knowledge_base import KnowledgeBase


# Маппинг файлов на категории
CATEGORIES = {
    "safety_regulations.md": "safety",
    "equipment_manual.md": "equipment",
    "pump_n101_manual.md": "equipment",
    "gost_welding_5264.md": "gost",
    "emergency_procedures.md": "emergency"
}


def main():
    """Загружает документы из knowledge_base/documents/ с чанкингом."""
    print("📚 Загрузка технической документации в базу знаний...")
    print("=" * 70)

    kb = KnowledgeBase()

    # Очищаем БД перед загрузкой
    kb.clear()

    docs_folder = Path("knowledge_base/documents")
    if not docs_folder.exists():
        print(f"❌ Папка не найдена: {docs_folder}")
        return

    total_chunks = 0
    total_files = 0

    for file_path in docs_folder.rglob("*.md"):
        category = CATEGORIES.get(file_path.name, "general")
        chunks = kb.add_file_with_chunking(file_path, category)
        total_chunks += chunks
        total_files += 1
        print(f"✅ {file_path.name} → {chunks} чанков (категория: {category})")

    print(f"\n{'=' * 70}")
    print(f"✅ Загружено файлов: {total_files}")
    print(f"📊 Всего чанков в базе: {kb.collection.count()}")
    print(f"📁 Статистика: {kb.get_stats()}")


if __name__ == "__main__":
    main()