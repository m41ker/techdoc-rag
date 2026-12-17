"""
Тесты RAG на технической документации завода.
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from app.pipeline import Pipeline


def test_rag():
    """Тест обработки вопросов инженеров."""
    print("🧪 Тест RAG на технической документации завода")
    print("=" * 70)
    
    pipeline = Pipeline()
    
    questions = [
        ("Какой момент затяжки болтов М16?", "equipment"),
        ("Какие СИЗ нужны для сварки?", "safety"),
        ("Что делать при аварии на насосе?", "emergency"),
        ("Какой ГОСТ на сварку?", "gost")
    ]
    
    passed = 0
    for i, (question, expected_category) in enumerate(questions, 1):
        print(f"\n{'─'*70}")
        print(f"❓ Вопрос #{i}: {question}")
        print(f"{'─'*70}")
        
        result = pipeline.process(question)
        
        print(f"\n✅ Ответ: {result['answer'][:150]}...")
        print(f"📚 Источники: {', '.join(result['sources'])}")
        print(f"🎯 Уверенность: {result['confidence']:.2f}")
        
        # Проверки
        assert len(result['answer']) > 0, "Ответ пустой!"
        assert len(result['sources']) > 0, "Источники пустые!"
        assert result['confidence'] > 0, "Уверенность = 0!"
        
        print(f"✅ Тест пройден")
        passed += 1
    
    print(f"\n{'='*70}")
    print(f"📊 Пройдено: {passed}/{len(questions)}")
    if passed == len(questions):
        print("✅ Все тесты пройдены!")
    else:
        print(f"⚠️ {len(questions) - passed} тестов не пройдено")


if __name__ == "__main__":
    test_rag()