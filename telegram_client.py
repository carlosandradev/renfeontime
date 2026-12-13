from __future__ import annotations

import os
from typing import Any

import certifi
import requests


class TelegramClient:
    def __init__(self, token: str | None = None, chat_id: str | None = None):
        self.token = (token or os.getenv("TELEGRAM_BOT_TOKEN", "")).strip()
        self.chat_id = (chat_id or os.getenv("TELEGRAM_CHAT_ID", "")).strip()
        self._last_update_id: int | None = None

        if not self.token:
            raise ValueError("Falta TELEGRAM_BOT_TOKEN en el entorno o .env")

    @property
    def _base_url(self) -> str:
        return f"https://api.telegram.org/bot{self.token}"

    def discover_chat_id(self) -> str | None:
        """Intenta detectar el chat_id a partir del último mensaje enviado al bot."""
        resp = requests.get(
            f"{self._base_url}/getUpdates",
            timeout=10,
            verify=certifi.where(),
        )
        resp.raise_for_status()
        updates = resp.json().get("result", [])
        if not updates:
            return None
        for upd in reversed(updates):
            msg = upd.get("message") or upd.get("edited_message")
            if msg and "chat" in msg:
                self.chat_id = str(msg["chat"]["id"])
                self._last_update_id = upd["update_id"]
                return self.chat_id
        return None

    def send_message(self, text: str, chat_id: str | None = None) -> bool:
        target = chat_id or self.chat_id
        if not target:
            target = self.discover_chat_id()
        if not target:
            print("[Telegram] No hay TELEGRAM_CHAT_ID todavía. Envía /start al bot.")
            return False

        resp = requests.post(
            f"{self._base_url}/sendMessage",
            json={
                "chat_id": target,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
            timeout=15,
            verify=certifi.where(),
        )
        if not resp.ok:
            print(f"[Telegram] Error enviando mensaje: {resp.status_code} {resp.text}")
            return False
        return True

    def poll_commands(self) -> list[tuple[str, str]]:
        """Devuelve comandos nuevos recibidos [(chat_id, text), ...] sin bloquear."""
        params: dict[str, Any] = {"timeout": 0}
        if self._last_update_id is not None:
            params["offset"] = self._last_update_id + 1
        try:
            resp = requests.get(
                f"{self._base_url}/getUpdates",
                params=params,
                timeout=8,
                verify=certifi.where(),
            )
            resp.raise_for_status()
            updates = resp.json().get("result", [])
        except Exception:
            return []

        commands: list[tuple[str, str]] = []
        for upd in updates:
            self._last_update_id = upd["update_id"]
            msg = upd.get("message")
            if not msg:
                continue
            cid = str(msg["chat"]["id"])
            text = str(msg.get("text", "")).strip()
            if text:
                commands.append((cid, text))
        return commands
