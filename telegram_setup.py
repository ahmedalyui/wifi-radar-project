"""
telegram_setup.py - one-time Telegram setup for WiFi Radar (run it once per laptop).

    python telegram_setup.py          (or menu option 8)

1. In Telegram, open @BotFather, send /newbot, choose a name, copy the token.
2. Open YOUR new bot in Telegram and send it "hi".
   For a TEAM GROUP instead: add the bot to the group and send  /start@YourBotName  there.
3. Run this script and paste the token when asked (it is hidden while you type).

It finds the chat by itself (asks you to choose if there are several), sends a test message,
and saves the token and chat id to a private file outside the project
(Linux: ~/.config/wifi_radar/telegram.env, Windows: %APPDATA%\\wifi_radar\\telegram.env).
The token is never written into the project folder, so it can't end up in a report or zip.
"""

import getpass
import os
import sys

import requests

from portable import fix_console, secret_dir

SECRET_FILE = os.path.join(secret_dir(), "telegram.env")


def saved_token():
    if not os.path.exists(SECRET_FILE):
        return ""
    for line in open(SECRET_FILE, encoding="utf-8"):
        key, _, value = line.strip().partition("=")
        if key == "WIFI_RADAR_TELEGRAM_TOKEN":
            return value
    return ""


def chat_name(c):
    if c.get("type") == "private":
        return f"private chat with {c.get('first_name', '')} {c.get('last_name', '')}".strip()
    return f"group '{c.get('title', '?')}'"


def main():
    fix_console()
    print(__doc__.split("\n\n")[1])
    token = ""
    old = saved_token()
    if old:
        answer = input(f"A bot token is already saved (ends ...{old[-4:]}). Use it? [Y/n]: ").strip().lower()
        if answer in ("", "y", "yes"):
            token = old
    if not token:
        token = getpass.getpass("Paste the bot token (hidden) and press Enter: ").strip()
    if ":" not in token:
        sys.exit("That doesn't look like a bot token (it looks like 123456789:ABC...).")
    api = f"https://api.telegram.org/bot{token}/"
    try:
        me = requests.get(api + "getMe", timeout=10)
    except requests.RequestException:
        sys.exit("No internet. Connect the laptop to Wi-Fi with internet (not the radar hotspot) and retry.")
    if me.status_code == 401:
        sys.exit("Telegram says the token is wrong. Copy it again from @BotFather.")
    bot = me.json()["result"]["username"]
    updates = requests.get(api + "getUpdates", timeout=10).json().get("result", [])
    chats = {}
    for u in updates:
        msg = u.get("message") or u.get("my_chat_member") or {}
        c = msg.get("chat")
        if c and c.get("type") in ("private", "group", "supergroup"):
            chats[c["id"]] = c                                # newest message wins
    if not chats:
        sys.exit(f"Bot @{bot} works, but nobody has messaged it yet.\n"
                 f"Open https://t.me/{bot} in Telegram, press Start / send 'hi', then run this again.\n"
                 f"(For a group: add @{bot} to the group and send  /start@{bot}  in it.)")
    options = list(chats.values())
    chat = options[-1]
    if len(options) > 1:
        print("\nThe bot has messages from:")
        for i, c in enumerate(options, 1):
            print(f"  {i}  {chat_name(c)}")
        pick = input(f"Send alerts to which one? [{len(options)}]: ").strip()
        if pick.isdigit() and 1 <= int(pick) <= len(options):
            chat = options[int(pick) - 1]
    r = requests.post(api + "sendMessage", timeout=10, data={
        "chat_id": chat["id"], "text": "✅ WiFi Radar is connected to this chat. Alerts will arrive here."})
    if not r.ok:
        sys.exit(f"Could not send the test message: {r.text[:150]}")
    os.makedirs(os.path.dirname(SECRET_FILE), exist_ok=True)
    fd = os.open(SECRET_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(f"WIFI_RADAR_TELEGRAM_TOKEN={token}\nWIFI_RADAR_TELEGRAM_CHAT_ID={chat['id']}\n")
    os.chmod(SECRET_FILE, 0o600)
    print(f"\nDone. Bot @{bot} -> {chat_name(chat)} ({chat['id']}).")
    print(f"A test message was sent. Settings saved privately in {SECRET_FILE}")
    print("Start the radar as usual; press 't' in the dashboard to test again.")


if __name__ == "__main__":
    main()
