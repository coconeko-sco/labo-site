import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"
MASTER_OS_FILE = BASE_DIR / "config" / "master_os.md"
VAULT_FILE = BASE_DIR / "data" / "vault_logs.json"

MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
    "gemini-3.1-flash-lite-preview",
]

THEMES = [
    ("南鳥島レアアース", "2011年の発見以降〜2026年12月までの重要な節目（JAMSTEC・東大・JOGMECの調査、揚泥試験、政府予算、日米連携など細かく）"),
    ("核融合", "2021年以降〜2026年12月までの重要な節目（米国NIF点火、日本のJT-60SA・ヘリカル型・核融合戦略、民間スタートアップの動きなど細かく）"),
    ("全固体電池", "2018年以降〜2026年12月までの重要な節目（トヨタ・出光・日産・ホンダ等の量産計画、中国勢の動き、試作・実証の節目など細かく）"),
]


def load_api_key() -> str:
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("GEMINI_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("GEMINI_API_KEY が見つかりません。")


def call_gemini_json(api_key: str, prompt: str) -> dict:
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.2,
        },
    }
    data_bytes = json.dumps(payload).encode("utf-8")

    for round_num in range(1, 3):
        for model in MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            print(f"  -> 試行中 ({round_num}周目): {model}")
            req = urllib.request.Request(
                url, data=data_bytes, headers={"Content-Type": "application/json"}, method="POST"
            )
            try:
                with urllib.request.urlopen(req, timeout=90) as res:
                    data = json.loads(res.read().decode("utf-8"))
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(text)
            except urllib.error.HTTPError as e:
                print(f"     HTTP {e.code} ({model}) - 5秒待機...")
                time.sleep(5)
                continue
        if round_num == 1:
            print("  全モデル混雑中。10秒待ってからもう1周試します...")
            time.sleep(10)
    raise RuntimeError("全モデルで失敗しました。少し時間を置いて再実行してください（保存済みテーマはスキップされます）。")


def save_vault(items: list):
    items.sort(key=lambda x: x.get("date", "0000-00-00"), reverse=True)
    VAULT_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    api_key = load_api_key()
    master_os = MASTER_OS_FILE.read_text(encoding="utf-8")

    all_items = []
    if VAULT_FILE.exists() and VAULT_FILE.stat().st_size > 0:
        all_items = json.loads(VAULT_FILE.read_text(encoding="utf-8"))

    seen_titles = {x.get("title", "") for x in all_items}
    done_themes = {x.get("theme") for x in all_items if x.get("is_base")}

    for theme, scope in THEMES:
        if theme in done_themes:
            print(f"\n[{theme}] はすでに土台作成済みのためスキップします。")
            continue

        print(f"\n[{theme}] の年表土台（12件）を生成中...")
        prompt = f"""
あなたは「labo」のリサーチャーです。以下のMASTER OSの前提を踏まえ、「{theme}」の網羅年表（Fact Vault）の土台となる重要イベントを12件、時系列で細かく作成してください。

【対象範囲】
{scope}

【MASTER OS（参考）】
{master_os[:4000]}

【ルール】
- 日付は必ず "YYYY-MM-DD" 形式にする（日が不明な場合は "YYYY-MM-01"）。
- すべての要素に必ず date, theme, score, title, summary, labo_memo, url, analyzed, is_base のキーを含める。
- 事実は淡々と2〜3行で要約し、labo_memoにMASTER OS視点の短い一言ツッコミ（1行）を入れる。
- 架空のURLは作らない（確実な公式トップURLがなければ空文字 "" にする）。
- 過去の土台データなので analyzed は true、is_base は true にする。

【出力JSONスキーマ】
{{
  "events": [
    {{
      "date": "YYYY-MM-DD",
      "theme": "{theme}",
      "score": 8,
      "title": "出来事の見出し",
      "summary": "事実の要約（2〜3行）",
      "labo_memo": "ラボの一言メモ（1行）",
      "url": "",
      "analyzed": true,
      "is_base": true
    }}
  ]
}}
"""
        res = call_gemini_json(api_key, prompt)
        events = res.get("events", []) if isinstance(res, dict) else []
        added = 0
        for ev in events:
            if not isinstance(ev, dict):
                continue
            title = (ev.get("title") or "").strip()
            if not title or title in seen_titles:
                continue
            item = {
                "date": str(ev.get("date") or "2020-01-01")[:10],
                "theme": theme,
                "score": int(ev.get("score") or 7),
                "title": title,
                "summary": str(ev.get("summary") or "").strip(),
                "labo_memo": str(ev.get("labo_memo") or "").strip(),
                "url": str(ev.get("url") or "").strip(),
                "analyzed": True,
                "is_base": True,
            }
            seen_titles.add(title)
            all_items.append(item)
            added += 1
            print(f"  + {item['date']} | {item['title']}")

        save_vault(all_items)
        print(f"  -> [{theme}] を {added} 件保存しました（現在合計 {len(all_items)} 件）")
        time.sleep(3)

    print(f"\n完了！網羅年表に合計 {len(all_items)} 件を日付順で保存しました。")


if __name__ == "__main__":
    main()
