import os, json, logging, threading, time, random
from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ChatPermissions
from telegram.ext import Application, CommandHandler, ContextTypes, CallbackQueryHandler
from telegram.constants import ParseMode

# ============ LOGGING ============
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ============ FLASK (Render port fix) ============
flask_app = Flask(__name__)

@flask_app.route('/')
@flask_app.route('/health')
def health():
    return "BOT RUNNING", 200

def run_flask():
    try:
        port = int(os.environ.get('PORT', 5000))
        flask_app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)
    except Exception as e:
        logger.error(f"Flask error: {e}")

# ============ CONFIG ============
BOT_TOKEN = os.environ.get('BOT_TOKEN')
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is not set.")

OWNER_ID = 7977493987
CHANNEL_INVITE_LINK = "https://t.me/+5Z_XCSm-BzE4YTJl"
CHANNEL_DISPLAY_NAME = "our group"

ADMINS_FILE = "admins.json"
GROUPS_FILE = "groups.json"
MAX_ADMINS = 25
IST = ZoneInfo("Asia/Kolkata")

def load_json(fp, default):
    if os.path.exists(fp):
        try:
            with open(fp, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load {fp}: {e}")
    return default

def save_json(fp, data):
    try:
        with open(fp, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.warning(f"Failed to save {fp}: {e}")

admins = load_json(ADMINS_FILE, {})
groups = load_json(GROUPS_FILE, {})

START_TIME = datetime.now()

# ============ STYLISH FONTS ============
STYLISH = {
    'A': '𝐀', 'B': '𝐁', 'C': '𝐂', 'D': '𝐃', 'E': '𝐄', 'F': '𝐅',
    'G': '𝐆', 'H': '𝐇', 'I': '𝐈', 'J': '𝐉', 'K': '𝐊', 'L': '𝐋',
    'M': '𝐌', 'N': '𝐍', 'O': '𝐎', 'P': '𝐏', 'Q': '𝐐', 'R': '𝐑',
    'S': '𝐒', 'T': '𝐓', 'U': '𝐔', 'V': '𝐕', 'W': '𝐖', 'X': '𝐗',
    'Y': '𝐘', 'Z': '𝐙',
    'a': '𝐚', 'b': '𝐛', 'c': '𝐜', 'd': '𝐝', 'e': '𝐞', 'f': '𝐟',
    'g': '𝐠', 'h': '𝐡', 'i': '𝐢', 'j': '𝐣', 'k': '𝐤', 'l': '𝐥',
    'm': '𝐦', 'n': '𝐧', 'o': '𝐨', 'p': '𝐩', 'q': '𝐪', 'r': '𝐫',
    's': '𝐬', 't': '𝐭', 'u': '𝐮', 'v': '𝐯', 'w': '𝐰', 'x': '𝐱',
    'y': '𝐲', 'z': '𝐳',
    '0': '𝟎', '1': '𝟏', '2': '𝟐', '3': '𝟑', '4': '𝟒',
    '5': '𝟓', '6': '𝟔', '7': '𝟕', '8': '𝟖', '9': '𝟗'
}

def stylish(text):
    result = ""
    for char in text:
        if char in STYLISH:
            result += STYLISH[char]
        else:
            result += char
    return result

# ============ NO EMOJIS - ONLY TEXT ============
def get_emoji():
    return ""

def get_specific_emoji(name):
    return ""

def decorate(text):
    return text

# ============ HELPERS ============
def is_owner(uid):
    return uid == OWNER_ID

def is_bot_admin(uid):
    return is_owner(uid) or str(uid) in admins

def group_entry(chat_id):
    cid = str(chat_id)
    if cid not in groups:
        groups[cid] = {"locked": False, "lock_time": None, "unlock_time": None, "speeches": []}
        save_json(GROUPS_FILE, groups)
    else:
        changed = False
        if "lock_time" not in groups[cid]:
            groups[cid]["lock_time"] = None
            changed = True
        if "unlock_time" not in groups[cid]:
            groups[cid]["unlock_time"] = None
            changed = True
        if "speeches" not in groups[cid]:
            groups[cid]["speeches"] = []
            changed = True
        if changed:
            save_json(GROUPS_FILE, groups)
    return groups[cid]

async def is_group_admin_or_bot_admin(update, context):
    uid = update.effective_user.id
    if is_bot_admin(uid):
        return True
    try:
        member = await context.bot.get_chat_member(update.effective_chat.id, uid)
        return member.status in ["administrator", "creator"]
    except Exception:
        return False

# ============ JOIN BUTTON ============
async def send_join_button(update, context):
    keyboard = [[InlineKeyboardButton("Join Group", url=CHANNEL_INVITE_LINK)]]
    msg = f"{stylish('WELCOME')}\n\nJoin {CHANNEL_DISPLAY_NAME} for updates!"
    await update.effective_message.reply_text(
        msg,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.HTML
    )

# ============ LOCK / UNLOCK ============
LOCKED_PERMS = ChatPermissions(
    can_send_messages=False, can_send_audios=False, can_send_documents=False,
    can_send_photos=False, can_send_videos=False, can_send_video_notes=False,
    can_send_voice_notes=False, can_send_polls=False, can_send_other_messages=False,
    can_add_web_page_previews=False,
)
UNLOCKED_PERMS = ChatPermissions(
    can_send_messages=True, can_send_audios=True, can_send_documents=True,
    can_send_photos=True, can_send_videos=True, can_send_video_notes=True,
    can_send_voice_notes=True, can_send_polls=True, can_send_other_messages=True,
    can_add_web_page_previews=True,
)

async def lock_cmd(update, context):
    if update.effective_chat.type not in ("group", "supergroup"):
        await update.message.reply_text("This only works inside a group.", parse_mode=ParseMode.HTML)
        return
    if not await is_group_admin_or_bot_admin(update, context):
        await update.message.reply_text("Admins only!", parse_mode=ParseMode.HTML)
        return
    try:
        await context.bot.set_chat_permissions(update.effective_chat.id, LOCKED_PERMS)
        group_entry(update.effective_chat.id)["locked"] = True
        save_json(GROUPS_FILE, groups)
        msg = f"{stylish('GROUP LOCKED')}\n\nOnly admins can send messages now."
        await update.message.reply_text(msg, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.warning(f"Lock failed: {e}")
        await update.message.reply_text(
            f"Failed to lock — make sure the bot is an admin with 'Restrict Members' permission.",
            parse_mode=ParseMode.HTML
        )

async def unlock_cmd(update, context):
    if update.effective_chat.type not in ("group", "supergroup"):
        await update.message.reply_text("This only works inside a group.", parse_mode=ParseMode.HTML)
        return
    if not await is_group_admin_or_bot_admin(update, context):
        await update.message.reply_text("Admins only!", parse_mode=ParseMode.HTML)
        return
    try:
        await context.bot.set_chat_permissions(update.effective_chat.id, UNLOCKED_PERMS)
        group_entry(update.effective_chat.id)["locked"] = False
        save_json(GROUPS_FILE, groups)
        msg = f"{stylish('GROUP UNLOCKED')}\n\nEveryone can send messages again."
        await update.message.reply_text(msg, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.warning(f"Unlock failed: {e}")
        await update.message.reply_text(
            f"Failed to unlock — make sure the bot is an admin with 'Restrict Members' permission.",
            parse_mode=ParseMode.HTML
        )

# ============ TIME ============
async def time_cmd(update, context):
    now = datetime.now(IST)
    uptime = datetime.now() - START_TIME
    hours, rem = divmod(int(uptime.total_seconds()), 3600)
    minutes, seconds = divmod(rem, 60)
    msg = (
        f"{stylish('BOT TIME')}\n\n"
        f"Current (IST): {now.strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"Uptime: {hours}h {minutes}m {seconds}s"
    )
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML)

# ============ SCHEDULED LOCK / UNLOCK ============
def parse_hhmm(text):
    try:
        parts = text.strip().split(":")
        if len(parts) != 2:
            return None
        h, m = int(parts[0]), int(parts[1])
        if 0 <= h <= 23 and 0 <= m <= 59:
            return dtime(hour=h, minute=m)
    except ValueError:
        pass
    return None

async def scheduled_lock_job(context):
    chat_id = context.job.chat_id
    try:
        await context.bot.set_chat_permissions(chat_id, LOCKED_PERMS)
        group_entry(chat_id)["locked"] = True
        save_json(GROUPS_FILE, groups)
        await context.bot.send_message(
            chat_id,
            f"{stylish('GROUP AUTO-LOCKED')} (scheduled)",
            parse_mode=ParseMode.HTML
        )
    except Exception as e:
        logger.warning(f"Scheduled lock failed for {chat_id}: {e}")

async def scheduled_unlock_job(context):
    chat_id = context.job.chat_id
    try:
        await context.bot.set_chat_permissions(chat_id, UNLOCKED_PERMS)
        group_entry(chat_id)["locked"] = False
        save_json(GROUPS_FILE, groups)
        await context.bot.send_message(
            chat_id,
            f"{stylish('GROUP AUTO-UNLOCKED')} (scheduled)",
            parse_mode=ParseMode.HTML
        )
    except Exception as e:
        logger.warning(f"Scheduled unlock failed for {chat_id}: {e}")

def schedule_group_jobs(app, chat_id):
    cid_str = str(chat_id)
    entry = group_entry(chat_id)
    for job in app.job_queue.get_jobs_by_name(f"lock_{cid_str}"):
        job.schedule_removal()
    for job in app.job_queue.get_jobs_by_name(f"unlock_{cid_str}"):
        job.schedule_removal()

    if entry.get("lock_time"):
        t = parse_hhmm(entry["lock_time"])
        if t:
            app.job_queue.run_daily(
                scheduled_lock_job, time=t.replace(tzinfo=IST),
                chat_id=chat_id, name=f"lock_{cid_str}"
            )
    if entry.get("unlock_time"):
        t = parse_hhmm(entry["unlock_time"])
        if t:
            app.job_queue.run_daily(
                scheduled_unlock_job, time=t.replace(tzinfo=IST),
                chat_id=chat_id, name=f"unlock_{cid_str}"
            )

async def setlock_cmd(update, context):
    if update.effective_chat.type not in ("group", "supergroup"):
        await update.message.reply_text("This only works inside a group.", parse_mode=ParseMode.HTML)
        return
    if not await is_group_admin_or_bot_admin(update, context):
        await update.message.reply_text("Admins only!", parse_mode=ParseMode.HTML)
        return
    if not context.args:
        await update.message.reply_text("Usage: /setlock HH:MM (24-hour, IST)\nExample: /setlock 23:00", parse_mode=ParseMode.HTML)
        return
    t = parse_hhmm(context.args[0])
    if not t:
        await update.message.reply_text(f"Invalid time. Use HH:MM in 24-hour format, e.g. 23:00", parse_mode=ParseMode.HTML)
        return
    entry = group_entry(update.effective_chat.id)
    entry["lock_time"] = context.args[0]
    save_json(GROUPS_FILE, groups)
    schedule_group_jobs(context.application, update.effective_chat.id)
    await update.message.reply_text(
        f"{stylish('AUTO-LOCK SET')}\n\nGroup will lock daily at {context.args[0]} IST.",
        parse_mode=ParseMode.HTML
    )

async def setunlock_cmd(update, context):
    if update.effective_chat.type not in ("group", "supergroup"):
        await update.message.reply_text("This only works inside a group.", parse_mode=ParseMode.HTML)
        return
    if not await is_group_admin_or_bot_admin(update, context):
        await update.message.reply_text("Admins only!", parse_mode=ParseMode.HTML)
        return
    if not context.args:
        await update.message.reply_text("Usage: /setunlock HH:MM (24-hour, IST)\nExample: /setunlock 08:00", parse_mode=ParseMode.HTML)
        return
    t = parse_hhmm(context.args[0])
    if not t:
        await update.message.reply_text(f"Invalid time. Use HH:MM in 24-hour format, e.g. 08:00", parse_mode=ParseMode.HTML)
        return
    entry = group_entry(update.effective_chat.id)
    entry["unlock_time"] = context.args[0]
    save_json(GROUPS_FILE, groups)
    schedule_group_jobs(context.application, update.effective_chat.id)
    await update.message.reply_text(
        f"{stylish('AUTO-UNLOCK SET')}\n\nGroup will unlock daily at {context.args[0]} IST.",
        parse_mode=ParseMode.HTML
    )

# ============ SCHEDULED SPEECH ============
async def scheduled_speech_job(context):
    chat_id = context.job.chat_id
    speech_text = context.job.data
    try:
        msg = f"{stylish('SCHEDULED MESSAGE')}\n\n{speech_text}"
        await context.bot.send_message(chat_id, msg, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.warning(f"Scheduled speech failed for {chat_id}: {e}")

def schedule_speech_jobs(app, chat_id):
    cid_str = str(chat_id)
    for job in app.job_queue.get_jobs_by_name(f"speech_{cid_str}"):
        job.schedule_removal()

    entry = group_entry(chat_id)
    speeches = entry.get("speeches", [])
    for speech in speeches:
        t = parse_hhmm(speech.get("time"))
        if t:
            app.job_queue.run_daily(
                scheduled_speech_job, time=t.replace(tzinfo=IST),
                chat_id=chat_id, name=f"speech_{cid_str}",
                data=speech.get("text", "")
            )

async def setspeech_cmd(update, context):
    if not is_bot_admin(update.effective_user.id):
        await update.message.reply_text("Owner/Admin only!", parse_mode=ParseMode.HTML)
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("Usage: /setspeech HH:MM <speech_text>\nExample: /setspeech 10:30 Good morning everyone!", parse_mode=ParseMode.HTML)
        return
    if not context.args or len(context.args) < 2:
        await update.message.reply_text("Usage: /setspeech HH:MM <speech_text>", parse_mode=ParseMode.HTML)
        return
    t = parse_hhmm(context.args[0])
    if not t:
        await update.message.reply_text(f"Invalid time format. Use HH:MM", parse_mode=ParseMode.HTML)
        return
    speech_text = " ".join(context.args[1:])
    entry = group_entry(update.effective_chat.id)
    if "speeches" not in entry:
        entry["speeches"] = []
    entry["speeches"].append({"time": context.args[0], "text": speech_text})
    save_json(GROUPS_FILE, groups)
    schedule_speech_jobs(context.application, update.effective_chat.id)
    await update.message.reply_text(
        f"{stylish('SPEECH SET')}\n\nSpeech will be sent daily at {context.args[0]} IST.",
        parse_mode=ParseMode.HTML
    )

async def viewspeech_cmd(update, context):
    if not is_bot_admin(update.effective_user.id):
        await update.message.reply_text("Owner/Admin only!", parse_mode=ParseMode.HTML)
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("This command works only in groups.", parse_mode=ParseMode.HTML)
        return
    entry = group_entry(update.effective_chat.id)
    speeches = entry.get("speeches", [])
    if not speeches:
        await update.message.reply_text("No scheduled speeches yet.", parse_mode=ParseMode.HTML)
        return
    body = "\n".join([f"{s['time']} — {s['text'][:50]}..." for s in speeches])
    msg = f"{stylish('SCHEDULED SPEECHES')}\n\n{body}"
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML)

# ============ SEND PHOTO / GIF ============
async def sendphoto_cmd(update, context):
    if not is_bot_admin(update.effective_user.id):
        await update.message.reply_text("Owner/Admin only!", parse_mode=ParseMode.HTML)
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("Usage: /sendphoto <link1> [link2] [link3] [link4]\nMax 4 photos per day", parse_mode=ParseMode.HTML)
        return
    if not context.args:
        await update.message.reply_text("Usage: /sendphoto <link1> [link2] [link3] [link4]", parse_mode=ParseMode.HTML)
        return
    links = context.args[:4]
    for link in links:
        try:
            await context.bot.send_photo(update.effective_chat.id, photo=link)
        except Exception as e:
            logger.warning(f"Failed to send photo {link}: {e}")
            await update.message.reply_text(f"Failed to send photo: {link}", parse_mode=ParseMode.HTML)
    await update.message.reply_text(f"Photos sent to group.", parse_mode=ParseMode.HTML)

async def sendgif_cmd(update, context):
    if not is_bot_admin(update.effective_user.id):
        await update.message.reply_text("Owner/Admin only!", parse_mode=ParseMode.HTML)
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("Usage: /sendgif <link1> [link2] [link3] [link4]\nMax 4 GIFs per day", parse_mode=ParseMode.HTML)
        return
    if not context.args:
        await update.message.reply_text("Usage: /sendgif <link1> [link2] [link3] [link4]", parse_mode=ParseMode.HTML)
        return
    links = context.args[:4]
    for link in links:
        try:
            await context.bot.send_animation(update.effective_chat.id, animation=link)
        except Exception as e:
            logger.warning(f"Failed to send GIF {link}: {e}")
            await update.message.reply_text(f"Failed to send GIF: {link}", parse_mode=ParseMode.HTML)
    await update.message.reply_text(f"GIFs sent to group.", parse_mode=ParseMode.HTML)

# ============ ADMIN PANEL ============
async def addadmin_cmd(update, context):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("Owner only!", parse_mode=ParseMode.HTML)
        return
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Usage: /addadmin USER_ID", parse_mode=ParseMode.HTML)
        return
    if len(admins) >= MAX_ADMINS:
        await update.message.reply_text(f"Max {MAX_ADMINS} admins reached.", parse_mode=ParseMode.HTML)
        return
    target = context.args[0]
    try:
        chat = await context.bot.get_chat(int(target))
        name = chat.first_name or chat.username or target
    except Exception:
        name = target
    admins[target] = name
    save_json(ADMINS_FILE, admins)
    await update.message.reply_text(
        f"{name} ({target}) added as bot admin. ({len(admins)}/{MAX_ADMINS})",
        parse_mode=ParseMode.HTML
    )

async def removeadmin_cmd(update, context):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("Owner only!", parse_mode=ParseMode.HTML)
        return
    if not context.args:
        await update.message.reply_text("Usage: /removeadmin USER_ID", parse_mode=ParseMode.HTML)
        return
    target = context.args[0]
    if target in admins:
        removed = admins.pop(target)
        save_json(ADMINS_FILE, admins)
        await update.message.reply_text(f"{removed} ({target}) removed.", parse_mode=ParseMode.HTML)
    else:
        await update.message.reply_text("That user is not a bot admin.", parse_mode=ParseMode.HTML)

async def adminlist_cmd(update, context):
    if not is_bot_admin(update.effective_user.id):
        await update.message.reply_text("Admins only!", parse_mode=ParseMode.HTML)
        return
    body = "\n".join([f"{name} — {uid}" for uid, name in admins.items()]) or "No bot admins added yet."
    msg = f"{stylish('ADMIN PANEL')} ({len(admins)}/{MAX_ADMINS})\n\n{body}"
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML)

# ============ BROADCAST ============
async def broadcast_cmd(update, context):
    if not is_bot_admin(update.effective_user.id):
        await update.message.reply_text("Admins only!", parse_mode=ParseMode.HTML)
        return
    if not context.args:
        await update.message.reply_text("Usage: /broadcast <message>", parse_mode=ParseMode.HTML)
        return
    text = " ".join(context.args)
    sent, failed = 0, 0
    await update.message.reply_text(f"Broadcasting to {len(groups)} groups...", parse_mode=ParseMode.HTML)
    for chat_id in list(groups.keys()):
        try:
            await context.bot.send_message(
                chat_id=int(chat_id),
                text=f"{stylish('ANNOUNCEMENT')}\n\n{text}",
                parse_mode=ParseMode.HTML
            )
            sent += 1
        except Exception as e:
            logger.warning(f"Broadcast to {chat_id} failed: {e}")
            failed += 1
    await update.message.reply_text(f"Sent: {sent} | Failed: {failed}", parse_mode=ParseMode.HTML)

# ============ TRACK GROUPS ============
async def track_group(update, context):
    if update.effective_chat and update.effective_chat.type in ("group", "supergroup"):
        group_entry(update.effective_chat.id)

# ============ START ============
async def start_cmd(update, context):
    uid = update.effective_user.id
    u = update.effective_user
    if update.effective_chat.type == "private":
        msg = (
            f"{stylish('WELCOME')}, {u.first_name}!\n\n"
            f"/lock - Lock this group\n"
            f"/unlock - Unlock this group\n"
            f"/setlock HH:MM - Auto-lock daily (IST)\n"
            f"/setunlock HH:MM - Auto-unlock daily (IST)\n"
            f"/time - Bot time & uptime\n"
        )
        if is_bot_admin(uid):
            msg += (
                f"\n{stylish('ADMIN PANEL')}\n"
                f"/addadmin USER_ID\n/removeadmin USER_ID\n/adminlist\n/broadcast <message>\n"
                f"/setspeech HH:MM <text>\n/viewspeech\n/sendphoto <link1> ...\n/sendgif <link1> ...\n"
            )
        keyboard = [[InlineKeyboardButton("Join Group", url=CHANNEL_INVITE_LINK)]]
        await update.message.reply_text(msg, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode=ParseMode.HTML)
    else:
        await track_group(update, context)
        await update.message.reply_text(
            f"Bot active here. Admins can use /lock and /unlock.",
            parse_mode=ParseMode.HTML
        )

# ============ ERROR HANDLER ============
async def error_handler(update, context):
    logger.error(f"Update {update} caused error: {context.error}", exc_info=context.error)

# ============ MAIN ============
def main():
    logger.info("Starting bot...")
    threading.Thread(target=run_flask, daemon=True).start()
    logger.info(f"Flask health server started on port {os.environ.get('PORT', '5000')}")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("time", time_cmd))
    app.add_handler(CommandHandler("lock", lock_cmd))
    app.add_handler(CommandHandler("unlock", unlock_cmd))
    app.add_handler(CommandHandler("setlock", setlock_cmd))
    app.add_handler(CommandHandler("setunlock", setunlock_cmd))
    app.add_handler(CommandHandler("setspeech", setspeech_cmd))
    app.add_handler(CommandHandler("viewspeech", viewspeech_cmd))
    app.add_handler(CommandHandler("sendphoto", sendphoto_cmd))
    app.add_handler(CommandHandler("sendgif", sendgif_cmd))
    app.add_handler(CommandHandler("addadmin", addadmin_cmd))
    app.add_handler(CommandHandler("removeadmin", removeadmin_cmd))
    app.add_handler(CommandHandler("adminlist", adminlist_cmd))
    app.add_handler(CommandHandler("broadcast", broadcast_cmd))
    app.add_error_handler(error_handler)

    # Reload schedules
    for cid_str in list(groups.keys()):
        try:
            schedule_group_jobs(app, int(cid_str))
            schedule_speech_jobs(app, int(cid_str))
        except Exception as e:
            logger.warning(f"Failed to reload schedules for {cid_str}: {e}")

    logger.info(f"Owner ID: {OWNER_ID}")
    logger.info(f"Channel invite link: {CHANNEL_INVITE_LINK}")

    while True:
        try:
            app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)
        except Exception as e:
            logger.error(f"Polling crashed: {e}")
            time.sleep(5)

if __name__ == "__main__":
    main()