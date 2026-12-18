"""
MCP server: Claude -> (ตัวกลางนี้) -> ntfy -> MacroDroid บนมือถือ -> YouTube

ติดตั้ง:  pip install "mcp[cli]<2" requests
ตั้งค่า environment:
  YT_API_KEY  = YouTube Data API v3 key (ฟรี จาก Google Cloud Console)
  NTFY_TOPIC  = ชื่อ topic ลับยาว ๆ เดายาก เช่น my-phone-9f3k2x8q
  PORT        = (ไม่บังคับ) ค่าเริ่มต้น 8000
รัน:  python phone_music_mcp.py
แล้ว deploy ขึ้นคลาวด์ (Render / Railway / Fly.io) ให้ได้ URL https
จากนั้นเพิ่ม https://<โดเมนของคุณ>/mcp เป็น custom connector ใน Claude
"""
import os
import requests
from mcp.server.fastmcp import FastMCP

YT_API_KEY = os.environ["YT_API_KEY"]
NTFY_TOPIC = os.environ["NTFY_TOPIC"]

mcp = FastMCP(
    "phone-music",
    host="0.0.0.0",
    port=int(os.environ.get("PORT", "8000")),
)


def send_to_phone(command: str) -> None:
    """ส่งคำสั่งไปที่มือถือผ่าน ntfy (MacroDroid จับการแจ้งเตือนของ ntfy)"""
    r = requests.post(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=command.encode("utf-8"),
        timeout=10,
    )
    r.raise_for_status()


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
    # ส่งเป็นลิงก์ล้วน ๆ (ไม่มี play| นำหน้า) ให้ MacroDroid เปิดได้ตรง ๆ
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


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
