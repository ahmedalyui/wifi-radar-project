"""
telegram_alert.py - optional Telegram messages for WARNING / ALERT decisions.

OFF by default. Set it up with the steps in config.py, section 5.
The bot token is read from an environment variable and is never written in the code.
Messages are sent in a background thread, so a slow network never freezes the radar.
"""

import threading
import time

import requests

ICON = {"ALERT": "\U0001F6A8", "WARNING": "⚠️", "INFO": "ℹ️", "OK": "✅"}


def format_decision(decision, risk=None, risk_label=None, t=None):
    lines = [f"{ICON.get(decision.level, '')} WiFi Radar {decision.level}: {decision.title}",
             f"Action: {decision.advice}", "Why:"]
    lines += [f"• {r}" for r in decision.reasons]
    if risk is not None:
        lines.append(f"Risk: {risk}/100 ({risk_label})")
    lines.append(time.strftime("%H:%M:%S", time.localtime(t or time.time())))
    return "\n".join(lines)


class TelegramNotifier:
    def __init__(self, enabled, token, chat_id, log=print):
        self.enabled, self.token, self.chat_id, self.log = enabled, token.strip(), str(chat_id).strip(), log

    def problem(self):
        """Why we can't send, or None if everything is set."""
        if not self.enabled:
            return "Telegram is OFF (set TELEGRAM_ENABLED = True in config.py)"
        if not self.token:
            return "no bot token: run  python telegram_setup.py  once (with internet)"
        if not self.chat_id:
            return "no chat id: send 'hi' to your bot, then run  python telegram_setup.py"
        return None

    def send(self, text, photo_path=None):
        why = self.problem()
        if why:
            self.log("Telegram not sent: " + why)
            return False
        threading.Thread(target=self._send, args=(text, photo_path), daemon=True).start()
        return True

    def test(self):
        return self.send("✅ WiFi Radar test message: Telegram alerts work.")

    def _send(self, text, photo_path):
        url = f"https://api.telegram.org/bot{self.token}/"
        try:
            if photo_path:
                with open(photo_path, "rb") as f:
                    r = requests.post(url + "sendPhoto", timeout=20,
                                      data={"chat_id": self.chat_id, "caption": text[:1000]},
                                      files={"photo": f})
            else:
                r = requests.post(url + "sendMessage", timeout=10,
                                  data={"chat_id": self.chat_id, "text": text})
            if r.status_code == 401:
                self.log("Telegram: the bot token is wrong (401). Copy it again from @BotFather.")
            elif r.status_code == 400 and "chat not found" in r.text:
                self.log("Telegram: chat not found. Send a message to your bot first, then run "
                         "python telegram_get_chat_id.py")
            elif not r.ok:
                self.log(f"Telegram error {r.status_code}: {r.text[:120]}")
            else:
                self.log("Telegram message sent.")
        except requests.RequestException as e:
            self.log(f"Telegram: no internet? ({type(e).__name__}). The phone hotspot needs mobile data.")
