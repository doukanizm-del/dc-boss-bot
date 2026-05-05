import os
from datetime import datetime, timedelta, timezone
from threading import Thread

import discord
from discord.ext import commands, tasks
from dotenv import load_dotenv
import firebase_admin
from firebase_admin import credentials, db

# 🌐 Web server için
from flask import Flask

load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
KANAL_ID = int(os.getenv("KANAL_ID", "0"))
ROL_ID = int(os.getenv("ROL_ID", "0"))
FIREBASE_DATABASE_URL = os.getenv("FIREBASE_DATABASE_URL")

FIREBASE_BOSSES_PATH = "bossTracker/bosses"
CHECK_SECONDS = 30

sent_five_min_alerts = set()
last_seen_kills = {}
first_scan_done = False

# 🔥 FLASK (Render için)
app = Flask(__name__)

@app.route("/")
def home():
    return "Bot aktif"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

# 🧠 Discord
intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

# 🔥 Firebase
def init_firebase():
    cred = credentials.Certificate("serviceAccountKey.json")
    firebase_admin.initialize_app(cred, {
        "databaseURL": FIREBASE_DATABASE_URL
    })

def parse_time(value):
    try:
        value = str(value).replace("Z", "+00:00")
        return datetime.fromisoformat(value).astimezone(timezone.utc)
    except:
        return None

def get_bosses():
    try:
        return db.reference(FIREBASE_BOSSES_PATH).get() or []
    except:
        return []

# 🔥 ANA LOOP
@tasks.loop(seconds=CHECK_SECONDS)
async def boss_control_loop():
    global first_scan_done

    bosses = get_bosses()
    now = datetime.now(timezone.utc)

    print("Boss sayısı:", len(bosses))

    for boss in bosses:
        boss_id = boss.get("id")
        boss_name = boss.get("name", "Boss")
        interval = int(boss.get("intervalMinutes", 0))
        last_killed = boss.get("lastKilledAt") or {}

        if isinstance(last_killed, list):
            last_killed = {
                str(i): v for i, v in enumerate(last_killed) if v
            }

        for ch, val in last_killed.items():
            killed_at = parse_time(val)
            if not killed_at:
                continue

            next_spawn = killed_at + timedelta(minutes=interval)
            key = f"{boss_id}:{ch}"
            prev = last_seen_kills.get(key)

            if prev is None:
                last_seen_kills[key] = killed_at.isoformat()

                if first_scan_done:
                    await notify_killed(boss_name, ch)

            elif prev != killed_at.isoformat():
                last_seen_kills[key] = killed_at.isoformat()
                await notify_killed(boss_name, ch)

    first_scan_done = True

async def notify_killed(name, ch):
    channel = bot.get_channel(KANAL_ID)
    if not channel:
        return

    await channel.send(f"☠️ {name} Kanal {ch} kesildi <@&{ROL_ID}>")

# 🧪 TEST KOMUTU
@bot.command()
async def test(ctx):
    await ctx.send("Bot aktif")

@bot.command()
async def bossdebug(ctx):
    bosses = get_bosses()
    await ctx.send(f"Boss sayısı: {len(bosses)}")

# 🚀 BAŞLAT
@bot.event
async def on_ready():
    print(f"{bot.user} aktif")
    boss_control_loop.start()

if __name__ == "__main__":
    init_firebase()

    # 🔥 Flask başlat (Render için)
    Thread(target=run_web).start()

    bot.run(DISCORD_TOKEN)