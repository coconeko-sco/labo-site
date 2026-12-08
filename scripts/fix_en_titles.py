import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
VAULT_FILE = BASE_DIR / "data" / "vault_logs.json"
ENV_FILE = BASE_DIR / ".env"

MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
    "gemini-3.1-flash-lite-preview",
]


def load_api_key() -> str:
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("GEMINI_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("GEMINI_API_KEY が見つかりません。")


def is_mostly_english(text: str) -> bool:
    en_chars = len(re.findall(r"[A-Za-z]", text))
    ja_chars = len(re.findall(r"[ぁ-んァ-ヶ一-龥]", text))
    return en_chars > ja_chars and en_chars >= 10


def call_gemini(api_key: str, prompt: str) -> dict:
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }).encode("utf-8")

    for round_num in range(1, 3):
        for m in MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
            print(f"  -> 翻訳試行 ({round_num}周目): {m}")
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=90) as r:
                    data = json.loads(r.read().decode("utf-8"))
                return json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
            except urllib.error.HTTPError as e:
                print(f"     HTTP {e.code} ({m}) - 5秒待機...")
                time.sleep(5)
        if round_num == 1:
            time.sleep(10)
    raise RuntimeError("全モデルで翻訳に失敗しました。")


def main():
    logs = json.loads(VAULT_FILE.read_text(encoding="utf-8"))
    targets = [(i, x["title"]) for i, x in enumerate(logs) if is_mostly_english(x.get("title", ""))]

    if not targets:
        print("英語タイトルは0件でした！")
        return

    print(f"英語タイトル {len(targets)} 件を一括翻訳します...")
    api_key = load_api_key()

    prompt = (
        "以下の英語ニュース見出しを、自然で分かりやすい日本語の見出しに翻訳してください。"
        "末尾のメディア名（- Bloomberg など）は省くか日本語にして自然な見出しに整えてください。"
        "必ず全件、入力のidをそのまま使ってJSONで返してください。\n\n"
        + json.dumps([{"id": i, "title": t} for i, t in targets], ensure_ascii=False)
        + '\n\n出力スキーマ: {"translations": [{"id": 0, "title_ja": "日本語見出し"}]}'
    )

    res = call_gemini(api_key, prompt)
    count = 0
    items = res if isinstance(res, list) else res.get("translations", [])
    for item in items:
        idx = int(item["id"])
        ja = str(item.get("title_ja", "")).strip()
        if ja:
            print(f"  [{idx}] {logs[idx]['title'][:40]}... -> {ja}")
            logs[idx]["title"] = ja
            count += 1

    VAULT_FILE.write_text(json.dumps(logs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n完了！ {count} 件のタイトルを日本語に書き換えました。")


if __name__ == "__main__":
    main()
