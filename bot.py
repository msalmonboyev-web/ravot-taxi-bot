import asyncio
import logging
import os
from datetime import datetime, timedelta

import asyncpg
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message,
    CallbackQuery,
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
)

# ================= SOZLAMALAR =================
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
DATABASE_URL = os.getenv("DATABASE_URL", "")
MINI_APP_URL = "https://frolicking-pastelito-105d48.netlify.app"
FEEDBACK_GROUP_URL = os.getenv("FEEDBACK_GROUP_URL", "https://t.me/ravot_taxi_chat")

TRIAL_DAYS = 40
SUB_DAYS = 30
SUB_PRICE = "20 000 soʻm"
CARD_NUMBER = "9860 0101 0755 9428"
CARD_OWNER = "Muxammad.S"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
db_pool: asyncpg.Pool | None = None

DEFAULT_LOCATIONS = [
    "Mustaqil Oʻzbekiston",
    "Muratali",
    "Boʻka",
    "Olmaliq",
    "Bekobod",
    "Piskent",
    "Toshkent",
    "Shvernik",
    "Qoʻshtepa",
    "Sayt",
]

# ================= 4 TA TIL (UZ / UZ-KIRILL / RU / EN) =================
T = {
    "uz": {
        "welcome": "🚕 <b>Ravot Taxi</b> botiga xush kelibsiz!\n\nBoʻsh mashinalarni koʻrish uchun <b>Mini App</b> yoki <b>Haydovchilar roʻyxati</b> tugmasini bosing.",
        "btn_miniapp": "🚕 Taksi topish (Mini App)",
        "btn_list": "📋 Haydovchilar roʻyxati",
        "btn_order": "📞 Taksi chaqirish",
        "btn_reg": "🚘 Haydovchi boʻlish",
        "btn_free": "🟢 Boʻshman",
        "btn_onway": "🟡 Yoʻlga chiqyapman",
        "btn_busy": "🔴 Bandman",
        "btn_pay": "💳 Obunani uzaytirish",
        "btn_profile": "👤 Profilim",
        "btn_feedback": "💬 Talab va takliflar",
        "btn_lang": "🌐 Tilni oʻzgartirish",
        "btn_admin": "👑 Admin panel",
        "btn_back": "🔙 Orqaga",
        "btn_phone": "📱 Raqamni yuborish",
        "btn_loc": "📍 Lokatsiya yuborish",
        "btn_skip": "⏭ Oʻtkazib yuborish",
        "cancelled": "Bosh menyuga qaytdingiz.",
        "sub_expired": "⛔ <b>Obuna muddatingiz tugagan!</b>\n\nDavom etish uchun obunani uzaytiring: <b>{price}</b> ({days} kun)",
        "banned": "⛔ <b>Siz admin tomonidan bloklangansiz.</b>",
        "muted": "⏳ <b>Sizga vaqtinchalik cheklov qoʻyilgan.</b>\nTugash vaqti: <b>{until}</b>",
        "feedback_txt": "📣 <b>Talab va takliflar guruhi</b>\n\nFikr, taklif yoki shikoyatingiz boʻlsa, guruhimizga yozishingiz mumkin:",
        "feedback_btn": "💬 Guruhga qoʻshilish",
        "ask_from": "Qayerdan?",
        "ask_to": "Qayerga?",
        "ask_landmark": "Aniq moʻljalni yozing (masalan, Bozor oldi):",
        "ask_seats": "Nechta boʻsh joy bor? (1, 2, 3 yoki 4):",
        "ask_phone": "Telefon raqamingizni yuboring:",
        "ask_loc": "Xohlasangiz lokatsiya yuboring yoki oʻtkazib yuboring:",
        "order_sent": "✅ Buyurtmangiz <b>{n} ta</b> boʻsh haydovchiga yuborildi! Kimdir qabul qilishi bilan xabar beramiz.",
        "no_drivers": "Hozircha roʻyxatda faol haydovchilar yoʻq.",
        "choose_list": "Iltimos, roʻyxatdan tanlang:",
        "reg_name": "Ism va familiyangizni kiriting:",
        "reg_model": "Mashina rusumini yozing (masalan, Cobalt, Nexia 3):",
        "reg_num": "Mashina davlat raqamini yozing (masalan, 10 A 123 AA):",
        "reg_photo": "📸 <b>Mashinangiz rasmini (raqami koʻringan holda)</b> yuboring:",
        "reg_done_free": "🎉 <b>Tabriklaymiz, roʻyxatdan oʻtdingiz!</b>\n\nXizmat hozircha mutlaqo <b>bepul</b>.\nIshni boshlash uchun <b>«🟢 Boʻshman»</b> tugmasini bosing!",
        "reg_done_paid": "🎉 <b>Tabriklaymiz, roʻyxatdan oʻtdingiz!</b>\n\n🎁 Sizga <b>{days} kunlik bepul sinov muddati</b> berildi ({date} gacha).\nIshni boshlash uchun <b>«🟢 Boʻshman»</b> tugmasini bosing!",
        "send_photo": "❗ Iltimos, rasm (foto) koʻrinishida yuboring.",
        "status_ok": "✅ <b>Holatingiz yangilandi!</b>\n{st} | {fr} → {to}\n📍 {lm} | 💺 {seats}",
        "busy_ok": "🔴 Holatingiz <b>Bandman</b> qilib belgilandi.",
        "pay_info": "💳 <b>Ravot Taxi — Oylik obuna</b>\n\n💰 Narxi: <b>{price}</b> ({days} kun)\n💳 Karta: <code>{card}</code>\n👤 Egasi: <b>{owner}</b>\n\nToʻlov chekini (skrinshot) shu yerga yuboring.",
        "pay_sent": "✅ <b>Chekingiz adminga yuborildi!</b> Tasdiqlangach obunangiz uzaytiriladi.",
    },
    "uz_cyrl": {
        "welcome": "🚕 <b>Ravot Taxi</b> ботига хуш келибсиз!\n\nБўш машиналарни кўриш учун <b>Mini App</b> ёки <b>Ҳайдовчилар рўйхати</b> тугмасини босинг.",
        "btn_miniapp": "🚕 Такси топиш (Mini App)",
        "btn_list": "📋 Ҳайдовчилар рўйхати",
        "btn_order": "📞 Такси чақириш",
        "btn_reg": "🚘 Ҳайдовчи бўлиш",
        "btn_free": "🟢 Бўшман",
        "btn_onway": "🟡 Йўлга чиқяпман",
        "btn_busy": "🔴 Бандман",
        "btn_pay": "💳 Обунани узайтириш",
        "btn_profile": "👤 Профилим",
        "btn_feedback": "💬 Талаб ва таклифлар",
        "btn_lang": "🌐 Тилни ўзгартириш",
        "btn_admin": "👑 Админ панель",
        "btn_back": "🔙 Орқага",
        "btn_phone": "📱 Рақамни юбориш",
        "btn_loc": "📍 Локация юбориш",
        "btn_skip": "⏭ Ўтказиб юбориш",
        "cancelled": "Бош менюга қайтдингиз.",
        "sub_expired": "⛔ <b>Обуна муддатингиз тугаган!</b>\n\nДавом этиш учун обунани узайтиринг: <b>{price}</b> ({days} кун)",
        "banned": "⛔ <b>Сиз админ томонидан блоклангансиз.</b>",
        "muted": "⏳ <b>Сизга вақтинчалик чеклов қўйилган.</b>\nТугаш вақти: <b>{until}</b>",
        "feedback_txt": "📣 <b>Талаб ва таклифлар гуруҳи</b>\n\nФикр, таклиф ёки шикоятингиз бўлса, гуруҳимизга ёзишингиз мумкин:",
        "feedback_btn": "💬 Гуруҳга қўшилиш",
        "ask_from": "Қаердан?",
        "ask_to": "Қаерга?",
        "ask_landmark": "Аниқ мўлжални ёзинг (масалан, Бозор олди):",
        "ask_seats": "Нечта бўш жой бор? (1, 2, 3 ёки 4):",
        "ask_phone": "Телефон рақамингизни юборинг:",
        "ask_loc": "Хоҳласангиз локация юборинг ёки ўтказиб юборинг:",
        "order_sent": "✅ Буюртмангиз <b>{n} та</b> бўш ҳайдовчига юборилди! Кимдир қабул қилиши билан хабар берамиз.",
        "no_drivers": "Ҳозирча рўйхатда фаол ҳайдовчилар йўқ.",
        "choose_list": "Илтимос, рўйхатдан танланг:",
        "reg_name": "Исм ва фамилиянгизни киритинг:",
        "reg_model": "Машина русумини ёзинг (масалан, Cobalt, Nexia 3):",
        "reg_num": "Машина давлат рақамини ёзинг (масалан, 10 A 123 AA):",
        "reg_photo": "📸 <b>Машинангиз расмини (рақами кўринган ҳолда)</b> юборинг:",
        "reg_done_free": "🎉 <b>Табриклаймиз, рўйхатдан ўтдингиз!</b>\n\nХизмат ҳозирча мутлақо <b>бепул</b>.\nИшни бошлаш учун <b>«🟢 Бўшман»</b> тугмасини босинг!",
        "reg_done_paid": "🎉 <b>Табриклаймиз, рўйхатдан ўтдингиз!</b>\n\n🎁 Сизга <b>{days} кунлик бепул синов муддати</b> берилди ({date} гача).\nИшни бошлаш учун <b>«🟢 Бўшман»</b> тугмасини босинг!",
        "send_photo": "❗ Илтимос, расм (фото) кўринишида юборинг.",
        "status_ok": "✅ <b>Ҳолатингиз янгиланди!</b>\n{st} | {fr} → {to}\n📍 {lm} | 💺 {seats}",
        "busy_ok": "🔴 Ҳолатингиз <b>Бандман</b> қилиб белгиланди.",
        "pay_info": "💳 <b>Ravot Taxi — Ойлик обуна</b>\n\n💰 Нархи: <b>{price}</b> ({days} кун)\n💳 Карта: <code>{card}</code>\n👤 Эгаси: <b>{owner}</b>\n\nТўлов чекини (скриншот) шу ерга юборинг.",
        "pay_sent": "✅ <b>Чекингиз админга юборилди!</b> Тасдиқлангач обунангиз узайтирилади.",
    },
    "ru": {
        "welcome": "🚕 Добро пожаловать в <b>Ravot Taxi</b>!\n\nЧтобы найти свободную машину, нажмите <b>Mini App</b> или <b>Список водителей</b>.",
        "btn_miniapp": "🚕 Найти такси (Mini App)",
        "btn_list": "📋 Список водителей",
        "btn_order": "📞 Вызвать такси",
        "btn_reg": "🚘 Стать водителем",
        "btn_free": "🟢 Свободен",
        "btn_onway": "🟡 Выезжаю",
        "btn_busy": "🔴 Занят",
        "btn_pay": "💳 Продлить подписку",
        "btn_profile": "👤 Профиль",
        "btn_feedback": "💬 Жалобы и предложения",
        "btn_lang": "🌐 Сменить язык",
        "btn_admin": "👑 Админ панель",
        "btn_back": "🔙 Назад",
        "btn_phone": "📱 Отправить номер",
        "btn_loc": "📍 Отправить локацию",
        "btn_skip": "⏭ Пропустить",
        "cancelled": "Вы вернулись в главное меню.",
        "sub_expired": "⛔ <b>Срок вашей подписки истёк!</b>\n\nДля продолжения продлите подписку: <b>{price}</b> ({days} дней)",
        "banned": "⛔ <b>Вы заблокированы администратором.</b>",
        "muted": "⏳ <b>Вам выдано временное ограничение.</b>\nДо: <b>{until}</b>",
        "feedback_txt": "📣 <b>Группа жалоб и предложений</b>\n\nПо всем вопросам и предложениям пишите в нашу группу:",
        "feedback_btn": "💬 Перейти в группу",
        "ask_from": "Откуда?",
        "ask_to": "Куда?",
        "ask_landmark": "Укажите ориентир (например, у базара):",
        "ask_seats": "Сколько свободных мест? (1, 2, 3 или 4):",
        "ask_phone": "Отправьте ваш номер телефона:",
        "ask_loc": "При желании отправьте локацию или пропустите:",
        "order_sent": "✅ Ваш заказ отправлен <b>{n}</b> свободным водителям! Мы сообщим, когда его примут.",
        "no_drivers": "Сейчас нет активных водителей в списке.",
        "choose_list": "Пожалуйста, выберите из списка:",
        "reg_name": "Введите ваше имя и фамилию:",
        "reg_model": "Марка машины (например, Cobalt, Nexia 3):",
        "reg_num": "Госномер машины (например, 10 A 123 AA):",
        "reg_photo": "📸 Отправьте <b>фото машины (с видимым номером)</b>:",
        "reg_done_free": "🎉 <b>Поздравляем, вы зарегистрированы!</b>\n\nСервис сейчас полностью <b>бесплатный</b>.\nЧтобы начать работу, нажмите <b>«🟢 Свободен»</b>!",
        "reg_done_paid": "🎉 <b>Поздравляем, вы зарегистрированы!</b>\n\n🎁 Вам дано <b>{days} дней бесплатно</b> (до {date}).\nЧтобы начать работу, нажмите <b>«🟢 Свободен»</b>!",
        "send_photo": "❗ Пожалуйста, отправьте фотографию.",
        "status_ok": "✅ <b>Статус обновлён!</b>\n{st} | {fr} → {to}\n📍 {lm} | 💺 {seats}",
        "busy_ok": "🔴 Ваш статус изменён на <b>Занят</b>.",
        "pay_info": "💳 <b>Ravot Taxi — Подписка</b>\n\n💰 Цена: <b>{price}</b> ({days} дней)\n💳 Карта: <code>{card}</code>\n👤 Владелец: <b>{owner}</b>\n\nОтправьте скриншот чека об оплате сюда.",
        "pay_sent": "✅ <b>Чек отправлен админу!</b> Подписка продлится после подтверждения.",
    },
    "en": {
        "welcome": "🚕 Welcome to <b>Ravot Taxi</b>!\n\nTap <b>Mini App</b> or <b>Drivers list</b> to find an available car.",
        "btn_miniapp": "🚕 Find Taxi (Mini App)",
        "btn_list": "📋 Drivers list",
        "btn_order": "📞 Call a Taxi",
        "btn_reg": "🚘 Become a Driver",
        "btn_free": "🟢 Free",
        "btn_onway": "🟡 On the way",
        "btn_busy": "🔴 Busy",
        "btn_pay": "💳 Renew subscription",
        "btn_profile": "👤 Profile",
        "btn_feedback": "💬 Feedback & Support",
        "btn_lang": "🌐 Change language",
        "btn_admin": "👑 Admin panel",
        "btn_back": "🔙 Back",
        "btn_phone": "📱 Share phone",
        "btn_loc": "📍 Share location",
        "btn_skip": "⏭ Skip",
        "cancelled": "Returned to main menu.",
        "sub_expired": "⛔ <b>Your subscription has expired!</b>\n\nRenew to continue: <b>{price}</b> ({days} days)",
        "banned": "⛔ <b>You have been banned by the admin.</b>",
        "muted": "⏳ <b>You are temporarily restricted.</b>\nUntil: <b>{until}</b>",
        "feedback_txt": "📣 <b>Feedback & Support group</b>\n\nFeel free to share suggestions or report issues in our group:",
        "feedback_btn": "💬 Join group",
        "ask_from": "From where?",
        "ask_to": "Where to?",
        "ask_landmark": "Enter a landmark (e.g., near the market):",
        "ask_seats": "How many free seats? (1, 2, 3 or 4):",
        "ask_phone": "Send your phone number:",
        "ask_loc": "Share your location (optional) or skip:",
        "order_sent": "✅ Your order was sent to <b>{n}</b> available drivers! You will be notified once accepted.",
        "no_drivers": "No active drivers available right now.",
        "choose_list": "Please choose from the list:",
        "reg_name": "Enter your full name:",
        "reg_model": "Car model (e.g., Cobalt, Nexia 3):",
        "reg_num": "License plate number (e.g., 10 A 123 AA):",
        "reg_photo": "📸 Send a <b>photo of your car (plate visible)</b>:",
        "reg_done_free": "🎉 <b>Welcome! You are registered!</b>\n\nThe service is currently <b>free</b>.\nTap <b>«🟢 Free»</b> to start!",
        "reg_done_paid": "🎉 <b>Welcome! You are registered!</b>\n\n🎁 You got a <b>{days}-day free trial</b> (until {date}).\nTap <b>«🟢 Free»</b> to start!",
        "send_photo": "❗ Please send a photo.",
        "status_ok": "✅ <b>Status updated!</b>\n{st} | {fr} → {to}\n📍 {lm} | 💺 {seats}",
        "busy_ok": "🔴 Your status is now <b>Busy</b>.",
        "pay_info": "💳 <b>Ravot Taxi — Subscription</b>\n\n💰 Price: <b>{price}</b> ({days} days)\n💳 Card: <code>{card}</code>\n👤 Owner: <b>{owner}</b>\n\nSend the payment receipt screenshot here.",
        "pay_sent": "✅ <b>Receipt sent to admin!</b> Your subscription will be renewed once confirmed.",
    },
}

ALL_BTNS = {key: {T[lang][key] for lang in T} for key in T["uz"] if key.startswith("btn_")}

# ================= FSM HOLATLARI =================
class DriverReg(StatesGroup):
    full_name = State()
    phone = State()
    car_model = State()
    car_number = State()
    car_photo = State()


class DriverStatus(StatesGroup):
    from_loc = State()
    to_loc = State()
    landmark = State()
    seats = State()


class OrderState(StatesGroup):
    from_loc = State()
    to_loc = State()
    phone = State()
    location = State()


class PaymentState(StatesGroup):
    waiting_for_receipt = State()


class AdminBroadcast(StatesGroup):
    waiting_for_text = State()


class AdminAddRoute(StatesGroup):
    waiting_for_name = State()


class AdminMsgDriver(StatesGroup):
    waiting_for_text = State()


# ================= YORDAMCHI FUNKSIYALAR =================
def parse_dt(value) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "")).replace(tzinfo=None)
        except ValueError:
            return None
    return None


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


async def is_paid_mode() -> bool:
    async with db_pool.acquire() as conn:
        val = await conn.fetchval("SELECT value FROM settings WHERE key='paid_mode'")
    return val == "1"


async def set_paid_mode(enabled: bool):
    async with db_pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO settings (key, value) VALUES ('paid_mode', $1)
            ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
        """, "1" if enabled else "0")


async def get_locations() -> list[str]:
    async with db_pool.acquire() as conn:
        rows = await conn.fetch("SELECT name FROM routes ORDER BY id ASC")
    return [r["name"] for r in rows] if rows else DEFAULT_LOCATIONS


def is_sub_active(driver, paid_mode: bool = False) -> bool:
    if not driver:
        return False
    if is_admin(driver["user_id"]):
        return True
    if driver.get("is_banned"):
        return False
    mute_until = parse_dt(driver.get("mute_until"))
    if mute_until and mute_until > datetime.now():
        return False
    if not paid_mode:
        return True
    trial_end = parse_dt(driver.get("trial_end"))
    return bool(trial_end and trial_end > datetime.now())


async def get_lang(user_id: int) -> str:
    async with db_pool.acquire() as conn:
        lang = await conn.fetchval("SELECT lang FROM users WHERE user_id = $1", user_id)
    return lang if lang in T else "uz"


async def set_lang(user, lang: str):
    async with db_pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO users (user_id, full_name, username, lang, joined_at, last_seen)
            VALUES ($1, $2, $3, $4, NOW(), NOW())
            ON CONFLICT (user_id) DO UPDATE SET
                full_name = EXCLUDED.full_name,
                username = EXCLUDED.username,
                lang = EXCLUDED.lang,
                last_seen = NOW();
        """, user.id, user.full_name or "", user.username or "", lang)


async def track_user(user):
    if not user:
        return
    async with db_pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO users (user_id, full_name, username, joined_at, last_seen)
            VALUES ($1, $2, $3, NOW(), NOW())
            ON CONFLICT (user_id) DO UPDATE SET
                full_name = EXCLUDED.full_name,
                username = EXCLUDED.username,
                last_seen = NOW();
        """, user.id, user.full_name or "", user.username or "")


async def get_driver(user_id: int):
    async with db_pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM drivers WHERE user_id = $1", user_id)
        return dict(row) if row else None


# ================= BAZA (POSTGRESQL) =================
async def init_db():
    global db_pool
    db_pool = await asyncpg.create_pool(DATABASE_URL)
    async with db_pool.acquire() as conn:
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            );
        """)
        await conn.execute("""
            INSERT INTO settings (key, value) VALUES ('paid_mode', '0')
            ON CONFLICT (key) DO NOTHING;
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS routes (
                id SERIAL PRIMARY KEY,
                name TEXT UNIQUE NOT NULL
            );
        """)
        for loc in DEFAULT_LOCATIONS:
            await conn.execute("INSERT INTO routes (name) VALUES ($1) ON CONFLICT (name) DO NOTHING", loc)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS drivers (
                user_id BIGINT PRIMARY KEY,
                full_name TEXT,
                phone TEXT,
                car_model TEXT,
                car_number TEXT,
                car_photo TEXT,
                status TEXT DEFAULT '🔴 Bandman',
                from_loc TEXT,
                to_loc TEXT,
                landmark TEXT,
                seats INTEGER DEFAULT 4,
                trial_end TEXT,
                updated_at TIMESTAMP DEFAULT NOW(),
                is_approved BOOLEAN DEFAULT TRUE,
                is_banned BOOLEAN DEFAULT FALSE,
                mute_until TEXT,
                rating_sum INTEGER DEFAULT 0,
                rating_count INTEGER DEFAULT 0,
                reminded_3d BOOLEAN DEFAULT FALSE,
                reminded_1d BOOLEAN DEFAULT FALSE
            );
        """)
        for q in [
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS car_photo TEXT;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS from_loc TEXT;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS to_loc TEXT;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS landmark TEXT;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS seats INTEGER DEFAULT 4;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS trial_end TEXT;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT NOW();",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS is_approved BOOLEAN DEFAULT TRUE;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS is_banned BOOLEAN DEFAULT FALSE;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS mute_until TEXT;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS rating_sum INTEGER DEFAULT 0;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS rating_count INTEGER DEFAULT 0;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS reminded_3d BOOLEAN DEFAULT FALSE;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS reminded_1d BOOLEAN DEFAULT FALSE;",
        ]:
            await conn.execute(q)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id BIGINT PRIMARY KEY,
                full_name TEXT,
                username TEXT,
                lang TEXT DEFAULT NULL,
                joined_at TIMESTAMP DEFAULT NOW(),
                last_seen TIMESTAMP DEFAULT NOW()
            );
        """)
        await conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS lang TEXT DEFAULT NULL;")

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id SERIAL PRIMARY KEY,
                passenger_id BIGINT,
                from_loc TEXT,
                to_loc TEXT,
                phone TEXT,
                lat DOUBLE PRECISION,
                lon DOUBLE PRECISION,
                accepted_by BIGINT DEFAULT NULL,
                created_at TIMESTAMP DEFAULT NOW()
            );
        """)


# ================= KLAVIATURALAR =================
def lang_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🇺🇿 Oʻzbek", callback_data="lang:uz"),
            InlineKeyboardButton(text="🇺🇿 Ўзбек", callback_data="lang:uz_cyrl"),
        ],
        [
            InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru"),
            InlineKeyboardButton(text="🇬🇧 English", callback_data="lang:en"),
        ],
        [InlineKeyboardButton(text="🔙 Orqaga", callback_data="go_home")],
    ])


def main_menu_kb(lang: str, driver: dict | None = None, user_id: int = 0, paid_mode: bool = False):
    t = T[lang]
    is_drv = bool(driver)
    buttons = [
        [KeyboardButton(text=t["btn_miniapp"], web_app=WebAppInfo(url=MINI_APP_URL))],
        [KeyboardButton(text=t["btn_list"]), KeyboardButton(text=t["btn_order"])],
    ]
    if is_drv:
        buttons.append([KeyboardButton(text=t["btn_free"]), KeyboardButton(text=t["btn_onway"])])
        if paid_mode:
            buttons.append([KeyboardButton(text=t["btn_busy"]), KeyboardButton(text=t["btn_pay"])])
        else:
            buttons.append([KeyboardButton(text=t["btn_busy"])])
        buttons.append([KeyboardButton(text=t["btn_profile"]), KeyboardButton(text=t["btn_feedback"])])
    else:
        buttons.append([KeyboardButton(text=t["btn_reg"]), KeyboardButton(text=t["btn_feedback"])])

    row_last = [KeyboardButton(text=t["btn_lang"])]
    if is_admin(user_id):
        row_last.append(KeyboardButton(text=t["btn_admin"]))
    buttons.append(row_last)
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)


def sub_expired_kb(lang: str):
    t = T[lang]
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t["btn_pay"])],
            [KeyboardButton(text=t["btn_profile"])],
            [KeyboardButton(text=t["btn_back"])],
        ],
        resize_keyboard=True,
    )


async def loc_kb(lang: str):
    locations = await get_locations()
    rows = [[KeyboardButton(text=loc) for loc in locations[i:i + 2]] for i in range(0, len(locations), 2)]
    rows.append([KeyboardButton(text=T[lang]["btn_back"])])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def back_kb(lang: str):
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=T[lang]["btn_back"])]], resize_keyboard=True)


def phone_kb(lang: str):
    t = T[lang]
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t["btn_phone"], request_contact=True)],
            [KeyboardButton(text=t["btn_back"])],
        ],
        resize_keyboard=True,
    )


def gps_kb(lang: str):
    t = T[lang]
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t["btn_loc"], request_location=True)],
            [KeyboardButton(text=t["btn_skip"]), KeyboardButton(text=t["btn_back"])],
        ],
        resize_keyboard=True,
    )


def admin_home_kb(paid_mode: bool):
    tarif_text = "💰 Tarif: Pullik (Oʻchirish)" if paid_mode else "🆓 Tarif: Bepul (Pullikni yoqish)"
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📊 Statistika", callback_data="adm:stats"),
            InlineKeyboardButton(text="📍 Yoʻnalishlar", callback_data="adm:routes"),
        ],
        [
            InlineKeyboardButton(text="🚘 Haydovchilar", callback_data="adm:drivers"),
            InlineKeyboardButton(text="📦 Buyurtmalar", callback_data="adm:orders"),
        ],
        [
            InlineKeyboardButton(text="👥 Foydalanuvchilar", callback_data="adm:users"),
            InlineKeyboardButton(text="📢 Eʼlon yuborish", callback_data="adm:broadcast"),
        ],
        [InlineKeyboardButton(text=tarif_text, callback_data="adm:toggle_paid")],
        [InlineKeyboardButton(text="🔙 Orqaga", callback_data="go_home")],
    ])


def back_to_admin_kb():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Orqaga", callback_data="adm:home")]])


# ================= /START VA TIL TANLASH =================
@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await track_user(message.from_user)
    async with db_pool.acquire() as conn:
        lang = await conn.fetchval("SELECT lang FROM users WHERE user_id = $1", message.from_user.id)

    if not lang or lang not in T:
        await message.answer(
            "🌐 Tilni tanlang / Тилни танланг / Выберите язык / Choose language:",
            reply_markup=lang_kb(),
        )
        return

    await show_home(message, lang)


@dp.message(F.text.in_(ALL_BTNS["btn_lang"]))
async def change_lang_cmd(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🌐 Tilni tanlang / Тилни танланг / Выберите язык / Choose language:",
        reply_markup=lang_kb(),
    )


@dp.callback_query(F.data == "go_home")
async def on_go_home(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    lang = await get_lang(callback.from_user.id)
    try:
        await callback.message.delete()
    except Exception:
        pass
    await show_home(callback.message, lang, user_id=callback.from_user.id)
    await callback.answer()


@dp.callback_query(F.data.startswith("lang:"))
async def on_lang_selected(callback: CallbackQuery):
    lang = callback.data.split(":")[1]
    if lang not in T:
        lang = "uz"
    await set_lang(callback.from_user, lang)
    try:
        await callback.message.delete()
    except Exception:
        pass
    await show_home(callback.message, lang, user_id=callback.from_user.id)
    await callback.answer()


async def show_home(message: Message, lang: str, user_id: int | None = None):
    uid = user_id or message.from_user.id
    t = T[lang]
    paid_mode = await is_paid_mode()
    driver = await get_driver(uid)
    if driver and not is_admin(uid):
        if driver.get("is_banned"):
            await message.answer(t["banned"], parse_mode="HTML")
            return
        mute_until = parse_dt(driver.get("mute_until"))
        if mute_until and mute_until > datetime.now():
            await message.answer(t["muted"].format(until=mute_until.strftime("%d.%m.%Y %H:%M")), parse_mode="HTML")
            return
        if paid_mode and not is_sub_active(driver, paid_mode):
            await message.answer(t["sub_expired"].format(price=SUB_PRICE, days=SUB_DAYS), parse_mode="HTML", reply_markup=sub_expired_kb(lang))
            return

    await message.answer(t["welcome"], parse_mode="HTML", reply_markup=main_menu_kb(lang, driver, uid, paid_mode))


@dp.message(F.text.in_(ALL_BTNS["btn_back"]))
@dp.message(Command("cancel"))
async def cmd_back(message: Message, state: FSMContext):
    await state.clear()
    lang = await get_lang(message.from_user.id)
    paid_mode = await is_paid_mode()
    driver = await get_driver(message.from_user.id)
    if driver and paid_mode and not is_sub_active(driver, paid_mode):
        await message.answer(T[lang]["cancelled"], reply_markup=sub_expired_kb(lang))
    else:
        await message.answer(T[lang]["cancelled"], reply_markup=main_menu_kb(lang, driver, message.from_user.id, paid_mode))


@dp.message(F.text.in_(ALL_BTNS["btn_feedback"]))
async def feedback_group(message: Message):
    lang = await get_lang(message.from_user.id)
    t = T[lang]
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t["feedback_btn"], url=FEEDBACK_GROUP_URL)],
        [InlineKeyboardButton(text=t["btn_back"], callback_data="go_home")],
    ])
    await message.answer(t["feedback_txt"], parse_mode="HTML", reply_markup=kb)


# ================= HAYDOVCHILAR ROʻYXATI =================
@dp.message(F.text.in_(ALL_BTNS["btn_list"]))
async def show_drivers_list(message: Message):
    lang = await get_lang(message.from_user.id)
    paid_mode = await is_paid_mode()
    async with db_pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT * FROM drivers
            WHERE is_banned = FALSE
            ORDER BY CASE WHEN status = '🟢 Boʻshman' THEN 1 WHEN status = '🟡 Yoʻlga chiqyapman' THEN 2 ELSE 3 END, updated_at DESC
        """)
    active = [dict(r) for r in rows if is_sub_active(dict(r), paid_mode)]
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=T[lang]["btn_back"], callback_data="go_home")]])
    if not active:
        await message.answer(T[lang]["no_drivers"], reply_markup=kb)
        return

    lines = [f"{T[lang]['btn_list']}\n"]
    for i, r in enumerate(active, 1):
        rating = f" | ⭐ {r['rating_sum']/r['rating_count']:.1f}" if r.get("rating_count", 0) > 0 else ""
        route = ""
        if r.get("from_loc") and r.get("to_loc") and r.get("status") != "🔴 Bandman":
            route = f"\n   📍 {r['from_loc']} → {r['to_loc']} ({r.get('landmark') or ''}) | 💺 {r.get('seats') or 4}"
        lines.append(f"{i}. {r['status']} — <b>{r['full_name']}</b>{rating}\n   🚘 {r['car_model']} ({r['car_number']}) | 📞 {r['phone']}{route}")
    await message.answer("\n".join(lines), parse_mode="HTML", reply_markup=kb)


# ================= HAYDOVCHI ROʻYXATDAN OʻTISH =================
@dp.message(F.text.in_(ALL_BTNS["btn_reg"]))
async def driver_reg_start(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    driver = await get_driver(message.from_user.id)
    if driver:
        await show_home(message, lang)
        return
    await state.set_state(DriverReg.full_name)
    await message.answer(T[lang]["reg_name"], reply_markup=back_kb(lang))


@dp.message(DriverReg.full_name)
async def driver_reg_name(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    await state.update_data(full_name=message.text.strip())
    await state.set_state(DriverReg.phone)
    await message.answer(T[lang]["ask_phone"], reply_markup=phone_kb(lang))


@dp.message(DriverReg.phone, F.contact)
@dp.message(DriverReg.phone, F.text)
async def driver_reg_phone(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    phone = message.contact.phone_number if message.contact else message.text.strip()
    await state.update_data(phone=phone)
    await state.set_state(DriverReg.car_model)
    await message.answer(T[lang]["reg_model"], reply_markup=back_kb(lang))


@dp.message(DriverReg.car_model)
async def driver_reg_model(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    await state.update_data(car_model=message.text.strip())
    await state.set_state(DriverReg.car_number)
    await message.answer(T[lang]["reg_num"], reply_markup=back_kb(lang))


@dp.message(DriverReg.car_number)
async def driver_reg_number(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    await state.update_data(car_number=message.text.strip())
    await state.set_state(DriverReg.car_photo)
    await message.answer(T[lang]["reg_photo"], parse_mode="HTML", reply_markup=back_kb(lang))


@dp.message(DriverReg.car_photo, F.photo)
async def driver_reg_finish(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    paid_mode = await is_paid_mode()
    data = await state.get_data()
    photo_id = message.photo[-1].file_id
    uid = message.from_user.id
    trial_end_dt = datetime.now() + timedelta(days=TRIAL_DAYS)
    trial_end_str = trial_end_dt.isoformat()
    date_str = trial_end_dt.strftime("%d.%m.%Y")

    async with db_pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO drivers (user_id, full_name, phone, car_model, car_number, car_photo, status, trial_end, is_approved, is_banned, updated_at)
            VALUES ($1, $2, $3, $4, $5, $6, '🔴 Bandman', $7, TRUE, FALSE, NOW())
            ON CONFLICT (user_id) DO UPDATE SET
                full_name=EXCLUDED.full_name, phone=EXCLUDED.phone, car_model=EXCLUDED.car_model,
                car_number=EXCLUDED.car_number, car_photo=EXCLUDED.car_photo, trial_end=EXCLUDED.trial_end,
                is_approved=TRUE, updated_at=NOW();
        """, uid, data["full_name"], data["phone"], data["car_model"], data["car_number"], photo_id, trial_end_str)
    await state.clear()

    if ADMIN_ID:
        cap = (
            f"🆕 <b>Yangi haydovchi qoʻshildi!</b>\n\n"
            f"👤 Ism: <b>{data['full_name']}</b>\n"
            f"🆔 ID: <code>{uid}</code>\n"
            f"📞 Telefon: <b>{data['phone']}</b>\n"
            f"🚘 Mashina: <b>{data['car_model']}</b> ({data['car_number']})"
        )
        try:
            await bot.send_photo(ADMIN_ID, photo=photo_id, caption=cap, parse_mode="HTML")
        except Exception:
            pass

    driver = await get_driver(uid)
    txt = T[lang]["reg_done_paid"].format(days=TRIAL_DAYS, date=date_str) if paid_mode else T[lang]["reg_done_free"]
    await message.answer(txt, parse_mode="HTML", reply_markup=main_menu_kb(lang, driver, uid, paid_mode))


@dp.message(DriverReg.car_photo)
async def driver_reg_photo_err(message: Message):
    lang = await get_lang(message.from_user.id)
    await message.answer(T[lang]["send_photo"], parse_mode="HTML", reply_markup=back_kb(lang))


# ================= PROFIL VA HOLATLAR =================
@dp.message(F.text.in_(ALL_BTNS["btn_profile"]))
async def show_profile(message: Message):
    lang = await get_lang(message.from_user.id)
    paid_mode = await is_paid_mode()
    driver = await get_driver(message.from_user.id)
    if not driver:
        return
    adm = is_admin(driver["user_id"])
    end_dt = parse_dt(driver.get("trial_end"))
    if adm:
        end_str = "♾ Admin"
    elif not paid_mode:
        end_str = "♾ Bepul"
    else:
        end_str = end_dt.strftime("%d.%m.%Y") if end_dt else "—"
    rating = f"⭐ {driver['rating_sum']/driver['rating_count']:.1f} ({driver['rating_count']})" if driver.get("rating_count", 0) > 0 else "—"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=T[lang]["btn_back"], callback_data="go_home")]])
    await message.answer(
        f"👤 <b>{driver['full_name']}</b>\n📞 {driver['phone']}\n🚘 {driver['car_model']} ({driver['car_number']})\n"
        f"Holat: {driver['status']}\n⭐ {rating}\n📅 {end_str}",
        parse_mode="HTML",
        reply_markup=kb,
    )


@dp.message(F.text.in_(ALL_BTNS["btn_free"] | ALL_BTNS["btn_onway"]))
async def status_start(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    paid_mode = await is_paid_mode()
    driver = await get_driver(message.from_user.id)
    if not driver or not is_sub_active(driver, paid_mode):
        await message.answer(T[lang]["sub_expired"].format(price=SUB_PRICE, days=SUB_DAYS), parse_mode="HTML", reply_markup=sub_expired_kb(lang))
        return
    st_val = "🟢 Boʻshman" if message.text in ALL_BTNS["btn_free"] else "🟡 Yoʻlga chiqyapman"
    await state.update_data(new_status=st_val)
    await state.set_state(DriverStatus.from_loc)
    await message.answer(T[lang]["ask_from"], reply_markup=await loc_kb(lang))


@dp.message(DriverStatus.from_loc)
async def status_from(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    locations = await get_locations()
    if message.text not in locations:
        return await message.answer(T[lang]["choose_list"], reply_markup=await loc_kb(lang))
    await state.update_data(from_loc=message.text)
    await state.set_state(DriverStatus.to_loc)
    await message.answer(T[lang]["ask_to"], reply_markup=await loc_kb(lang))


@dp.message(DriverStatus.to_loc)
async def status_to(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    locations = await get_locations()
    if message.text not in locations:
        return await message.answer(T[lang]["choose_list"], reply_markup=await loc_kb(lang))
    await state.update_data(to_loc=message.text)
    await state.set_state(DriverStatus.landmark)
    await message.answer(T[lang]["ask_landmark"], reply_markup=back_kb(lang))


@dp.message(DriverStatus.landmark)
async def status_landmark(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    await state.update_data(landmark=message.text.strip())
    await state.set_state(DriverStatus.seats)
    await message.answer(T[lang]["ask_seats"], reply_markup=back_kb(lang))


@dp.message(DriverStatus.seats)
async def status_finish(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    paid_mode = await is_paid_mode()
    seats = int(message.text) if message.text.isdigit() else 4
    data = await state.get_data()
    async with db_pool.acquire() as conn:
        await conn.execute("""
            UPDATE drivers SET status=$1, from_loc=$2, to_loc=$3, landmark=$4, seats=$5, updated_at=NOW()
            WHERE user_id=$6
        """, data["new_status"], data["from_loc"], data["to_loc"], data["landmark"], seats, message.from_user.id)
    await state.clear()
    driver = await get_driver(message.from_user.id)
    await message.answer(
        T[lang]["status_ok"].format(st=data["new_status"], fr=data["from_loc"], to=data["to_loc"], lm=data["landmark"], seats=seats),
        parse_mode="HTML",
        reply_markup=main_menu_kb(lang, driver, message.from_user.id, paid_mode),
    )


@dp.message(F.text.in_(ALL_BTNS["btn_busy"]))
async def status_busy(message: Message, state: FSMContext):
    await state.clear()
    lang = await get_lang(message.from_user.id)
    paid_mode = await is_paid_mode()
    driver = await get_driver(message.from_user.id)
    if not driver or not is_sub_active(driver, paid_mode):
        return
    async with db_pool.acquire() as conn:
        await conn.execute("UPDATE drivers SET status='🔴 Bandman', updated_at=NOW() WHERE user_id=$1", message.from_user.id)
    await message.answer(T[lang]["busy_ok"], parse_mode="HTML", reply_markup=main_menu_kb(lang, driver, message.from_user.id, paid_mode))


# ================= BUYURTMA (GPS + QABUL QILISH TUGMASI) =================
@dp.message(F.text.in_(ALL_BTNS["btn_order"]))
async def order_start(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    await state.set_state(OrderState.from_loc)
    await message.answer(T[lang]["ask_from"], reply_markup=await loc_kb(lang))


@dp.message(OrderState.from_loc)
async def order_from(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    locations = await get_locations()
    if message.text not in locations:
        return await message.answer(T[lang]["choose_list"], reply_markup=await loc_kb(lang))
    await state.update_data(from_loc=message.text)
    await state.set_state(OrderState.to_loc)
    await message.answer(T[lang]["ask_to"], reply_markup=await loc_kb(lang))


@dp.message(OrderState.to_loc)
async def order_to(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    locations = await get_locations()
    if message.text not in locations:
        return await message.answer(T[lang]["choose_list"], reply_markup=await loc_kb(lang))
    await state.update_data(to_loc=message.text)
    await state.set_state(OrderState.phone)
    await message.answer(T[lang]["ask_phone"], reply_markup=phone_kb(lang))


@dp.message(OrderState.phone, F.contact)
@dp.message(OrderState.phone, F.text)
async def order_phone(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    phone = message.contact.phone_number if message.contact else message.text.strip()
    await state.update_data(phone=phone)
    await state.set_state(OrderState.location)
    await message.answer(T[lang]["ask_loc"], reply_markup=gps_kb(lang))


@dp.message(OrderState.location)
async def order_finish(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    paid_mode = await is_paid_mode()
    data = await state.get_data()
    lat = message.location.latitude if message.location else None
    lon = message.location.longitude if message.location else None
    await state.clear()

    async with db_pool.acquire() as conn:
        order_id = await conn.fetchval("""
            INSERT INTO orders (passenger_id, from_loc, to_loc, phone, lat, lon)
            VALUES ($1, $2, $3, $4, $5, $6) RETURNING id
        """, message.from_user.id, data["from_loc"], data["to_loc"], data["phone"], lat, lon)
        active_drivers = await conn.fetch("SELECT * FROM drivers WHERE is_banned=FALSE AND status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman')")

    gps_line = f"\n🗺 <a href='https://maps.google.com/?q={lat},{lon}'>Google Maps</a>" if lat and lon else ""
    text = f"🚨 <b>Buyurtma #{order_id}</b>\n📍 <b>{data['from_loc']} → {data['to_loc']}</b>\n📞 <b>{data['phone']}</b>{gps_line}"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ Buyurtmani oldim", callback_data=f"take:{order_id}")]])

    sent = 0
    for row in active_drivers:
        if is_sub_active(dict(row), paid_mode):
            try:
                await bot.send_message(row["user_id"], text, parse_mode="HTML", reply_markup=kb)
                sent += 1
            except Exception:
                pass

    driver = await get_driver(message.from_user.id)
    await message.answer(T[lang]["order_sent"].format(n=sent), parse_mode="HTML", reply_markup=main_menu_kb(lang, driver, message.from_user.id, paid_mode))


@dp.callback_query(F.data.startswith("take:"))
async def take_order(callback: CallbackQuery):
    order_id = int(callback.data.split(":")[1])
    driver_id = callback.from_user.id
    async with db_pool.acquire() as conn:
        res = await conn.fetchrow("UPDATE orders SET accepted_by=$1 WHERE id=$2 AND accepted_by IS NULL RETURNING passenger_id, phone", driver_id, order_id)
    if not res:
        await callback.answer("Bu buyurtma olib boʻlingan!", show_alert=True)
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        return

    driver = await get_driver(driver_id)
    try:
        await callback.message.edit_text((callback.message.text or "") + "\n\n✅ <b>Siz qabul qildingiz!</b>", parse_mode="HTML")
    except Exception:
        pass
    await callback.answer("Buyurtma sizniki!")

    if driver:
        rate_kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=f"{s}⭐", callback_data=f"rate:{driver_id}:{s}") for s in range(1, 6)
        ]])
        try:
            await bot.send_message(
                res["passenger_id"],
                f"🚕 <b>Buyurtmangiz qabul qilindi!</b>\n👤 <b>{driver['full_name']}</b>\n🚘 {driver['car_model']} ({driver['car_number']})\n📞 <b>{driver['phone']}</b>",
                parse_mode="HTML",
                reply_markup=rate_kb,
            )
        except Exception:
            pass


@dp.callback_query(F.data.startswith("rate:"))
async def handle_rating(callback: CallbackQuery):
    _, drv_id, stars = callback.data.split(":")
    async with db_pool.acquire() as conn:
        await conn.execute("UPDATE drivers SET rating_sum=rating_sum+$1, rating_count=rating_count+1 WHERE user_id=$2", int(stars), int(drv_id))
    await callback.message.edit_text(f"⭐ Rahmat! <b>{stars}/5</b>", parse_mode="HTML")
    await callback.answer()


# ================= OBUNA VA TOʻLOV =================
@dp.message(F.text.in_(ALL_BTNS["btn_pay"]))
async def start_payment(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    if not await is_paid_mode():
        await show_home(message, lang)
        return
    await state.set_state(PaymentState.waiting_for_receipt)
    await message.answer(
        T[lang]["pay_info"].format(price=SUB_PRICE, days=SUB_DAYS, card=CARD_NUMBER, owner=CARD_OWNER),
        parse_mode="HTML",
        reply_markup=back_kb(lang),
    )


@dp.message(PaymentState.waiting_for_receipt, F.photo)
async def receive_receipt(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    paid_mode = await is_paid_mode()
    uid = message.from_user.id
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=f"✅ +{SUB_DAYS} kun", callback_data=f"pay_ok:{uid}"),
        InlineKeyboardButton(text="❌ Rad etish", callback_data=f"pay_no:{uid}"),
    ]])
    await bot.send_photo(ADMIN_ID, photo=message.photo[-1].file_id, caption=f"🧾 Toʻlov cheki!\n👤 {message.from_user.full_name}\n🆔 <code>{uid}</code>", parse_mode="HTML", reply_markup=kb)
    await state.clear()
    driver = await get_driver(uid)
    await message.answer(T[lang]["pay_sent"], parse_mode="HTML", reply_markup=main_menu_kb(lang, driver, uid, paid_mode) if (driver and is_sub_active(driver, paid_mode)) else sub_expired_kb(lang))


@dp.callback_query(F.data.startswith("pay_ok:"))
async def approve_payment(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("Faqat admin!", show_alert=True)
    try:
        uid = int(callback.data.split(":")[1])
        paid_mode = await is_paid_mode()
        async with db_pool.acquire() as conn:
            row = await conn.fetchrow("SELECT trial_end FROM drivers WHERE user_id=$1", uid)
            now = datetime.now()
            old = parse_dt(row["trial_end"]) if row else None
            new_end = (old + timedelta(days=SUB_DAYS)) if (old and old > now) else (now + timedelta(days=SUB_DAYS))
            await conn.execute("UPDATE drivers SET trial_end=$1, reminded_3d=FALSE, reminded_1d=FALSE WHERE user_id=$2", new_end.isoformat(), uid)
        ds = new_end.strftime("%d.%m.%Y")
        new_cap = (callback.message.caption or callback.message.text or "") + f"\n\n✅ +{SUB_DAYS} kun ({ds})"
        try:
            if callback.message.photo:
                await callback.message.edit_caption(caption=new_cap, parse_mode="HTML")
            else:
                await callback.message.edit_text(text=new_cap, parse_mode="HTML")
        except Exception:
            await callback.message.answer(f"✅ Toʻlov tasdiqlandi! (<code>{uid}</code> → {ds})", parse_mode="HTML")
        d_lang = await get_lang(uid)
        drv = await get_driver(uid)
        try:
            await bot.send_message(uid, f"🎉 Obunangiz {ds} gacha uzaytirildi!", reply_markup=main_menu_kb(d_lang, drv, uid, paid_mode))
        except Exception:
            pass
        await callback.answer("Tasdiqlandi!", show_alert=True)
    except Exception as e:
        await callback.answer(f"Xato: {e}"[:190], show_alert=True)


@dp.callback_query(F.data.startswith("pay_no:"))
async def reject_payment(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("Faqat admin!", show_alert=True)
    try:
        uid = int(callback.data.split(":")[1])
        new_cap = (callback.message.caption or callback.message.text or "") + "\n\n❌ RAD ETILDI"
        try:
            if callback.message.photo:
                await callback.message.edit_caption(caption=new_cap, parse_mode="HTML")
            else:
                await callback.message.edit_text(text=new_cap, parse_mode="HTML")
        except Exception:
            await callback.message.answer(f"❌ Toʻlov rad etildi (<code>{uid}</code>).", parse_mode="HTML")
        try:
            await bot.send_message(uid, "❌ Toʻlov cheki rad etildi.")
        except Exception:
            pass
        await callback.answer("Rad etildi!", show_alert=True)
    except Exception as e:
        await callback.answer(f"Xato: {e}"[:190], show_alert=True)


# ================= KENGAYTIRILGAN ADMIN PANEL =================
@dp.message(F.text.in_(ALL_BTNS["btn_admin"]))
@dp.message(Command("admin"))
async def admin_panel(message: Message):
    if not is_admin(message.from_user.id):
        return
    paid_mode = await is_paid_mode()
    st = "Pullik (faol)" if paid_mode else "Bepul (toʻlovlar yashirilgan)"
    await message.answer(
        f"👑 <b>Ravot Taxi — Admin panel</b>\nHozirgi rejim: <b>{st}</b>\nKerakli boʻlimni tanlang:",
        parse_mode="HTML",
        reply_markup=admin_home_kb(paid_mode),
    )


@dp.callback_query(F.data == "adm:home")
async def adm_home_cb(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    await state.clear()
    paid_mode = await is_paid_mode()
    st = "Pullik (faol)" if paid_mode else "Bepul (toʻlovlar yashirilgan)"
    try:
        await callback.message.edit_text(
            f"👑 <b>Ravot Taxi — Admin panel</b>\nHozirgi rejim: <b>{st}</b>\nKerakli boʻlimni tanlang:",
            parse_mode="HTML",
            reply_markup=admin_home_kb(paid_mode),
        )
    except Exception:
        await callback.message.answer(
            f"👑 <b>Ravot Taxi — Admin panel</b>\nHozirgi rejim: <b>{st}</b>\nKerakli boʻlimni tanlang:",
            parse_mode="HTML",
            reply_markup=admin_home_kb(paid_mode),
        )
    await callback.answer()


@dp.callback_query(F.data == "adm:toggle_paid")
async def adm_toggle_paid(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    new_val = not (await is_paid_mode())
    await set_paid_mode(new_val)
    st = "Pullik (faol)" if new_val else "Bepul (toʻlovlar yashirilgan)"
    await callback.message.edit_text(
        f"👑 <b>Ravot Taxi — Admin panel</b>\nHozirgi rejim: <b>{st}</b>\nKerakli boʻlimni tanlang:",
        parse_mode="HTML",
        reply_markup=admin_home_kb(new_val),
    )
    await callback.answer("Pullik tarif yoqildi!" if new_val else "Bepul rejim yoqildi!", show_alert=True)


# --- 1. Kengaytirilgan statistika ---
@dp.callback_query(F.data == "adm:stats")
async def adm_stats(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    async with db_pool.acquire() as conn:
        u_all = await conn.fetchval("SELECT COUNT(*) FROM users")
        u_today = await conn.fetchval("SELECT COUNT(*) FROM users WHERE joined_at >= CURRENT_DATE")
        d_all = await conn.fetchval("SELECT COUNT(*) FROM drivers")
        d_free = await conn.fetchval("SELECT COUNT(*) FROM drivers WHERE status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman') AND is_banned=FALSE")
        d_ban = await conn.fetchval("SELECT COUNT(*) FROM drivers WHERE is_banned=TRUE")
        o_all = await conn.fetchval("SELECT COUNT(*) FROM orders")
        o_ok = await conn.fetchval("SELECT COUNT(*) FROM orders WHERE accepted_by IS NOT NULL")
        o_today = await conn.fetchval("SELECT COUNT(*) FROM orders WHERE created_at >= CURRENT_DATE")
        lang_rows = await conn.fetch("SELECT COALESCE(lang, 'uz') AS l, COUNT(*) AS c FROM users GROUP BY l")
    langs = {r["l"]: r["c"] for r in lang_rows}
    text = (
        f"📊 <b>Kengaytirilgan statistika</b>\n\n"
        f"👥 Foydalanuvchilar: <b>{u_all}</b> (bugun: +{u_today})\n"
        f"🚘 Haydovchilar: <b>{d_all}</b> (boʻsh/yoʻlda: {d_free} | blok: {d_ban})\n"
        f"📦 Buyurtmalar: <b>{o_all}</b> (bugun: {o_today} | olingan: {o_ok})\n\n"
        f"🌐 <b>Tillar boʻyicha:</b>\n"
        f"🇺🇿 Oʻzbek: {langs.get('uz', 0)} | ЎЗ: {langs.get('uz_cyrl', 0)}\n"
        f"🇷🇺 Рус: {langs.get('ru', 0)} | 🇬🇧 EN: {langs.get('en', 0)}"
    )
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=back_to_admin_kb())
    await callback.answer()


# --- 2. Yoʻnalishlar (koʻrish, qoʻshish, oʻchirish) ---
@dp.callback_query(F.data == "adm:routes")
async def adm_routes(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    async with db_pool.acquire() as conn:
        routes = await conn.fetch("SELECT id, name FROM routes ORDER BY id ASC")
        drv_rows = await conn.fetch("SELECT from_loc, to_loc FROM drivers WHERE is_banned=FALSE AND status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman')")
    counts = {}
    for d in drv_rows:
        if d["from_loc"]:
            counts[d["from_loc"]] = counts.get(d["from_loc"], 0) + 1
    lines = ["📍 <b>Yoʻnalishlar (marshrutlar):</b>\n"]
    kb_rows = []
    for r in routes:
        c = counts.get(r["name"], 0)
        lines.append(f"• <b>{r['name']}</b> — {c} ta boʻsh")
        kb_rows.append([InlineKeyboardButton(text=f"🗑 {r['name']} ({c})", callback_data=f"admrdel:{r['id']}")])
    kb_rows.append([InlineKeyboardButton(text="➕ Yangi yoʻnalish qoʻshish", callback_data="adm:route_add")])
    kb_rows.append([InlineKeyboardButton(text="🔙 Orqaga", callback_data="adm:home")])
    await callback.message.edit_text("\n".join(lines), parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows))
    await callback.answer()


@dp.callback_query(F.data == "adm:route_add")
async def adm_route_add_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    await state.set_state(AdminAddRoute.waiting_for_name)
    await callback.message.answer("➕ Yangi yoʻnalish nomini yozing (masalan, <b>Yangiyer</b>):", parse_mode="HTML", reply_markup=back_kb("uz"))
    await callback.answer()


@dp.message(AdminAddRoute.waiting_for_name)
async def adm_route_add_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    name = message.text.strip()
    await state.clear()
    async with db_pool.acquire() as conn:
        await conn.execute("INSERT INTO routes (name) VALUES ($1) ON CONFLICT (name) DO NOTHING", name)
    paid_mode = await is_paid_mode()
    await message.answer(f"✅ <b>{name}</b> yoʻnalishi qoʻshildi!", parse_mode="HTML", reply_markup=admin_home_kb(paid_mode))


@dp.callback_query(F.data.startswith("admrdel:"))
async def adm_route_del(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    rid = int(callback.data.split(":")[1])
    async with db_pool.acquire() as conn:
        await conn.execute("DELETE FROM routes WHERE id=$1", rid)
    await callback.answer("Yoʻnalish oʻchirildi!", show_alert=True)
    await adm_routes(callback)


# --- 3. Buyurtmalar tarixi ---
@dp.callback_query(F.data == "adm:orders")
async def adm_orders(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    async with db_pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT o.*, d.full_name AS drv_name
            FROM orders o
            LEFT JOIN drivers d ON o.accepted_by = d.user_id
            ORDER BY o.id DESC LIMIT 20
        """)
    if not rows:
        await callback.message.edit_text("📦 Hozircha buyurtmalar yoʻq.", reply_markup=back_to_admin_kb())
        return await callback.answer()
    lines = ["📦 <b>Oxirgi buyurtmalar:</b>\n"]
    for r in rows:
        dt = r["created_at"].strftime("%d.%m %H:%M") if r["created_at"] else ""
        st = f"✅ {r['drv_name'] or r['accepted_by']}" if r["accepted_by"] else "⏳ Kutilmoqda"
        lines.append(f"<b>#{r['id']}</b> ({dt}) | {r['from_loc']} → {r['to_loc']}\n   📞 {r['phone']} | {st}")
    await callback.message.edit_text("\n".join(lines), parse_mode="HTML", reply_markup=back_to_admin_kb())
    await callback.answer()


# --- 4. Kengaytirilgan haydovchilar boshqaruvi ---
@dp.callback_query(F.data == "adm:drivers")
async def adm_drivers(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    async with db_pool.acquire() as conn:
        rows = await conn.fetch("SELECT user_id, full_name, is_banned, status FROM drivers ORDER BY updated_at DESC LIMIT 30")
    if not rows:
        return await callback.answer("Haydovchilar yoʻq!", show_alert=True)
    kb = [[InlineKeyboardButton(text=f"{'⛔' if r['is_banned'] else ('🟢' if 'Boʻsh' in (r['status'] or '') else '🚘')} {r['full_name']}", callback_data=f"admdrv:{r['user_id']}")] for r in rows]
    kb.append([InlineKeyboardButton(text="🔙 Orqaga", callback_data="adm:home")])
    await callback.message.edit_text("🚘 Boshqarish uchun haydovchini tanlang:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await callback.answer()


@dp.callback_query(F.data.startswith("admdrv:"))
async def adm_driver_card(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    uid = int(callback.data.split(":")[1])
    d = await get_driver(uid)
    if not d:
        return await callback.answer("Topilmadi!")
    end_dt = parse_dt(d.get("trial_end"))
    end_str = end_dt.strftime("%d.%m.%Y") if end_dt else "—"
    rating = f"⭐ {d['rating_sum']/d['rating_count']:.1f} ({d['rating_count']})" if d.get("rating_count", 0) > 0 else "—"
    route = f"{d.get('from_loc') or '—'} → {d.get('to_loc') or '—'}"
    cap = (
        f"👤 <b>{d['full_name']}</b> (<code>{uid}</code>)\n"
        f"📞 {d['phone']}\n"
        f"🚘 {d['car_model']} ({d['car_number']})\n"
        f"Holat: {d['status']} | Blok: {'Ha' if d.get('is_banned') else 'Yoʻq'}\n"
        f"📍 Yoʻnalish: <b>{route}</b> ({d.get('landmark') or '—'})\n"
        f"💺 Boʻsh joy: {d.get('seats') or 4} | ⭐ {rating}\n"
        f"📅 Obuna muddati: {end_str}"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Bandan chiqarish" if d.get("is_banned") else "⛔ Bloklash", callback_data=f"admtogban:{uid}"),
            InlineKeyboardButton(text="➕ 30 kun", callback_data=f"admadd30:{uid}"),
        ],
        [
            InlineKeyboardButton(text="⏳ 1 kun cheklov", callback_data=f"admmute:{uid}:1"),
            InlineKeyboardButton(text="⏳ 3 kun cheklov", callback_data=f"admmute:{uid}:3"),
        ],
        [
            InlineKeyboardButton(text="✉️ Xabar yozish", callback_data=f"admmsg:{uid}"),
            InlineKeyboardButton(text="🔄 Bandman qilish", callback_data=f"admbusy:{uid}"),
        ],
        [InlineKeyboardButton(text="🗑 Oʻchirish", callback_data=f"admdel:{uid}")],
        [InlineKeyboardButton(text="🔙 Orqaga", callback_data="adm:drivers")],
    ])
    if d.get("car_photo"):
        try:
            await callback.message.delete()
        except Exception:
            pass
        await callback.message.answer_photo(photo=d["car_photo"], caption=cap, parse_mode="HTML", reply_markup=kb)
    else:
        await callback.message.edit_text(cap, parse_mode="HTML", reply_markup=kb)
    await callback.answer()


@dp.callback_query(F.data.startswith("admmsg:"))
async def adm_msg_driver_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    uid = int(callback.data.split(":")[1])
    await state.update_data(target_uid=uid)
    await state.set_state(AdminMsgDriver.waiting_for_text)
    await callback.message.answer(f"✉️ Haydovchiga (<code>{uid}</code>) yuboriladigan xabar matnini yozing:", parse_mode="HTML", reply_markup=back_kb("uz"))
    await callback.answer()


@dp.message(AdminMsgDriver.waiting_for_text)
async def adm_msg_driver_send(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    uid = data["target_uid"]
    await state.clear()
    paid_mode = await is_paid_mode()
    try:
        await bot.send_message(uid, f"📩 <b>Admin xabari:</b>\n\n{message.text}", parse_mode="HTML")
        await message.answer("✅ Xabar yuborildi!", reply_markup=admin_home_kb(paid_mode))
    except Exception as e:
        await message.answer(f"❌ Yuborilmadi: {e}", reply_markup=admin_home_kb(paid_mode))


@dp.callback_query(F.data.startswith("admbusy:"))
async def adm_set_busy(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    uid = int(callback.data.split(":")[1])
    async with db_pool.acquire() as conn:
        await conn.execute("UPDATE drivers SET status='🔴 Bandman', updated_at=NOW() WHERE user_id=$1", uid)
    await callback.answer("Haydovchi 'Bandman' holatiga oʻtkazildi!", show_alert=True)


@dp.callback_query(F.data.startswith("admtogban:"))
async def adm_toggle_ban(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    uid = int(callback.data.split(":")[1])
    async with db_pool.acquire() as conn:
        cur = await conn.fetchval("SELECT is_banned FROM drivers WHERE user_id=$1", uid)
        await conn.execute("UPDATE drivers SET is_banned=$1, status='🔴 Bandman' WHERE user_id=$2", not cur, uid)
    await callback.answer("Bandan chiqarildi!" if cur else "Bloklandi!", show_alert=True)


@dp.callback_query(F.data.startswith("admadd30:"))
async def adm_add30(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    uid = int(callback.data.split(":")[1])
    async with db_pool.acquire() as conn:
        old = parse_dt(await conn.fetchval("SELECT trial_end FROM drivers WHERE user_id=$1", uid))
        now = datetime.now()
        new_end = (old + timedelta(days=30)) if (old and old > now) else (now + timedelta(days=30))
        await conn.execute("UPDATE drivers SET trial_end=$1, reminded_3d=FALSE, reminded_1d=FALSE WHERE user_id=$2", new_end.isoformat(), uid)
    await callback.answer(f"+30 kun ({new_end.strftime('%d.%m.%Y')})", show_alert=True)


@dp.callback_query(F.data.startswith("admmute:"))
async def adm_mute(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    _, uid_s, days_s = callback.data.split(":")
    until = datetime.now() + timedelta(days=int(days_s))
    async with db_pool.acquire() as conn:
        await conn.execute("UPDATE drivers SET mute_until=$1, status='🔴 Bandman' WHERE user_id=$2", until.isoformat(), int(uid_s))
    await callback.answer(f"{days_s} kun cheklov qoʻyildi!", show_alert=True)


@dp.callback_query(F.data.startswith("admdel:"))
async def adm_del(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    uid = int(callback.data.split(":")[1])
    async with db_pool.acquire() as conn:
        await conn.execute("DELETE FROM drivers WHERE user_id=$1", uid)
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.message.answer("🗑 Haydovchi oʻchirildi.", reply_markup=back_to_admin_kb())
    await callback.answer()


@dp.callback_query(F.data == "adm:users")
async def adm_users(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    async with db_pool.acquire() as conn:
        rows = await conn.fetch("SELECT user_id, full_name, username, last_seen FROM users ORDER BY last_seen DESC LIMIT 25")
    lines = ["👥 <b>Oxirgi kirib-chiqqanlar:</b>\n"]
    for i, r in enumerate(rows, 1):
        lines.append(f"{i}. <b>{r['full_name']}</b> {('@'+r['username']) if r['username'] else ''} — {r['last_seen'].strftime('%d.%m %H:%M') if r['last_seen'] else ''}")
    await callback.message.edit_text("\n".join(lines), parse_mode="HTML", reply_markup=back_to_admin_kb())
    await callback.answer()


@dp.callback_query(F.data == "adm:broadcast")
async def adm_broadcast_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    await state.set_state(AdminBroadcast.waiting_for_text)
    await callback.message.answer("📢 Hammaga yuboriladigan xabar matnini yozing:", reply_markup=back_kb("uz"))
    await callback.answer()


@dp.message(AdminBroadcast.waiting_for_text)
async def adm_broadcast_send(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    paid_mode = await is_paid_mode()
    async with db_pool.acquire() as conn:
        rows = await conn.fetch("SELECT user_id FROM users")
    sent = 0
    for r in rows:
        try:
            await bot.send_message(r["user_id"], f"📢 <b>Ravot Taxi:</b>\n\n{message.text}", parse_mode="HTML")
            sent += 1
        except Exception:
            pass
    await message.answer(f"✅ {sent} ta foydalanuvchiga yuborildi!", reply_markup=admin_home_kb(paid_mode))


# ================= FON JARAYONI =================
async def background_tasks():
    while True:
        await asyncio.sleep(3600)
        try:
            now = datetime.now()
            paid_mode = await is_paid_mode()
            async with db_pool.acquire() as conn:
                rows = await conn.fetch("SELECT * FROM drivers WHERE is_banned=FALSE")
                for r in rows:
                    d = dict(r)
                    uid = d["user_id"]
                    if is_admin(uid):
                        continue
                    upd = parse_dt(d.get("updated_at"))
                    if d["status"] in ("🟢 Boʻshman", "🟡 Yoʻlga chiqyapman") and upd and (now - upd) > timedelta(hours=3):
                        await conn.execute("UPDATE drivers SET status='🔴 Bandman', updated_at=NOW() WHERE user_id=$1", uid)
                    if paid_mode:
                        end = parse_dt(d.get("trial_end"))
                        if end:
                            left = (end - now).days
                            if left == 3 and not d.get("reminded_3d"):
                                await conn.execute("UPDATE drivers SET reminded_3d=TRUE WHERE user_id=$1", uid)
                                try:
                                    await bot.send_message(uid, "⏰ Obunangiz tugashiga 3 kun qoldi.")
                                except Exception:
                                    pass
                            elif left == 1 and not d.get("reminded_1d"):
                                await conn.execute("UPDATE drivers SET reminded_1d=TRUE WHERE user_id=$1", uid)
                                try:
                                    await bot.send_message(uid, "⏰ Obunangiz tugashiga 1 kun qoldi!")
                                except Exception:
                                    pass
        except Exception as e:
            logging.error(f"bg error: {e}")


# ================= AIOHTTP API (MINI APP) =================
async def api_drivers(request):
    try:
        paid_mode = await is_paid_mode()
        async with db_pool.acquire() as conn:
            rows = await conn.fetch("SELECT * FROM drivers WHERE is_banned=FALSE AND status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman') ORDER BY updated_at DESC")
        drivers = []
        for r in rows:
            d = dict(r)
            if is_sub_active(d, paid_mode):
                drivers.append({
                    "full_name": d["full_name"] or "",
                    "phone": d["phone"] or "",
                    "car_model": d["car_model"] or "",
                    "car_number": d["car_number"] or "",
                    "status": d["status"] or "",
                    "from_loc": d["from_loc"] or "",
                    "to_loc": d["to_loc"] or "",
                    "landmark": d["landmark"] or "",
                    "seats": d["seats"] or 4,
                    "rating": round(d["rating_sum"]/d["rating_count"], 1) if d.get("rating_count", 0) > 0 else None,
                    "updated_at": d["updated_at"].strftime("%H:%M") if d["updated_at"] else "",
                })
        return web.json_response({"drivers": drivers}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        return web.json_response({"drivers": [], "error": str(e)}, status=200, headers={"Access-Control-Allow-Origin": "*"})


async def start_web_server():
    app = web.Application()
    app.router.add_get("/api/drivers", api_drivers)
    app.router.add_get("/", lambda r: web.Response(text="Ravot Taxi API is running!"))
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", "8080"))).start()


async def main():
    await init_db()
    await start_web_server()
    asyncio.create_task(background_tasks())
    logging.info("Ravot Taxi bot ishga tushdi!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
