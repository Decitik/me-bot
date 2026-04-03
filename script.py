import sqlite3
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types
from aiogram.types import LabeledPrice, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils import executor
import logging
import json

TOKEN = "7908485056:AAFnE5cj8ezFIxGQAlpY7VIdbKyZL1N_2DM"
PROVIDER_TOKEN = "1744374395:TEST:44f04806ff62bfb29795"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=TOKEN)
dp = Dispatcher(bot)

# Подключаем SQLite
conn = sqlite3.connect("subscriptions.db")
cursor = conn.cursor()
cursor.execute("""CREATE TABLE IF NOT EXISTS subscriptions(
    user_id INTEGER PRIMARY KEY,
    subscription_end TIMESTAMP
)""")
conn.commit()

# Функция проверки подписки
def has_active_subscription(user_id):
    cursor.execute("SELECT subscription_end FROM subscriptions WHERE user_id=?", (user_id,))
    result = cursor.fetchone()
    if result:
        return datetime.fromisoformat(result[0]) > datetime.now()
    return False

# Кнопки для подписчиков
def subscriber_keyboard():
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton(text="Доступ к урокам", callback_data="lessons"),
        InlineKeyboardButton(text="Личный кабинет", callback_data="profile")
    )
    return kb

# Старт и кнопка Web App
@dp.message_handler(commands=["start"])
async def start(message: types.Message):
    keyboard = InlineKeyboardMarkup()
    keyboard.add(
        InlineKeyboardButton(
            text="Открыть Web App",
            web_app=types.WebAppInfo(url="https://ваш-домен.com/webapp/index.html")
        )
    )
    await message.answer("Выберите тариф подписки через Web App:", reply_markup=keyboard)

# Обработка данных из Web App
@dp.message_handler(content_types=["web_app_data"])
async def handle_webapp(msg: types.Message):
    data = json.loads(msg.web_app_data.data)
    user_id = msg.from_user.id
    plan = data.get("plan")

    if plan=="7_days": amount=10000; title="Подписка 7 дней"
    elif plan=="30_days": amount=50000; title="Подписка 30 дней"
    elif plan=="365_days": amount=500000; title="Подписка 365 дней"
    else: await msg.answer("Ошибка выбора тарифа"); return

    prices = [LabeledPrice(label=title, amount=amount)]
    await bot.send_invoice(
        chat_id=user_id,
        title=title,
        description=f"Оплата {title}",
        provider_token=PROVIDER_TOKEN,
        currency="RUB",
        prices=prices,
        start_parameter=f"{plan}_subscription",
        payload=f"{plan}_subscription"
    )

# После успешной оплаты
@dp.message_handler(content_types=types.ContentType.SUCCESSFUL_PAYMENT)
async def payment_success(message: types.Message):
    user_id = message.from_user.id
    payload = message.successful_payment.invoice_payload
    # Определяем срок подписки
    if "7_days" in payload: delta=7
    elif "30_days" in payload: delta=30
    elif "365_days" in payload: delta=365
    else: delta=0

    end_date = datetime.now() + timedelta(days=delta)
    cursor.execute("INSERT OR REPLACE INTO subscriptions(user_id, subscription_end) VALUES(?, ?)",
                   (user_id, end_date.isoformat()))
    conn.commit()

    await message.answer("Спасибо! Ваша подписка активирована ✅")
    await message.answer("Теперь доступны новые функции:", reply_markup=subscriber_keyboard())

# Обработка кнопок подписчиков
@dp.callback_query_handler(lambda c: c.data in ["lessons","profile"])
async def access_features(call: types.CallbackQuery):
    user_id = call.from_user.id
    if not has_active_subscription(user_id):
        await call.answer("У вас нет активной подписки 😕", show_alert=True)
        return

    if call.data=="lessons":
        await call.message.answer("Вот ваши уроки 📚")
    elif call.data=="profile":
        await call.message.answer("Личный кабинет 👤")

if __name__=="__main__":
    executor.start_polling(dp, skip_updates=True)
