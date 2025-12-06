# my_telegram_bot/bot.py

import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

from .config import Config
from .database import CurrencyDatabase
from .converter import CurrencyConverter

Config.validate()
db = CurrencyDatabase()
converter = CurrencyConverter(db)


class TelegramBot:
    def __init__(self, token: str):
        self.app = Application.builder().token(token).build()
        self._setup_handlers()

    def _setup_handlers(self):
        self.app.add_handler(CommandHandler("start", self.start))
        self.app.add_handler(CommandHandler("help", self.help_cmd))
        self.app.add_handler(CommandHandler("currency", self.currency))
        self.app.add_handler(CommandHandler("history", self.history))
        self.app.add_handler(CommandHandler("rates", self.rates))
        self.app.add_error_handler(self._error_handler)

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        db.save_user(user.id, user.username, user.first_name)
        text = (
            "💱 Добро пожаловать в CurrencyBot!\n\n"
            "Команды:\n"
            "/currency USD RUB 100 — конвертация\n"
            "/history — последние 5 операций\n"
            "/rates — список валют\n"
            "/help — справка"
        )
        await update.message.reply_text(text)

    async def help_cmd(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        text = (
            "📚 Как пользоваться:\n"
            "1. Укажите валюту ИЗ (например, USD)\n"
            "2. Валюту В (например, RUB)\n"
            "3. Сумму\n"
            "Пример: `/currency EUR USD 50`\n\n"
            "Поддерживаемые валюты: /rates"
        )
        await update.message.reply_text(text)

    async def currency(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        db.save_user(user.id, user.username, user.first_name)

        args = context.args
        if len(args) != 3:
            await update.message.reply_text(
                "❗ Формат: /currency <из> <в> <сумма>\nПример: /currency USD RUB 100"
            )
            return

        from_curr, to_curr, amount_str = args[0].upper(), args[1].upper(), args[2]
        try:
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError("Сумма должна быть > 0")
        except ValueError:
            await update.message.reply_text("❌ Сумма должна быть положительным числом")
            return

        try:
            result = converter.convert(from_curr, to_curr, amount)
            db.save_conversion(user.id, from_curr, to_curr, amount, result)
            await update.message.reply_text(
                f"✅ {amount} {from_curr} = {result:.2f} {to_curr}"
            )
        except ValueError as e:
            await update.message.reply_text(f"⚠️ {e}")
        except ConnectionError as e:
            await update.message.reply_text(f"⚠️ {e}")

    async def history(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        conversions = db.get_user_conversions(user.id)
        if not conversions:
            await update.message.reply_text("🕗 У вас ещё нет операций.")
            return

        lines = ["📋 Последние конвертации:"]
        for conv in conversions:
            lines.append(
                f"{conv['amount']} {conv['from_curr']} → {conv['to_curr']} = {conv['result']:.2f}"
            )
        await update.message.reply_text("\n".join(lines))

    async def rates(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        rates = db.get_all_rates()
        if not rates:
            try:
                converter.ensure_rates_updated()
                rates = db.get_all_rates()
            except:
                await update.message.reply_text("⚠️ Не удалось загрузить курсы.")
                return

        lines = ["📊 Доступные валюты (курс к 1 RUB):"]
        for r in sorted(rates, key=lambda x: x['char_code']):
            rate = r['value'] / r['nominal']
            lines.append(f"{r['char_code']} ({r['name']}) — {rate:.4f}")
        msg = "\n".join(lines[:30]) + "\n\n(и ещё несколько...)"
        await update.message.reply_text(msg[:4000])

    async def _error_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        logger.error(f"Обработана ошибка: {context.error}", exc_info=True)
        if update and update.effective_message:
            await update.effective_message.reply_text("❗ Возникла ошибка. Администратор уведомлён.")

    def run(self):
        logger.info("🚀 Бот запущен...")
        self.app.run_polling()


if __name__ == "__main__":
    bot = TelegramBot(Config.BOT_TOKEN)
    bot.run()