import sqlite3
import logging

from aiogram import Bot, Dispatcher, executor, types
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

# =====================================
# НАСТРОЙКИ
# =====================================
TOKEN = "8624841400:AAESlXSFvcFcvINojngbgNkVK9-LUIJMpcE"

logging.basicConfig(level=logging.INFO)

bot = Bot(token=TOKEN)
dp = Dispatcher(bot)

# =====================================
# БАЗА ДАННЫХ (SQLite)
# =====================================
conn = sqlite3.connect("shoestore.db", check_same_thread=False)
cursor = conn.cursor()

def create_db():
    cursor.execute('''CREATE TABLE IF NOT EXISTS manufacturers (
        manufacturer_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, country TEXT NOT NULL)''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS customers (
        customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, phone TEXT NOT NULL, email TEXT NOT NULL)''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS shoes (
        shoe_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, size INTEGER NOT NULL, color TEXT NOT NULL,
        manufacturer_id INTEGER,
        FOREIGN KEY (manufacturer_id) REFERENCES manufacturers(manufacturer_id))''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS orders (
        order_id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER, order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id))''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS order_items (
        item_id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER, shoe_id INTEGER, quantity INTEGER,
        FOREIGN KEY (order_id) REFERENCES orders(order_id),
        FOREIGN KEY (shoe_id) REFERENCES shoes(shoe_id))''')

    # Заполнение тестовыми данными
    cursor.execute("SELECT COUNT(*) FROM manufacturers")
    if cursor.fetchone()[0] == 0:
        manufacturers = [('Nike', 'USA'), ('Adidas', 'Germany'), ('Puma', 'Germany')]
        cursor.executemany("INSERT INTO manufacturers(name, country) VALUES (?, ?)", manufacturers)
        
        shoes = [('Air Max', 42, 'Black', 1), ('Ultraboost', 43, 'White', 2), ('Suede', 41, 'Blue', 3)]
        cursor.executemany("INSERT INTO shoes(name, size, color, manufacturer_id) VALUES (?, ?, ?, ?)", shoes)
        
        conn.commit()

create_db()

# =====================================
# КЛАВИАТУРА
# =====================================
menu = ReplyKeyboardMarkup(resize_keyboard=True)
menu.add(KeyboardButton("👟 Каталог"), KeyboardButton("🏭 Производители"))
menu.add(KeyboardButton("🔍 Поиск"), KeyboardButton("🛒 Заказ"))
menu.add(KeyboardButton("📦 Мои заказы"), KeyboardButton("👤 Регистрация"))
menu.add(KeyboardButton("⚙️ Админ"))

# =====================================
# ОБРАБОТЧИКИ
# =====================================

@dp.message_handler(commands=['start'])
async def start(message: types.Message):
    await message.answer("👟 Добро пожаловать в Shoe Store Bot!", reply_markup=menu)

@dp.message_handler(lambda message: message.text == "👟 Каталог")
async def catalog(message: types.Message):
    cursor.execute('SELECT s.shoe_id, s.name, s.size, s.color, m.name FROM shoes s JOIN manufacturers m ON s.manufacturer_id = m.manufacturer_id')
    shoes = cursor.fetchall()
    text = "👟 Каталог обуви\n\n"
    for shoe in shoes:
        text += f"ID: {shoe[0]} | {shoe[1]}\n📏 Размер: {shoe[2]} | 🎨: {shoe[3]}\n🏭 Бренд: {shoe[4]}\n---\n"
    await message.answer(text)

@dp.message_handler(lambda message: message.text == "🏭 Производители")
async def manufacturers(message: types.Message):
    cursor.execute("SELECT name, country FROM manufacturers")
    data = cursor.fetchall()
    text = "🏭 Производители\n\n" + "\n".join([f"• {i[0]} ({i[1]})" for i in data])
    await message.answer(text)

@dp.message_handler(lambda message: message.text == "👤 Регистрация")
async def register(message: types.Message):
    await message.answer("Введите данные через запятую:\nИмя, Телефон, Email\nПример: Иван, +7999, ivan@mail.ru")

@dp.message_handler(lambda message: message.text == "🛒 Заказ")
async def order_info(message: types.Message):
    await message.answer("Для заказа введите через пробел:\nID_КЛИЕНТА ID_ТОВАРА КОЛ-ВО\nПример: 1 2 1")

@dp.message_handler(lambda message: message.text == "⚙️ Админ")
async def admin(message: types.Message):
    cursor.execute("SELECT (SELECT COUNT(*) FROM customers), (SELECT COUNT(*) FROM shoes), (SELECT COUNT(*) FROM orders)")
    stats = cursor.fetchone()
    await message.answer(f"📊 Статистика:\n👤 Клиентов: {stats[0]}\n👟 Обуви: {stats[1]}\n🛒 Заказов: {stats[2]}")

@dp.message_handler()
async def universal_handler(message: types.Message):
    text = message.text

    # Обработка регистрации (если есть запятая)
    if "," in text:
        try:
            name, phone, email = [i.strip() for i in text.split(",")]
            cursor.execute("INSERT INTO customers(name, phone, email) VALUES (?, ?, ?)", (name, phone, email))
            conn.commit()
            await message.answer(f"✅ Регистрация успешна! Ваш ID: {cursor.lastrowid}")
        except:
            await message.answer("❌ Ошибка. Формат: Имя, Телефон, Email")

    # Обработка заказа (если 3 числа)
    elif len(text.split()) == 3 and all(i.isdigit() for i in text.split()):
        try:
            c_id, s_id, qty = map(int, text.split())
            cursor.execute("INSERT INTO orders(customer_id) VALUES (?)", (c_id,))
            order_id = cursor.lastrowid
            cursor.execute("INSERT INTO order_items(order_id, shoe_id, quantity) VALUES (?, ?, ?)", (order_id, s_id, qty))
            conn.commit()
            await message.answer(f"✅ Заказ #{order_id} создан!")
        except Exception as e:
            await message.answer(f"❌ Ошибка: {e}")

    # Поиск или Мои заказы (если одно число)
    elif text.isdigit():
        customer_id = int(text)
        cursor.execute('''SELECT o.order_id, s.name, oi.quantity FROM orders o 
                          JOIN order_items oi ON o.order_id = oi.order_id 
                          JOIN shoes s ON oi.shoe_id = s.shoe_id WHERE o.customer_id = ?''', (customer_id,))
        orders = cursor.fetchall()
        if orders:
            msg = "📦 Ваши заказы:\n" + "\n".join([f"#{o[0]} - {o[1]} ({o[2]}шт)" for o in orders])
        else:
            msg = "❌ Заказы не найдены"
        await message.answer(msg)
    
    else:
        await message.answer("Пожалуйста, воспользуйтесь меню или введите данные в нужном формате.")

if __name__ == '__main__':
    print("Бот запущен...")
    executor.start_polling(dp, skip_updates=True)