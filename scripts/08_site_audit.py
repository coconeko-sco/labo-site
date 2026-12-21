import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ARTICLES_DIR = BASE_DIR / "data" / "articles"
AUDIO_DIR = BASE_DIR / "public" / "audio"
VAULT_PATH = BASE_DIR / "data" / "vault_logs.json"
MASTER_OS_PATH = BASE_DIR / "config" / "master_os.md"
REPORT_PATH = BASE_DIR / "docs" / "site_audit_report.md"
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
                with urllib.request.urlopen(req, timeout=120) as res:
                    body = json.loads(res.read().decode("utf-8"))
                    text = body["candidates"][0]["content"]["parts"][0]["text"]
                    return json.loads(text)
            except urllib.error.HTTPError as e:
                print(f"  [WARN] Gemini HTTP {e.code} ({model})")
                if e.code in (500, 502, 503, 504) and attempt == 0:
                    time.sleep(10)
                    continue
                break
            except Exception as e:
                print(f"  [WARN] Gemini Error ({model}): {e}")
                break
    raise RuntimeError("All Gemini models failed.")


def send_line_push(text: str) -> bool:
    token = load_env("LINE_CHANNEL_ACCESS_TOKEN")
    user_id = load_env("LINE_USER_ID")
    if not token or not user_id:
        print("[WARN] LINE credentials missing (LINE_CHANNEL_ACCESS_TOKEN or LINE_USER_ID).")
        return False
    payload = {
        "to": user_id,
        "messages": [{"type": "text", "text": text[:4500]}],
    }
    req = urllib.request.Request(
        "https://api.line.me/v2/bot/message/push",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            print(f"[OK] LINE push sent (HTTP {res.status})")
            return True
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", "ignore")
        print(f"[ERROR] LINE push failed: HTTP {e.code} | {err_body}")
        return False
    except Exception as e:
        print(f"[ERROR] LINE push failed: {e}")
        return False


def main():
    api_key = load_env("GEMINI_API_KEY")
    if not api_key:
        print("[ERROR] GEMINI_API_KEY is not set.")
        sys.exit(1)

    today = datetime.date.today().isoformat()
    article_files = sorted(ARTICLES_DIR.glob("*.json"))
    audio_count = len(list(AUDIO_DIR.glob("*.mp3"))) if AUDIO_DIR.exists() else 0
    vault_data = json.loads(VAULT_PATH.read_text(encoding="utf-8")) if VAULT_PATH.exists() else []
    vault_count = len(vault_data) if isinstance(vault_data, list) else 0
    master_os = MASTER_OS_PATH.read_text(encoding="utf-8") if MASTER_OS_PATH.exists() else ""

    all_meta = []
    loaded = []
    for p in article_files:
        d = json.loads(p.read_text(encoding="utf-8"))
        loaded.append((p.stem, d))
        all_meta.append({
            "slug": p.stem,
            "date": d.get("date", ""),
            "title_ja": d.get("title_ja", ""),
            "x_post_ja": d.get("x_post_ja", ""),
            "has_audio": bool(d.get("audio_script_ja")),
        })

    # 日替わりで5本を全文精査（約5日で全記事を一巡）
    n = len(loaded)
    batch_size = min(5, n)
    start = (datetime.date.today().toordinal() * batch_size) % n if n else 0
    rotated = loaded[start:] + loaded[:start]
    deep_targets = rotated[:batch_size]
    deep_payload = [
        {
            "slug": slug,
            "title_ja": d.get("title_ja", ""),
            "x_post_ja": d.get("x_post_ja", ""),
            "body_ja": d.get("body_ja", "")[:3500],
            "audio_script_ja": d.get("audio_script_ja", "")[:1500],
        }
        for slug, d in deep_targets
    ]

    prompt = f"""あなたは次世代インフラ・地政学メディア（labo-site）の厳格な編集長兼品質監査官です。
【重要前提】本日は {today} です。2026年の出来事は現在・過去の事実として扱ってください。

以下の「運用基準（master_os抜粋）」「全記事一覧（{n}件）」「本日の全文精査対象（{batch_size}件）」を精査し、
サイト全体の問題点と改善すべき課題（問題定義）を出力してください。

【監査の基準】
1. 誇張・断定：「無限電力」「タダ同然」「100%」など物理・経済的に無理のある表現、または独自仮説（九州精錬ハブ等）を確定事実のように断定している箇所。
2. 煽り・内輪表現：「お金の暴力」「デスゲーム」「要塞」「3大テーマ」などの煽りや内輪語。
   ※「トカマク」「ヘリカル」「サプライチェーン」などの固有名詞・一般的なニュース用語は知的な読者向けなので指摘不要。
   ※既存のファイル名・URLスラッグ（slug）はリンク切れ防止のため変更禁止なので、スラッグ内の単語は絶対に指摘対象外とすること。
   ※無理に指摘件数を埋める必要はない。明確な事実誤認・誇張・独自仮説の断定がなければ issues を空配列 [] にし、overall_status を「良好」とすること。
3. 記事間の整合性：核融合の3フェーズ（実証2035年前後／商用初号機2040年前後／量産入口2045〜2050年頃）の混同や矛盾。
4. サイト全体の問題定義：テーマの偏り、説明不足、読者目線で改善すべき構造的課題。

【運用基準（抜粋）】
{master_os[:2500]}

【全記事一覧】
{json.dumps(all_meta, ensure_ascii=False)[:6000]}

【本日の全文精査対象（5本）】
{json.dumps(deep_payload, ensure_ascii=False)[:22000]}

【出力JSON形式】
{{
  "overall_status": "良好 | 要改善あり | 要注意",
  "summary": "本日の精査総評（2〜3文）",
  "issues": [
    {{
      "severity": "高 | 中 | 低",
      "target": "記事スラッグ または サイト全体",
      "category": "誇張・断定 | 表現・トーン | 整合性 | 構成・不足",
      "quote": "問題箇所の短い抜粋（なければ空文字）",
      "problem": "何が問題か（1〜2文）",
      "fix": "具体的な改善案（1〜2文）"
    }}
  ],
  "next_actions": [
    "サイト全体への問題定義・次の一手（最大2件）"
  ]
}}
"""
    res = call_gemini_json(api_key, prompt)
    status = res.get("overall_status", "確認済み")
    summary = res.get("summary", "")
    issues = (res.get("issues") or [])[:5]
    next_actions = (res.get("next_actions") or [])[:2]
    target_slugs = [slug for slug, _ in deep_targets]

    # Markdownレポート追記（最新を先頭に）
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    header = "# labo-site 毎日サイト精査・問題定義レポート\n\n"
    existing = REPORT_PATH.read_text(encoding="utf-8") if REPORT_PATH.exists() else ""
    existing_body = existing.replace(header, "", 1) if header.strip() in existing else existing

    md = [
        f"## {today}（判定：{status}）",
        f"- 稼働状況：記事 {n}件 / 音声MP3 {audio_count}件 / 網羅年表 {vault_count}件",
        f"- 本日の全文精査（{batch_size}本）：" + ", ".join(target_slugs),
        f"- 総評：{summary}",
    ]
    if issues:
        md.append("### 指摘事項")
        for it in issues:
            q = f"（抜粋: {it.get('quote')}）" if it.get("quote") else ""
            md.append(f"- **[{it.get('severity','中')}][{it.get('category','')}]** `{it.get('target','')}`{q}")
            md.append(f"  - 問題：{it.get('problem','')}")
            md.append(f"  - 改善案：{it.get('fix','')}")
    else:
        md.append("- 大きな問題箇所は検知されませんでした。")
    if next_actions:
        md.append("### 問題定義・次の一手")
        for act in next_actions:
            md.append(f"- {act}")
    md.append("")
    REPORT_PATH.write_text(header + "\n".join(md) + "\n" + existing_body, encoding="utf-8")

    # 毎朝必ずLINEへ送信
    line_parts = [
        f"【labo サイト精査 {today}】判定：{status}",
        f"記事:{n}件 / 音声:{audio_count}件 / 年表:{vault_count}件",
        "",
        f"■総評\n{summary}",
    ]
    if issues:
        line_parts.append("\n■指摘事項")
        for i, it in enumerate(issues, 1):
            line_parts.append(
                f"{i}. [{it.get('severity','中')}] {it.get('target','')}\n"
                f"・{it.get('problem','')}\n"
                f"→ {it.get('fix','')}"
            )
    if next_actions:
        line_parts.append("\n■問題定義・次の一手")
        for act in next_actions:
            line_parts.append(f"・{act}")
    line_parts.append("\n※詳細: docs/site_audit_report.md")

    sent = send_line_push("\n".join(line_parts))
    print(f"[SUMMARY] 08_site_audit.py | status={status} issues={len(issues)} line_sent={sent}")


if __name__ == "__main__":
    main()
