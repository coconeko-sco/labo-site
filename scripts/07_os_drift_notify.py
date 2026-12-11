import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
VAULT_PATH = BASE_DIR / "data" / "vault_logs.json"
MASTER_OS_PATH = BASE_DIR / "config" / "master_os.md"
DRIFT_REPORT_PATH = BASE_DIR / "docs" / "os_drift_report.md"
ENV_PATH = BASE_DIR / ".env"

MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
    "gemini-3.1-flash-lite-preview",
]


def load_env(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if val:
        return val
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith(f"{name}="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def call_gemini_json(api_key: str, prompt: str) -> dict:
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
    }
    data = json.dumps(payload).encode("utf-8")
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        for attempt in range(2):
            req = urllib.request.Request(
                url, data=data, headers={"Content-Type": "application/json"}, method="POST"
            )
            try:
                with urllib.request.urlopen(req, timeout=90) as res:
                    body = json.loads(res.read().decode("utf-8"))
                    return json.loads(body["candidates"][0]["content"]["parts"][0]["text"])
            except urllib.error.HTTPError as e:
                if e.code in (500, 502, 503, 504) and attempt == 0:
                    time.sleep(10)
                    continue
                break
            except Exception:
                break
    raise RuntimeError("All Gemini models failed.")


def send_smartphone_notification(title: str, message: str) -> list:
    sent = []

    # 手段A: ntfy（NTFY_TOPIC が設定されていれば送信）
    ntfy_topic = load_env("NTFY_TOPIC")
    if ntfy_topic:
        url = f"https://ntfy.sh/{ntfy_topic}"
        req = urllib.request.Request(
            url,
            data=message.encode("utf-8"),
            headers={"Title": title.encode("utf-8").decode("latin-1", "ignore") or "labo OS Drift"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15):
                sent.append("ntfy")
        except Exception as e:
            print(f"[WARN] ntfy failed: {e}")

    # 手段B: LINE Messaging API（LINE_CHANNEL_ACCESS_TOKEN と LINE_USER_ID があれば送信）
    line_token = load_env("LINE_CHANNEL_ACCESS_TOKEN")
    line_user = load_env("LINE_USER_ID")
    if line_token and line_user:
        payload = {
            "to": line_user,
            "messages": [{"type": "text", "text": f"{title}\n\n{message}"[:4500]}],
        }
        req = urllib.request.Request(
            "https://api.line.me/v2/bot/message/push",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {line_token}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15):
                sent.append("LINE")
        except Exception as e:
            print(f"[WARN] LINE push failed: {e}")

    return sent


def main():
    api_key = load_env("GEMINI_API_KEY")
    if not api_key or not VAULT_PATH.exists() or not MASTER_OS_PATH.exists():
        print("[SKIP] Missing API key or required files.")
        sys.exit(0)

    today = datetime.date.today().isoformat()
    master_os = MASTER_OS_PATH.read_text(encoding="utf-8")
    vault = json.loads(VAULT_PATH.read_text(encoding="utf-8"))
    # 先頭が最新なので [:30] を取得
    recent_logs = vault[:30] if isinstance(vault, list) else []

    prompt = f"""あなたは厳格なファクトチェッカー兼アナリストです。
【重要前提】本日は {today} です。2026年の出来事は未来ではなく現在・過去の事実として扱ってください。

以下の「現在の思考OS（master_os.md）」の前提や仮説と、「最新のニュース年表（直近30件）」を突き合わせ、
世の中の流れ（資金規模・タイムライン・技術進捗・勢力図など）と明確にズレ始めている点があれば抽出してください。
※思考OSの文体や独自の視点を否定せず、「事実前提のズレ」のみ最大3点まで簡潔に挙げてください。
※明確なズレがなければ has_drift を false にしてください。

【現在の思考OS】
{master_os[:6000]}

【最新ニュース年表（直近30件）】
{json.dumps(recent_logs, ensure_ascii=False)[:5000]}

【出力JSON形式】
{{
  "has_drift": true,
  "items": [
    {{
      "section": "該当領域",
      "current_os": "現行OSの前提",
      "new_signal": "最新ニュースの現実",
      "proposal": "人間への検討提案（1〜2文）"
    }}
  ]
}}
"""
    res = call_gemini_json(api_key, prompt)
    items = res.get("items") or []
    has_drift = bool(res.get("has_drift") and items)

    DRIFT_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    header = "# MASTER OS ズレ検知・改訂提案レポート（朝6時自動チェック・本体は未変更）\n\n"
    existing = DRIFT_REPORT_PATH.read_text(encoding="utf-8") if DRIFT_REPORT_PATH.exists() else ""
    if header.strip() in existing:
        existing_body = existing.replace(header, "", 1)
    else:
        existing_body = existing

    lines = [f"## {today}"]
    notify_lines = []
    if has_drift:
        for it in items:
            sec = it.get("section", "全般")
            prop = it.get("proposal", "")
            lines.append(f"- **{sec}**")
            lines.append(f"  - 現行OS前提: {it.get('current_os', '')}")
            lines.append(f"  - 現実のシグナル: {it.get('new_signal', '')}")
            lines.append(f"  - 改訂提案: {prop}")
            notify_lines.append(f"【{sec}】\n{prop}")
    else:
        lines.append("- 本日時点での大きな前提ズレは検知されませんでした。")
    lines.append("")

    # 最新の日付が上に来るように先頭追記
    DRIFT_REPORT_PATH.write_text(header + "\n".join(lines) + "\n" + existing_body, encoding="utf-8")

    sent = []
    if has_drift:
        sent = send_smartphone_notification(
            f"labo OSズレ検知 ({today})",
            "\n\n".join(notify_lines),
        )

    print(f"[SUMMARY] 07_os_drift_notify.py | has_drift={has_drift} items={len(items)} notified={sent or 'none'}")


if __name__ == "__main__":
    main()
