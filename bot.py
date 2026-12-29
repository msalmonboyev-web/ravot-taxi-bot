import asyncio
import logging
import os
from datetime import datetime, timedelta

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
# BOT_TOKEN va ADMIN_ID ni 3-qadamda Railway / Render saytiga kiritasiz (kodga yozmang!)
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

# Sizning tayyor Mini App (Netlify) manzilingiz:
MINI_APP_URL = "https://graceful-buttercream-1c69b1.netlify.app"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# ================= VAQTINCHALIK MA'LUMOTLAR BAZASI =================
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

drivers_db = {}

# ================= HOLATLAR (FSM) =================
class DriverSetup(StatesGroup):
    from_loc = State()
    to_loc = State()
    landmark = State()
    seats = State()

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
            [KeyboardButton(text="⚡️ Boʻsh mashinalar roʻyxati")],
            [KeyboardButton(text="⬅️ Asosiy menyu")],
        ],
        resize_keyboard=True,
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
async def cmd_start(message: Message):
    await message.answer(
        f"Assalomu alaykum, <b>{message.from_user.first_name}</b>!\n\n"
        "<b>Ravot Taxi</b> ga xush kelibsiz.\n"
        "Boʻka, Mustaqil Oʻzbekiston, Muratali, Olmaliq, Bekobod, Piskent va Toshkent yoʻnalishlarida "
        "real vaqtda boʻsh mashinalarni toping yoki yoʻlovchi oling.\n\n"
        "<i>© 2026 Ravot Taxi. Barcha huquqlar himoyalangan.</i>",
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
        "✅ Moʻljal va GPS orqali tezkor topish.\n\n"
        "Yaratuvchi va rasmiy egasi: @Ravot_taxibot maʼmuriyati.",
        parse_mode="HTML",
    )

# ================= YO'LOVCHI BO'LIMI =================
@dp.message(F.text == "🔍 Yoʻlovchi menyusi")
async def open_passenger(message: Message):
    await message.answer(
        "Yoʻlovchi menyusi. Qulayroq koʻrish uchun <b>Mini App</b> tugmasini bosing:",
        parse_mode="HTML",
        reply_markup=passenger_menu(),
    )


@dp.message(F.text == "⚡️ Boʻsh mashinalar roʻyxati")
async def show_active_drivers(message: Message):
    active = [
        d for d in drivers_db.values()
        if d.get("status") in ("🟢 Boʻshman", "🟡 Yoʻlga chiqyapman")
    ]
    if not active:
        await message.answer("Hozircha liniyada boʻsh mashina yoʻq. Birozdan soʻng qayta tekshirib koʻring.")
        return

    text = "<b>Hozirgi boʻsh mashinalar:</b>\n\n"
    for d in active[:10]:
        text += (
            f"{d['status']} | <b>{d.get('from_loc', '—')} → {d.get('to_loc', '—')}</b>\n"
            f"👤 {d['name']} | 💺 Boʻsh joy: {d.get('seats', '?')} ta\n"
            f"📍 Moʻljal: {d.get('landmark', 'Koʻrsatilmagan')}\n"
            f"🕒 Yangilangan: {d['updated']}\n\n"
        )
    await message.answer(text, parse_mode="HTML")

# ================= HAYDOVCHI BO'LIMI =================
@dp.message(F.text == "🚖 Haydovchi menyusi")
async def open_driver(message: Message):
    uid = message.from_user.id
    if uid not in drivers_db:
        trial_end = datetime.now() + timedelta(days=40)
        drivers_db[uid] = {
            "name": message.from_user.full_name,
            "status": "🔴 Bandman",
            "from_loc": "—",
            "to_loc": "—",
            "landmark": "Koʻrsatilmagan",
            "seats": 4,
            "trial_end": trial_end.strftime("%d.%m.%Y"),
            "updated": datetime.now().strftime("%H:%M"),
            "lat": None,
            "lon": None,
        }
        await message.answer(
            "🎉 Tabriklaymiz! Sizga <b>40 kunlik bepul obuna</b> taqdim etildi "
            f"(amal qilish muddati: {drivers_db[uid]['trial_end']} gacha).",
            parse_mode="HTML",
        )
    await message.answer(
        "Haydovchi boshqaruv paneli. Holatingizni yoki yoʻnalishingizni yangilang:",
        reply_markup=driver_menu(),
    )


@dp.message(F.text.in_({"🟢 Boʻshman", "🟡 Yoʻlga chiqyapman", "🔴 Bandman"}))
async def update_status(message: Message):
    uid = message.from_user.id
    if uid not in drivers_db:
        await message.answer("Avval «🚖 Haydovchi menyusi» tugmasini bosing.")
        return
    drivers_db[uid]["status"] = message.text
    drivers_db[uid]["updated"] = datetime.now().strftime("%H:%M")
    await message.answer(f"Holatingiz yangilandi: <b>{message.text}</b>", parse_mode="HTML")


@dp.message(F.text == "📅 Obuna holatim")
async def subscription_info(message: Message):
    uid = message.from_user.id
    d = drivers_db.get(uid)
    if not d:
        await message.answer("Avval haydovchi sifatida roʻyxatdan oʻting.")
        return
    await message.answer(
        f"👤 Haydovchi: <b>{d['name']}</b>\n"
        f"🎁 40 kunlik bepul obuna muddati: <b>{d['trial_end']}</b> gacha\n"
        f"🗺 Yoʻnalish: {d['from_loc']} → {d['to_loc']}\n"
        f"📍 Moʻljal: {d['landmark']}",
        parse_mode="HTML",
    )


@dp.message(F.location)
async def handle_gps_location(message: Message):
    uid = message.from_user.id
    if uid not in drivers_db:
        await message.answer("GPS lokatsiya saqlash uchun avval «🚖 Haydovchi menyusi» ga kiring.")
        return
    drivers_db[uid]["lat"] = message.location.latitude
    drivers_db[uid]["lon"] = message.location.longitude
    drivers_db[uid]["updated"] = datetime.now().strftime("%H:%M")
    await message.answer(
        "✅ GPS lokatsiyangiz muvaffaqiyatli saqlandi! Yoʻlovchilar sizning masofangizni real vaqtda koʻra oladi."
    )


@dp.message(F.text == "🗺 Yoʻnalishni belgilash")
async def set_route_start(message: Message, state: FSMContext):
    await state.set_state(DriverSetup.from_loc)
    await message.answer("Qayerdan yoʻlga chiqyapsiz?", reply_markup=locations_inline("from"))


@dp.callback_query(DriverSetup.from_loc, F.data.startswith("from:"))
async def set_from_loc(call: CallbackQuery, state: FSMContext):
    from_loc = call.data.split(":", 1)[1]
    await state.update_data(from_loc=from_loc)
    await state.set_state(DriverSetup.to_loc)
    await call.message.edit_text(
        f"Qayerdan: <b>{from_loc}</b>\nEndi qayerga borishingizni tanlang:",
        parse_mode="HTML",
        reply_markup=locations_inline("to"),
    )


@dp.callback_query(DriverSetup.to_loc, F.data.startswith("to:"))
async def set_to_loc(call: CallbackQuery, state: FSMContext):
    to_loc = call.data.split(":", 1)[1]
    data = await state.get_data()
    from_loc = data["from_loc"]
    await state.update_data(to_loc=to_loc)

    marks = LANDMARKS.get(from_loc, ["Markaz"])
    rows = [[InlineKeyboardButton(text=m, callback_data=f"mark:{m}")] for m in marks]
    await state.set_state(DriverSetup.landmark)
    await call.message.edit_text(
        f"Yoʻnalish: <b>{from_loc} → {to_loc}</b>\n"
        "Hozirgi moʻljalingizni tanlang:",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@dp.callback_query(DriverSetup.landmark, F.data.startswith("mark:"))
async def set_landmark(call: CallbackQuery, state: FSMContext):
    landmark = call.data.split(":", 1)[1]
    await state.update_data(landmark=landmark)
    rows = [[InlineKeyboardButton(text=f"{n} ta", callback_data=f"seat:{n}") for n in (1, 2, 3, 4)]]
    await state.set_state(DriverSetup.seats)
    await call.message.edit_text(
        f"Moʻljal: <b>{landmark}</b>\nNechta boʻsh joy bor?",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@dp.callback_query(DriverSetup.seats, F.data.startswith("seat:"))
async def set_seats(call: CallbackQuery, state: FSMContext):
    seats = int(call.data.split(":", 1)[1])
    data = await state.get_data()
    uid = call.from_user.id

    if uid in drivers_db:
        drivers_db[uid].update({
            "from_loc": data["from_loc"],
            "to_loc": data["to_loc"],
            "landmark": data["landmark"],
            "seats": seats,
            "status": "🟢 Boʻshman",
            "updated": datetime.now().strftime("%H:%M"),
        })

    await state.clear()
    await call.message.edit_text(
        "✅ <b>Maʼlumotlaringiz saqlandi!</b>\n\n"
        f"🗺 Yoʻnalish: {data['from_loc']} → {data['to_loc']}\n"
        f"📍 Moʻljal: {data['landmark']}\n"
        f"💺 Boʻsh joy: {seats} ta\n"
        f"Holat: 🟢 Boʻshman",
        parse_mode="HTML",
    )

# ================= ADMIN PANEL (FAQAT SIZ UCHUN) =================
@dp.message(F.text == "👑 Admin panel")
@dp.message(Command("admin"))
async def admin_panel(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔️ Sizda admin huquqi yoʻq.")
        return

    total = len(drivers_db)
    online = sum(1 for d in drivers_db.values() if d.get("status") != "🔴 Bandman")
    await message.answer(
        "👑 <b>Ravot Taxi — Admin Panel</b>\n\n"
        f"👥 Jami roʻyxatdan oʻtgan haydovchilar: <b>{total}</b>\n"
        f"🟢 Hozir liniyada: <b>{online}</b>\n"
        f"🔒 Himoya: faqat sizning ID ({ADMIN_ID}) orqali kirish yoqilgan.",
        parse_mode="HTML",
    )

# ================= ISHGA TUSHIRISH =================
async def main():
    print("Ravot Taxi bot ishga tushdi...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
