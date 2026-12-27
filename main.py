import os
import re
import telebot
import yt_dlp
from telebot.types import Message
ដាក់ Token ពី @BotFather នៅទីនេះ
BOT_TOKEN = "9062874067:AAGSutJxOAwMhCPpF5GrL22Q_dVmiEbvXvk"
bot = telebot.TeleBot(BOT_TOKEN)
កំណត់ទីតាំងទាញយកបណ្តោះអាសន្ន
DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)
Regex សម្រាប់ចាប់យក Link TikTok និង YouTube
URL_REGEX = re.compile(
r'(https?://(?:www.)?(?:tiktok.com|vt.tiktok.com|vm.tiktok.com|'
r'youtube.com|youtu.be|m.youtube.com)[^\s]+)'
)
@bot.message_handler(commands=['start'])
def start(message: Message):
bot.reply_to(
message,
"👋 សួស្តី! ផ្ញើ Link TikTok ឬ YouTube មកខ្ញុំ ខ្ញុំនឹងទាញយកវីដេអូឱ្យ!\n\n"
"✅ គាំទ្រ៖ TikTok, YouTube, YouTube Shorts\n"
"⚠️ វីដេអូធំជាង 50MB មិនអាចផ្ញើតាម Telegram បានទេ។"
)
@bot.message_handler(func=lambda m: True)
def handle_message(message: Message):
text = message.text or ""
match = URL_REGEX.search(text)
if not match:
    bot.reply_to(message, "❌ សូមផ្ញើ Link TikTok ឬ YouTube ឱ្យបានត្រឹមត្រូវ។")
    return

url = match.group(1)
status = bot.reply_to(message, "⏳ កំពុងទាញយកវីដេអូ... សូមរង់ចាំបន្តិច")

# កំណត់ឈ្មោះ File តាម User ID ដើម្បីការពារការជាន់គ្នា
outtmpl = os.path.join(DOWNLOAD_DIR, f"{message.from_user.id}_%(id)s.%(ext)s")

ydl_opts = {
    "outtmpl": outtmpl,
    "format": "best[ext=mp4][filesize<50M]/best[filesize<50M]/best",
    "merge_output_format": "mp4",
    "quiet": True,
    "no_warnings": True,
    "noplaylist": True,
    "max_filesize": 50 * 1024 * 1024,  # 50MB ការពារ RAM
    "socket_timeout": 30,
}

try:
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        file_path = ydl.prepare_filename(info)

        # បើ merge format អាចផ្លាស់ប្តូរជា .mp4
        if not os.path.exists(file_path):
            base, _ = os.path.splitext(file_path)
            file_path = base + ".mp4"

    # ពិនិត្យទំហំ File
    if not os.path.exists(file_path):
        bot.edit_message_text("❌ ទាញយកមិនបានជោគជ័យ។", message.chat.id, status.message_id)
        return

    size_mb = os.path.getsize(file_path) / (1024 * 1024)
    if size_mb > 50:
        bot.edit_message_text(
            f"⚠️ វីដេអូធំពេក ({size_mb:.1f}MB) មិនអាចផ្ញើតាម Bot បានទេ។",
            message.chat.id, status.message_id
        )
        os.remove(file_path)
        return

    # ផ្ញើវីដេអូទៅអ្នកប្រើ
    with open(file_path, "rb") as video:
        bot.send_video(
            message.chat.id,
            video,
            caption=f"✅ ទាញយកបានជោគជ័យ\n📦 ទំហំ៖ {size_mb:.1f}MB",
            supports_streaming=True,
            timeout=120
        )

    bot.delete_message(message.chat.id, status.message_id)

except Exception as e:
    bot.edit_message_text(
        f"❌ មានបញ្ហា៖ {str(e)[:200]}",
        message.chat.id, status.message_id
    )
finally:
    # លុប File ចោលដើម្បីសន្សំ Disk 512MB
    try:
        if 'file_path' in locals() and os.path.exists(file_path):
            os.remove(file_path)
    except:
        pass
print("🚀 Bot កំពុងដំណើរការ...")
bot.infinity_polling(timeout=60)