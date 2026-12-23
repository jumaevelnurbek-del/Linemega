
import os
import sqlite3
import logging
import asyncio
from datetime import datetime

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from telegram.error import RetryAfter, TelegramError
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# ================= SOZLAMALAR =================

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

DB_NAME = "linemega.db"
REWARD = 20000
REQUIRED_REFERRALS = 5

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# ================= DATABASE =================

def db():
    return sqlite3.connect(DB_NAME)


def init_db():
    con = db()
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            full_name TEXT,
            referrer INTEGER DEFAULT 0,
            referrals INTEGER DEFAULT 0,
            reward_claimed INTEGER DEFAULT 0,
            created_at TEXT,
            phone_number TEXT DEFAULT ''
        )
    """)

    cur.execute("PRAGMA table_info(users)")
    columns = [row[1] for row in cur.fetchall()]

    if "phone_number" not in columns:
        cur.execute("""
            ALTER TABLE users
            ADD COLUMN phone_number TEXT DEFAULT ''
        """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS reward_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            status TEXT DEFAULT 'pending',
            created_at TEXT
        )
    """)

    con.commit()
    con.close()


def get_user(user_id):
    con = db()
    cur = con.cursor()
    cur.execute(
        "SELECT * FROM users WHERE user_id=?",
        (user_id,)
    )
    result = cur.fetchone()
    con.close()
    return result


def get_user_info(user_id):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT username, full_name, phone_number, referrals
        FROM users
        WHERE user_id=?
    """, (user_id,))

    result = cur.fetchone()
    con.close()

    return result


def username_text(username):
    if username:
        return "@" + username.lstrip("@")
    return "Username yo'q"


def phone_text(phone):
    return phone if phone else "Hali ulashmagan"


def total_users():
    con = db()
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM users")
    result = cur.fetchone()[0]
    con.close()
    return result


def get_all_user_ids():
    con = db()
    cur = con.cursor()

    cur.execute("SELECT user_id FROM users")
    rows = cur.fetchall()

    con.close()

    return [row[0] for row in rows]


def user_referrals(user_id):
    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT referrals FROM users WHERE user_id=?",
        (user_id,)
    )

    result = cur.fetchone()
    con.close()

    return result[0] if result else 0


def add_user(user, referrer=0):
    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT user_id FROM users WHERE user_id=?",
        (user.id,)
    )

    exists = cur.fetchone()

    if exists:
        cur.execute("""
            UPDATE users
            SET username=?, full_name=?
            WHERE user_id=?
        """, (
            user.username or "",
            user.full_name,
            user.id
        ))

        con.commit()
        con.close()
        return False, 0

    if referrer == user.id:
        referrer = 0

    cur.execute("""
        INSERT INTO users
        (user_id, username, full_name, referrer,
         referrals, reward_claimed, created_at, phone_number)
        VALUES (?, ?, ?, ?, 0, 0, ?, '')
    """, (
        user.id,
        user.username or "",
        user.full_name,
        referrer,
        datetime.now().isoformat()
    ))

    new_count = 0

    if referrer:
        cur.execute(
            "SELECT user_id FROM users WHERE user_id=?",
            (referrer,)
        )

        if cur.fetchone():
            cur.execute("""
                UPDATE users
                SET referrals = referrals + 1
                WHERE user_id=?
            """, (referrer,))

            cur.execute(
                "SELECT referrals FROM users WHERE user_id=?",
                (referrer,)
            )

            new_count = cur.fetchone()[0]

    con.commit()
    con.close()

    return True, new_count


# ================= TUGMALAR =================

def main_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🟢 SHAXSIY HAVOLAM",
                callback_data="link"
            )
        ],
        [
            InlineKeyboardButton(
                "🟢 REFERALLARIM",
                callback_data="refs"
            )
        ],
        [
            InlineKeyboardButton(
                "💚 20 000 SO'M SOVG'A",
                callback_data="gift"
            )
        ],
        [
            InlineKeyboardButton(
                "🏆 TOP-10",
                callback_data="top"
            )
        ],
        [
            InlineKeyboardButton(
                "📊 STATISTIKA",
                callback_data="stats"
            )
        ]
    ])


def admin_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "📊 UMUMIY STATISTIKA",
                callback_data="admin_stats"
            )
        ],
        [
            InlineKeyboardButton(
                "🏆 TOP-10",
                callback_data="top"
            )
        ],
        [
            InlineKeyboardButton(
                "📢 BARCHA A'ZOLARGA XABAR",
                callback_data="admin_broadcast"
            )
        ]
    ])


def phone_keyboard():
    return ReplyKeyboardMarkup(
        [[KeyboardButton(
            "📱 Telefon raqamni ulashish",
            request_contact=True
        )]],
        resize_keyboard=True,
        one_time_keyboard=True
    )


# ================= START =================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    referrer = 0

    if context.args:
        try:
            referrer = int(context.args[0])
        except ValueError:
            referrer = 0

    is_new, ref_count = add_user(user, referrer)

    if is_new and ADMIN_ID:
        try:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=(
                    "🟢 YANGI FOYDALANUVCHI\n\n"
                    f"👤 Ismi: {user.full_name}\n"
                    f"🔖 Username: {username_text(user.username)}\n"
                    f"🆔 Telegram ID: {user.id}\n"
                    f"📱 Telefon: Hali ulashmagan\n"
                    f"🔗 Taklif qilgan ID: "
                    f"{referrer if referrer else 'Yo‘q'}\n"
                    f"👥 Jami foydalanuvchilar: {total_users()}"
                )
            )
        except Exception:
            logging.exception("Admin xabari yuborilmadi")

    if is_new and referrer and ref_count:
        if ref_count % REQUIRED_REFERRALS == 0:
            try:
                info = get_user_info(referrer)

                if info:
                    username, full_name, phone, referrals = info

                    await context.bot.send_message(
                        chat_id=ADMIN_ID,
                        text=(
                            "🎉 REFERAL MARRASI!\n\n"
                            f"👤 Ismi: {full_name}\n"
                            f"🔖 Username: {username_text(username)}\n"
                            f"🆔 Telegram ID: {referrer}\n"
                            f"📱 Telefon: {phone_text(phone)}\n"
                            f"👥 Referallar soni: {ref_count}\n"
                            f"💰 Sovg'a: {REWARD:,} so'm"
                        )
                    )
            except Exception:
                logging.exception("Referal xabari yuborilmadi")

    await update.message.reply_text(
        "💚 LINEMEGA\n\n"
        "Botdan foydalanishni boshlash uchun "
        "telefon raqamingizni ulashing.",
        reply_markup=phone_keyboard()
    )


# ================= TELEFON =================

async def contact_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user = update.effective_user
    contact = update.message.contact

    if contact.user_id != user.id:
        await update.message.reply_text(
            "Iltimos, o'zingizning telefon raqamingizni ulashing.",
            reply_markup=phone_keyboard()
        )
        return

    phone = contact.phone_number

    con = db()
    cur = con.cursor()

    cur.execute("""
        UPDATE users
        SET phone_number=?, username=?, full_name=?
        WHERE user_id=?
    """, (
        phone,
        user.username or "",
        user.full_name,
        user.id
    ))

    con.commit()
    con.close()

    if ADMIN_ID:
        try:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=(
                    "📱 FOYDALANUVCHI TELEFONINI ULASHDI\n\n"
                    f"👤 Ismi: {user.full_name}\n"
                    f"🔖 Username: {username_text(user.username)}\n"
                    f"🆔 Telegram ID: {user.id}\n"
                    f"📞 Telefon raqami: {phone}"
                )
            )
        except Exception:
            logging.exception("Telefon haqidagi admin xabari yuborilmadi")

    await update.message.reply_text(
        "💚 LINEMEGA GA XUSH KELIBSIZ!\n\n"
        f"👥 Jami foydalanuvchilar: {total_users():,}\n\n"
        "Quyidagi bo'limlardan foydalanishingiz mumkin.",
        reply_markup=ReplyKeyboardRemove()
    )

    await update.message.reply_text(
        "💚 ASOSIY MENYU",
        reply_markup=main_keyboard()
    )


# ================= REFERAL HAVOLA =================

async def send_link(query, context):
    user_id = query.from_user.id
    bot_info = await context.bot.get_me()

    link = f"https://t.me/{bot_info.username}?start={user_id}"

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🔗 HAVOLANI ULASHISH",
                url=f"https://t.me/share/url?url={link}"
            )
        ],
        [
            InlineKeyboardButton(
                "⬅️ ORQAGA",
                callback_data="home"
            )
        ]
    ])

    await query.edit_message_text(
        "🔗 SIZNING SHAXSIY HAVOLANGIZ\n\n"
        f"{link}\n\n"
        "Do'stlaringizga yuboring va referal to'plang!",
        reply_markup=keyboard
    )


# ================= REFERALLAR =================

async def show_refs(query):
    user_id = query.from_user.id
    count = user_referrals(user_id)

    remaining = max(0, REQUIRED_REFERRALS - count)

    await query.edit_message_text(
        "👥 REFERALLAR HISOBLAGICHI\n\n"
        f"💚 Sizning referallaringiz: {count}\n"
        f"🎯 Maqsad: {REQUIRED_REFERRALS} ta\n"
        f"📌 Qolgan referallar: {remaining}\n\n"
        f"👥 Jami foydalanuvchilar: {total_users():,}",
        reply_markup=InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "⬅️ ORQAGA",
                    callback_data="home"
                )
            ]
        ])
    )


# ================= SOVG'A =================

async def gift_handler(query, context):
    user_id = query.from_user.id
    count = user_referrals(user_id)

    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT reward_claimed FROM users WHERE user_id=?",
        (user_id,)
    )

    row = cur.fetchone()

    if not row:
        con.close()
        return

    if row[0]:
        con.close()

        await query.edit_message_text(
            "✅ Siz sovg'a uchun so'rov yuborgansiz yoki sovg'ani olgansiz.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⬅️ ORQAGA", callback_data="home")]
            ])
        )
        return

    if count < REQUIRED_REFERRALS:
        con.close()

        await query.edit_message_text(
            "🎁 20 000 SO'M SOVG'A\n\n"
            f"💚 Hozirgi referallar: {count}\n"
            f"🎯 Kerakli referallar: {REQUIRED_REFERRALS}\n"
            f"👥 Yana {REQUIRED_REFERRALS-count} ta do'stingizni taklif qiling.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⬅️ ORQAGA", callback_data="home")]
            ])
        )
        return

    cur.execute("""
        SELECT id FROM reward_requests
        WHERE user_id=? AND status='pending'
    """, (user_id,))

    pending = cur.fetchone()

    if pending:
        con.close()

        await query.edit_message_text(
            "⏳ Sizning sovg'a so'rovingiz admin tomonidan ko'rib chiqilmoqda.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⬅️ ORQAGA", callback_data="home")]
            ])
        )
        return

    cur.execute("""
        INSERT INTO reward_requests (user_id, status, created_at)
        VALUES (?, 'pending', ?)
    """, (user_id, datetime.now().isoformat()))

    request_id = cur.lastrowid

    con.commit()
    con.close()

    await query.edit_message_text(
        "💚 SOVG'A SO'ROVI YUBORILDI!\n\n"
        "Admin so'rovingizni tekshiradi.\n"
        "Natija haqida xabar beriladi."
    )

    if ADMIN_ID:
        info = get_user_info(user_id)

        username = info[0] if info else ""
        full_name = info[1] if info else query.from_user.full_name
        phone = info[2] if info else ""

        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "✅ TASDIQLASH",
                    callback_data=f"approve_{request_id}"
                ),
                InlineKeyboardButton(
                    "❌ RAD ETISH",
                    callback_data=f"reject_{request_id}"
                )
            ]
        ])

        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=(
                "🎁 YANGI SOVG'A SO'ROVI\n\n"
                f"👤 Ism: {full_name}\n"
                f"🔖 Username: {username_text(username)}\n"
                f"🆔 Telegram ID: {user_id}\n"
                f"📱 Telefon: {phone_text(phone)}\n"
                f"👥 Referallar: {count}\n"
                f"💰 Miqdor: {REWARD:,} so'm"
            ),
            reply_markup=keyboard
        )


# ================= TOP 10 =================

async def show_top(query):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT full_name, referrals
        FROM users
        ORDER BY referrals DESC
        LIMIT 10
    """)

    rows = cur.fetchall()
    con.close()

    text = "🏆 LINEMEGA TOP-10\n\n"

    if not rows:
        text += "Hozircha foydalanuvchilar yo'q."
    else:
        for i, row in enumerate(rows, 1):
            text += f"{i}. {row[0]} — {row[1]} ta\n"

    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ ORQAGA", callback_data="home")]
        ])
    )


# ================= ADMIN STATISTIKA =================

async def admin_stats(query):
    if query.from_user.id != ADMIN_ID:
        await query.answer("Ruxsat yo'q!", show_alert=True)
        return

    con = db()
    cur = con.cursor()

    cur.execute("SELECT COUNT(*) FROM users")
    users = cur.fetchone()[0]

    cur.execute("SELECT SUM(referrals) FROM users")
    refs = cur.fetchone()[0] or 0

    cur.execute(
        "SELECT COUNT(*) FROM reward_requests WHERE status='pending'"
    )
    pending = cur.fetchone()[0]

    cur.execute(
        "SELECT COUNT(*) FROM reward_requests WHERE status='approved'"
    )
    approved = cur.fetchone()[0]

    con.close()

    await query.edit_message_text(
        "⚙️ LINEMEGA ADMIN PANEL\n\n"
        f"👥 Jami foydalanuvchilar: {users}\n"
        f"🔗 Jami referallar: {refs}\n"
        f"⏳ Kutilayotgan sovg'a so'rovlari: {pending}\n"
        f"✅ Tasdiqlangan sovg'alar: {approved}",
        reply_markup=admin_keyboard()
    )


# ================= ADMIN XABAR YUBORISH =================

async def start_broadcast(query, context):
    if query.from_user.id != ADMIN_ID:
        await query.answer("Ruxsat yo'q!", show_alert=True)
        return

    context.user_data["awaiting_broadcast"] = True

    await query.edit_message_text(
        "📢 BARCHA A'ZOLARGA XABAR\n\n"
        f"👥 Jami a'zolar: {total_users()}\n\n"
        "Yubormoqchi bo'lgan xabaringizni yozing.\n\n"
        "Bekor qilish uchun quyidagi tugmani bosing.",
        reply_markup=InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "❌ BEKOR QILISH",
                    callback_data="broadcast_cancel"
                )
            ]
        ])
    )


async def cancel_broadcast(query, context):
    if query.from_user.id != ADMIN_ID:
        await query.answer("Ruxsat yo'q!", show_alert=True)
        return

    context.user_data.pop("awaiting_broadcast", None)

    await query.edit_message_text(
        "❌ Xabar yuborish bekor qilindi.",
        reply_markup=admin_keyboard()
    )


async def broadcast_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user = update.effective_user

    if not user or user.id != ADMIN_ID:
        return

    if not context.user_data.get("awaiting_broadcast"):
        return

    message_text = update.message.text.strip()

    if not message_text:
        await update.message.reply_text(
            "Xabar bo'sh bo'lmasligi kerak. Qayta yozing."
        )
        return

    if len(message_text) > 4096:
        await update.message.reply_text(
            "Xabar juda uzun. 4096 belgidan oshirmang."
        )
        return

    context.user_data.pop("awaiting_broadcast", None)

    user_ids = get_all_user_ids()

    sent = 0
    failed = 0

    status_message = await update.message.reply_text(
        "⏳ Xabar yuborish boshlandi...\n"
        f"👥 Jami: {len(user_ids)}"
    )

    for user_id in user_ids:
        try:
            await context.bot.send_message(
                chat_id=user_id,
                text=message_text
            )
            sent += 1

        except RetryAfter as error:
            wait_time = error.retry_after

            if hasattr(wait_time, "total_seconds"):
                wait_time = wait_time.total_seconds()

            await asyncio.sleep(float(wait_time) + 1)

            try:
                await context.bot.send_message(
                    chat_id=user_id,
                    text=message_text
                )
                sent += 1
            except TelegramError:
                failed += 1

        except TelegramError:
            failed += 1

        except Exception:
            failed += 1
            logging.exception(
                "Xabar yuborishda xato: %s", user_id
            )

        await asyncio.sleep(0.05)

    await status_message.edit_text(
        "✅ XABAR YUBORISH YAKUNLANDI!\n\n"
        f"👥 Jami a'zolar: {len(user_ids)}\n"
        f"🟢 Muvaffaqiyatli yuborildi: {sent}\n"
        f"🔴 Yetib bormadi: {failed}\n\n"
        "⚙️ ADMIN PANEL",
        reply_markup=admin_keyboard()
    )


# ================= ADMIN TASDIQLASH =================

async def reward_decision(query, context):
    if query.from_user.id != ADMIN_ID:
        await query.answer("Bu tugma faqat admin uchun!", show_alert=True)
        return

    action, request_id = query.data.split("_", 1)
    request_id = int(request_id)

    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT user_id, status
        FROM reward_requests
        WHERE id=?
    """, (request_id,))

    request = cur.fetchone()

    if not request or request[1] != "pending":
        con.close()
        await query.answer("Bu so'rov allaqachon ko'rib chiqilgan.")
        return

    user_id = request[0]

    if action == "approve":
        cur.execute("""
            UPDATE reward_requests
            SET status='approved'
            WHERE id=?
        """, (request_id,))

        cur.execute("""
            UPDATE users
            SET reward_claimed=1
            WHERE user_id=?
        """, (user_id,))

        result_text = "✅ SOVG'A TASDIQLANDI"

    else:
        cur.execute("""
            UPDATE reward_requests
            SET status='rejected'
            WHERE id=?
        """, (request_id,))

        result_text = "❌ SOVG'A RAD ETILDI"

    con.commit()
    con.close()

    await query.edit_message_text(result_text)

    try:
        if action == "approve":
            await context.bot.send_message(
                user_id,
                "🎉 Tabriklaymiz!\n\n"
                "20 000 so'mlik sovg'a so'rovingiz admin tomonidan tasdiqlandi."
            )
        else:
            await context.bot.send_message(
                user_id,
                "Sovg'a so'rovingiz admin tomonidan rad etildi."
            )
    except Exception:
        logging.exception("Foydalanuvchiga xabar yuborilmadi")


# ================= CALLBACK =================

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data

    if data == "home":
        await query.edit_message_text(
            "💚 LINEMEGA ASOSIY MENYU\n\n"
            f"👥 Jami foydalanuvchilar: {total_users():,}",
            reply_markup=main_keyboard()
        )

    elif data == "link":
        await send_link(query, context)

    elif data == "refs":
        await show_refs(query)

    elif data == "gift":
        await gift_handler(query, context)

    elif data == "top":
        await show_top(query)

    elif data == "stats":
        await query.edit_message_text(
            "📊 LINEMEGA STATISTIKA\n\n"
            f"👥 Jami foydalanuvchilar: {total_users():,}",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⬅️ ORQAGA", callback_data="home")]
            ])
        )

    elif data == "admin_stats":
        await admin_stats(query)

    elif data == "admin_broadcast":
        await start_broadcast(query, context)

    elif data == "broadcast_cancel":
        await cancel_broadcast(query, context)

    elif data.startswith("approve_") or data.startswith("reject_"):
        await reward_decision(query, context)


# ================= ADMIN BUYRUG'I =================

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    context.user_data.pop("awaiting_broadcast", None)

    await update.message.reply_text(
        "⚙️ LINEMEGA ADMIN PANEL",
        reply_markup=admin_keyboard()
    )


# ================= MAIN =================

def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN sozlanmagan!")

    if not ADMIN_ID:
        raise ValueError("ADMIN_ID sozlanmagan!")

    init_db()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_command))

    app.add_handler(
        MessageHandler(filters.CONTACT, contact_handler)
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            broadcast_message
        )
    )

    app.add_handler(
        CallbackQueryHandler(button_handler)
    )

    print("LINEMEGA BOT ISHLAMOQDA...")

    app.run_polling()


if __name__ == "__main__":
    main()
