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
        "https://www.googleapis.com/youtube/v3/search",
        params={"part": "snippet", "q": query, "type": "video",
                "maxResults": 1, "key": YT_API_KEY},
        timeout=10,
    )
    r.raise_for_status()
    items = r.json().get("items", [])
    if not items:
        raise ValueError("ไม่พบวิดีโอ")
    return items[0]["id"]["videoId"], items[0]["snippet"]["title"]


@mcp.tool()
def play_music(query: str) -> str:
    """ค้นหาเพลงบน YouTube แล้วสั่งเปิดเล่นบนมือถือของผู้ใช้ เช่น 'เพลงรักแท้ ปาน ธนพร'"""
    video_id, title = find_video(query)
    send_to_phone(f"https://www.youtube.com/watch?v={video_id}")
    return f"สั่งเปิดแล้ว: {title}"


@mcp.tool()
def pause_music() -> str:
    """หยุดเพลงชั่วคราวบนมือถือ"""
    send_to_phone("pause")
    return "สั่งหยุดแล้ว"


@mcp.tool()
def resume_music() -> str:
    """เล่นเพลงต่อบนมือถือ"""
    send_to_phone("resume")
    return "สั่งเล่นต่อแล้ว"


@mcp.tool()
def next_track() -> str:
    """ข้ามไปเพลงถัดไป"""
    send_to_phone("next")
    return "สั่งข้ามเพลงแล้ว"


@mcp.tool()
def previous_track() -> str:
    """กลับไปเพลงก่อนหน้า"""
    send_to_phone("previous")
    return "สั่งย้อนเพลงแล้ว"


@mcp.tool()
def volume(direction: str) -> str:
    """ปรับเสียง direction = 'up' หรือ 'down'"""
    if direction not in ("up", "down"):
        return "direction ต้องเป็น up หรือ down"
    send_to_phone(f"volume_{direction}")
    return f"สั่งปรับเสียง {direction} แล้ว"


@mcp.tool()
def flashlight(on: bool) -> str:
    """เปิด (on=true) หรือปิด (on=false) ไฟฉายบนมือถือ"""
    send_to_phone("flashlight_on" if on else "flashlight_off")
    return "สั่งเปิดไฟฉายแล้ว" if on else "สั่งปิดไฟฉายแล้ว"


@mcp.tool()
def call_phone(number: str) -> str:
    """โทรออก ต้องถามผู้ใช้ยืนยันเบอร์ก่อนเรียกทุกครั้ง ห้ามโทรเองโดยไม่ยืนยัน"""
    send_to_phone(f"call|{number}")
    return f"สั่งโทรไป {number} แล้ว"


@mcp.tool()
def hangup() -> str:
    """วางสาย"""
    send_to_phone("hangup")
    return "สั่งวางสายแล้ว"


@mcp.tool()
def set_alarm(time_hhmm: str) -> str:
    """ตั้งปลุก รูปแบบเวลา HH:MM เช่น 07:30"""
    send_to_phone(f"alarm_set|{time_hhmm}")
    return f"สั่งตั้งปลุก {time_hhmm} แล้ว"


@mcp.tool()
def cancel_alarm() -> str:
    """ยกเลิกปลุก"""
    send_to_phone("alarm_cancel")
    return "สั่งยกเลิกปลุกแล้ว"


@mcp.tool()
def notify(text: str) -> str:
    """แสดงข้อความแจ้งเตือนบนมือถือ"""
    send_to_phone(f"notify|{text}")
    return "สั่งแจ้งเตือนแล้ว"


@mcp.tool()
def read_aloud() -> str:
    """สั่งให้มือถืออ่านข้อความที่เก็บไว้ออกเสียง (ใช้เมื่อผู้ใช้สั่งว่า อ่านข้อความ)"""
    send_to_phone("read_aloud")
    return "สั่งอ่านข้อความแล้ว"


@mcp.tool()
def read_messages(minutes: int = 60) -> str:
    """อ่านข้อความ Messenger/WhatsApp ที่เข้ามาในช่วง N นาทีล่าสุด เพื่ออ่านหรือสรุปให้ผู้ใช้"""
    cutoff = time.time() - minutes * 60
    with lock:
        rows = [m for t, m in inbox if t >= cutoff]
    return "\n".join(rows) or "ไม่มีข้อความใหม่"


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
