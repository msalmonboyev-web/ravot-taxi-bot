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

# Obuna sozlamalari
TRIAL_DAYS = 40
SUB_DAYS = 30
SUB_PRICE = "20 000 soʻm"
CARD_NUMBER = "9860 0101 0755 9428"
CARD_OWNER = "Muxammad.S"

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


class PaymentState(StatesGroup):
    waiting_for_receipt = State()


# ================= YORDAMCHI FUNKSIYALAR =================
def parse_dt(value) -> datetime | None:
    """Bazadan str yoki datetime kelishidan qat'iy nazar xatosiz datetime qaytaradi."""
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
        alters = [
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
        ]
        for q in alters:
            await conn.execute(q)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id BIGINT PRIMARY KEY,
                full_name TEXT,
                username TEXT,
                joined_at TIMESTAMP DEFAULT NOW(),
                last_seen TIMESTAMP DEFAULT NOW()
            );
        """)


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


# ================= KLAVIATURALAR =================
def main_menu_kb(driver: dict | None = None, user_id: int = 0):
    is_drv = bool(driver and driver.get("is_approved", False))
    buttons = [
        [KeyboardButton(text="🚕 Taksi topish (Mini App)", web_app=WebAppInfo(url=MINI_APP_URL))],
        [KeyboardButton(text="📋 Haydovchilar roʻyxati"), KeyboardButton(text="📞 Taksi chaqirish")],
    ]
    if is_drv:
        buttons.append([KeyboardButton(text="🟢 Boʻshman"), KeyboardButton(text="🟡 Yoʻlga chiqyapman")])
        buttons.append([KeyboardButton(text="🔴 Bandman"), KeyboardButton(text="💳 Obunani uzaytirish")])
        buttons.append([KeyboardButton(text="👤 Profilim / Obuna"), KeyboardButton(text="💬 Talab va takliflar")])
    else:
        buttons.append([KeyboardButton(text="🚘 Haydovchi boʻlish"), KeyboardButton(text="💬 Talab va takliflar")])

    if is_admin(user_id):
        buttons.append([KeyboardButton(text="👑 Admin panel")])

    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)


def sub_expired_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💳 Obunani uzaytirish")],
            [KeyboardButton(text="👤 Profilim / Obuna")],
        ],
        resize_keyboard=True,
    )


def loc_kb():
    rows = []
    for i in range(0, len(LOCATIONS), 2):
        rows.append([KeyboardButton(text=loc) for loc in LOCATIONS[i:i + 2]])
    rows.append([KeyboardButton(text="❌ Bekor qilish")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def cancel_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Bekor qilish")]],
        resize_keyboard=True,
    )


def phone_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Raqamni yuborish", request_contact=True)],
            [KeyboardButton(text="❌ Bekor qilish")],
        ],
        resize_keyboard=True,
    )


# ================= UMUMIY KOMANDALAR =================
@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await track_user(message.from_user)
    driver = await get_driver(message.from_user.id)

    if driver and not is_admin(message.from_user.id):
        if driver.get("is_banned"):
            await message.answer("⛔ <b>Siz admin tomonidan bloklangansiz.</b>", parse_mode="HTML")
            return
        mute_until = parse_dt(driver.get("mute_until"))
        if mute_until and mute_until > datetime.now():
            await message.answer(
                f"⏳ <b>Sizga vaqtinchalik cheklov qoʻyilgan.</b>\n"
                f"Tugash vaqti: <b>{mute_until.strftime('%d.%m.%Y %H:%M')}</b>",
                parse_mode="HTML",
            )
            return
        if not driver.get("is_approved", True):
            await message.answer(
                "⏳ <b>Arizangiz koʻrib chiqilmoqda.</b>\n"
                "Admin tasdiqlashi bilan sizga xabar beramiz!",
                parse_mode="HTML",
            )
            return
        if not is_sub_active(driver):
            await message.answer(
                "⛔ <b>Obuna muddatingiz tugagan!</b>\n\n"
                f"Davom etish uchun obunani uzaytiring: <b>{SUB_PRICE}</b> ({SUB_DAYS} kun)",
                parse_mode="HTML",
                reply_markup=sub_expired_kb(),
            )
            return

    await message.answer(
        "🚕 <b>Ravot Taxi</b> botiga xush kelibsiz!\n\n"
        "Boʻsh mashinalarni koʻrish uchun <b>Mini App</b> yoki <b>📋 Haydovchilar roʻyxati</b> tugmasini bosing.",
        parse_mode="HTML",
        reply_markup=main_menu_kb(driver, message.from_user.id),
    )


@dp.message(F.text == "❌ Bekor qilish")
@dp.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await track_user(message.from_user)
    driver = await get_driver(message.from_user.id)
    if driver and not is_sub_active(driver):
        await message.answer("Jarayon bekor qilindi.", reply_markup=sub_expired_kb())
    else:
        await message.answer("Jarayon bekor qilindi.", reply_markup=main_menu_kb(driver, message.from_user.id))


@dp.message(F.text == "💬 Talab va takliflar")
async def feedback_group(message: Message):
    await track_user(message.from_user)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💬 Guruhga qoʻshilish", url=FEEDBACK_GROUP_URL)]
    ])
    await message.answer(
        "📣 <b>Talab va takliflar guruhi</b>\n\n"
        "Fikr, taklif yoki shikoyatingiz boʻlsa, quyidagi tugma orqali guruhimizga yozishingiz mumkin:",
        parse_mode="HTML",
        reply_markup=kb,
    )


# ================= HAYDOVCHILAR ROʻYXATI (BOʻSH / BAND) =================
@dp.message(F.text == "📋 Haydovchilar roʻyxati")
async def show_drivers_list(message: Message):
    await track_user(message.from_user)
    async with db_pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT user_id, full_name, phone, car_model, car_number, status, from_loc, to_loc,
                   landmark, seats, trial_end, is_approved, is_banned, mute_until, rating_sum, rating_count
            FROM drivers
            WHERE is_approved = TRUE AND is_banned = FALSE
            ORDER BY
                CASE
                    WHEN status = '🟢 Boʻshman' THEN 1
                    WHEN status = '🟡 Yoʻlga chiqyapman' THEN 2
                    ELSE 3
                END,
                updated_at DESC
        """)

    active_rows = [dict(r) for r in rows if is_sub_active(dict(r))]
    if not active_rows:
        await message.answer("Hozircha roʻyxatda faol haydovchilar yoʻq.")
        return

    free_count = sum(1 for r in active_rows if r["status"] in ("🟢 Boʻshman", "🟡 Yoʻlga chiqyapman"))
    busy_count = len(active_rows) - free_count

    lines = [
        "📋 <b>Haydovchilar roʻyxati</b>",
        f"🟢 Boʻsh/Yoʻlga chiqyapman: <b>{free_count}</b> | 🔴 Band: <b>{busy_count}</b>\n",
    ]
    for i, r in enumerate(active_rows, 1):
        status = r["status"] or "🔴 Bandman"
        name = r["full_name"] or "Haydovchi"
        car = f"{r['car_model'] or ''} ({r['car_number'] or ''})".strip()
        phone = r["phone"] or ""
        rating_str = ""
        if r.get("rating_count", 0) > 0:
            avg = r["rating_sum"] / r["rating_count"]
            rating_str = f" | ⭐ {avg:.1f}"
        route = ""
        if r["from_loc"] and r["to_loc"] and status != "🔴 Bandman":
            route = f"\n   📍 {r['from_loc']} → {r['to_loc']}"
            if r["landmark"]:
                route += f" ({r['landmark']})"
            if r["seats"]:
                route += f" | 💺 {r['seats']} ta joy"
        lines.append(
            f"{i}. {status} — <b>{name}</b>{rating_str}\n"
            f"   🚘 {car} | 📞 {phone}{route}"
        )

    await message.answer("\n".join(lines), parse_mode="HTML")


# ================= HAYDOVCHI ROʻYXATDAN OʻTISH (+ MASHINA RASMI + ADMIN TASDIGʻI) =================
@dp.message(F.text == "🚘 Haydovchi boʻlish")
async def driver_reg_start(message: Message, state: FSMContext):
    await track_user(message.from_user)
    driver = await get_driver(message.from_user.id)
    if driver:
        if driver.get("is_banned"):
            await message.answer("⛔ Siz bloklangansiz.")
        elif not driver.get("is_approved", True):
            await message.answer("⏳ Arizangiz admin tomonidan koʻrib chiqilmoqda.")
        else:
            await message.answer("Siz allaqachon haydovchisiz!", reply_markup=main_menu_kb(driver, message.from_user.id))
        return
    await state.set_state(DriverReg.full_name)
    await message.answer("Ism va familiyangizni kiriting:", reply_markup=cancel_kb())


@dp.message(DriverReg.full_name)
async def driver_reg_name(message: Message, state: FSMContext):
    await state.update_data(full_name=message.text.strip())
    await state.set_state(DriverReg.phone)
    await message.answer("Telefon raqamingizni yuboring:", reply_markup=phone_kb())


@dp.message(DriverReg.phone, F.contact)
@dp.message(DriverReg.phone, F.text)
async def driver_reg_phone(message: Message, state: FSMContext):
    phone = message.contact.phone_number if message.contact else message.text.strip()
    await state.update_data(phone=phone)
    await state.set_state(DriverReg.car_model)
    await message.answer("Mashina rusumini yozing (masalan, Cobalt, Nexia 3):", reply_markup=cancel_kb())


@dp.message(DriverReg.car_model)
async def driver_reg_model(message: Message, state: FSMContext):
    await state.update_data(car_model=message.text.strip())
    await state.set_state(DriverReg.car_number)
    await message.answer("Mashina davlat raqamini yozing (masalan, 10 A 123 AA):", reply_markup=cancel_kb())


@dp.message(DriverReg.car_number)
async def driver_reg_number(message: Message, state: FSMContext):
    await state.update_data(car_number=message.text.strip())
    await state.set_state(DriverReg.car_photo)
    await message.answer(
        "📸 <b>Mashinangiz rasmini (raqami koʻringan holda)</b> yuboring.\n"
        "Admin tekshirib tasdiqlaganidan soʻng ishga tushasiz.",
        parse_mode="HTML",
        reply_markup=cancel_kb(),
    )


@dp.message(DriverReg.car_photo, F.photo)
async def driver_reg_finish(message: Message, state: FSMContext):
    data = await state.get_data()
    photo_id = message.photo[-1].file_id
    user_id = message.from_user.id

    async with db_pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO drivers (user_id, full_name, phone, car_model, car_number, car_photo, status, is_approved, is_banned, updated_at)
            VALUES ($1, $2, $3, $4, $5, $6, '🔴 Bandman', FALSE, FALSE, NOW())
            ON CONFLICT (user_id) DO UPDATE SET
                full_name = EXCLUDED.full_name,
                phone = EXCLUDED.phone,
                car_model = EXCLUDED.car_model,
                car_number = EXCLUDED.car_number,
                car_photo = EXCLUDED.car_photo,
                is_approved = FALSE,
                updated_at = NOW();
        """, user_id, data["full_name"], data["phone"], data["car_model"], data["car_number"], photo_id)

    await state.clear()

    if ADMIN_ID:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text=f"✅ Tasdiqlash ({TRIAL_DAYS} kun)", callback_data=f"drv_ok:{user_id}"),
                InlineKeyboardButton(text="❌ Rad etish", callback_data=f"drv_no:{user_id}"),
            ]
        ])
        caption = (
            f"🆕 <b>Yangi haydovchi arizasi!</b>\n\n"
            f"👤 Ism: <b>{data['full_name']}</b>\n"
            f"🆔 ID: <code>{user_id}</code>\n"
            f"📞 Telefon: <b>{data['phone']}</b>\n"
            f"🚘 Mashina: <b>{data['car_model']}</b> ({data['car_number']})"
        )
        await bot.send_photo(ADMIN_ID, photo=photo_id, caption=caption, parse_mode="HTML", reply_markup=kb)

    await message.answer(
        "✅ <b>Arizangiz qabul qilindi va adminga yuborildi!</b>\n"
        "Admin tasdiqlashi bilan sizga xabar beriladi.",
        parse_mode="HTML",
        reply_markup=main_menu_kb(None, user_id),
    )


@dp.message(DriverReg.car_photo)
async def driver_reg_photo_invalid(message: Message):
    await message.answer("❗ Iltimos, mashina rasmini <b>foto</b> koʻrinishida yuboring.", parse_mode="HTML")


@dp.callback_query(F.data.startswith("drv_ok:"))
async def approve_driver(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Faqat admin uchun!", show_alert=True)
        return
    driver_id = int(callback.data.split(":")[1])
    trial_end = datetime.now() + timedelta(days=TRIAL_DAYS)
    async with db_pool.acquire() as conn:
        await conn.execute("""
            UPDATE drivers
            SET is_approved = TRUE, is_banned = FALSE, trial_end = $1, reminded_3d = FALSE, reminded_1d = FALSE
            WHERE user_id = $2
        """, trial_end, driver_id)
    date_str = trial_end.strftime("%d.%m.%Y")
    await callback.message.edit_caption(
        caption=(callback.message.caption or "") + f"\n\n✅ <b>TASDIQLANDI!</b> ({date_str} gacha)",
        parse_mode="HTML",
    )
    driver = await get_driver(driver_id)
    try:
        await bot.send_message(
            driver_id,
            f"🎉 <b>Arizangiz tasdiqlandi!</b>\n\n"
            f"🎁 Sizga <b>{TRIAL_DAYS} kunlik bepul sinov muddati</b> berildi ({date_str} gacha).\n"
            f"Ishni boshlash uchun <b>«🟢 Boʻshman»</b> tugmasini bosing!",
            parse_mode="HTML",
            reply_markup=main_menu_kb(driver, driver_id),
        )
    except Exception:
        pass
    await callback.answer("Haydovchi tasdiqlandi!")


@dp.callback_query(F.data.startswith("drv_no:"))
async def reject_driver(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Faqat admin uchun!", show_alert=True)
        return
    driver_id = int(callback.data.split(":")[1])
    async with db_pool.acquire() as conn:
        await conn.execute("DELETE FROM drivers WHERE user_id = $1", driver_id)
    await callback.message.edit_caption(
        caption=(callback.message.caption or "") + "\n\n❌ <b>RAD ETILDI</b>",
        parse_mode="HTML",
    )
    try:
        await bot.send_message(driver_id, "❌ Haydovchilik arizangiz rad etildi.")
    except Exception:
        pass
    await callback.answer("Ariza rad etildi!")


# ================= PROFIL VA OBUNA =================
@dp.message(F.text == "👤 Profilim / Obuna")
async def show_profile(message: Message):
    driver = await get_driver(message.from_user.id)
    if not driver:
        await message.answer("Siz hali haydovchi sifatida roʻyxatdan oʻtmagansiz.")
        return

    adm = is_admin(driver["user_id"])
    active = is_sub_active(driver)
    end_dt = parse_dt(driver.get("trial_end"))
    end_str = "♾ Cheksiz (Admin)" if adm else (end_dt.strftime("%d.%m.%Y %H:%M") if end_dt else "Yoʻq")
    status_line = "👑 Admin (bepul)" if adm else ("✅ Faol" if active else "⛔ Tugagan / Bloklangan")
    rating_str = "Hali baho yoʻq"
    if driver.get("rating_count", 0) > 0:
        rating_str = f"⭐ {driver['rating_sum'] / driver['rating_count']:.1f} ({driver['rating_count']} ta)"

    await message.answer(
        f"👤 <b>Haydovchi profili</b>\n\n"
        f"Ism: <b>{driver['full_name']}</b>\n"
        f"Telefon: <b>{driver['phone']}</b>\n"
        f"Mashina: <b>{driver['car_model']}</b> ({driver['car_number']})\n"
        f"Holat: <b>{driver['status']}</b>\n"
        f"Reyting: <b>{rating_str}</b>\n\n"
        f"💳 Obuna: <b>{status_line}</b>\n"
        f"📅 Tugash sanasi: <b>{end_str}</b>",
        parse_mode="HTML",
        reply_markup=main_menu_kb(driver, message.from_user.id) if active else sub_expired_kb(),
    )


# ================= HAYDOVCHI HOLATINI OʻZGARTIRISH =================
@dp.message(F.text.in_(["🟢 Boʻshman", "🟡 Yoʻlga chiqyapman"]))
async def status_start(message: Message, state: FSMContext):
    driver = await get_driver(message.from_user.id)
    if not driver or not is_sub_active(driver):
        await message.answer("⛔ Obuna muddatingiz tugagan yoki sizga cheklov qoʻyilgan!", reply_markup=sub_expired_kb())
        return
    await state.update_data(new_status=message.text)
    await state.set_state(DriverStatus.from_loc)
    await message.answer("Qayerdan yoʻlga chiqasiz?", reply_markup=loc_kb())


@dp.message(DriverStatus.from_loc)
async def status_from(message: Message, state: FSMContext):
    if message.text not in LOCATIONS:
        await message.answer("Iltimos, roʻyxatdan tanlang:", reply_markup=loc_kb())
        return
    await state.update_data(from_loc=message.text)
    await state.set_state(DriverStatus.to_loc)
    await message.answer("Qayerga borasiz?", reply_markup=loc_kb())


@dp.message(DriverStatus.to_loc)
async def status_to(message: Message, state: FSMContext):
    if message.text not in LOCATIONS:
        await message.answer("Iltimos, roʻyxatdan tanlang:", reply_markup=loc_kb())
        return
    await state.update_data(to_loc=message.text)
    await state.set_state(DriverStatus.landmark)
    await message.answer("Aniq moʻljalni yozing (masalan, Bozor oldi):", reply_markup=cancel_kb())


@dp.message(DriverStatus.landmark)
async def status_landmark(message: Message, state: FSMContext):
    await state.update_data(landmark=message.text.strip())
    await state.set_state(DriverStatus.seats)
    await message.answer("Nechta boʻsh joy bor? (1, 2, 3 yoki 4):", reply_markup=cancel_kb())


@dp.message(DriverStatus.seats)
async def status_finish(message: Message, state: FSMContext):
    seats = int(message.text) if message.text.isdigit() else 4
    data = await state.get_data()
    async with db_pool.acquire() as conn:
        await conn.execute("""
            UPDATE drivers
            SET status = $1, from_loc = $2, to_loc = $3, landmark = $4, seats = $5, updated_at = NOW()
            WHERE user_id = $6
        """, data["new_status"], data["from_loc"], data["to_loc"], data["landmark"], seats, message.from_user.id)

    await state.clear()
    driver = await get_driver(message.from_user.id)
    await message.answer(
        f"✅ <b>Holatingiz yangilandi!</b>\n"
        f"{data['new_status']} | {data['from_loc']} → {data['to_loc']}\n"
        f"📍 Moʻljal: {data['landmark']} | 💺 Joy: {seats} ta",
        parse_mode="HTML",
        reply_markup=main_menu_kb(driver, message.from_user.id),
    )


@dp.message(F.text == "🔴 Bandman")
async def status_busy(message: Message, state: FSMContext):
    await state.clear()
    driver = await get_driver(message.from_user.id)
    if not driver or not is_sub_active(driver):
        return
    async with db_pool.acquire() as conn:
        await conn.execute("UPDATE drivers SET status = '🔴 Bandman', updated_at = NOW() WHERE user_id = $1", message.from_user.id)
    await message.answer("🔴 Holatingiz <b>Bandman</b> qilib belgilandi.", parse_mode="HTML", reply_markup=main_menu_kb(driver, message.from_user.id))


# ================= TAKSI CHAQIRISH (BUYURTMA + REYTING) =================
@dp.message(F.text == "📞 Taksi chaqirish")
async def order_start(message: Message, state: FSMContext):
    await track_user(message.from_user)
    await state.set_state(OrderState.from_loc)
    await message.answer("Qayerdan ketasiz?", reply_markup=loc_kb())


@dp.message(OrderState.from_loc)
async def order_from(message: Message, state: FSMContext):
    if message.text not in LOCATIONS:
        await message.answer("Iltimos, roʻyxatdan tanlang:", reply_markup=loc_kb())
        return
    await state.update_data(from_loc=message.text)
    await state.set_state(OrderState.to_loc)
    await message.answer("Qayerga borasiz?", reply_markup=loc_kb())


@dp.message(OrderState.to_loc)
async def order_to(message: Message, state: FSMContext):
    if message.text not in LOCATIONS:
        await message.answer("Iltimos, roʻyxatdan tanlang:", reply_markup=loc_kb())
        return
    await state.update_data(to_loc=message.text)
    await state.set_state(OrderState.phone)
    await message.answer("Telefon raqamingizni yuboring:", reply_markup=phone_kb())


@dp.message(OrderState.phone, F.contact)
@dp.message(OrderState.phone, F.text)
async def order_finish(message: Message, state: FSMContext):
    phone = message.contact.phone_number if message.contact else message.text.strip()
    data = await state.get_data()
    await state.clear()

    async with db_pool.acquire() as conn:
        active_drivers = await conn.fetch("""
            SELECT * FROM drivers
            WHERE is_approved = TRUE AND is_banned = FALSE
              AND status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman')
        """)

    text = (
        f"🚨 <b>Yangi buyurtma!</b>\n\n"
        f"📍 Yoʻnalish: <b>{data['from_loc']} → {data['to_loc']}</b>\n"
        f"📞 Telefon: <b>{phone}</b>\n"
        f"👤 Yoʻlovchi: {message.from_user.full_name}"
    )
    sent_count = 0
    for row in active_drivers:
        if is_sub_active(dict(row)):
            try:
                await bot.send_message(row["user_id"], text, parse_mode="HTML")
                sent_count += 1
            except Exception:
                pass

    driver = await get_driver(message.from_user.id)
    await message.answer(
        f"✅ Buyurtmangiz <b>{sent_count} ta</b> boʻsh haydovchiga yuborildi!",
        parse_mode="HTML",
        reply_markup=main_menu_kb(driver, message.from_user.id),
    )


@dp.callback_query(F.data.startswith("rate:"))
async def handle_rating(callback: CallbackQuery):
    _, drv_id, stars = callback.data.split(":")
    async with db_pool.acquire() as conn:
        await conn.execute("""
            UPDATE drivers
            SET rating_sum = rating_sum + $1, rating_count = rating_count + 1
            WHERE user_id = $2
        """, int(stars), int(drv_id))
    await callback.message.edit_text(f"⭐ Rahmat! Haydovchiga <b>{stars} yulduz</b> baho berdingiz.", parse_mode="HTML")
    await callback.answer("Bahoyingiz saqlandi!")


# ================= OBUNA VA TOʻLOV (CHEK) =================
@dp.message(F.text == "💳 Obunani uzaytirish")
async def start_payment(message: Message, state: FSMContext):
    text = (
        f"💳 <b>Ravot Taxi — Oylik obuna</b>\n\n"
        f"💰 Narxi: <b>{SUB_PRICE}</b> ({SUB_DAYS} kun)\n"
        f"💳 Karta raqam: <code>{CARD_NUMBER}</code>\n"
        f"👤 Karta egasi: <b>{CARD_OWNER}</b>\n\n"
        f"Toʻlovni amalga oshirgach, <b>chek skrinshotini</b> shu yerga yuboring."
    )
    await state.set_state(PaymentState.waiting_for_receipt)
    await message.answer(text, parse_mode="HTML", reply_markup=cancel_kb())


@dp.message(PaymentState.waiting_for_receipt, F.photo)
async def receive_receipt(message: Message, state: FSMContext):
    user_id = message.from_user.id
    photo_id = message.photo[-1].file_id
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=f"✅ Tasdiqlash (+{SUB_DAYS} kun)", callback_data=f"pay_ok:{user_id}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"pay_no:{user_id}"),
        ]
    ])
    caption = (
        f"🧾 <b>Yangi toʻlov cheki!</b>\n\n"
        f"👤 Haydovchi: <b>{message.from_user.full_name}</b>\n"
        f"🆔 ID: <code>{user_id}</code>\n"
        f"💰 Summa: <b>{SUB_PRICE}</b>"
    )
    await bot.send_photo(ADMIN_ID, photo=photo_id, caption=caption, parse_mode="HTML", reply_markup=kb)
    await state.clear()
    driver = await get_driver(user_id)
    await message.answer(
        "✅ <b>Chekingiz adminga yuborildi!</b> Tasdiqlangach obunangiz uzaytiriladi.",
        parse_mode="HTML",
        reply_markup=main_menu_kb(driver, user_id) if (driver and is_sub_active(driver)) else sub_expired_kb(),
    )


@dp.callback_query(F.data.startswith("pay_ok:"))
async def approve_payment(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Faqat admin uchun!", show_alert=True)
        return
    driver_id = int(callback.data.split(":")[1])
    async with db_pool.acquire() as conn:
        row = await conn.fetchrow("SELECT trial_end FROM drivers WHERE user_id = $1", driver_id)
        now = datetime.now()
        old_end = parse_dt(row["trial_end"]) if row else None
        new_end = (old_end + timedelta(days=SUB_DAYS)) if (old_end and old_end > now) else (now + timedelta(days=SUB_DAYS))
        await conn.execute("""
            UPDATE drivers
            SET trial_end = $1, reminded_3d = FALSE, reminded_1d = FALSE
            WHERE user_id = $2
        """, new_end, driver_id)

    date_str = new_end.strftime("%d.%m.%Y")
    await callback.message.edit_caption(
        caption=(callback.message.caption or "") + f"\n\n✅ <b>TASDIQLANDI!</b> ({date_str} gacha)",
        parse_mode="HTML",
    )
    driver = await get_driver(driver_id)
    try:
        await bot.send_message(
            driver_id,
            f"🎉 <b>Toʻlovingiz tasdiqlandi!</b>\nObunangiz <b>{date_str}</b> gacha uzaytirildi. 🚕",
            parse_mode="HTML",
            reply_markup=main_menu_kb(driver, driver_id),
        )
    except Exception:
        pass
    await callback.answer("Tasdiqlandi!")


@dp.callback_query(F.data.startswith("pay_no:"))
async def reject_payment(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Faqat admin uchun!", show_alert=True)
        return
    driver_id = int(callback.data.split(":")[1])
    await callback.message.edit_caption(
        caption=(callback.message.caption or "") + "\n\n❌ <b>RAD ETILDI</b>",
        parse_mode="HTML",
    )
    try:
        await bot.send_message(driver_id, "❌ Toʻlov chekingiz rad etildi.")
    except Exception:
        pass
    await callback.answer("Rad etildi!")


# ================= KENGAYTIRILGAN ADMIN PANEL =================
@dp.message(F.text == "👑 Admin panel")
@dp.message(Command("admin"))
async def admin_panel(message: Message):
    if not is_admin(message.from_user.id):
        return
    text = (
        "👑 <b>Ravot Taxi — Admin panel</b>\n\n"
        "📊 <code>/stats</code> — Statistika\n"
        "👥 <code>/users</code> — Kirib-chiqqanlar roʻyxati\n"
        "⛔ <code>/ban ID</code> — Haydovchini bloklash\n"
        "✅ <code>/unban ID</code> — Bandan chiqarish\n"
        "⏳ <code>/mute ID kun</code> — Kunlik cheklov qoʻyish\n"
        "🗑 <code>/del ID</code> — Haydovchini bazadan oʻchirish\n"
        "📢 <code>/broadcast matn</code> — Hammaga xabar yuborish"
    )
    await message.answer(text, parse_mode="HTML")


@dp.message(Command("stats"))
async def admin_stats(message: Message):
    if not is_admin(message.from_user.id):
        return
    async with db_pool.acquire() as conn:
        total_users = await conn.fetchval("SELECT COUNT(*) FROM users")
        total_drv = await conn.fetchval("SELECT COUNT(*) FROM drivers WHERE is_approved = TRUE")
        pending_drv = await conn.fetchval("SELECT COUNT(*) FROM drivers WHERE is_approved = FALSE")
        banned_drv = await conn.fetchval("SELECT COUNT(*) FROM drivers WHERE is_banned = TRUE")
        free_drv = await conn.fetchval("SELECT COUNT(*) FROM drivers WHERE status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman')")
    await message.answer(
        f"📊 <b>Bot statistikasi</b>\n\n"
        f"👥 Jami foydalanuvchilar: <b>{total_users}</b>\n"
        f"🚘 Tasdiqlangan haydovchilar: <b>{total_drv}</b>\n"
        f"⏳ Tasdiq kutilayotganlar: <b>{pending_drv}</b>\n"
        f"🟢 Hozir boʻsh/yoʻlda: <b>{free_drv}</b>\n"
        f"⛔ Bloklanganlar: <b>{banned_drv}</b>",
        parse_mode="HTML",
    )


@dp.message(Command("users"))
async def admin_users(message: Message):
    if not is_admin(message.from_user.id):
        return
    async with db_pool.acquire() as conn:
        rows = await conn.fetch("SELECT user_id, full_name, username, last_seen FROM users ORDER BY last_seen DESC LIMIT 30")
    if not rows:
        await message.answer("Hozircha foydalanuvchilar yoʻq.")
        return
    lines = ["👥 <b>Oxirgi 30 ta kirib-chiqqan foydalanuvchi:</b>\n"]
    for i, r in enumerate(rows, 1):
        u = f"@{r['username']}" if r["username"] else ""
        t = r["last_seen"].strftime("%d.%m %H:%M") if r["last_seen"] else ""
        lines.append(f"{i}. <b>{r['full_name']}</b> {u} — <code>{r['user_id']}</code> ({t})")
    await message.answer("\n".join(lines), parse_mode="HTML")


@dp.message(Command("ban"))
async def admin_ban(message: Message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Ishlatish: <code>/ban USER_ID</code>", parse_mode="HTML")
        return
    uid = int(parts[1])
    async with db_pool.acquire() as conn:
        await conn.execute("UPDATE drivers SET is_banned = TRUE, status = '🔴 Bandman' WHERE user_id = $1", uid)
    await message.answer(f"⛔ <code>{uid}</code> bloklandi.", parse_mode="HTML")


@dp.message(Command("unban"))
async def admin_unban(message: Message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Ishlatish: <code>/unban USER_ID</code>", parse_mode="HTML")
        return
    uid = int(parts[1])
    async with db_pool.acquire() as conn:
        await conn.execute("UPDATE drivers SET is_banned = FALSE, mute_until = NULL WHERE user_id = $1", uid)
    await message.answer(f"✅ <code>{uid}</code> bandan chiqarildi.", parse_mode="HTML")


@dp.message(Command("mute"))
async def admin_mute(message: Message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) < 3 or not parts[1].isdigit() or not parts[2].isdigit():
        await message.answer("Ishlatish: <code>/mute USER_ID KUN</code>", parse_mode="HTML")
        return
    uid, days = int(parts[1]), int(parts[2])
    until = datetime.now() + timedelta(days=days)
    async with db_pool.acquire() as conn:
        await conn.execute("UPDATE drivers SET mute_until = $1, status = '🔴 Bandman' WHERE user_id = $2", until, uid)
    await message.answer(f"⏳ <code>{uid}</code> ga <b>{days} kun</b> cheklov qoʻyildi ({until.strftime('%d.%m.%Y')} gacha).", parse_mode="HTML")


@dp.message(Command("del"))
async def admin_del(message: Message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Ishlatish: <code>/del USER_ID</code>", parse_mode="HTML")
        return
    uid = int(parts[1])
    async with db_pool.acquire() as conn:
        await conn.execute("DELETE FROM drivers WHERE user_id = $1", uid)
    await message.answer(f"🗑 <code>{uid}</code> haydovchilar bazasidan oʻchirildi.", parse_mode="HTML")


@dp.message(Command("broadcast"))
async def admin_broadcast(message: Message):
    if not is_admin(message.from_user.id):
        return
    text = message.text.replace("/broadcast", "", 1).strip()
    if not text:
        await message.answer("Ishlatish: <code>/broadcast Xabar matni</code>", parse_mode="HTML")
        return
    async with db_pool.acquire() as conn:
        rows = await conn.fetch("SELECT user_id FROM users")
    sent = 0
    for r in rows:
        try:
            await bot.send_message(r["user_id"], f"📢 <b>Ravot Taxi eʼloni:</b>\n\n{text}", parse_mode="HTML")
            sent += 1
        except Exception:
            pass
    await message.answer(f"✅ Xabar <b>{sent} ta</b> foydalanuvchiga yuborildi!", parse_mode="HTML")


# ================= FON JARAYONI (AVTO-ESLATMA & STATUS TOZALASH) =================
async def background_tasks():
    while True:
        await asyncio.sleep(3600)
        try:
            now = datetime.now()
            async with db_pool.acquire() as conn:
                rows = await conn.fetch("SELECT * FROM drivers WHERE is_approved = TRUE AND is_banned = FALSE")
                for r in rows:
                    d = dict(r)
                    uid = d["user_id"]
                    if is_admin(uid):
                        continue
                    upd = parse_dt(d.get("updated_at"))
                    if d["status"] in ("🟢 Boʻshman", "🟡 Yoʻlga chiqyapman") and upd and (now - upd) > timedelta(hours=3):
                        await conn.execute("UPDATE drivers SET status = '🔴 Bandman', updated_at = NOW() WHERE user_id = $1", uid)
                        try:
                            await bot.send_message(uid, "ℹ️ 3 soatdan beri statusingiz yangilanmagani uchun avtomatik <b>🔴 Bandman</b> holatiga oʻtkazildi.", parse_mode="HTML")
                        except Exception:
                            pass
                    end = parse_dt(d.get("trial_end"))
                    if end:
                        left = (end - now).days
                        if left == 3 and not d.get("reminded_3d"):
                            await conn.execute("UPDATE drivers SET reminded_3d = TRUE WHERE user_id = $1", uid)
                            try:
                                await bot.send_message(uid, "⏰ <b>Eslatma:</b> Obuna muddatingiz tugashiga <b>3 kun</b> qoldi.", parse_mode="HTML")
                            except Exception:
                                pass
                        elif left == 1 and not d.get("reminded_1d"):
                            await conn.execute("UPDATE drivers SET reminded_1d = TRUE WHERE user_id = $1", uid)
                            try:
                                await bot.send_message(uid, "⏰ <b>Eslatma:</b> Obuna muddatingiz tugashiga <b>1 kun</b> qoldi!", parse_mode="HTML")
                            except Exception:
                                pass
        except Exception as e:
            logging.error(f"background_tasks xatolik: {e}")


# ================= AIOHTTP API (MINI APP UCHUN) =================
async def api_drivers(request):
    try:
        async with db_pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT * FROM drivers
                WHERE is_approved = TRUE AND is_banned = FALSE
                  AND status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman')
                ORDER BY updated_at DESC
            """)
        drivers = []
        for r in rows:
            d = dict(r)
            if is_sub_active(d):
                avg_rating = round(d["rating_sum"] / d["rating_count"], 1) if d.get("rating_count", 0) > 0 else None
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
                    "rating": avg_rating,
                    "updated_at": d["updated_at"].strftime("%H:%M") if d["updated_at"] else "",
                })
        return web.json_response({"drivers": drivers}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logging.error(f"api_drivers xatolik: {e}")
        return web.json_response({"drivers": [], "error": str(e)}, status=200, headers={"Access-Control-Allow-Origin": "*"})


async def start_web_server():
    app = web.Application()
    app.router.add_get("/api/drivers", api_drivers)
    app.router.add_get("/", lambda r: web.Response(text="Ravot Taxi API is running!"))
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", "8080"))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


# ================= ISHGA TUSHIRISH =================
async def main():
    await init_db()
    await start_web_server()
    asyncio.create_task(background_tasks())
    logging.info("Ravot Taxi bot ishga tushdi!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
