"""
MCP server: Claude -> ntfy -> MacroDroid บนมือถือ
env: YT_API_KEY, NTFY_TOPIC (ช่องคำสั่ง), MSG_TOPIC (ช่องข้อความเข้า), PORT
env เพิ่มเติม (ไม่บังคับ): NTFY_TOKEN
"""
import os
import json
import time
import requests
from mcp.server.fastmcp import FastMCP

YT_API_KEY = os.environ["YT_API_KEY"]
NTFY_TOPIC = os.environ["NTFY_TOPIC"]
MSG_TOPIC = os.environ["MSG_TOPIC"]
NTFY_TOKEN = os.environ.get("NTFY_TOKEN")  # ไม่บังคับ

mcp = FastMCP(
    "phone-music",
    host="0.0.0.0",
    port=int(os.environ.get("PORT", "8000")),
)


def send_to_phone(command: str) -> None:
    headers = {}
    if NTFY_TOKEN:
        headers["Authorization"] = f"Bearer {NTFY_TOKEN}"

    last_status = None
    for attempt in range(3):
        r = requests.post(
            f"https://ntfy.sh/{NTFY_TOPIC}",
            data=command.encode("utf-8"),
            headers=headers,
            timeout=10,
        )
        last_status = r.status_code
        if r.status_code != 429:
            r.raise_for_status()
            return
        # โดนจำกัด: รอแล้วลองใหม่ (ไม่เกิน 5 วินาที)
        try:
            wait = min(float(r.headers.get("Retry-After", 2)), 5)
        except ValueError:
            wait = 2
        time.sleep(wait)

    raise RuntimeError(
        f"ntfy ปฏิเสธคำสั่ง (HTTP {last_status}) ส่งเกินโควตา ลองใหม่ภายหลัง"
    )


def find_video(query: str) -> tuple[str, str]:
    r = requests.get(
        "https://www.googleapis.com/youtube/v3/search",
        params={
            "part": "snippet",
            "q": query,
            "type": "video",
            "maxResults": 1,
            "key": YT_API_KEY,
        },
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
def read_messages(minutes: int = 30) -> str:
    """ดึงข้อความ Messenger/WhatsApp ที่เข้ามาในช่วง N นาทีล่าสุดมาให้ Claude อ่านหรือสรุป"""
    r = requests.get(
        f"https://ntfy.sh/{MSG_TOPIC}/json",
        params={"poll": 1, "since": f"{minutes}m"},
        timeout=10,
    )
    r.raise_for_status()
    rows = [json.loads(l) for l in r.text.splitlines() if l.strip()]
    texts = [m["message"] for m in rows if m.get("event") == "message"]
    return "\n".join(texts) or "ไม่มีข้อความใหม่"


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
