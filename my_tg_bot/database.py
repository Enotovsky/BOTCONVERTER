# my_telegram_bot/database.py

import sqlite3
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class CurrencyDatabase:
    def __init__(self, db_path: str = "currency_bot.db"):
        self.db_path = db_path
        self._init_db()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """Создаёт все таблицы при первом запуске"""
        with self._get_conn() as conn:
            # Таблица курсов (кешируем 1 раз в сутки)
            conn.execute('''
                CREATE TABLE IF NOT EXISTS currency_rates (
                    char_code TEXT PRIMARY KEY,
                    num_code TEXT,
                    nominal INTEGER,
                    name TEXT,
                    value REAL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # История конвертаций
            conn.execute('''
                CREATE TABLE IF NOT EXISTS conversions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    from_curr TEXT NOT NULL,
                    to_curr TEXT NOT NULL,
                    amount REAL NOT NULL,
                    result REAL NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Пользователи (для статистики)
            conn.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
        logger.info("✅ База данных инициализирована")

    # === Работа с курсами ===
    def is_rates_cache_expired(self, max_age_hours: int = 24) -> bool:
        """Проверяет, нужно ли обновить курсы"""
        with self._get_conn() as conn:
            row = conn.execute("SELECT updated_at FROM currency_rates LIMIT 1").fetchone()
            if not row:
                return True  # Нет данных → нужно обновить
            updated = datetime.fromisoformat(row[0])
            return datetime.now() - updated > timedelta(hours=max_age_hours)

    def save_rates(self, rates: dict):
        """Сохраняет курсы из API"""
        with self._get_conn() as conn:
            conn.execute("DELETE FROM currency_rates")  # Очищаем старые
            for code, data in rates.items():
                conn.execute('''
                    INSERT INTO currency_rates (char_code, num_code, nominal, name, value, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (
                    code,
                    data['NumCode'],
                    data['Nominal'],
                    data['Name'],
                    data['Value'],
                    datetime.now().isoformat()
                ))
        logger.info(f"📥 Сохранено {len(rates)} курсов")

    def get_rate(self, char_code: str) -> float | None:
        """Возвращает курс относительно рубля (RUB = 1)"""
        if char_code.upper() == "RUB":
            return 1.0
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT value, nominal FROM currency_rates WHERE char_code = ?",
                (char_code.upper(),)
            ).fetchone()
            if row:
                return row['value'] / row['nominal']
        return None

    def get_all_rates(self) -> list[dict]:
        """Возвращает все курсы для /rates"""
        with self._get_conn() as conn:
            rows = conn.execute("SELECT * FROM currency_rates ORDER BY char_code").fetchall()
            return [dict(row) for row in rows]

    # === Работа с пользователями и конвертациями ===
    def save_user(self, user_id: int, username: str | None, first_name: str | None):
        with self._get_conn() as conn:
            conn.execute('''
                INSERT OR REPLACE INTO users (user_id, username, first_name, last_activity)
                VALUES (?, ?, ?, ?)
            ''', (user_id, username, first_name, datetime.now()))

    def save_conversion(self, user_id: int, from_curr: str, to_curr: str, amount: float, result: float):
        with self._get_conn() as conn:
            conn.execute('''
                INSERT INTO conversions (user_id, from_curr, to_curr, amount, result)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, from_curr, to_curr, amount, result))

    def get_user_conversions(self, user_id: int, limit: int = 5) -> list[dict]:
        with self._get_conn() as conn:
            rows = conn.execute('''
                SELECT * FROM conversions
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            ''', (user_id, limit)).fetchall()
            return [dict(row) for row in rows]