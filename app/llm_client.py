"""
LLM Client: обёртка для YandexGPT API.
Поддерживает retry с backoff и graceful degradation.
"""

import os
import time
import logging
import requests
from typing import Optional
from pathlib import Path
from dotenv import load_dotenv


# Загружаем .env из корня проекта
load_dotenv(Path(__file__).parent.parent / ".env")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class YandexGPTClient:
    """Клиент для YandexGPT API с retry и graceful degradation."""

    API_URL = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"

    def __init__(
        self,
        api_key: Optional[str] = None,
        folder_id: Optional[str] = None,
        model: str = "yandexgpt-lite",
        max_retries: int = 3,
        retry_delay: float = 1.0
    ):
        self.api_key = api_key or os.getenv("YANDEX_API_KEY")
        self.folder_id = folder_id or os.getenv("YANDEX_FOLDER_ID")
        self.model = model
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        
        if not self.api_key or not self.folder_id:
            raise ValueError("❌ YANDEX_API_KEY или YANDEX_FOLDER_ID не найдены в .env")
        
        self.model_uri = f"gpt://{self.folder_id}/{self.model}/latest"
        logger.info(f"🤖 YandexGPT клиент инициализирован (модель: {model})")

    def generate(
        self,
        prompt: str,
        system_prompt: str = "Ты — полезный ассистент.",
        temperature: float = 0.2,
        max_tokens: int = 1000
    ) -> str:
        """Генерирует текст через YandexGPT с retry."""
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Api-Key {self.api_key}",
            "x-folder-id": self.folder_id
        }
        
        payload = {
            "modelUri": self.model_uri,
            "completionOptions": {
                "stream": False,
                "temperature": temperature,
                "maxTokens": str(max_tokens)
            },
            "messages": [
                {"role": "system", "text": system_prompt},
                {"role": "user", "text": prompt}
            ]
        }
        
        last_error = None
        for attempt in range(self.max_retries):
            try:
                response = requests.post(
                    self.API_URL,
                    headers=headers,
                    json=payload,
                    timeout=30
                )
                
                if response.status_code == 429:
                    # Rate limit — ждём дольше
                    wait_time = self.retry_delay * (2 ** attempt)
                    logger.warning(f"⏳ Rate limit, жду {wait_time} сек...")
                    time.sleep(wait_time)
                    continue
                
                if response.status_code != 200:
                    raise Exception(f"YandexGPT статус {response.status_code}: {response.text[:200]}")
                
                data = response.json()
                alternatives = data.get("result", {}).get("alternatives", [])
                
                if not alternatives:
                    raise Exception("Пустой ответ от YandexGPT")
                
                return alternatives[0].get("message", {}).get("text", "")
                
            except requests.exceptions.RequestException as e:
                last_error = e
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (2 ** attempt)
                    logger.warning(f"⚠️ Ошибка сети (попытка {attempt+1}/{self.max_retries}): {e}")
                    time.sleep(wait_time)
                else:
                    logger.error(f"❌ Все попытки исчерпаны: {e}")
        
        raise Exception(f"Не удалось получить ответ от YandexGPT: {last_error}")


def create_llm_client(provider: str = "yandex") -> YandexGPTClient:
    """Фабрика для создания LLM-клиента."""
    if provider == "yandex":
        return YandexGPTClient()
    else:
        raise ValueError(f"Неизвестный провайдер: {provider}")