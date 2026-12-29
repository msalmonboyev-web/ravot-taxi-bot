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


logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
db_pool: asyncpg.Pool | None = None

# ================= LOKATSIYALAR =================
LOCATIONS = [
    "Mustaqil Oʻzbekiston",
    "Muratali",
    "Boʻka",
    "Olmaliq",
    "Bekobod",
    "Piskent",
    "Toshkent",
]

LANDMARKS = {
    "Mustaqil Oʻzbekiston": ["Markaz", "Maktab oldi", "Koʻprik", "Doʻkonlar"],
    "Muratali": ["Markaz", "Avtobekat", "Doʻkonlar"],
    "Boʻka": ["Markaziy bozor", "Shifoxona", "Avtostansiya", "Kurgash"],
    "Olmaliq": ["Avtovokzal", "Ehtirom bozori", "Metallurg", "5/2-daha"],
    "Bekobod": ["Yangi bozor", "Eski shahar", "Vokzal", "Dehqon bozor"],
    "Piskent": ["Markaziy bozor", "GAI posti", "Piskent krug"],
    "Toshkent": ["Qoʻyliq bozori", "Rohat krug", "Kuylyuk metro"],
}

# ================= MA'LUMOTLAR BAZASI =================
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
                status TEXT DEFAULT '🔴 Bandman',
                from_loc TEXT DEFAULT '—',
                to_loc TEXT DEFAULT '—',
                landmark TEXT DEFAULT 'Koʻrsatilmagan',
                seats INTEGER DEFAULT 4,
                trial_end TEXT,
                updated_at TEXT,
                lat DOUBLE PRECISION,
                lon DOUBLE PRECISION
            );
        """)
    logging.info("PostgreSQL bazasi muvaffaqiyatli ulandi!")

# ================= HOLATLAR (FSM) =================
class DriverRegister(StatesGroup):
    phone = State()
    car_model = State()
    car_number = State()

class DriverRoute(StatesGroup):
    from_loc = State()
    to_loc = State()
    landmark = State()
    seats = State()

class PassengerOrder(StatesGroup):
    from_loc = State()
    to_loc = State()
    seats = State()
    phone = State()

# ================= KLAVIATURALAR =================
def main_menu(user_id: int) -> ReplyKeyboardMarkup:
    buttons = [
        [KeyboardButton(text="🚕 Taksi topish (Mini App)", web_app=WebAppInfo(url=MINI_APP_URL))],
        [KeyboardButton(text="🔍 Yoʻlovchi menyusi"), KeyboardButton(text="🚖 Haydovchi menyusi")],
        [KeyboardButton(text="ℹ️ Loyiha haqida")],
    ]
    if user_id == ADMIN_ID:
        buttons.append([KeyboardButton(text="👑 Admin panel")])
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)

def driver_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🟢 Boʻshman"), KeyboardButton(text="🟡 Yoʻlga chiqyapman"), KeyboardButton(text="🔴 Bandman")],
            [KeyboardButton(text="🗺 Yoʻnalishni belgilash"), KeyboardButton(text="📍 GPS lokatsiya yuborish", request_location=True)],
            [KeyboardButton(text="📅 Obuna holatim"), KeyboardButton(text="⬅️ Asosiy menyu")],
        ],
        resize_keyboard=True,
    )

def passenger_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🚕 Taksi topish (Mini App)", web_app=WebAppInfo(url=MINI_APP_URL))],
            [KeyboardButton(text="🚕 Taksi chaqirish"), KeyboardButton(text="⚡️ Boʻsh mashinalar roʻyxati")],
            [KeyboardButton(text="⬅️ Asosiy menyu")],
        ],
        resize_keyboard=True,
    )

def phone_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)],
            [KeyboardButton(text="⬅️ Asosiy menyu")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )

def locations_inline(prefix: str) -> InlineKeyboardMarkup:
    rows = []
    for i in range(0, len(LOCATIONS), 2):
        row = [
            InlineKeyboardButton(text=loc, callback_data=f"{prefix}:{loc}")
            for loc in LOCATIONS[i : i + 2]
        ]
        rows.append(row)
    return InlineKeyboardMarkup(inline_keyboard=rows)

# ================= ASOSIY HANDLERLAR =================
@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        f"Assalomu alaykum, <b>{message.from_user.first_name}</b>!\n\n"
        "<b>Ravot Taxi</b> ga xush kelibsiz.\n"
        "Boʻka, Mustaqil Oʻzbekiston, Muratali, Olmaliq, Bekobod, Piskent va Toshkent yoʻnalishlarida "
        "real vaqtda boʻsh mashinalarni toping yoki yoʻlovchi oling.",
        parse_mode="HTML",
        reply_markup=main_menu(message.from_user.id),
    )

@dp.message(F.text == "⬅️ Asosiy menyu")
async def back_to_main(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Asosiy menyu:", reply_markup=main_menu(message.from_user.id))

@dp.message(F.text == "ℹ️ Loyiha haqida")
async def about_project(message: Message):
    await message.answer(
        "<b>Ravot Taxi</b> — Boʻka va qoʻshni hududlar uchun qulay taksi infratuzilmasi.\n\n"
        "✅ Yoʻlovchilar uchun 100% bepul.\n"
        "✅ Haydovchilar uchun 40 kunlik bepul sinov muddati.\n"
        "✅ Moʻljal va GPS orqali tezkor topish.",
        parse_mode="HTML",
    )

# ================= YO'LOVCHI BO'LIMI =================
@dp.message(F.text == "🔍 Yoʻlovchi menyusi")
async def open_passenger(message: Message):
    await message.answer(
        "Yoʻlovchi menyusi. Buyurtma berish yoki boʻsh mashinalarni koʻrish uchun kerakli tugmani bosing:",
        parse_mode="HTML",
        reply_markup=passenger_menu(),
    )

@dp.message(F.text == "⚡️ Boʻsh mashinalar roʻyxati")
async def show_active_drivers(message: Message):
    async with db_pool.acquire() as conn:
        active = await conn.fetch(
            "SELECT * FROM drivers WHERE status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman') ORDER BY updated_at DESC LIMIT 15"
        )
    if not active:
        await message.answer("Hozircha liniyada boʻsh mashina yoʻq. Birozdan soʻng qayta tekshirib koʻring.")
        return

    text = "<b>Hozirgi boʻsh mashinalar:</b>\n\n"
    for d in active:
        text += (
            f"{d['status']} | <b>{d['from_loc']} → {d['to_loc']}</b>\n"
            f"👤 {d['full_name']} | 🚘 {d['car_model']} ({d['car_number']})\n"
            f"📞 Tel: {d['phone']} | 💺 Boʻsh joy: {d['seats']} ta\n"
            f"📍 Moʻljal: {d['landmark']} | 🕒 {d['updated_at']}\n\n"
        )
    await message.answer(text, parse_mode="HTML")

# ================= YO'LOVCHI BUYURTMASI =================
@dp.message(F.text == "🚕 Taksi chaqirish")
async def start_order(message: Message, state: FSMContext):
    await state.set_state(PassengerOrder.from_loc)
    await message.answer("📍 Qayerdan ketmoqchisiz?", reply_markup=locations_inline("p_from"))

@dp.callback_query(PassengerOrder.from_loc, F.data.startswith("p_from:"))
async def order_from(call: CallbackQuery, state: FSMContext):
    from_loc = call.data.split(":", 1)[1]
    await state.update_data(from_loc=from_loc)
    await state.set_state(PassengerOrder.to_loc)
    await call.message.edit_text(
        f"Qayerdan: <b>{from_loc}</b>\nEndi qayerga borasiz?",
        parse_mode="HTML",
        reply_markup=locations_inline("p_to"),
    )

@dp.callback_query(PassengerOrder.to_loc, F.data.startswith("p_to:"))
async def order_to(call: CallbackQuery, state: FSMContext):
    to_loc = call.data.split(":", 1)[1]
    await state.update_data(to_loc=to_loc)
    rows = [[InlineKeyboardButton(text=f"{n} kishi", callback_data=f"p_seat:{n}") for n in (1, 2, 3, 4)]]
    await state.set_state(PassengerOrder.seats)
    await call.message.edit_text(
        f"Qayerga: <b>{to_loc}</b>\nNecha kishi ketasiz?",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )

@dp.callback_query(PassengerOrder.seats, F.data.startswith("p_seat:"))
async def order_seats(call: CallbackQuery, state: FSMContext):
    seats = int(call.data.split(":", 1)[1])
    await state.update_data(seats=seats)
    await state.set_state(PassengerOrder.phone)
    await call.message.answer(
        "📞 Haydovchi siz bilan bogʻlanishi uchun telefon raqamingizni yuboring:",
        reply_markup=phone_keyboard(),
    )

@dp.message(PassengerOrder.phone, F.contact)
async def order_phone_contact(message: Message, state: FSMContext):
    await send_order_to_drivers(message, state, message.contact.phone_number)

@dp.message(PassengerOrder.phone)
async def order_phone_text(message: Message, state: FSMContext):
    await send_order_to_drivers(message, state, message.text.strip())

async def send_order_to_drivers(message: Message, state: FSMContext, phone: str):
    data = await state.get_data()
    from_loc = data["from_loc"]
    to_loc = data["to_loc"]
    seats = data["seats"]
    p_id = message.from_user.id
    p_name = message.from_user.full_name

    async with db_pool.acquire() as conn:
        drivers = await conn.fetch(
            "SELECT user_id FROM drivers WHERE status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman')"
        )

    await state.clear()
    await message.answer(
        f"✅ <b>Buyurtmangiz yuborildi!</b>\n"
        f"🗺 {from_loc} → {to_loc} ({seats} kishi)\n"
        f"📞 Tel: {phone}\n\n"
        f"Hozirgi {len(drivers)} ta boʻsh haydovchiga xabar yetkazildi. Haydovchi qabul qilishi bilan sizga xabar keladi!",
        parse_mode="HTML",
        reply_markup=passenger_menu(),
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Buyurtmani qabul qilish", callback_data=f"accept:{p_id}:{phone}")]
    ])
    for d in drivers:
        try:
            await bot.send_message(
                d["user_id"],
                f"🆕 <b>YANGI BUYURTMA!</b>\n\n"
                f"👤 Yoʻlovchi: {p_name}\n"
                f"🗺 Yoʻnalish: <b>{from_loc} → {to_loc}</b>\n"
                f"💺 Joy: {seats} kishi\n"
                f"📞 Tel: {phone}",
                parse_mode="HTML",
                reply_markup=kb,
            )
        except Exception:
            pass

@dp.callback_query(F.data.startswith("accept:"))
async def accept_order(call: CallbackQuery):
    _, p_id_str, p_phone = call.data.split(":", 2)
    p_id = int(p_id_str)
    async with db_pool.acquire() as conn:
        d = await conn.fetchrow("SELECT * FROM drivers WHERE user_id = $1", call.from_user.id)
    if not d:
        await call.answer("Avval haydovchi sifatida roʻyxatdan oʻting!", show_alert=True)
        return

    await call.message.edit_text(
        f"✅ <b>Buyurtmani qabul qildingiz!</b>\n📞 Yoʻlovchi raqami: {p_phone}",
        parse_mode="HTML",
    )
    try:
        await bot.send_message(
            p_id,
            f"🚖 <b>Haydovchi topildi!</b>\n\n"
            f"👤 Haydovchi: {d['full_name']}\n"
            f"🚘 Mashina: {d['car_model']} ({d['car_number']})\n"
            f"📞 Tel: {d['phone']}",
            parse_mode="HTML",
        )
    except Exception:
        pass

# ================= HAYDOVCHINI RO'YXATDAN O'TKAZISH =================
@dp.message(F.text == "🚖 Haydovchi menyusi")
async def open_driver(message: Message, state: FSMContext):
    uid = message.from_user.id
    async with db_pool.acquire() as conn:
        driver = await conn.fetchrow("SELECT * FROM drivers WHERE user_id = $1", uid)

    if not driver:
        await state.set_state(DriverRegister.phone)
        await message.answer(
            "🚖 <b>Haydovchi sifatida roʻyxatdan oʻtish</b>\n\n"
            "Boshlash uchun pastdagi tugma orqali telefon raqamingizni yuboring:",
            parse_mode="HTML",
            reply_markup=phone_keyboard(),
        )
        return

    await message.answer(
        f"Xush kelibsiz, <b>{driver['full_name']}</b>!\n"
        f"🚘 Mashina: {driver['car_model']} ({driver['car_number']})\n"
        "Holatingizni yoki yoʻnalishingizni yangilang:",
        parse_mode="HTML",
        reply_markup=driver_menu(),
    )

@dp.message(DriverRegister.phone, F.contact)
async def reg_phone_contact(message: Message, state: FSMContext):
    await state.update_data(phone=message.contact.phone_number)
    await state.set_state(DriverRegister.car_model)
    await message.answer("🚘 Mashinangiz rusumi va rangini yozing (masalan: <i>Oq Cobalt</i>):", parse_mode="HTML")

@dp.message(DriverRegister.phone)
async def reg_phone_text(message: Message, state: FSMContext):
    await state.update_data(phone=message.text.strip())
    await state.set_state(DriverRegister.car_model)
    await message.answer("🚘 Mashinangiz rusumi va rangini yozing (masalan: <i>Oq Cobalt</i>):", parse_mode="HTML")

@dp.message(DriverRegister.car_model)
async def reg_car_model(message: Message, state: FSMContext):
    await state.update_data(car_model=message.text.strip())
    await state.set_state(DriverRegister.car_number)
    await message.answer("🔢 Mashinangiz davlat raqamini yozing (masalan: <i>10 A 123 BB</i>):", parse_mode="HTML")

@dp.message(DriverRegister.car_number)
async def reg_car_number(message: Message, state: FSMContext):
    data = await state.get_data()
    uid = message.from_user.id
    car_number = message.text.strip().upper()
    trial_end = (datetime.now() + timedelta(days=40)).strftime("%d.%m.%Y")
    now_str = datetime.now().strftime("%H:%M")

    async with db_pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO drivers (user_id, full_name, phone, car_model, car_number, status, trial_end, updated_at)
            VALUES ($1, $2, $3, $4, $5, '🔴 Bandman', $6, $7)
            ON CONFLICT (user_id) DO UPDATE SET
                phone = EXCLUDED.phone,
                car_model = EXCLUDED.car_model,
                car_number = EXCLUDED.car_number,
                updated_at = EXCLUDED.updated_at;
        """, uid, message.from_user.full_name, data["phone"], data["car_model"], car_number, trial_end, now_str)

    await state.clear()
    await message.answer(
        "🎉 <b>Muvaffaqiyatli roʻyxatdan oʻtdingiz!</b>\n\n"
        f"👤 Ism: {message.from_user.full_name}\n"
        f"📞 Tel: {data['phone']}\n"
        f"🚘 Mashina: {data['car_model']} ({car_number})\n"
        f"🎁 <b>40 kunlik bepul obuna</b> faollashtirildi (amal qilish muddati: <b>{trial_end}</b> gacha).",
        parse_mode="HTML",
        reply_markup=driver_menu(),
    )

# ================= HAYDOVCHI BOSHQARUVI =================
@dp.message(F.text.in_({"🟢 Boʻshman", "🟡 Yoʻlga chiqyapman", "🔴 Bandman"}))
async def update_status(message: Message):
    uid = message.from_user.id
    now_str = datetime.now().strftime("%H:%M")
    async with db_pool.acquire() as conn:
        res = await conn.execute(
            "UPDATE drivers SET status = $1, updated_at = $2 WHERE user_id = $3",
            message.text, now_str, uid
        )
    if res == "UPDATE 0":
        await message.answer("Avval «🚖 Haydovchi menyusi» orqali roʻyxatdan oʻting.")
        return
    await message.answer(f"Holatingiz yangilandi: <b>{message.text}</b>", parse_mode="HTML")

@dp.message(F.text == "📅 Obuna holatim")
async def subscription_info(message: Message):
    async with db_pool.acquire() as conn:
        d = await conn.fetchrow("SELECT * FROM drivers WHERE user_id = $1", message.from_user.id)
    if not d:
        await message.answer("Avval haydovchi sifatida roʻyxatdan oʻting.")
        return
    await message.answer(
        f"👤 Haydovchi: <b>{d['full_name']}</b>\n"
        f"🚘 Mashina: {d['car_model']} ({d['car_number']})\n"
        f"📞 Tel: {d['phone']}\n"
        f"🎁 40 kunlik bepul obuna muddati: <b>{d['trial_end']}</b> gacha\n"
        f"🗺 Yoʻnalish: {d['from_loc']} → {d['to_loc']}\n"
        f"📍 Moʻljal: {d['landmark']}",
        parse_mode="HTML",
    )

@dp.message(F.location)
async def handle_gps_location(message: Message):
    now_str = datetime.now().strftime("%H:%M")
    async with db_pool.acquire() as conn:
        res = await conn.execute(
            "UPDATE drivers SET lat = $1, lon = $2, updated_at = $3 WHERE user_id = $4",
            message.location.latitude, message.location.longitude, now_str, message.from_user.id
        )
    if res == "UPDATE 0":
        await message.answer("Avval «🚖 Haydovchi menyusi» orqali roʻyxatdan oʻting.")
        return
    await message.answer("✅ GPS lokatsiyangiz bazaga saqlandi!")

@dp.message(F.text == "🗺 Yoʻnalishni belgilash")
async def set_route_start(message: Message, state: FSMContext):
    await state.set_state(DriverRoute.from_loc)
    await message.answer("Qayerdan yoʻlga chiqyapsiz?", reply_markup=locations_inline("from"))

@dp.callback_query(DriverRoute.from_loc, F.data.startswith("from:"))
async def set_from_loc(call: CallbackQuery, state: FSMContext):
    from_loc = call.data.split(":", 1)[1]
    await state.update_data(from_loc=from_loc)
    await state.set_state(DriverRoute.to_loc)
    await call.message.edit_text(
        f"Qayerdan: <b>{from_loc}</b>\nEndi qayerga borishingizni tanlang:",
        parse_mode="HTML",
        reply_markup=locations_inline("to"),
    )

@dp.callback_query(DriverRoute.to_loc, F.data.startswith("to:"))
async def set_to_loc(call: CallbackQuery, state: FSMContext):
    to_loc = call.data.split(":", 1)[1]
    data = await state.get_data()
    from_loc = data["from_loc"]
    await state.update_data(to_loc=to_loc)

    marks = LANDMARKS.get(from_loc, ["Markaz"])
    rows = [[InlineKeyboardButton(text=m, callback_data=f"mark:{m}")] for m in marks]
    await state.set_state(DriverRoute.landmark)
    await call.message.edit_text(
        f"Yoʻnalish: <b>{from_loc} → {to_loc}</b>\nHozirgi moʻljalingizni tanlang:",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )

@dp.callback_query(DriverRoute.landmark, F.data.startswith("mark:"))
async def set_landmark(call: CallbackQuery, state: FSMContext):
    landmark = call.data.split(":", 1)[1]
    await state.update_data(landmark=landmark)
    rows = [[InlineKeyboardButton(text=f"{n} ta", callback_data=f"seat:{n}") for n in (1, 2, 3, 4)]]
    await state.set_state(DriverRoute.seats)
    await call.message.edit_text(
        f"Moʻljal: <b>{landmark}</b>\nNechta boʻsh joy bor?",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )

@dp.callback_query(DriverRoute.seats, F.data.startswith("seat:"))
async def set_seats(call: CallbackQuery, state: FSMContext):
    seats = int(call.data.split(":", 1)[1])
    data = await state.get_data()
    now_str = datetime.now().strftime("%H:%M")

    async with db_pool.acquire() as conn:
        await conn.execute("""
            UPDATE drivers
            SET from_loc = $1, to_loc = $2, landmark = $3, seats = $4,
                status = '🟢 Boʻshman', updated_at = $5
            WHERE user_id = $6
        """, data["from_loc"], data["to_loc"], data["landmark"], seats, now_str, call.from_user.id)

    await state.clear()
    await call.message.edit_text(
        "✅ <b>Maʼlumotlaringiz bazaga saqlandi!</b>\n\n"
        f"🗺 Yoʻnalish: {data['from_loc']} → {data['to_loc']}\n"
        f"📍 Moʻljal: {data['landmark']}\n"
        f"💺 Boʻsh joy: {seats} ta\n"
        f"Holat: 🟢 Boʻshman",
        parse_mode="HTML",
    )

# ================= ADMIN PANEL =================
@dp.message(F.text == "👑 Admin panel")
@dp.message(Command("admin"))
async def admin_panel(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔️ Sizda admin huquqi yoʻq.")
        return

    async with db_pool.acquire() as conn:
        total = await conn.fetchval("SELECT COUNT(*) FROM drivers")
        online = await conn.fetchval("SELECT COUNT(*) FROM drivers WHERE status != '🔴 Bandman'")

    await message.answer(
        "👑 <b>Ravot Taxi — Admin Panel</b>\n\n"
        f"👥 Jami roʻyxatdan oʻtgan haydovchilar: <b>{total}</b>\n"
        f"🟢 Hozir liniyada: <b>{online}</b>\n"
        f"💾 Baza: PostgreSQL (ulangan)\n"
        f"🌐 API: <code>https://ravot-taxi-bot-production.up.railway.app/api/drivers</code>",
        parse_mode="HTML",
    )

# ================= MINI APP API (AIOHTTP) =================
async def api_drivers(request):
    async with db_pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT user_id, full_name, phone, car_model, car_number, status, from_loc, to_loc, landmark, seats, updated_at, lat, lon "
            "FROM drivers WHERE status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman') ORDER BY updated_at DESC"
        )
    data = [dict(r) for r in rows]
    return web.json_response(
        {"drivers": data},
        headers={"Access-Control-Allow-Origin": "*"},
    )

async def api_health(request):
    return web.json_response({"status": "ok"}, headers={"Access-Control-Allow-Origin": "*"})

async def start_api():
    app = web.Application()
    app.router.add_get("/", api_health)
    app.router.add_get("/api/drivers", api_drivers)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", "8080"))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logging.info(f"API server {port}-portda ishga tushdi!")

# ================= ISHGA TUSHIRISH =================
async def main():
    await init_db()
    await start_api()
    print("Ravot Taxi bot + API ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
