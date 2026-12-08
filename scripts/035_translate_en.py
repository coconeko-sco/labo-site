import json
import os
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

BATCH_SIZE = 15


def load_api_key() -> str:
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("GEMINI_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("GEMINI_API_KEY が見つかりません。")


def call_gemini(api_key: str, prompt: str):
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }).encode("utf-8")

    for round_num in range(1, 3):
        for m in MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
            print(f"  -> 英訳試行 ({round_num}周目): {m}")
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=90) as r:
                    data = json.loads(r.read().decode("utf-8"))
                return json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
            except urllib.error.HTTPError as e:
                print(f"     HTTP {e.code} ({m}) - 5秒待機...")
                time.sleep(5)
        if round_num == 1:
            print("  混雑中。10秒待機して再試行します...")
            time.sleep(10)
    raise RuntimeError("全モデルで英訳に失敗しました。再実行すると続きから再開します。")


def main():
    if not VAULT_FILE.exists():
        print("vault_logs.json が見つかりません。")
        return

    logs = json.loads(VAULT_FILE.read_text(encoding="utf-8"))
    targets = [i for i, x in enumerate(logs) if not x.get("title_en")]

    if not targets:
        print("すべての網羅ログが英訳済みです！")
        return

    print(f"未英訳の網羅ログ {len(targets)} 件を {BATCH_SIZE} 件ずつ英訳します...")
    api_key = load_api_key()

    for pos in range(0, len(targets), BATCH_SIZE):
        chunk_ids = targets[pos : pos + BATCH_SIZE]
        batch_in = [
            {
                "id": idx,
                "title": logs[idx].get("title", ""),
                "summary": logs[idx].get("summary", ""),
                "labo_memo": logs[idx].get("labo_memo", ""),
            }
            for idx in chunk_ids
        ]
        print(f"\n[バッチ {pos // BATCH_SIZE + 1}] {len(batch_in)} 件を英訳中...")

        prompt = (
            "Translate the following Japanese news vault items into concise, sharp, natural English "
            "keeping the analytical geopolitical tone. Return ALL items with the exact same 'id'.\n\n"
            + json.dumps(batch_in, ensure_ascii=False)
            + '\n\nOutput JSON schema: {"items": [{"id": 0, "title_en": "...", "summary_en": "...", "labo_memo_en": "..."}]}'
        )

        res = call_gemini(api_key, prompt)
        items = res if isinstance(res, list) else res.get("items", [])

        updated = 0
        for item in items:
            if not isinstance(item, dict) or "id" not in item:
                continue
            idx = int(item["id"])
            if 0 <= idx < len(logs):
                logs[idx]["title_en"] = str(item.get("title_en") or "").strip()
                logs[idx]["summary_en"] = str(item.get("summary_en") or "").strip()
                logs[idx]["labo_memo_en"] = str(item.get("labo_memo_en") or "").strip()
                updated += 1

        VAULT_FILE.write_text(json.dumps(logs, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  -> {updated} 件を保存完了")
        time.sleep(2)

    print("\n英訳完了！")


if __name__ == "__main__":
    main()
