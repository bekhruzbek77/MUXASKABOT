import asyncio
import os
import random
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import traceback
import uuid
from contextlib import closing

# ======================================================================
#  SETTINGS - change these if needed
# ======================================================================
CHANNEL = "@bekhruzbeksss"        # users must subscribe to this channel
SUPPORT = "@bekhruzbek717"        # shown by /support
ADMIN_IDS = []                    # your Telegram number id, e.g. [123456789]  (send /myid to the bot)
MAX_DOWNLOAD = 20 * 1024 * 1024   # Telegram bots can download files up to 20 MB
# ======================================================================



from aiohttp import web
from aiogram import BaseMiddleware, Bot, Dispatcher, F
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    BotCommand,
    CallbackQuery,
    ErrorEvent,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from mutagen.easyid3 import EasyID3
from mutagen.id3 import APIC, ID3, ID3NoHeaderError
from mutagen.mp3 import MP3

# Read the Telegram token from the hosting provider's Environment Variables.
TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("BOT_TOKEN is missing. Add it in Render Environment Variables.")

# Long timeout: uploading a track over a slow connection must not fail.
bot = Bot(TOKEN, session=AiohttpSession(timeout=300))
dp = Dispatcher(storage=MemoryStorage())

WORK = "work"
os.makedirs(WORK, exist_ok=True)


class Edit(StatesGroup):
    text = State()
    cover = State()
    trim = State()
    speed = State()


# text fields the user can change: callback -> (mutagen key, name shown to user)
FIELDS = {
    "t_title": ("title", "title"),
    "t_artist": ("artist", "artist name"),
    "t_album": ("album", "album name"),
    "t_year": ("date", "year"),
}

# audio effects: callback -> ffmpeg audio filter
RESAMPLE = "aresample=44100"
EFFECTS = {
    "fast": "atempo=1.25",
    "slow": "atempo=0.85",
    "8d": "apulsator=hz=0.2,aecho=0.8:0.88:60:0.4",
    "slowrev": f"{RESAMPLE},asetrate=44100*0.85,{RESAMPLE},aecho=0.8:0.9:1000|1800:0.3|0.25",
    "nightcore": f"{RESAMPLE},asetrate=44100*1.25,{RESAMPLE}",
    "bass": "bass=g=10:f=100,alimiter=limit=0.95",
    "loud": "volume=1.6,alimiter=limit=0.95",
    "quiet": "volume=0.6",
    "echo": "aecho=0.8:0.9:500:0.35",
    "radio": "highpass=f=300,lowpass=f=3400,volume=1.3",
    "karaoke": "aformat=channel_layouts=stereo,pan=stereo|c0=c0-c1|c1=c1-c0",
    "reverse": "areverse",
}

START_TEXT = (
    "👋 Hi, {name}! I'm Muxaska, a music editor bot.\n\n"
    "Send me an MP3 and I can:\n"
    "• change its title, artist, album, year and cover picture\n"
    "• make a voice message or a spinning record video circle\n"
    "• change speed, add 8D, bass boost, slowed + reverb, nightcore, echo and more\n"
    "• trim it, fade it in/out, show its info and waveform\n"