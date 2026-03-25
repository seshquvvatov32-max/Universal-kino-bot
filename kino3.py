import logging
import asyncio
import sqlite3
import random
import atexit
import os
from flask import Flask
import threading

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

# --- RENDER UCHUN FLASK QISMI ---
app = Flask(__name__)

@app.route('/')
def index():
    return "Movie Bot is running!"

def run_flask():
    # Render PORTni avtomatik beradi, bo'lmasa 8080 ishlatiladi
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

# --- BOT SOZLAMALARI ---
API_TOKEN = "7658056244:AAE1SOWhH6Qc2WvPpqNS8j6H7V30K2cgn2s" # O'z tokeningizni qo'ying
ADMIN_ID = 8213102743

logging.basicConfig(level=logging.INFO)
bot = Bot(token=API_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN))
dp = Dispatcher(storage=MemoryStorage())

# --- DATABASE ---
class Database:
    def __init__(self, db_name="pro_kino.db"):
        self.conn = sqlite3.connect(db_name, check_same_thread=False)
        self.create_tables()

    def create_tables(self):
        c = self.conn.cursor()
        c.execute('CREATE TABLE IF NOT EXISTS movies (kod TEXT PRIMARY KEY, nomi TEXT, janri TEXT, yil TEXT, tili TEXT, turi TEXT, views INTEGER DEFAULT 0)')
        c.execute('CREATE TABLE IF NOT EXISTS episodes (kod TEXT, part INTEGER, file_id TEXT)')
        c.execute('CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY)')
        self.conn.commit()

    def query(self, query, params=(), fetch=False, fetchone=False):
        cursor = self.conn.cursor()
        cursor.execute(query, params)
        res = None
        if fetch:
            res = cursor.fetchall()
        elif fetchone:
            res = cursor.fetchone()
        self.conn.commit()
        return res

db = Database()
atexit.register(db.conn.close)

# --- STATES ---
class AdminStates(StatesGroup):
    add_m_data = State()
    add_m_file = State()
    add_s_data = State()
    add_s_parts = State()
    send_ads = State()

# --- KEYBOARDS ---
def get_admin_kb():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="🎥 Kino qo'shish"), KeyboardButton(text="🎬 Serial qo'shish")],
        [KeyboardButton(text="📊 Statistika"), KeyboardButton(text="📢 Reklama")],
        [KeyboardButton(text="🏠 Bosh sahifa")]
    ], resize_keyboard=True)

def get_user_kb():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="🎲 Tasodifiy")],
        [KeyboardButton(text="📃 Barcha kinolar")],
        [KeyboardButton(text="🏠 Bosh sahifa")]
    ], resize_keyboard=True)

# --- START ---
@dp.message(Command("start"))
@dp.message(F.text == "🏠 Bosh sahifa")
async def start(m: Message, state: FSMContext):
    await state.clear()
    db.query("INSERT OR IGNORE INTO users VALUES (?)", (m.from_user.id,))
    kb = get_admin_kb() if int(m.from_user.id) == ADMIN_ID else get_user_kb()
    await m.answer("✅ Bot faol! Kino kodini yuboring yoki menyudan foydalaning:", reply_markup=kb)

# --- KINO QO'SHISH ---
@dp.message(F.text == "🎥 Kino qo'shish", F.from_user.id == ADMIN_ID)
async def kino1(m: Message, state: FSMContext):
    await m.answer("Format: `kod | nomi | janr | yil | til`")
    await state.set_state(AdminStates.add_m_data)

@dp.message(AdminStates.add_m_data)
async def kino2(m: Message, state: FSMContext):
    p = [i.strip() for i in m.text.split("|")]
    if len(p) != 5:
        return await m.answer("Format xato!\nkod | nomi | janr | yil | til")
    await state.update_data(info=p)
    await m.answer("Video yoki Fayl yuboring")
    await state.set_state(AdminStates.add_m_file)

@dp.message(AdminStates.add_m_file, F.video | F.document)
async def kino3(m: Message, state: FSMContext):
    d = await state.get_data()
    p = d['info']
    f = m.video.file_id if m.video else m.document.file_id
    db.query("INSERT OR REPLACE INTO movies VALUES (?,?,?,?,?,?,0)", (p[0], p[1], p[2], p[3], p[4], "kino"))
    db.query("DELETE FROM episodes WHERE kod=?", (p[0],))
    db.query("INSERT INTO episodes VALUES (?,?,?)", (p[0], 1, f))
    await m.answer("✅ Kino saqlandi", reply_markup=get_admin_kb())
    await state.clear()

# --- SERIAL QO'SHISH ---
@dp.message(F.text == "🎬 Serial qo'shish", F.from_user.id == ADMIN_ID)
async def serial1(m: Message, state: FSMContext):
    await m.answer("Format: `kod | nomi | janr | yil | til`")
    await state.set_state(AdminStates.add_s_data)

@dp.message(AdminStates.add_s_data)
async def serial2(m: Message, state: FSMContext):
    p = [i.strip() for i in m.text.split("|")]
    if len(p) != 5:
        return await m.answer("Format xato!")
    db.query("INSERT OR REPLACE INTO movies VALUES (?,?,?,?,?,?,0)", (p[0], p[1], p[2], p[3], p[4], "serial"))
    db.query("DELETE FROM episodes WHERE kod=?", (p[0],))
    await state.update_data(kod=p[0], count=0)
    await m.answer("Qismlarni ketma-ket yuboring", reply_markup=ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="✅ Tugatish")]], resize_keyboard=True))
    await state.set_state(AdminStates.add_s_parts)

@dp.message(AdminStates.add_s_parts, F.video | F.document)
async def serial3(m: Message, state: FSMContext):
    d = await state.get_data()
    count = d['count'] + 1
    f = m.video.file_id if m.video else m.document.file_id
    db.query("INSERT INTO episodes VALUES (?,?,?)", (d['kod'], count, f))
    await state.update_data(count=count)
    await m.answer(f"{count}-qism saqlandi")

@dp.message(AdminStates.add_s_parts, F.text == "✅ Tugatish")
async def serial4(m: Message, state: FSMContext):
    await m.answer("✅ Serial tayyor", reply_markup=get_admin_kb())
    await state.clear()

# --- QIDIRUV ---
@dp.message(F.text.regexp(r'^\d+$'))
async def search(m: Message):
    kod = m.text
    res = db.query("SELECT * FROM movies WHERE kod=?", (kod,), fetchone=True)
    if not res:
        return await m.answer("❌ Topilmadi")
    db.query("UPDATE movies SET views = views + 1 WHERE kod=?", (kod,))
    res = db.query("SELECT * FROM movies WHERE kod=?", (kod,), fetchone=True)
    eps = db.query("SELECT part, file_id FROM episodes WHERE kod=? ORDER BY part", (kod,), fetch=True)
    cap = f"🎬 {res[1]}\n🎭 {res[2]}\n📅 {res[3]}\n🌐 {res[4]}\n👁 {res[6]}"
    if res[5] == "kino":
        await m.answer_video(eps[0][1], caption=cap)
    else:
        kb = []
        row = []
        for p, f in eps:
            row.append(InlineKeyboardButton(text=f"{p}-qism", callback_data=f"v|{kod}|{p}"))
            if len(row) == 3:
                kb.append(row)
                row = []
        if row: kb.append(row)
        await m.answer(cap + "\n\nQism tanlang:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))

# --- PLAY CALLBACK ---
@dp.callback_query(F.data.startswith("v|"))
async def play(c: CallbackQuery):
    _, kod, p = c.data.split("|")
    res = db.query("SELECT file_id FROM episodes WHERE kod=? AND part=?", (kod, int(p)), fetchone=True)
    if res:
        await c.answer()
        await c.message.answer_video(res[0], caption=f"{kod} | {p}-qism")
    else:
        await c.answer("Topilmadi", show_alert=True)

# --- BOSHQA FUNKSIYALAR ---
@dp.message(F.text == "🎲 Tasodifiy")
async def rand(m: Message):
    res = db.query("SELECT kod FROM movies", fetch=True)
    if res:
        kod = random.choice(res)[0]
        m.text = str(kod)
        await search(m)

@dp.message(F.text == "📃 Barcha kinolar")
async def all_movies(m: Message):
    res = db.query("SELECT kod, nomi, turi FROM movies ORDER BY nomi ASC", fetch=True)
    if not res: return await m.answer("❌ Bazada kinolar yo‘q")
    text = "🎬 Barcha kinolar:\n\n"
    for r in res:
        icon = "🎥" if r[2] == "kino" else "🎬"
        text += f"{icon} {r[1]} — Kod: {r[0]}\n"
    await m.answer(text + f"\n📊 Jami: {len(res)} ta")

@dp.message(F.text == "📊 Statistika", F.from_user.id == ADMIN_ID)
async def stat(m: Message):
    u = db.query("SELECT COUNT(*) FROM users", fetchone=True)[0]
    c = db.query("SELECT COUNT(*) FROM movies", fetchone=True)[0]
    await m.answer(f"Foydalanuvchilar: {u}\nKinolar: {c}")

@dp.message(F.text == "📢 Reklama", F.from_user.id == ADMIN_ID)
async def ads1(m: Message, state: FSMContext):
    await m.answer("Reklama postini yuboring")
    await state.set_state(AdminStates.send_ads)

@dp.message(AdminStates.send_ads)
async def ads2(m: Message, state: FSMContext):
    users = db.query("SELECT user_id FROM users", fetch=True)
    count = 0
    for u in users:
        try:
            await bot.copy_message(chat_id=u[0], from_chat_id=m.chat.id, message_id=m.message_id)
            count += 1
            await asyncio.sleep(0.05)
        except: continue
    await m.answer(f"{count} ta userga yuborildi", reply_markup=get_admin_kb())
    await state.clear()

# --- MAIN RUN ---
async def main_bot():
    await dp.start_polling(bot)

if __name__ == "__main__":
    # Flaskni alohida oqimda ishga tushirish
    threading.Thread(target=run_flask, daemon=True).start()
    # Botni ishga tushirish
    asyncio.run(main_bot())

