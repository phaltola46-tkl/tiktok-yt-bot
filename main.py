import os
import re
import json
import requests
import telebot
from bs4 import BeautifulSoup
from telebot.types import Message

# ដាក់ Token ពី @BotFather នៅទីនេះ
BOT_TOKEN = "9062874067:AAGSutJxOAwMhCPpF5GrL22Q_dVmiEbvXvk"
bot = telebot.TeleBot(BOT_TOKEN)

DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

URL_REGEX = re.compile(
    r'(https?://(?:www\.)?(?:tiktok\.com|vt\.tiktok\.com|vm\.tiktok\.com|'
    r'youtube\.com|youtu\.be|m\.youtube\.com|youtube\.com/shorts)[^\s]+)'
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0 Safari/537.36"
}


def get_tiktok_video_url(url: str):
    """ទាញយក direct video URL ពី TikTok (ប្រើ requests)"""
    try:
        # ប្រើ API សាធារណៈដែលមិនបាច់ key
        api = f"https://www.tikwm.com/api/?url={url}"
        r = requests.get(api, headers=HEADERS, timeout=20)
        data = r.json()
        if data.get("code") == 0 and data.get("data", {}).get("play"):
            return data["data"]["play"]
    except Exception:
        pass

    # Fallback: ទាញពី HTML
    try:
        r = requests.get(url, headers=HEADERS, timeout=20)
        soup = BeautifulSoup(r.text, "html.parser")
        tag = soup.find("script", id="__UNIVERSAL_DATA_FOR_REHYDRATION__")
        if tag and tag.string:
            data = json.loads(tag.string)
            # ស្វែងរក playAddr
            def find_play(obj):
                if isinstance(obj, dict):
                    for k, v in obj.items():
                        if k == "playAddr" and isinstance(v, str):
                            return v
                        res = find_play(v)
                        if res:
                            return res
                elif isinstance(obj, list):
                    for item in obj:
                        res = find_play(item)
                        if res:
                            return res
                return None
            return find_play(data)
    except Exception:
        pass
    return None


def get_youtube_video_url(url: str):
    """ទាញយក direct video URL ពី YouTube (ប្រើ requests + parsing)"""
    try:
        # ប្រើ Invidious instance ជា API សាធារណៈ
        # ដាក់ video ID
        m = re.search(r'(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})', url)
        if not m:
            return None
        vid = m.group(1)

        # សាកល្បង Invidious instances
        instances = [
            "https://inv.nadeko.net",
            "https://invidious.nerdvpn.de",
            "https://yewtu.be",
        ]
        for inst in instances:
            try:
                api = f"{inst}/api/v1/videos/{vid}"
                r = requests.get(api, headers=HEADERS, timeout=15)
                if r.status_code == 200:
                    data = r.json()
                    formats = data.get("formatStreams", [])
                    # យក mp4 ដែលមានទំហំតូចជាងគេបំផុត តែមានគុណភាពល្អ
                    for fmt in formats:
                        if fmt.get("container") == "mp4" and fmt.get("url"):
                            return fmt["url"]
            except Exception:
                continue
    except Exception:
        pass
    return None


def download_file(url: str, path: str):
    """ទាញយក File ដោយប្រើ requests (stream)"""
    with requests.get(url, headers=HEADERS, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
    return path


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

    video_url = None
    if "tiktok" in url:
        video_url = get_tiktok_video_url(url)
    elif "youtu" in url:
        video_url = get_youtube_video_url(url)

    if not video_url:
        bot.edit_message_text(
            "❌ មិនអាចទាញយកវីដេអូបានទេ។ សូមព្យាយាមម្តងទៀត ឬប្រើ Link ផ្សេង។",
            message.chat.id, status.message_id
        )
        return

    file_path = os.path.join(DOWNLOAD_DIR, f"{message.from_user.id}_{message.message_id}.mp4")

    try:
        download_file(video_url, file_path)

        size_mb = os.path.getsize(file_path) / (1024 * 1024)
        if size_mb > 50:
            bot.edit_message_text(
                f"⚠️ វីដេអូធំពេក ({size_mb:.1f}MB) មិនអាចផ្ញើតាម Bot បានទេ។",
                message.chat.id, status.message_id
            )
            return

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
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except:
            pass


print("🚀 Bot កំពុងដំណើរការ...")
bot.infinity_polling(timeout=60)