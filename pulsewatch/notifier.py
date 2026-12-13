from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
import urllib.error
from urllib.parse import urlsplit
import urllib.request

from pulsewatch.state import AlertEvent

ButtonSpec = tuple[str, str]
_ALLOWED_BUTTON_SCHEMES = {"http", "https", "tg"}


@dataclass
class NotifierConfig:
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None
    discord_webhook_url: str | None = None
    timeout_seconds: float = 10.0


def _format_local_timestamp(ts: str) -> str:
    try:
        dt = datetime.fromisoformat(ts).astimezone()
        return dt.strftime("%Y-%m-%d %H:%M:%S %z")
    except ValueError:
        return ts


def _is_valid_button_url(url: str) -> bool:
    parts = urlsplit(url.strip())
    return parts.scheme.lower() in _ALLOWED_BUTTON_SCHEMES and bool(parts.netloc or parts.path)


def _build_inline_keyboard(buttons: list[ButtonSpec] | None) -> dict[str, object] | None:
    if not buttons:
        return None

    rows: list[list[dict[str, str]]] = []
    for label, url in buttons:
        clean_label = label.strip()
        clean_url = url.strip()
        if clean_label and _is_valid_button_url(clean_url):
            rows.append([{"text": clean_label, "url": clean_url}])

    if not rows:
        return None

    return {"inline_keyboard": rows}


class Notifier:
    """Отправка алертов в Telegram и/или Discord."""

    def __init__(self, config: NotifierConfig) -> None:
        self.config = config

    def format_message(self, event: AlertEvent) -> str:
        icon = "🔴 DOWN" if event.event_type == "down" else "🟢 UP"
        latency_part = (
            f"\n⏱ Задержка: `{event.latency_ms:.1f} ms`"
            if event.latency_ms is not None
            else ""
        )
        local_time = _format_local_timestamp(event.timestamp)
        return (
            f"*PulseWatch — {icon}*\n"
            f"🎯 Цель: `{event.target_name}`\n"
            f"📌 Причина: {event.reason}{latency_part}\n"
            f"🕒 Время: `{local_time}`"
        )

    def send(
        self,
        event: AlertEvent,
        *,
        buttons: list[ButtonSpec] | None = None,
    ) -> dict[str, bool]:
        """Возвращает словарь {канал: успешно_ли_отправлено}."""
        results: dict[str, bool] = {}
        text = self.format_message(event)

        if self.config.telegram_bot_token and self.config.telegram_chat_id:
            results["telegram"] = self._send_telegram(
                bot_token=self.config.telegram_bot_token,
                chat_id=self.config.telegram_chat_id,
                text=text,
                buttons=buttons,
            )

        if self.config.discord_webhook_url:
            results["discord"] = self._send_discord(
                webhook_url=self.config.discord_webhook_url,
                text=text.replace("`", ""),
            )

        return results

    def _send_telegram(
        self,
        *,
        bot_token: str,
        chat_id: str,
        text: str,
        buttons: list[ButtonSpec] | None = None,
    ) -> bool:
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload_dict: dict[str, object] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "Markdown",
            "disable_web_page_preview": True,
        }

        reply_markup = _build_inline_keyboard(buttons)
        if reply_markup is not None:
            payload_dict["reply_markup"] = reply_markup

        payload = json.dumps(payload_dict).encode("utf-8")
        return self._post_json(url, payload)

    def _send_discord(self, *, webhook_url: str, text: str) -> bool:
        payload = json.dumps({"content": text}).encode("utf-8")
        return self._post_json(webhook_url, payload)

    def _post_json(self, url: str, payload: bytes) -> bool:
        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "PulseWatch/0.1",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.config.timeout_seconds) as resp:
                return 200 <= resp.status < 300
        except (urllib.error.URLError, TimeoutError, OSError):
            return False