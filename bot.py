
import os
import sqlite3
import logging
import asyncio
from datetime import datetime
from urllib.parse import quote

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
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
DB_NAME = "linebet.db"

REFERRAL_LIMIT = 5
REWARD_AMOUNT = 20000

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

logger = logging.getLogger(__name__)


# ================= BAZA =================

def db():
    return sqlite3.connect(DB_NAME, timeout=30)


def init_db():
    con = db()
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT DEFAULT '',
            full_name TEXT DEFAULT '',
            phone TEXT DEFAULT '',
            joined TEXT DEFAULT '',
            referred_by INTEGER,
            reward_status TEXT DEFAULT 'none'
        )
    """)

    cur.execute("PRAGMA table_info(users)")
    columns = [row[1] for row in cur.fetchall()]

    if "referred_by" not in columns:
        cur.execute(
            "ALTER TABLE users ADD COLUMN referred_by INTEGER"
        )

    if "reward_status" not in columns:
        cur.execute(
            "ALTER TABLE users ADD COLUMN reward_status TEXT DEFAULT 'none'"
        )

    con.commit()
    con.close()


def register_user(user, referrer_id=None):
    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT user_id FROM users WHERE user_id=?",
        (user.id,)
    )

    existing = cur.fetchone()

    if existing:
        cur.execute("""
            UPDATE users
            SET username=?, full_name=?
            WHERE user_id=?
        """, (
            user.username or "",
            user.full_name or "",
            user.id
        ))

        cur.execute(
            "SELECT COUNT(*) FROM users WHERE referred_by=?",
            (user.id,)
        )

        count = cur.fetchone()[0]

        con.commit()
        con.close()

        return False, None, count

    valid_referrer = None

    if referrer_id and referrer_id != user.id:
        cur.execute(
            "SELECT user_id FROM users WHERE user_id=?",
            (referrer_id,)
        )

        if cur.fetchone():
            valid_referrer = referrer_id

    cur.execute("""
        INSERT INTO users
        (user_id, username, full_name, joined, referred_by, reward_status)
        VALUES (?, ?, ?, ?, ?, 'none')
    """, (
        user.id,
        user.username or "",
        user.full_name or "",
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        valid_referrer
    ))

    reward_user = None
    referral_count = 0

    if valid_referrer:
        cur.execute("""
            SELECT COUNT(*)
            FROM users
            WHERE referred_by=?
        """, (valid_referrer,))

        referral_count = cur.fetchone()[0]

        if referral_count >= REFERRAL_LIMIT:
            cur.execute("""
                UPDATE users
                SET reward_status='pending'
                WHERE user_id=? AND reward_status='none'
            """, (valid_referrer,))

            if cur.rowcount > 0:
                reward_user = valid_referrer

    con.commit()
    con.close()

    return True, reward_user, referral_count


def save_profile(user):
    con = db()
    cur = con.cursor()

    cur.execute("""
        UPDATE users
        SET username=?, full_name=?
        WHERE user_id=?
    """, (
        user.username or "",
        user.full_name or "",
        user.id
    ))

    con.commit()
    con.close()


def save_phone(user_id, phone):
    con = db()
    cur = con.cursor()

    cur.execute(
        "UPDATE users SET phone=? WHERE user_id=?",
        (phone, user_id)
    )

    con.commit()
    con.close()


def get_users():
    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT user_id FROM users WHERE user_id != ?",
        (ADMIN_ID,)
    )

    result = [row[0] for row in cur.fetchall()]
    con.close()

    return result


def get_users_count():
    return len(get_users())


def get_referral_count(user_id):
    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT COUNT(*) FROM users WHERE referred_by=?",
        (user_id,)
    )

    count = cur.fetchone()[0]
    con.close()

    return count


def get_reward_status(user_id):
    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT reward_status FROM users WHERE user_id=?",
        (user_id,)
    )

    row = cur.fetchone()
    con.close()

    return row[0] if row else "none"


def approve_reward(user_id):
    con = db()
    cur = con.cursor()

    cur.execute("""
        UPDATE users
        SET reward_status='paid'
        WHERE user_id=? AND reward_status='pending'
    """, (user_id,))

    changed = cur.rowcount

    con.commit()
    con.close()

    return changed > 0


# ================= MENYU =================

def main_keyboard():
    return ReplyKeyboardMarkup(
        [
            ["🎁 20 000 so'm sovg'a"],
            ["🔗 Shaxsiy taklif havolasi"],
            ["👥 Referallarim"],
            ["✉️ Adminga xabar"],
            [
                KeyboardButton(
                    "📱 Telefon raqamni ulashish",
                    request_contact=True
                )
            ],
        ],
        resize_keyboard=True
    )


def admin_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "📢 Barchaga xabar",
                callback_data="broadcast"
            )
        ],
        [
            InlineKeyboardButton(
                "👥 Obunachilar soni",
                callback_data="users"
            )
        ],
        [
            InlineKeyboardButton(
                "🔄 Yangilash",
                callback_data="refresh"
            )
        ],
    ])


def header():
    return (
        "🟢 <b>LINEBET</b>\n"
        f"👥 Obunachilar: <b>{get_users_count()}</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
    )


# ================= SOVG'A XABARI =================

async def notify_reward_admin(context, user_id):
    count = get_referral_count(user_id)

    try:
        await context.bot.send_message(
            ADMIN_ID,
            "🎁 YANGI SOVG'A SO'ROVI\n\n"
            f"👤 Foydalanuvchi ID: {user_id}\n"
            f"👥 Referallar: {count}\n"
            f"💰 Sovg'a: {REWARD_AMOUNT:,} so'm",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    "✅ To'landi",
                    callback_data=f"paid_{user_id}"
                )
            ]])
        )
    except Exception:
        logger.exception("Admin sovg'a xabari yuborilmadi")


# ================= START =================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    context.user_data.clear()

    referrer_id = None

    if context.args:
        try:
            referrer_id = int(context.args[0])
        except ValueError:
            referrer_id = None

    if user.id != ADMIN_ID:
        is_new, reward_user, referral_count = register_user(
            user,
            referrer_id
        )

        if not is_new:
            save_profile(user)

        if reward_user:
            try:
                await context.bot.send_message(
                    reward_user,
                    "🎉 TABRIKLAYMIZ!\n\n"
                    f"Siz {REFERRAL_LIMIT} ta referal yig'dingiz.\n"
                    f"🎁 {REWARD_AMOUNT:,} so'm sovg'a olish huquqiga ega bo'ldingiz.\n\n"
                    "Sovg'angiz admin tomonidan tasdiqlanadi."
                )
            except Exception:
                logger.exception("Foydalanuvchiga sovg'a xabari yuborilmadi")

            await notify_reward_admin(context, reward_user)

    await update.message.reply_text(
        header() +
        "\nAssalomu alaykum!\n"
        "LINEBET botiga xush kelibsiz.\n\n"
        "Kerakli bo'limni tanlang:",
        reply_markup=main_keyboard(),
        parse_mode="HTML"
    )

    if user.id == ADMIN_ID:
        await update.message.reply_text(
            "⚙️ ADMIN PANELI",
            reply_markup=admin_keyboard()
        )


# ================= SHAXSIY REFERAL HAVOLA =================

async def referral_link(update, context):
    user = update.effective_user

    if user.id == ADMIN_ID:
        await update.message.reply_text(
            "Admin uchun referal havolasi mavjud emas."
        )
        return

    try:
        bot_info = await context.bot.get_me()

        if not bot_info.username:
            await update.message.reply_text(
                "❌ Bot username aniqlanmadi."
            )
            return

        # Har bir foydalanuvchi uchun alohida havola
        link = f"https://t.me/{bot_info.username}?start={user.id}"

        count = get_referral_count(user.id)

        share_link = (
            "https://t.me/share/url?url=" + quote(link)
        )

        await update.message.reply_text(
            "🟢 SHAXSIY TAKLIF HAVOLANGIZ\n"
            "━━━━━━━━━━━━━━━━━━\n\n"
            f"🔗 <code>{link}</code>\n\n"
            f"👥 Taklif qilganlaringiz: {count}\n"
            f"🎯 Maqsad: {REFERRAL_LIMIT} ta\n"
            f"🎁 Sovg'a: {REWARD_AMOUNT:,} so'm\n\n"
            "Havolangizni do'stlaringizga yuboring.\n"
            "Yangi foydalanuvchi havola orqali botga kirsa, referalingiz hisoblanadi.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "📤 HAVOLANI ULASHISH",
                        url=share_link
                    )
                ]
            ])
        )

    except Exception:
        logger.exception("Referal havola xatosi")

        await update.message.reply_text(
            "❌ Havola yaratilmadi. Iltimos, qayta urinib ko'ring."
        )


# ================= REFERAL STATISTIKA =================

async def referral_stats(update, context):
    user = update.effective_user

    count = get_referral_count(user.id)
    status = get_reward_status(user.id)

    if status == "paid":
        reward_text = "✅ Sovg'a to'langan"

    elif status == "pending":
        reward_text = "⏳ Admin tasdig'ini kutmoqda"

    elif count >= REFERRAL_LIMIT:
        reward_text = "🎁 Sovg'a olish huquqi mavjud"

    else:
        reward_text = (
            f"Yana {REFERRAL_LIMIT - count} ta referal kerak"
        )

    await update.message.reply_text(
        "👥 REFERAL STATISTIKASI\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        f"👥 Taklif qilganlaringiz: {count}\n"
        f"🎯 Kerakli referal: {REFERRAL_LIMIT}\n"
        f"💰 Sovg'a: {REWARD_AMOUNT:,} so'm\n\n"
        f"{reward_text}"
    )


# ================= SOVG'A =================

async def reward_info(update, context):
    user = update.effective_user

    count = get_referral_count(user.id)
    status = get_reward_status(user.id)

    if count >= REFERRAL_LIMIT and status == "none":
        con = db()
        cur = con.cursor()

        cur.execute("""
            UPDATE users
            SET reward_status='pending'
            WHERE user_id=? AND reward_status='none'
        """, (user.id,))

        created = cur.rowcount > 0

        con.commit()
        con.close()

        if created:
            status = "pending"
            await notify_reward_admin(context, user.id)

    if status == "paid":
        reward_text = "✅ Sovg'angiz to'langan."

    elif status == "pending":
        reward_text = "⏳ Sovg'a so'rovingiz admin tasdig'ini kutmoqda."

    elif count >= REFERRAL_LIMIT:
        reward_text = "🎁 Sovg'a olish huquqiga egasiz."

    else:
        reward_text = (
            f"Yana {REFERRAL_LIMIT - count} ta referal yig'ing."
        )

    await update.message.reply_text(
        "🎁 20 000 SO'M SOVG'A\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        f"👥 Referallaringiz: {count}/{REFERRAL_LIMIT}\n"
        f"💰 Sovg'a: {REWARD_AMOUNT:,} so'm\n\n"
        f"{reward_text}"
    )


# ================= ADMIN PANELI =================

async def admin_callback(update, context):
    query = update.callback_query

    if query.from_user.id != ADMIN_ID:
        await query.answer("Ruxsat yo'q!", show_alert=True)
        return

    await query.answer()

    data = query.data

    if data == "users":
        await query.message.reply_text(
            f"👥 Jami obunachilar: {get_users_count()}"
        )

    elif data == "refresh":
        await query.message.reply_text(
            header(),
            parse_mode="HTML"
        )

    elif data == "broadcast":
        context.user_data.clear()
        context.user_data["waiting_broadcast"] = True

        await query.message.reply_text(
            "📢 BARCHAGA XABAR YUBORISH\n\n"
            "Yubormoqchi bo'lgan xabaringizni jo'nating.\n"
            "Matn, rasm, video va boshqa xabarlar qabul qilinadi.\n\n"
            "Bekor qilish: /cancel"
        )

    elif data.startswith("paid_"):
        target_id = int(data.split("_", 1)[1])

        if approve_reward(target_id):
            try:
                await context.bot.send_message(
                    target_id,
                    "🎉 TABRIKLAYMIZ!\n\n"
                    "20 000 so'm sovg'angiz admin tomonidan "
                    "to'langan deb tasdiqlandi."
                )

                await query.message.reply_text(
                    "✅ Sovg'a to'langan deb belgilandi."
                )

            except Exception:
                await query.message.reply_text(
                    "Bazaga tasdiqlandi, lekin foydalanuvchiga "
                    "xabar yetkazilmadi."
                )

        else:
            await query.message.reply_text(
                "Bu sovg'a so'rovi topilmadi yoki avval tasdiqlangan."
            )


# ================= XABAR TARQATISH =================

async def broadcast_message(update, context):
    message = update.message
    users = get_users()

    if not users:
        await message.reply_text("Obunachilar mavjud emas.")
        return

    status = await message.reply_text(
        "📢 Xabar tarqatilmoqda..."
    )

    sent = 0
    failed = 0

    for user_id in users:
        try:
            await context.bot.copy_message(
                chat_id=user_id,
                from_chat_id=message.chat_id,
                message_id=message.message_id
            )

            sent += 1
            await asyncio.sleep(0.04)

        except Exception as error:
            failed += 1
            logger.warning(
                "Yuborilmadi: %s | %s",
                user_id,
                error
            )

    await status.edit_text(
        "✅ TARQATISH YAKUNLANDI\n\n"
        f"👥 Jami: {len(users)}\n"
        f"✅ Yetkazildi: {sent}\n"
        f"❌ Yetkazilmadi: {failed}"
    )


# ================= TELEFON =================

async def contact_handler(update, context):
    user = update.effective_user
    contact = update.message.contact

    if contact.user_id and contact.user_id != user.id:
        await update.message.reply_text(
            "Iltimos, o'zingizning raqamingizni ulashing."
        )
        return

    if user.id != ADMIN_ID:
        register_user(user)
        save_profile(user)

    save_phone(user.id, contact.phone_number)

    await update.message.reply_text(
        "✅ Telefon raqamingiz saqlandi.",
        reply_markup=main_keyboard()
    )

    if ADMIN_ID:
        await context.bot.send_message(
            ADMIN_ID,
            "📱 YANGI TELEFON RAQAMI\n\n"
            f"Ism: {user.full_name}\n"
            f"ID: {user.id}\n"
            f"Username: @{user.username or 'yo‘q'}\n"
            f"Telefon: {contact.phone_number}"
        )


# ================= ADMINGA XABAR =================

async def send_to_admin(update, context):
    user = update.effective_user
    message = update.message

    try:
        await context.bot.send_message(
            ADMIN_ID,
            "📩 OBUNACHIDAN YANGI XABAR\n\n"
            f"👤 Ism: {user.full_name}\n"
            f"🆔 ID: {user.id}\n"
            f"Username: @{user.username or 'yo‘q'}"
        )

        await context.bot.copy_message(
            chat_id=ADMIN_ID,
            from_chat_id=message.chat_id,
            message_id=message.message_id,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    "↩️ Javob berish",
                    callback_data=f"reply_{user.id}"
                )
            ]])
        )

        await message.reply_text(
            "✅ Xabaringiz adminga yuborildi."
        )

    except Exception:
        logger.exception("Admin xabar xatosi")

        await message.reply_text(
            "❌ Xabar yuborilmadi. Keyinroq urinib ko'ring."
        )


# ================= ADMIN JAVOBI =================

async def reply_callback(update, context):
    query = update.callback_query

    if query.from_user.id != ADMIN_ID:
        await query.answer("Ruxsat yo'q!", show_alert=True)
        return

    await query.answer()

    target_id = int(query.data.split("_", 1)[1])

    context.user_data.clear()
    context.user_data["reply_to_user"] = target_id

    await query.message.reply_text(
        f"✍️ {target_id} foydalanuvchiga javob yozing.\n"
        "Bekor qilish: /cancel"
    )


async def admin_reply(update, context):
    message = update.message
    target_id = context.user_data.get("reply_to_user")

    if not target_id:
        return False

    try:
        await context.bot.copy_message(
            chat_id=target_id,
            from_chat_id=message.chat_id,
            message_id=message.message_id
        )

        await message.reply_text(
            "✅ Xabar obunachiga yuborildi."
        )

    except Exception:
        logger.exception("Admin javobi yuborilmadi")

        await message.reply_text(
            "❌ Xabar yuborilmadi."
        )

    context.user_data.pop("reply_to_user", None)
    return True


# ================= BEKOR QILISH =================

async def cancel(update, context):
    context.user_data.clear()

    await update.message.reply_text(
        "❌ Amal bekor qilindi.",
        reply_markup=main_keyboard()
    )


# ================= ASOSIY XABAR HANDLER =================

async def message_handler(update, context):
    user = update.effective_user
    message = update.message

    if not message:
        return

    # ADMIN
    if user.id == ADMIN_ID:

        if context.user_data.get("waiting_broadcast"):
            context.user_data["waiting_broadcast"] = False
            await broadcast_message(update, context)
            return

        if context.user_data.get("reply_to_user"):
            await admin_reply(update, context)
            return

        await message.reply_text(
            "⚙️ Admin paneli",
            reply_markup=admin_keyboard()
        )
        return

    # OBUNACHI
    register_user(user)
    save_profile(user)

    text = message.text or ""

    if context.user_data.get("waiting_message"):
        context.user_data["waiting_message"] = False
        await send_to_admin(update, context)
        return

    if text == "✉️ Adminga xabar":
        context.user_data["waiting_message"] = True

        await message.reply_text(
            "✍️ Adminga yubormoqchi bo'lgan xabaringizni yozing."
        )
        return

    if text == "🔗 Shaxsiy taklif havolasi":
        await referral_link(update, context)
        return

    if text == "👥 Referallarim":
        await referral_stats(update, context)
        return

    if text == "🎁 20 000 so'm sovg'a":
        await reward_info(update, context)
        return

    await message.reply_text(
        "Menyudan kerakli bo'limni tanlang.",
        reply_markup=main_keyboard()
    )


# ================= ISHGA TUSHIRISH =================

def main():
    if not BOT_TOKEN or not ADMIN_ID:
        raise ValueError(
            "BOT_TOKEN yoki ADMIN_ID sozlanmagan!"
        )

    init_db()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))

    app.add_handler(
        CallbackQueryHandler(
            reply_callback,
            pattern=r"^reply_"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            admin_callback,
            pattern=r"^(users|broadcast|refresh|paid_\d+)$"
        )
    )

    app.add_handler(
        MessageHandler(
            filters.CONTACT,
            contact_handler
        )
    )

    app.add_handler(
        MessageHandler(
            filters.ALL & ~filters.COMMAND,
            message_handler
        )
    )

    logger.info("LINEBET bot ishga tushdi!")

    app.run_polling()


if __name__ == "__main__":
    main()
