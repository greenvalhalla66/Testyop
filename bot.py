from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import ReplyKeyboardBuilder
import os
import logging
from dotenv import load_dotenv

# Настройка логирования
logging.basicConfig(
    level=getattr(logging, os.getenv('LOG_LEVEL', 'INFO')),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

load_dotenv()

# Конфигурация
try:
    BOT_TOKEN = os.getenv('BOT_TOKEN')
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN не задан в .env")

    ADMIN_ID = int(os.getenv('ADMIN_ID'))
    ACCESS_PRICE = float(os.getenv('ACCESS_PRICE'))
    REFERRAL_LEVEL1 = float(os.getenv('REFERRAL_LEVEL1'))
    REFERRAL_LEVEL2 = float(os.getenv('REFERRAL_LEVEL2'))
    MIN_DEPOSIT = float(os.getenv('MIN_DEPOSIT'))
    MIN_WITHDRAWAL = float(os.getenv('MIN_WITHDRAWAL'))
    AGREEMENT_URL = os.getenv('AGREEMENT_URL', '')

except (ValueError, TypeError) as e:
    logger.error(f"Ошибка конфигурации: {e}")
    raise

# Инициализация
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Клавиатуры
def main_keyboard() -> types.ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add("🔐 Купить доступ")
    builder.add("💰 Мой баланс")
    builder.add("💸 Вывод средств")
    builder.add("🎁 Реферальная программа")
    builder.add("💬 Поддержка")
    builder.add("📜 Пользовательское соглашение")
    return builder.as_markup(resize_keyboard=True)

def agreement_keyboard() -> types.ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row("✅ Я согласен", "❌ Не согласен")
    return builder.as_markup(resize_keyboard=True)

# Декоратор проверки соглашения
def require_agreement(handler):
    async def wrapper(message: types.Message):
        from database import has_accepted_agreement
        if not has_accepted_agreement(message.from_user.id):
            await message.answer(
                "⚠️ Для использования сервиса необходимо принять пользовательское соглашение.\n"
                f"Ознакомьтесь с ним по ссылке: {AGREEMENT_URL}\n\n"
                "Нажмите кнопку ниже, чтобы подтвердить согласие:",
                reply_markup=agreement_keyboard(),
                disable_web_page_preview=True
            )
            return
        return await handler(message)
    return wrapper

# Команды
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    from database import add_user, has_accepted_agreement

    user_id = message.from_user.id
    username = message.from_user.username or f"user_{user_id}"

    # Добавляем пользователя в БД
    add_user(user_id, username)

    if has_accepted_agreement(user_id):
        await message.answer("Добро пожаловать!", reply_markup=main_keyboard())
    else:
        await show_agreement(message)

@dp.message(F.text == "📜 Пользовательское соглашение")
async def show_agreement(message: types.Message):
    agreement_text = (
        "<b>Пользовательское соглашение</b>\n\n"
        "1. Общие положения\n"
        "   • Сервис предоставляет доступ к платному контенту.\n"
        "   • Использование сервиса подразумевает согласие с условиями.\n\n"
        "2. Оплата и доступ\n"
        "   • Доступ предоставляется после оплаты.\n"
        "   • Возврат средств возможен в исключительных случаях.\n\n"
        "3. Ответственность\n"
        "   • Пользователь несёт ответственность за сохранность своих данных.\n"
        "   • Администрация не отвечает за сбои третьих сервисов.\n\n"
        "4. Изменения\n"
        "   • Условия могут быть изменены без предварительного уведомления.\n\n"
        f"<i>Полная версия: {AGREEMENT_URL}</i>\n\n"
        "<i>Пожалуйста, подтвердите, что вы согласны с условиями.</i>"
    )

    await message.answer(agreement_text, parse_mode="HTML", reply_markup=agreement_keyboard())

@dp.message(F.text == "✅ Я согласен")
async def agree_to_terms(message: types.Message):
    from database import accept_agreement
    user_id = message.from_user.id
    accept_agreement(user_id)

    await message.answer(
        "✅ Вы приняли пользовательское соглашение.\n"
        "Теперь вы можете пользоваться сервисом.",
        reply_markup=main_keyboard()
    )

@dp.message(F.text == "❌ Не согласен")
async def disagree_to_terms(message: types.Message):
    await message.answer(
        "❌ Без принятия соглашения доступ к сервису ограничен.\n"
        "Вы можете ознакомиться с условиями позже через меню.",
        reply_markup=types.ReplyKeyboardRemove()
    )

@dp.message(F.text == "🔐 Купить доступ")
@require_agreement
async def buy_access(message: types.Message):
    await message.answer(f"Стоимость доступа: <b>{ACCESS_PRICE} ₽</b>", parse_mode="HTML")

@dp.message(F.text == "💰 Мой баланс")
@require_agreement
async def show_balance(message: types.Message):
    from database import get_user
    user = get_user(message.from_user.id)
    balance = user['balance'] if user else 0.0
    await message.answer(f"Ваш баланс: <b>{balance:.2f} ₽</b>", parse_mode="HTML")

# Другие команды (аналогично с @require_agreement)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
