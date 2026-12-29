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
                status TEXT DEFAULT '🔴 Bandman',
                from_loc TEXT,
                to_loc TEXT,
                landmark TEXT,
                seats INTEGER DEFAULT 4,
                trial_end TIMESTAMP,
                updated_at TIMESTAMP DEFAULT NOW()
            );
        """)
        await conn.execute("ALTER TABLE drivers ADD COLUMN IF NOT EXISTS from_loc TEXT;")
        await conn.execute("ALTER TABLE drivers ADD COLUMN IF NOT EXISTS to_loc TEXT;")
        await conn.execute("ALTER TABLE drivers ADD COLUMN IF NOT EXISTS landmark TEXT;")
        await conn.execute("ALTER TABLE drivers ADD COLUMN IF NOT EXISTS seats INTEGER DEFAULT 4;")
        await conn.execute("ALTER TABLE drivers ADD COLUMN IF NOT EXISTS trial_end TIMESTAMP;")
        await conn.execute("ALTER TABLE drivers ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT NOW();")
        await conn.execute("""
            UPDATE drivers
            SET trial_end = NOW() + INTERVAL '40 days'
            WHERE trial_end IS NULL;
        """)


async def get_driver(user_id: int):
    async with db_pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM drivers WHERE user_id = $1", user_id)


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


def is_sub_active(driver) -> bool:
    if not driver:
        return False
    # Admin (bot egasi) uchun mutlaqo tekin va cheksiz!
    if driver["user_id"] == ADMIN_ID:
        return True
    trial_end = parse_dt(driver["trial_end"])
    if not trial_end:
        return False
    return trial_end > datetime.now()


# ================= KLAVIATURALAR =================
def main_menu_kb(is_driver: bool = False):
    buttons = [
        [KeyboardButton(text="🚕 Taksi topish (Mini App)", web_app=WebAppInfo(url=MINI_APP_URL))],
        [KeyboardButton(text="📋 Haydovchilar roʻyxati"), KeyboardButton(text="📞 Taksi chaqirish")],
    ]
    if is_driver:
        buttons.append([KeyboardButton(text="🟢 Boʻshman"), KeyboardButton(text="🟡 Yoʻlga chiqyapman")])
        buttons.append([KeyboardButton(text="🔴 Bandman"), KeyboardButton(text="💳 Obunani uzaytirish")])
        buttons.append([KeyboardButton(text="👤 Profilim / Obuna")])
    else:
        buttons.append([KeyboardButton(text="🚘 Haydovchi boʻlish")])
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
        row = [KeyboardButton(text=loc) for loc in LOCATIONS[i:i + 2]]
        rows.append(row)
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
    driver = await get_driver(message.from_user.id)
    if driver and not is_sub_active(driver):
        await message.answer(
            "⛔ <b>Obuna muddatingiz tugagan!</b>\n\n"
            "Botdan foydalanish va buyurtmalar olish uchun obunani uzaytiring:\n"
            f"💰 Narxi: <b>{SUB_PRICE}</b> ({SUB_DAYS} kun)",
            parse_mode="HTML",
            reply_markup=sub_expired_kb(),
        )
        return

    await message.answer(
        "🚕 <b>Ravot Taxi</b> botiga xush kelibsiz!\n\n"
        "Boʻsh mashinalarni koʻrish uchun <b>Mini App</b> yoki <b>📋 Haydovchilar roʻyxati</b> tugmasini bosing.",
        parse_mode="HTML",
        reply_markup=main_menu_kb(is_driver=bool(driver)),
    )


@dp.message(F.text == "❌ Bekor qilish")
@dp.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    driver = await get_driver(message.from_user.id)
    if driver and not is_sub_active(driver):
        await message.answer("Jarayon bekor qilindi.", reply_markup=sub_expired_kb())
    else:
        await message.answer("Jarayon bekor qilindi.", reply_markup=main_menu_kb(is_driver=bool(driver)))


# ================= HAYDOVCHILAR ROʻYXATI (BOʻSH / BAND) =================
@dp.message(F.text == "📋 Haydovchilar roʻyxati")
async def show_drivers_list(message: Message):
    async with db_pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT user_id, full_name, phone, car_model, car_number, status, from_loc, to_loc, landmark, seats, trial_end
            FROM drivers
            ORDER BY
                CASE
                    WHEN status = '🟢 Boʻshman' THEN 1
                    WHEN status = '🟡 Yoʻlga chiqyapman' THEN 2
                    ELSE 3
                END,
                updated_at DESC
        """)

    active_rows = []
    for r in rows:
        if r["user_id"] == ADMIN_ID:
            active_rows.append(r)
        else:
            dt = parse_dt(r["trial_end"])
            if dt and dt > datetime.now():
                active_rows.append(r)

    if not active_rows:
        await message.answer("Hozircha roʻyxatda haydovchilar yoʻq.")
        return

    free_count = sum(1 for r in active_rows if r["status"] in ("🟢 Boʻshman", "🟡 Yoʻlga chiqyapman"))
    busy_count = len(active_rows) - free_count

    lines = [
        f"📋 <b>Haydovchilar roʻyxati</b>",
        f"🟢 Boʻsh/Yoʻlga chiqyapman: <b>{free_count}</b> | 🔴 Band: <b>{busy_count}</b>\n",
    ]
    for i, r in enumerate(active_rows, 1):
        status = r["status"] or "🔴 Bandman"
        name = r["full_name"] or "Haydovchi"
        car = f"{r['car_model'] or ''} ({r['car_number'] or ''})".strip()
        phone = r["phone"] or ""
        route = ""
        if r["from_loc"] and r["to_loc"] and status != "🔴 Bandman":
            route = f"\n   📍 {r['from_loc']} → {r['to_loc']}"
            if r["landmark"]:
                route += f" ({r['landmark']})"
            if r["seats"]:
                route += f" | 💺 {r['seats']} ta joy"
        lines.append(
            f"{i}. {status} — <b>{name}</b>\n"
            f"   🚘 {car} | 📞 {phone}{route}"
        )

    await message.answer("\n".join(lines), parse_mode="HTML")


# ================= HAYDOVCHI ROʻYXATDAN OʻTISH =================
@dp.message(F.text == "🚘 Haydovchi boʻlish")
async def driver_reg_start(message: Message, state: FSMContext):
    driver = await get_driver(message.from_user.id)
    if driver:
        await message.answer("Siz allaqachon haydovchi sifatida roʻyxatdan oʻtgansiz!", reply_markup=main_menu_kb(True))
        return
    await state.set_state(DriverReg.full_name)
    await message.answer("Ism va familiyangizni kiriting:", reply_markup=cancel_kb())


@dp.message(DriverReg.full_name)
async def driver_reg_name(message: Message, state: FSMContext):
    await state.update_data(full_name=message.text.strip())
    await state.set_state(DriverReg.phone)
    await message.answer("Telefon raqamingizni yuboring:", reply_markup=phone_kb())


@dp.message(DriverReg.phone, F.contact)
async def driver_reg_phone_contact(message: Message, state: FSMContext):
    await state.update_data(phone=message.contact.phone_number)
    await state.set_state(DriverReg.car_model)
    await message.answer("Mashina rusumini yozing (masalan, Cobalt, Nexia 3):", reply_markup=cancel_kb())


@dp.message(DriverReg.phone, F.text)
async def driver_reg_phone_text(message: Message, state: FSMContext):
    await state.update_data(phone=message.text.strip())
    await state.set_state(DriverReg.car_model)
    await message.answer("Mashina rusumini yozing (masalan, Cobalt, Nexia 3):", reply_markup=cancel_kb())


@dp.message(DriverReg.car_model)
async def driver_reg_model(message: Message, state: FSMContext):
    await state.update_data(car_model=message.text.strip())
    await state.set_state(DriverReg.car_number)
    await message.answer("Mashina davlat raqamini yozing (masalan, 10 A 123 AA):", reply_markup=cancel_kb())


@dp.message(DriverReg.car_number)
async def driver_reg_finish(message: Message, state: FSMContext):
    data = await state.get_data()
    trial_end = datetime.now() + timedelta(days=TRIAL_DAYS)
    async with db_pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO drivers (user_id, full_name, phone, car_model, car_number, status, trial_end, updated_at)
            VALUES ($1, $2, $3, $4, $5, '🔴 Bandman', $6, NOW())
            ON CONFLICT (user_id) DO UPDATE SET
                full_name = EXCLUDED.full_name,
                phone = EXCLUDED.phone,
                car_model = EXCLUDED.car_model,
                car_number = EXCLUDED.car_number,
                updated_at = NOW();
        """, message.from_user.id, data["full_name"], data["phone"], data["car_model"], message.text.strip(), trial_end)

    await state.clear()
    await message.answer(
        f"✅ <b>Tabriklaymiz, roʻyxatdan oʻtdingiz!</b>\n\n"
        f"🎁 Sizga <b>{TRIAL_DAYS} kunlik bepul sinov muddati</b> berildi.\n"
        f"📅 Amal qilish muddati: <b>{trial_end.strftime('%d.%m.%Y')}</b> gacha.\n\n"
        f"Ishni boshlash uchun <b>«🟢 Boʻshman»</b> tugmasini bosing!",
        parse_mode="HTML",
        reply_markup=main_menu_kb(is_driver=True),
    )


# ================= PROFIL VA OBUNA TEKSHIRISH =================
@dp.message(F.text == "👤 Profilim / Obuna")
async def show_profile(message: Message):
    driver = await get_driver(message.from_user.id)
    if not driver:
        await message.answer("Siz hali haydovchi sifatida roʻyxatdan oʻtmagansiz.", reply_markup=main_menu_kb(False))
        return

    is_admin = driver["user_id"] == ADMIN_ID
    active = is_sub_active(driver)
    end_dt = parse_dt(driver["trial_end"])
    end_str = "♾ Cheksiz (Admin)" if is_admin else (end_dt.strftime("%d.%m.%Y %H:%M") if end_dt else "Yoʻq")
    status_line = "👑 Admin (bepul)" if is_admin else ("✅ Faol" if active else "⛔ Tugagan (bloklangan)")

    await message.answer(
        f"👤 <b>Haydovchi profili</b>\n\n"
        f"Ism: <b>{driver['full_name']}</b>\n"
        f"Telefon: <b>{driver['phone']}</b>\n"
        f"Mashina: <b>{driver['car_model']}</b> ({driver['car_number']})\n"
        f"Holat: <b>{driver['status']}</b>\n\n"
        f"💳 Obuna holati: <b>{status_line}</b>\n"
        f"📅 Tugash sanasi: <b>{end_str}</b>",
        parse_mode="HTML",
        reply_markup=main_menu_kb(True) if active else sub_expired_kb(),
    )


# ================= HAYDOVCHI HOLATINI OʻZGARTIRISH =================
@dp.message(F.text.in_(["🟢 Boʻshman", "🟡 Yoʻlga chiqyapman"]))
async def status_start(message: Message, state: FSMContext):
    driver = await get_driver(message.from_user.id)
    if not driver:
        await message.answer("Avval haydovchi sifatida roʻyxatdan oʻting.", reply_markup=main_menu_kb(False))
        return
    if not is_sub_active(driver):
        await message.answer(
            "⛔ <b>Obuna muddatingiz tugagan!</b>\n"
            f"Davom etish uchun <b>{SUB_PRICE}</b> toʻlab obunani uzaytiring.",
            parse_mode="HTML",
            reply_markup=sub_expired_kb(),
        )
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
    await message.answer("Aniq moʻljalni yozing (masalan, Bozor oldi, Bekat):", reply_markup=cancel_kb())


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
    await message.answer(
        f"✅ <b>Holatingiz yangilandi!</b>\n"
        f"{data['new_status']} | {data['from_loc']} → {data['to_loc']}\n"
        f"📍 Moʻljal: {data['landmark']} | 💺 Joy: {seats} ta",
        parse_mode="HTML",
        reply_markup=main_menu_kb(True),
    )


@dp.message(F.text == "🔴 Bandman")
async def status_busy(message: Message, state: FSMContext):
    await state.clear()
    driver = await get_driver(message.from_user.id)
    if not driver:
        return
    if not is_sub_active(driver):
        await message.answer("⛔ Obuna muddatingiz tugagan!", reply_markup=sub_expired_kb())
        return
    async with db_pool.acquire() as conn:
        await conn.execute("UPDATE drivers SET status = '🔴 Bandman', updated_at = NOW() WHERE user_id = $1", message.from_user.id)
    await message.answer("🔴 Holatingiz <b>Bandman</b> qilib belgilandi. Mini App da koʻrinmaysiz.", parse_mode="HTML", reply_markup=main_menu_kb(True))


# ================= TAKSI CHAQIRISH (BUYURTMA) =================
@dp.message(F.text == "📞 Taksi chaqirish")
async def order_start(message: Message, state: FSMContext):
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
            SELECT user_id, trial_end FROM drivers
            WHERE status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman')
        """)

    text = (
        f"🚨 <b>Yangi buyurtma!</b>\n\n"
        f"📍 Yoʻnalish: <b>{data['from_loc']} → {data['to_loc']}</b>\n"
        f"📞 Telefon: <b>{phone}</b>\n"
        f"👤 Yoʻlovchi: {message.from_user.full_name}"
    )
    sent_count = 0
    for row in active_drivers:
        dt = parse_dt(row["trial_end"])
        if row["user_id"] == ADMIN_ID or (dt and dt > datetime.now()):
            try:
                await bot.send_message(row["user_id"], text, parse_mode="HTML")
                sent_count += 1
            except Exception:
                pass

    driver = await get_driver(message.from_user.id)
    await message.answer(
        f"✅ Buyurtmangiz <b>{sent_count} ta</b> boʻsh haydovchiga yuborildi!\nTez orada siz bilan bogʻlanishadi.",
        parse_mode="HTML",
        reply_markup=main_menu_kb(is_driver=bool(driver)),
    )


# ================= OBUNA VA TOʻLOV (CHEK) TIZIMI =================
@dp.message(F.text == "💳 Obunani uzaytirish")
async def start_payment(message: Message, state: FSMContext):
    text = (
        f"💳 <b>Ravot Taxi — Oylik obuna</b>\n\n"
        f"💰 Narxi: <b>{SUB_PRICE}</b> ({SUB_DAYS} kun)\n"
        f"💳 Karta raqam: <code>{CARD_NUMBER}</code>\n"
        f"👤 Karta egasi: <b>{CARD_OWNER}</b>\n\n"
        f"Toʻlovni amalga oshirgach, <b>chek skrinshotini (rasmini)</b> shu yerga yuboring."
    )
    await state.set_state(PaymentState.waiting_for_receipt)
    await message.answer(text, parse_mode="HTML", reply_markup=cancel_kb())


@dp.message(PaymentState.waiting_for_receipt, F.photo)
async def receive_receipt(message: Message, state: FSMContext):
    user_id = message.from_user.id
    full_name = message.from_user.full_name or "Nomaʼlum"
    username = f"@{message.from_user.username}" if message.from_user.username else "yoʻq"
    photo_id = message.photo[-1].file_id

    if not ADMIN_ID:
        await message.answer("⚠️ Admin ID sozlanmagan. Iltimos, adminga murojaat qiling.")
        await state.clear()
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=f"✅ Tasdiqlash (+{SUB_DAYS} kun)", callback_data=f"pay_ok:{user_id}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"pay_no:{user_id}"),
        ]
    ])

    caption = (
        f"🧾 <b>Yangi toʻlov cheki!</b>\n\n"
        f"👤 Haydovchi: <b>{full_name}</b>\n"
        f"🆔 ID: <code>{user_id}</code>\n"
        f"🔗 Username: {username}\n"
        f"💰 Summa: <b>{SUB_PRICE}</b>"
    )

    await bot.send_photo(chat_id=ADMIN_ID, photo=photo_id, caption=caption, parse_mode="HTML", reply_markup=kb)
    await state.clear()

    driver = await get_driver(user_id)
    await message.answer(
        "✅ <b>Chekingiz qabul qilindi va adminga yuborildi!</b>\n"
        f"Tasdiqlangandan soʻng obunangiz avtomatik <b>{SUB_DAYS} kunga</b> uzaytiriladi.",
        parse_mode="HTML",
        reply_markup=main_menu_kb(True) if (driver and is_sub_active(driver)) else sub_expired_kb(),
    )


@dp.message(PaymentState.waiting_for_receipt)
async def invalid_receipt(message: Message):
    await message.answer("❗ Iltimos, toʻlov chekini <b>rasm (skrinshot)</b> koʻrinishida yuboring.", parse_mode="HTML")


@dp.callback_query(F.data.startswith("pay_ok:"))
async def approve_payment(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Bu tugma faqat admin uchun!", show_alert=True)
        return

    driver_id = int(callback.data.split(":")[1])
    async with db_pool.acquire() as conn:
        row = await conn.fetchrow("SELECT trial_end FROM drivers WHERE user_id = $1", driver_id)
        now = datetime.now()
        old_end = parse_dt(row["trial_end"]) if row else None
        if old_end and old_end > now:
            new_end = old_end + timedelta(days=SUB_DAYS)
        else:
            new_end = now + timedelta(days=SUB_DAYS)
        await conn.execute("UPDATE drivers SET trial_end = $1 WHERE user_id = $2", new_end, driver_id)

    date_str = new_end.strftime("%d.%m.%Y")
    await callback.message.edit_caption(
        caption=(callback.message.caption or "") + f"\n\n✅ <b>TASDIQLANDI!</b> (+{SUB_DAYS} kun → {date_str} gacha)",
        parse_mode="HTML",
    )
    try:
        await bot.send_message(
            chat_id=driver_id,
            text=f"🎉 <b>Toʻlovingiz tasdiqlandi!</b>\nObunangiz <b>{date_str}</b> gacha uzaytirildi. Oq yoʻl! 🚕",
            parse_mode="HTML",
            reply_markup=main_menu_kb(True),
        )
    except Exception:
        pass
    await callback.answer(f"Tasdiqlandi (+{SUB_DAYS} kun)!")


@dp.callback_query(F.data.startswith("pay_no:"))
async def reject_payment(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Bu tugma faqat admin uchun!", show_alert=True)
        return

    driver_id = int(callback.data.split(":")[1])
    await callback.message.edit_caption(
        caption=(callback.message.caption or "") + "\n\n❌ <b>RAD ETILDI</b>",
        parse_mode="HTML",
    )
    try:
        await bot.send_message(
            chat_id=driver_id,
            text="❌ <b>Toʻlov chekingiz rad etildi.</b>\nIltimos, chekni tekshirib qayta yuboring yoki adminga murojaat qiling.",
            parse_mode="HTML",
        )
    except Exception:
        pass
    await callback.answer("Rad etildi!")


# ================= AIOHTTP API (MINI APP UCHUN) =================
async def api_drivers(request):
    try:
        async with db_pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT user_id, full_name, phone, car_model, car_number, status, from_loc, to_loc, landmark, seats, trial_end, updated_at
                FROM drivers
                WHERE status IN ('🟢 Boʻshman', '🟡 Yoʻlga chiqyapman')
                ORDER BY updated_at DESC
            """)
        drivers = []
        now = datetime.now()
        for r in rows:
            dt = parse_dt(r["trial_end"])
            if r["user_id"] == ADMIN_ID or (dt and dt > now):
                drivers.append({
                    "full_name": r["full_name"] or "",
                    "phone": r["phone"] or "",
                    "car_model": r["car_model"] or "",
                    "car_number": r["car_number"] or "",
                    "status": r["status"] or "",
                    "from_loc": r["from_loc"] or "",
                    "to_loc": r["to_loc"] or "",
                    "landmark": r["landmark"] or "",
                    "seats": r["seats"] or 4,
                    "updated_at": r["updated_at"].strftime("%H:%M") if r["updated_at"] else "",
                })
        return web.json_response(
            {"drivers": drivers},
            headers={"Access-Control-Allow-Origin": "*"},
        )
    except Exception as e:
        logging.error(f"api_drivers xatolik: {e}")
        return web.json_response(
            {"drivers": [], "error": str(e)},
            status=200,
            headers={"Access-Control-Allow-Origin": "*"},
        )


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
    logging.info("Ravot Taxi bot ishga tushdi!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
