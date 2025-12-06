# my_telegram_bot/converter.py

import requests
import logging
from datetime import datetime

logger = logging.getLogger(__name__)
CBR_API_URL = "https://www.cbr-xml-daily.ru/daily_json.js"

class CurrencyConverter:
    def __init__(self, db):
        self.db = db

    def fetch_rates_from_api(self) -> dict:
        """Получает курсы напрямую с API ЦБ РФ"""
        try:
            logger.info("📡 Запрос курсов к API ЦБ РФ...")
            resp = requests.get(CBR_API_URL, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            return data['Valute']
        except Exception as e:
            logger.error(f"❌ Ошибка при получении курсов: {e}")
            raise ConnectionError("Не удалось обновить курсы. Попробуйте позже.")

    def ensure_rates_updated(self):
        """Обновляет курсы, если кэш устарел"""
        if self.db.is_rates_cache_expired():
            rates = self.fetch_rates_from_api()
            self.db.save_rates(rates)
            logger.info("✅ Курсы обновлены")

    def convert(self, from_curr: str, to_curr: str, amount: float) -> float:
        """Конвертирует сумму с учётом RUB как базовой валюты"""
        self.ensure_rates_updated()

        rate_from = self.db.get_rate(from_curr)
        rate_to = self.db.get_rate(to_curr)

        if rate_from is None:
            raise ValueError(f"Валюта '{from_curr}' не поддерживается")
        if rate_to is None:
            raise ValueError(f"Валюта '{to_curr}' не поддерживается")

        # Конвертация: amount * (rate_from / rate_to)
        return (amount * rate_from) / rate_to