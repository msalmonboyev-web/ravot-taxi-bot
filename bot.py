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

LOCATIONS = [
    "Mustaqil Oʻzbekiston",
    "Muratali",
    "Boʻka",
    "Olmaliq",
    "Bekobod",
    "Piskent",
    "Toshkent",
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
        "btn_profile": "👤 Profilim / Obuna",
        "btn_feedback": "💬 Talab va takliflar",
        "btn_lang": "🌐 Tilni oʻzgartirish",
        "btn_admin": "👑 Admin panel",
        "btn_cancel": "❌ Bekor qilish",
        "btn_phone": "📱 Raqamni yuborish",
        "btn_loc": "📍 Lokatsiya yuborish",
        "btn_skip": "⏭ Oʻtkazib yuborish",
        "cancelled": "Jarayon bekor qilindi.",
        "sub_expired": "⛔ <b>Obuna muddatingiz tugagan!</b>\n\nDavom etish uchun obunani uzaytiring: <b>{price}</b> ({days} kun)",
        "banned": "⛔ <b>Siz admin tomonidan bloklangansiz.</b>",
        "muted": "⏳ <b>Sizga vaqtinchalik cheklov qoʻyilgan.</b>\nTugash vaqti: <b>{until}</b>",
        "pending": "⏳ <b>Arizangiz koʻrib chiqilmoqda.</b>\nAdmin tasdiqlashi bilan sizga xabar beramiz!",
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
        "reg_done": "✅ <b>Arizangiz adminga yuborildi!</b> Tasdiqlangach xabar beramiz.",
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
        "btn_profile": "👤 Профилим / Обуна",
        "btn_feedback": "💬 Талаб ва таклифлар",
        "btn_lang": "🌐 Тилни ўзгартириш",
        "btn_admin": "👑 Админ панель",
        "btn_cancel": "❌ Бекор қилиш",
        "btn_phone": "📱 Рақамни юбориш",
        "btn_loc": "📍 Локация юбориш",
        "btn_skip": "⏭ Ўтказиб юбориш",
        "cancelled": "Жараён бекор қилинди.",
        "sub_expired": "⛔ <b>Обуна муддатингиз тугаган!</b>\n\nДавом этиш учун обунани узайтиринг: <b>{price}</b> ({days} кун)",
        "banned": "⛔ <b>Сиз админ томонидан блоклангансиз.</b>",
        "muted": "⏳ <b>Сизга вақтинчалик чеклов қўйилган.</b>\nТугаш вақти: <b>{until}</b>",
        "pending": "⏳ <b>Аризангиз кўриб чиқилмоқда.</b>\nАдмин тасдиқлаши билан хабар берамиз!",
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
        "reg_done": "✅ <b>Аризангиз админга юборилди!</b> Тасдиқлангач хабар берамиз.",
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
        "btn_profile": "👤 Профиль / Подписка",
        "btn_feedback": "💬 Жалобы и предложения",
        "btn_lang": "🌐 Сменить язык",
        "btn_admin": "👑 Админ панель",
        "btn_cancel": "❌ Отмена",
        "btn_phone": "📱 Отправить номер",
        "btn_loc": "📍 Отправить локацию",
        "btn_skip": "⏭ Пропустить",
        "cancelled": "Действие отменено.",
        "sub_expired": "⛔ <b>Срок вашей подписки истёк!</b>\n\nДля продолжения продлите подписку: <b>{price}</b> ({days} дней)",
        "banned": "⛔ <b>Вы заблокированы администратором.</b>",
        "muted": "⏳ <b>Вам выдано временное ограничение.</b>\nДо: <b>{until}</b>",
        "pending": "⏳ <b>Ваша заявка на рассмотрении.</b>\nМы сообщим после подтверждения!",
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
        "reg_done": "✅ <b>Заявка отправлена админу!</b> Сообщим после проверки.",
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
        "btn_profile": "👤 Profile / Subscription",
        "btn_feedback": "💬 Feedback & Support",
        "btn_lang": "🌐 Change language",
        "btn_admin": "👑 Admin panel",
        "btn_cancel": "❌ Cancel",
        "btn_phone": "📱 Share phone",
        "btn_loc": "📍 Share location",
        "btn_skip": "⏭ Skip",
        "cancelled": "Action cancelled.",
        "sub_expired": "⛔ <b>Your subscription has expired!</b>\n\nRenew to continue: <b>{price}</b> ({days} days)",
        "banned": "⛔ <b>You have been banned by the admin.</b>",
        "muted": "⏳ <b>You are temporarily restricted.</b>\nUntil: <b>{until}</b>",
        "pending": "⏳ <b>Your application is under review.</b>\nWe will notify you once approved!",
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
        "reg_done": "✅ <b>Application sent to admin!</b> We will notify you after review.",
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


def is_sub_active(driver) -> bool:
    if not driver:
        return False
    if is_admin(driver["user_id"]):
        return True
    if driver.get("is_banned"):
        return False
    mute_until = parse_dt(driver.get("mute_until"))
    if mute_until and mute_until > datetime.now():
        return False
    if not driver.get("is_approved", True):
        return False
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
                trial_end TIMESTAMP,
                updated_at TIMESTAMP DEFAULT NOW(),
                is_approved BOOLEAN DEFAULT TRUE,
                is_banned BOOLEAN DEFAULT FALSE,
                mute_until TIMESTAMP,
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
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS trial_end TIMESTAMP;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT NOW();",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS is_approved BOOLEAN DEFAULT TRUE;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS is_banned BOOLEAN DEFAULT FALSE;",
            "ALTER TABLE drivers ADD COLUMN IF NOT EXISTS mute_until TIMESTAMP;",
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
    ])


def main_menu_kb(lang: str, driver: dict | None = None, user_id: int = 0):
    t = T[lang]
    is_drv = bool(driver and driver.get("is_approved", False))
    buttons = [
        [KeyboardButton(text=t["btn_miniapp"], web_app=WebAppInfo(url=MINI_APP_URL))],
        [KeyboardButton(text=t["btn_list"]), KeyboardButton(text=t["btn_order"])],
    ]
    if is_drv:
        buttons.append([KeyboardButton(text=t["btn_free"]), KeyboardButton(text=t["btn_onway"])])
        buttons.append([KeyboardButton(text=t["btn_busy"]), KeyboardButton(text=t["btn_pay"])])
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
        keyboard=[[KeyboardButton(text=t["btn_pay"])], [KeyboardButton(text=t["btn_profile"])]],
        resize_keyboard=True,
    )


def loc_kb(lang: str):
    rows = [[KeyboardButton(text=loc) for loc in LOCATIONS[i:i + 2]] for i in range(0, len(LOCATIONS), 2)]
    rows.append([KeyboardButton(text=T[lang]["btn_cancel"])])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def cancel_kb(lang: str):
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=T[lang]["btn_cancel"])]], resize_keyboard=True)


def phone_kb(lang: str):
    t = T[lang]
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t["btn_phone"], request_contact=True)],
            [KeyboardButton(text=t["btn_cancel"])],
        ],
        resize_keyboard=True,
    )


def gps_kb(lang: str):
    t = T[lang]
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t["btn_loc"], request_location=True)],
            [KeyboardButton(text=t["btn_skip"]), KeyboardButton(text=t["btn_cancel"])],
        ],
        resize_keyboard=True,
    )


def admin_home_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📊 Statistika", callback_data="adm:stats"),
            InlineKeyboardButton(text="⏳ Arizalar", callback_data="adm:pending"),
        ],
        [
            InlineKeyboardButton(text="🚘 Haydovchilar", callback_data="adm:drivers"),
            InlineKeyboardButton(text="👥 Foydalanuvchilar", callback_data="adm:users"),
        ],
        [InlineKeyboardButton(text="📢 Eʼlon yuborish", callback_data="adm:broadcast")],
    ])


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
    driver = await get_driver(uid)
    if driver and not is_admin(uid):
        if driver.get("is_banned"):
            await message.answer(t["banned"], parse_mode="HTML")
            return
        mute_until = parse_dt(driver.get("mute_until"))
        if mute_until and mute_until > datetime.now():
            await message.answer(t["muted"].format(until=mute_until.strftime("%d.%m.%Y %H:%M")), parse_mode="HTML")
            return
        if not driver.get("is_approved", True):
            await message.answer(t["pending"], parse_mode="HTML")
            return
        if not is_sub_active(driver):
            await message.answer(t["sub_expired"].format(price=SUB_PRICE, days=SUB_DAYS), parse_mode="HTML", reply_markup=sub_expired_kb(lang))
            return

    await message.answer(t["welcome"], parse_mode="HTML", reply_markup=main_menu_kb(lang, driver, uid))


@dp.message(F.text.in_(ALL_BTNS["btn_cancel"]))
@dp.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    lang = await get_lang(message.from_user.id)
    driver = await get_driver(message.from_user.id)
    if driver and not is_sub_active(driver):
        await message.answer(T[lang]["cancelled"], reply_markup=sub_expired_kb(lang))
    else:
        await message.answer(T[lang]["cancelled"], reply_markup=main_menu_kb(lang, driver, message.from_user.id))


@dp.message(F.text.in_(ALL_BTNS["btn_feedback"]))
async def feedback_group(message: Message):
    lang = await get_lang(message.from_user.id)
    t = T[lang]
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t["feedback_btn"], url=FEEDBACK_GROUP_URL)]])
    await message.answer(t["feedback_txt"], parse_mode="HTML", reply_markup=kb)


# ================= HAYDOVCHILAR ROʻYXATI =================
@dp.message(F.text.in_(ALL_BTNS["btn_list"]))
async def show_drivers_list(message: Message):
    lang = await get_lang(message.from_user.id)
    async with db_pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT * FROM drivers
            WHERE is_approved = TRUE AND is_banned = FALSE
            ORDER BY CASE WHEN status = '🟢 Boʻshman' THEN 1 WHEN status = '🟡 Yoʻlga chiqyapman' THEN 2 ELSE 3 END, updated_at DESC
        """)
    active = [dict(r) for r in rows if is_sub_active(dict(r))]
    if not active:
        await message.answer(T[lang]["no_drivers"])
        return

    lines = [f"{T[lang]['btn_list']}\n"]
    for i, r in enumerate(active, 1):
        rating = f" | ⭐ {r['rating_sum']/r['rating_count']:.1f}" if r.get("rating_count", 0) > 0 else ""
        route = ""
        if r.get("from_loc") and r.get("to_loc") and r.get("status") != "🔴 Bandman":
            route = f"\n   📍 {r['from_loc']} → {r['to_loc']} ({r.get('landmark') or ''}) | 💺 {r.get('seats') or 4}"
        lines.append(f"{i}. {r['status']} — <b>{r['full_name']}</b>{rating}\n   🚘 {r['car_model']} ({r['car_number']}) | 📞 {r['phone']}{route}")
    await message.answer("\n".join(lines), parse_mode="HTML")


# ================= HAYDOVCHI ROʻYXATDAN OʻTISH =================
@dp.message(F.text.in_(ALL_BTNS["btn_reg"]))
async def driver_reg_start(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    driver = await get_driver(message.from_user.id)
    if driver:
        await show_home(message, lang)
        return
    await state.set_state(DriverReg.full_name)
    await message.answer(T[lang]["reg_name"], reply_markup=cancel_kb(lang))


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
    await message.answer(T[lang]["reg_model"], reply_markup=cancel_kb(lang))


@dp.message(DriverReg.car_model)
async def driver_reg_model(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    await state.update_data(car_model=message.text.strip())
    await state.set_state(DriverReg.car_number)
    await message.answer(T[lang]["reg_num"], reply_markup=cancel_kb(lang))


@dp.message(DriverReg.car_number)
async def driver_reg_number(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    await state.update_data(car_number=message.text.strip())
    await state.set_state(DriverReg.car_photo)
    await message.answer(T[lang]["reg_photo"], parse_mode="HTML", reply_markup=cancel_kb(lang))


@dp.message(DriverReg.car_photo, F.photo)
async def driver_reg_finish(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    data = await state.get_data()
    photo_id = message.photo[-1].file_id
    uid = message.from_user.id
    async with db_pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO drivers (user_id, full_name, phone, car_model, car_number, car_photo, status, is_approved, is_banned, updated_at)
            VALUES ($1, $2, $3, $4, $5, $6, '🔴 Bandman', FALSE, FALSE, NOW())
            ON CONFLICT (user_id) DO UPDATE SET
                full_name=EXCLUDED.full_name, phone=EXCLUDED.phone, car_model=EXCLUDED.car_model,
                car_number=EXCLUDED.car_number, car_photo=EXCLUDED.car_photo, is_approved=FALSE, updated_at=NOW();
        """, uid, data["full_name"], data["phone"], data["car_model"], data["car_number"], photo_id)
    await state.clear()
    if ADMIN_ID:
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=f"✅ Tasdiqlash ({TRIAL_DAYS} kun)", callback_data=f"drv_ok:{uid}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"drv_no:{uid}"),
        ]])
        cap = f"🆕 <b>Yangi haydovchi arizasi!</b>\n👤 {data['full_name']}\n🆔 <code>{uid}</code>\n📞 {data['phone']}\n🚘 {data['car_model']} ({data['car_number']})"
        await bot.send_photo(ADMIN_ID, photo=photo_id, caption=cap, parse_mode="HTML", reply_markup=kb)
    await message.answer(T[lang]["reg_done"], parse_mode="HTML", reply_markup=main_menu_kb(lang, None, uid))


@dp.message(DriverReg.car_photo)
async def driver_reg_photo_err(message: Message):
    lang = await get_lang(message.from_user.id)
    await message.answer(T[lang]["send_photo"], parse_mode="HTML")


@dp.callback_query(F.data.startswith("drv_ok:"))
async def approve_driver(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("Faqat admin!", show_alert=True)
    try:
        uid = int(callback.data.split(":")[1])
        trial_end = datetime.now() + timedelta(days=TRIAL_DAYS)
        async with db_pool.acquire() as conn:
            await conn.execute(
                "UPDATE drivers SET is_approved=TRUE, is_banned=FALSE, trial_end=$1, reminded_3d=FALSE, reminded_1d=FALSE WHERE user_id=$2",
                trial_end, uid,
            )
        ds = trial_end.strftime("%d.%m.%Y")
        new_cap = (callback.message.caption or callback.message.text or "") + f"\n\n✅ TASDIQLANDI ({ds} gacha)"
        try:
            if callback.message.photo:
                await callback.message.edit_caption(caption=new_cap, parse_mode="HTML")
            else:
                await callback.message.edit_text(text=new_cap, parse_mode="HTML")
        except Exception:
            await callback.message.answer(f"✅ Haydovchi (<code>{uid}</code>) tasdiqlandi! ({ds} gacha)", parse_mode="HTML")

        d_lang = await get_lang(uid)
        drv = await get_driver(uid)
        try:
            await bot.send_message(
                uid,
                f"🎉 <b>Arizangiz tasdiqlandi!</b> ({TRIAL_DAYS} kun / {ds} gacha)",
                parse_mode="HTML",
                reply_markup=main_menu_kb(d_lang, drv, uid),
            )
        except Exception:
            pass
        await callback.answer("Tasdiqlandi!", show_alert=True)
    except Exception as e:
        await callback.answer(f"Xato: {e}"[:190], show_alert=True)


@dp.callback_query(F.data.startswith("drv_no:"))
async def reject_driver(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("Faqat admin!", show_alert=True)
    try:
        uid = int(callback.data.split(":")[1])
        async with db_pool.acquire() as conn:
            await conn.execute("DELETE FROM drivers WHERE user_id=$1", uid)
        new_cap = (callback.message.caption or callback.message.text or "") + "\n\n❌ RAD ETILDI"
        try:
            if callback.message.photo:
                await callback.message.edit_caption(caption=new_cap, parse_mode="HTML")
            else:
                await callback.message.edit_text(text=new_cap, parse_mode="HTML")
        except Exception:
            await callback.message.answer(f"❌ Ariza (<code>{uid}</code>) rad etildi.", parse_mode="HTML")
        try:
            await bot.send_message(uid, "❌ Arizangiz rad etildi / Заявка отклонена / Application rejected.")
        except Exception:
            pass
        await callback.answer("Rad etildi!", show_alert=True)
    except Exception as e:
        await callback.answer(f"Xato: {e}"[:190], show_alert=True)


# ================= PROFIL VA HOLATLAR =================
@dp.message(F.text.in_(ALL_BTNS["btn_profile"]))
async def show_profile(message: Message):
    lang = await get_lang(message.from_user.id)
    driver = await get_driver(message.from_user.id)
    if not driver:
        return
    adm = is_admin(driver["user_id"])
    end_dt = parse_dt(driver.get("trial_end"))
    end_str = "♾ Admin" if adm else (end_dt.strftime("%d.%m.%Y") if end_dt else "—")
    rating = f"⭐ {driver['rating_sum']/driver['rating_count']:.1f} ({driver['rating_count']})" if driver.get("rating_count", 0) > 0 else "—"
    await message.answer(
        f"👤 <b>{driver['full_name']}</b>\n📞 {driver['phone']}\n🚘 {driver['car_model']} ({driver['car_number']})\n"
        f"Holat: {driver['status']}\n⭐ {rating}\n📅 {end_str}",
        parse_mode="HTML",
        reply_markup=main_menu_kb(lang, driver, message.from_user.id) if is_sub_active(driver) else sub_expired_kb(lang),
    )


@dp.message(F.text.in_(ALL_BTNS["btn_free"] | ALL_BTNS["btn_onway"]))
async def status_start(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    driver = await get_driver(message.from_user.id)
    if not driver or not is_sub_active(driver):
        await message.answer(T[lang]["sub_expired"].format(price=SUB_PRICE, days=SUB_DAYS), parse_mode="HTML", reply_markup=sub_expired_kb(lang))
        return
    st_val = "🟢 Boʻshman" if message.text in ALL_BTNS["btn_free"] else "🟡 Yoʻlga chiqyapman"
    await state.update_data(new_status=st_val)
    await state.set_state(DriverStatus.from_loc)
    await message.answer(T[lang]["ask_from"], reply_markup=loc_kb(lang))


@dp.message(DriverStatus.from_loc)
async def status_from(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    if message.text not in LOCATIONS:
        return await message.answer(T[lang]["choose_list"], reply_markup=loc_kb(lang))
    await state.update_data(from_loc=message.text)
    await state.set_state(DriverStatus.to_loc)
    await message.answer(T[lang]["ask_to"], reply_markup=loc_kb(lang))


@dp.message(DriverStatus.to_loc)
async def status_to(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    if message.text not in LOCATIONS:
        return await message.answer(T[lang]["choose_list"], reply_markup=loc_kb(lang))
    await state.update_data(to_loc=message.text)
    await state.set_state(DriverStatus.landmark)
    await message.answer(T[lang]["ask_landmark"], reply_markup=cancel_kb(lang))


@dp.message(DriverStatus.landmark)
async def status_landmark(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    await state.update_data(landmark=message.text.strip())
    await state.set_state(DriverStatus.seats)
    await message.answer(T[lang]["ask_seats"], reply_markup=cancel_kb(lang))


@dp.message(DriverStatus.seats)
async def status_finish(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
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
        reply_markup=main_menu_kb(lang, driver, message.from_user.id),
    )


@dp.message(F.text.in_(ALL_BTNS["btn_busy"]))
async def status_busy(message: Message, state: FSMContext):
    await state.clear()
    lang = await get_lang(message.from_user.id)
    driver = await get_driver(message.from_user.id)
    if not driver or not is_sub_active(driver):
        return
    async with db_pool.acquire() as conn:
        await conn.execute("UPDATE drivers SET status='🔴 Bandman', updated_at=NOW() WHERE user_id=$1", message.from_user.id)
    await message.answer(T[lang]["busy_ok"], parse_mode="HTML", reply_markup=main_menu_kb(lang, driver, message.from_user.id))


# ================= BUYURTMA (GPS + QABUL QILISH TUGMASI) =================
@dp.message(F.text.in_(ALL_BTNS["btn_order"]))
async def order_start(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    await state.set_state(OrderState.from_loc)
    await message.answer(T[lang]["ask_from"], reply_markup=loc_kb(lang))


@dp.message(OrderState.from_loc)
async def order_from(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    if message.text not in LOCATIONS:
        return await message.answer(T[lang]["choose_list"], reply_markup=loc_kb(lang))
    await state.update_data(from_loc=message.text)
    await state.set_state(OrderState.to_loc)
    await message.answer(T[lang]["ask_to"], reply_markup=loc_kb(lang))


@dp.message(OrderState.to_loc)
async def order_to(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    if message.text not in LOCATIONS:
        return await message.answer(T[lang]["choose_list"], reply_markup=loc_kb(lang))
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
    data = await state.get_data()
    lat = message.location.latitude if message.location else None
    lon = message.location.longitude if message.location else None
    await state.clear()

    async with db_pool.acquire() as conn:
        order_id = await conn.fetchval("""
            INSERT INTO orders (passenger_id, from_loc, to_loc, phone, lat, lon)
            VALUES ($1, $2, $3, $4, $5, $6) RETURNING id
        """, message.from_user.id, data["from_loc"], data["to_loc"], data["phone"], lat, lon)
        active_drivers = await conn.fetch("SELECT * FROM drivers WHERE is_approved=TRUE AND is_banned=FALSE AND status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman')")

    gps_line = f"\n🗺 <a href='https://maps.google.com/?q={lat},{lon}'>Google Maps</a>" if lat and lon else ""
    text = f"🚨 <b>Buyurtma #{order_id}</b>\n📍 <b>{data['from_loc']} → {data['to_loc']}</b>\n📞 <b>{data['phone']}</b>{gps_line}"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ Buyurtmani oldim", callback_data=f"take:{order_id}")]])

    sent = 0
    for row in active_drivers:
        if is_sub_active(dict(row)):
            try:
                await bot.send_message(row["user_id"], text, parse_mode="HTML", reply_markup=kb)
                sent += 1
            except Exception:
                pass

    driver = await get_driver(message.from_user.id)
    await message.answer(T[lang]["order_sent"].format(n=sent), parse_mode="HTML", reply_markup=main_menu_kb(lang, driver, message.from_user.id))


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
    await state.set_state(PaymentState.waiting_for_receipt)
    await message.answer(
        T[lang]["pay_info"].format(price=SUB_PRICE, days=SUB_DAYS, card=CARD_NUMBER, owner=CARD_OWNER),
        parse_mode="HTML",
        reply_markup=cancel_kb(lang),
    )


@dp.message(PaymentState.waiting_for_receipt, F.photo)
async def receive_receipt(message: Message, state: FSMContext):
    lang = await get_lang(message.from_user.id)
    uid = message.from_user.id
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=f"✅ +{SUB_DAYS} kun", callback_data=f"pay_ok:{uid}"),
        InlineKeyboardButton(text="❌ Rad etish", callback_data=f"pay_no:{uid}"),
    ]])
    await bot.send_photo(ADMIN_ID, photo=message.photo[-1].file_id, caption=f"🧾 Toʻlov cheki!\n👤 {message.from_user.full_name}\n🆔 <code>{uid}</code>", parse_mode="HTML", reply_markup=kb)
    await state.clear()
    driver = await get_driver(uid)
    await message.answer(T[lang]["pay_sent"], parse_mode="HTML", reply_markup=main_menu_kb(lang, driver, uid) if (driver and is_sub_active(driver)) else sub_expired_kb(lang))


@dp.callback_query(F.data.startswith("pay_ok:"))
async def approve_payment(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("Faqat admin!", show_alert=True)
    try:
        uid = int(callback.data.split(":")[1])
        async with db_pool.acquire() as conn:
            row = await conn.fetchrow("SELECT trial_end FROM drivers WHERE user_id=$1", uid)
            now = datetime.now()
            old = parse_dt(row["trial_end"]) if row else None
            new_end = (old + timedelta(days=SUB_DAYS)) if (old and old > now) else (now + timedelta(days=SUB_DAYS))
            await conn.execute("UPDATE drivers SET trial_end=$1, reminded_3d=FALSE, reminded_1d=FALSE WHERE user_id=$2", new_end, uid)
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
            await bot.send_message(uid, f"🎉 Obunangiz {ds} gacha uzaytirildi!", reply_markup=main_menu_kb(d_lang, drv, uid))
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


# ================= 100% TUGMALI ADMIN PANEL =================
@dp.message(F.text.in_(ALL_BTNS["btn_admin"]))
@dp.message(Command("admin"))
async def admin_panel(message: Message):
    if not is_admin(message.from_user.id):
        return
    await message.answer("👑 <b>Ravot Taxi — Admin panel</b>\nKerakli boʻlimni tanlang:", parse_mode="HTML", reply_markup=admin_home_kb())


@dp.callback_query(F.data == "adm:stats")
async def adm_stats(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    async with db_pool.acquire() as conn:
        u = await conn.fetchval("SELECT COUNT(*) FROM users")
        d = await conn.fetchval("SELECT COUNT(*) FROM drivers WHERE is_approved=TRUE")
        p = await conn.fetchval("SELECT COUNT(*) FROM drivers WHERE is_approved=FALSE")
        f = await conn.fetchval("SELECT COUNT(*) FROM drivers WHERE status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman')")
        b = await conn.fetchval("SELECT COUNT(*) FROM drivers WHERE is_banned=TRUE")
    await callback.message.answer(f"📊 <b>Statistika</b>\n👥 Foydalanuvchilar: <b>{u}</b>\n🚘 Haydovchilar: <b>{d}</b>\n⏳ Kutilayotgan: <b>{p}</b>\n🟢 Boʻsh/yoʻlda: <b>{f}</b>\n⛔ Bloklangan: <b>{b}</b>", parse_mode="HTML", reply_markup=admin_home_kb())
    await callback.answer()


@dp.callback_query(F.data == "adm:pending")
async def adm_pending(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    async with db_pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM drivers WHERE is_approved=FALSE LIMIT 10")
    if not rows:
        await callback.answer("Yangi arizalar yoʻq!", show_alert=True)
        return
    for r in rows:
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=f"✅ Tasdiqlash ({TRIAL_DAYS}k)", callback_data=f"drv_ok:{r['user_id']}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"drv_no:{r['user_id']}"),
        ]])
        await callback.message.answer(f"⏳ <b>{r['full_name']}</b>\n🚘 {r['car_model']} ({r['car_number']})\n📞 {r['phone']}", parse_mode="HTML", reply_markup=kb)
    await callback.answer()


@dp.callback_query(F.data == "adm:drivers")
async def adm_drivers(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    async with db_pool.acquire() as conn:
        rows = await conn.fetch("SELECT user_id, full_name, is_banned FROM drivers WHERE is_approved=TRUE ORDER BY updated_at DESC LIMIT 20")
    if not rows:
        return await callback.answer("Haydovchilar yoʻq!", show_alert=True)
    kb = [[InlineKeyboardButton(text=f"{'⛔' if r['is_banned'] else '🚘'} {r['full_name']}", callback_data=f"admdrv:{r['user_id']}")] for r in rows]
    await callback.message.answer("🚘 Boshqarish uchun haydovchini tanlang:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await callback.answer()


@dp.callback_query(F.data.startswith("admdrv:"))
async def adm_driver_card(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    uid = int(callback.data.split(":")[1])
    d = await get_driver(uid)
    if not d:
        return await callback.answer("Topilmadi!")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Bandan chiqarish" if d.get("is_banned") else "⛔ Bloklash", callback_data=f"admtogban:{uid}"),
            InlineKeyboardButton(text="➕ 30 kun", callback_data=f"admadd30:{uid}"),
        ],
        [
            InlineKeyboardButton(text="⏳ 1 kun cheklov", callback_data=f"admmute:{uid}:1"),
            InlineKeyboardButton(text="⏳ 3 kun cheklov", callback_data=f"admmute:{uid}:3"),
        ],
        [InlineKeyboardButton(text="🗑 Oʻchirish", callback_data=f"admdel:{uid}")],
    ])
    await callback.message.answer(f"👤 <b>{d['full_name']}</b>\n🚘 {d['car_model']} ({d['car_number']})\n📞 {d['phone']}", parse_mode="HTML", reply_markup=kb)
    await callback.answer()


@dp.callback_query(F.data.startswith("admtogban:"))
async def adm_toggle_ban(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    uid = int(callback.data.split(":")[1])
    async with db_pool.acquire() as conn:
        cur = await conn.fetchval("SELECT is_banned FROM drivers WHERE user_id=$1", uid)
        await conn.execute("UPDATE drivers SET is_banned=$1, status='🔴 Bandman' WHERE user_id=$2", not cur, uid)
    await callback.answer("Holat oʻzgardi!" if cur else "Bloklandi!", show_alert=True)


@dp.callback_query(F.data.startswith("admadd30:"))
async def adm_add30(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    uid = int(callback.data.split(":")[1])
    async with db_pool.acquire() as conn:
        old = parse_dt(await conn.fetchval("SELECT trial_end FROM drivers WHERE user_id=$1", uid))
        now = datetime.now()
        new_end = (old + timedelta(days=30)) if (old and old > now) else (now + timedelta(days=30))
        await conn.execute("UPDATE drivers SET trial_end=$1, reminded_3d=FALSE, reminded_1d=FALSE WHERE user_id=$2", new_end, uid)
    await callback.answer(f"+30 kun ({new_end.strftime('%d.%m.%Y')})", show_alert=True)


@dp.callback_query(F.data.startswith("admmute:"))
async def adm_mute(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    _, uid_s, days_s = callback.data.split(":")
    until = datetime.now() + timedelta(days=int(days_s))
    async with db_pool.acquire() as conn:
        await conn.execute("UPDATE drivers SET mute_until=$1, status='🔴 Bandman' WHERE user_id=$2", until, int(uid_s))
    await callback.answer(f"{days_s} kun cheklov qoʻyildi!", show_alert=True)


@dp.callback_query(F.data.startswith("admdel:"))
async def adm_del(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    uid = int(callback.data.split(":")[1])
    async with db_pool.acquire() as conn:
        await conn.execute("DELETE FROM drivers WHERE user_id=$1", uid)
    await callback.message.edit_text("🗑 Haydovchi oʻchirildi.")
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
    await callback.message.answer("\n".join(lines), parse_mode="HTML")
    await callback.answer()


@dp.callback_query(F.data == "adm:broadcast")
async def adm_broadcast_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    await state.set_state(AdminBroadcast.waiting_for_text)
    await callback.message.answer("📢 Hammaga yuboriladigan xabar matnini yozing (bekor qilish uchun /cancel):")
    await callback.answer()


@dp.message(AdminBroadcast.waiting_for_text)
async def adm_broadcast_send(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    async with db_pool.acquire() as conn:
        rows = await conn.fetch("SELECT user_id FROM users")
    sent = 0
    for r in rows:
        try:
            await bot.send_message(r["user_id"], f"📢 <b>Ravot Taxi:</b>\n\n{message.text}", parse_mode="HTML")
            sent += 1
        except Exception:
            pass
    await message.answer(f"✅ {sent} ta foydalanuvchiga yuborildi!", reply_markup=admin_home_kb())


# ================= FON JARAYONI =================
async def background_tasks():
    while True:
        await asyncio.sleep(3600)
        try:
            now = datetime.now()
            async with db_pool.acquire() as conn:
                rows = await conn.fetch("SELECT * FROM drivers WHERE is_approved=TRUE AND is_banned=FALSE")
                for r in rows:
                    d = dict(r)
                    uid = d["user_id"]
                    if is_admin(uid):
                        continue
                    upd = parse_dt(d.get("updated_at"))
                    if d["status"] in ("🟢 Boʻshman", "🟡 Yoʻlga chiqyapman") and upd and (now - upd) > timedelta(hours=3):
                        await conn.execute("UPDATE drivers SET status='🔴 Bandman', updated_at=NOW() WHERE user_id=$1", uid)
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
        async with db_pool.acquire() as conn:
            rows = await conn.fetch("SELECT * FROM drivers WHERE is_approved=TRUE AND is_banned=FALSE AND status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman') ORDER BY updated_at DESC")
        drivers = []
        for r in rows:
            d = dict(r)
            if is_sub_active(d):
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
