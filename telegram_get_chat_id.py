"""
telegram_get_chat_id.py - prints your Telegram chat id (advanced; telegram_setup.py is easier).

    export WIFI_RADAR_TELEGRAM_TOKEN="123456:ABC..."     (Linux, token from @BotFather)
    set WIFI_RADAR_TELEGRAM_TOKEN=123456:ABC...          (Windows cmd)
    (send any message to your bot in Telegram first)
    python telegram_get_chat_id.py
"""
import os
import sys

import requests

from portable import fix_console, set_env_hint

fix_console()

token = os.environ.get("WIFI_RADAR_TELEGRAM_TOKEN", "").strip()
if not token:
    sys.exit("Easiest: python telegram_setup.py\nOr set the token first:  "
             + set_env_hint("WIFI_RADAR_TELEGRAM_TOKEN", "123456:ABC..."))
try:
    r = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=10)
except requests.RequestException:
    sys.exit("No internet connection.")
if r.status_code == 401:
    sys.exit("The token is wrong (401). Copy it again from @BotFather.")
chats = {}
for upd in r.json().get("result", []):
    msg = upd.get("message") or upd.get("channel_post") or {}
    chat = msg.get("chat")
    if chat:
        chats[chat["id"]] = chat.get("first_name") or chat.get("title") or ""
if not chats:
    sys.exit("No messages yet. Open your bot in Telegram, send it 'hi', then run this again.")
for cid, name in chats.items():
    print(f"chat id {cid}  ({name})")
print("\nNow run:  " + set_env_hint("WIFI_RADAR_TELEGRAM_CHAT_ID", next(iter(chats))))
