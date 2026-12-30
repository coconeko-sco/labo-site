import json
import os
import urllib.request
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "").strip()
USER_ID = os.getenv("LINE_USER_ID", "").strip()
SUMMARY_PATH = "data/line_summary.txt"

def main():
    if not TOKEN or not USER_ID:
        print("[SKIP] LINE_CHANNEL_ACCESS_TOKEN または LINE_USER_ID が .env に未設定です")
        return
    if not os.path.exists(SUMMARY_PATH):
        print(f"[SKIP] {SUMMARY_PATH} が見つかりません")
        return

    with open(SUMMARY_PATH, "r", encoding="utf-8") as f:
        text = f.read().strip()

    payload = json.dumps({
        "to": USER_ID,
        "messages": [{"type": "text", "text": text}],
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.line.me/v2/bot/message/push",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {TOKEN}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as res:
        print(f"LINE送信完了 (HTTP {res.status})")

if __name__ == "__main__":
    main()
