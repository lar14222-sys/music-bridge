"""
MCP server: Claude -> Telegram bot -> MacroDroid บนมือถือ
env: YT_API_KEY, TG_BOT_TOKEN, TG_CHAT_ID, POLL_KEY, PORT
"""
import os
import time
import threading

import requests
from mcp.server.fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import PlainTextResponse

YT_API_KEY = os.environ["YT_API_KEY"]
TG_BOT_TOKEN = os.environ["TG_BOT_TOKEN"]
TG_CHAT_ID = os.environ["TG_CHAT_ID"]
POLL_KEY = os.environ["POLL_KEY"]

MAX_MSGS = 200
lock = threading.Lock()
inbox = []

mcp = FastMCP(
    "phone-music",
    host="0.0.0.0",
    port=int(os.environ.get("PORT", "8000")),
)


def send_to_phone(command: str) -> None:
    r = requests.post(
        f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage",
        data={"chat_id": TG_CHAT_ID, "text": command},
        timeout=15,
    )
    r.raise_for_status()


@mcp.custom_route("/msg", methods=["POST"])
async def add_message(request: Request) -> PlainTextResponse:
    if request.query_params.get("key") != POLL_KEY:
        return PlainTextResponse("", status_code=403)
    text = (await request.body()).decode("utf-8", errors="replace").strip()
    if text:
        with lock:
            inbox.append((time.time(), text[:2000]))
            del inbox[:-MAX_MSGS]
    return PlainTextResponse("ok")


def find_video(query: str) -> tuple[str, str]:
    r = requests.get(
        "https://www.googleapis.com/youtube/
