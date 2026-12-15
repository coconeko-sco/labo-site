import argparse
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

MAX_RUN_SECONDS = 25 * 60
SLEEP_BETWEEN_CALLS = 6


class QuotaExhaustedError(Exception):
    """全モデル429（本日のクォータ上限）到達時の正常終了用例外"""
    pass


def load_api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("GEMINI_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def call_gemini_json(api_key: str, prompt: str) -> dict:
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.4,
        },
    }
    data = json.dumps(payload).encode("utf-8")
    all_429 = True

    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        for attempt in range(2):
            req = urllib.request.Request(
                url, data=data, headers={"Content-Type": "application/json"}, method="POST"
            )
            try:
                with urllib.request.urlopen(req, timeout=90) as res:
                    body = json.loads(res.read().decode("utf-8"))
                    text = body["candidates"][0]["content"]["parts"][0]["text"]
                    return json.loads(text)
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    print(f"  [429] {model} quota reached, trying next model...")
                    break
                all_429 = False
                if e.code in (500, 502, 503, 504) and attempt == 0:
                    print(f"  [WARN] HTTP {e.code} ({model}), retrying in 10s...")
                    time.sleep(10)
                    continue
                print(f"  [WARN] HTTP {e.code} ({model}), switching model...")
                break
            except Exception as e:
                all_429 = False
                print(f"  [WARN] Error ({model}): {e}")
                break

    if all_429:
        raise QuotaExhaustedError("All models returned HTTP 429.")
    raise RuntimeError("All models failed without 429.")


def is_time_up(start_time: float) -> bool:
    return (time.time() - start_time) >= MAX_RUN_SECONDS


def task_generate_radio_scripts(api_key: str, start_time: float, master_os: str, limit: int) -> int:
    """優先度1：スコア7点以上で音声台本が未生成の記事に可変長ラジオ台本（3〜8分）を生成"""
    done = 0
    for path in sorted(ARTICLES_DIR.glob("*.json"), reverse=True):
        if is_time_up(start_time) or (limit > 0 and done >= limit):
            break
        article = json.loads(path.read_text(encoding="utf-8"))
        if article.get("audio_script_ja（※冒頭の挨拶（こんにちは・編集長です・運転中の方へ等）や締めの挨拶（以上です・安全運転で等）は一切書かず、本題から始めて本題で終えること（締めはシステム側で自動付与する）。）") or article.get("podcast_score", 0) < 7:
            continue

        prompt = f"""あなたは未来インフラ分析メディアの編集長「labo」です。
以下の思考OSと記事本文をもとに、運転中の聞き流しに最適な日本語ラジオ台本を生成してください。

【ルール】
- 情報の重さと密度に応じて文字数を可変にする（サクッと回：1,000〜1,400字 / じっくり回：2,500〜3,500字）。無理な水増しは禁止。
- マークダウン記号（#や*など）は一切使わず、自然な話し言葉にする。
- 句点「。」と段落の改行を必ず入れる。
- 「3大テーマ」という内輪表現は使わず、「核融合・レアアース・全固体電池」「次世代インフラ」等に言い換える。
- 冒頭は「こんにちは、編集長のlaboです。」から始める。

【思考OS】
{master_os[:4000]}

【記事タイトル】
{article.get("title_ja", "")}

【記事本文】
{article.get("body_ja", "")}

【出力JSON形式】
{{"audio_script_ja": "ここに台本全文"}}
"""
        print(f"[RADIO] Generating script for {path.name}...")
        res = call_gemini_json(api_key, prompt)
        script = (res.get("audio_script_ja") or "").strip()
        if script:
            article["audio_script_ja"] = script
            path.write_text(json.dumps(article, ensure_ascii=False, indent=2), encoding="utf-8")
            done += 1
            time.sleep(SLEEP_BETWEEN_CALLS)
    return done


def task_add_layers_and_delta(api_key: str, start_time: float, master_os: str, limit: int) -> int:
    """優先度2：既存記事に「一次事実／構造予測／独自仮説」の3層分離と「OS変化差分」を付与"""
    done = 0
    for path in sorted(ARTICLES_DIR.glob("*.json"), reverse=True):
        if is_time_up(start_time) or (limit > 0 and done >= limit):
            break
        article = json.loads(path.read_text(encoding="utf-8"))
        if article.get("layers_ja") and article.get("os_delta_ja"):
            continue

        prompt = f"""以下の思考OSと記事本文を読み、読者が「どこまでが事実で、どこからが独自仮説か」「過去の考察がどう変化したか」を一目で理解できる構造化データを日英で生成してください。

【ルール】
- fact: 一次情報・報道から確認できる確定事実のみ（推測を含めない、2〜3点）。
- projection: 事実と業界構造から導かれる蓋然性の高い見通し（1〜2点）。
- hypothesis: 思考OSに基づく独自の読み・裏の意図・九州ローカルへの影響等（1〜2点）。
- os_delta: 思考OSの既存前提に対してこの記事がどう作用したか。
  - statusは "仮説強化" / "タイムライン前倒し" / "前提修正・ズレ検知" / "新論点追加" のいずれか（英語は "Hypothesis Reinforced" / "Timeline Accelerated" / "Premise Adjusted" / "New Signal"）。
  - summaryは2行以内の簡潔な変化の要約。
- 「3大テーマ」という内輪表現は使わない。

【思考OS（抜粋）】
{master_os[:4000]}

【記事タイトル】
{article.get("title_ja", "")}

【記事本文】
{article.get("body_ja", "")}

【出力JSON形式】
{{
  "layers_ja": {{
    "fact": ["..."],
    "projection": ["..."],
    "hypothesis": ["..."]
  }},
  "layers_en": {{
    "fact": ["..."],
    "projection": ["..."],
    "hypothesis": ["..."]
  }},
  "os_delta_ja": {{
    "status": "仮説強化",
    "summary": "..."
  }},
  "os_delta_en": {{
    "status": "Hypothesis Reinforced",
    "summary": "..."
  }}
}}
"""
        print(f"[LAYER/DELTA] Analyzing {path.name}...")
        res = call_gemini_json(api_key, prompt)
        if res.get("layers_ja") and res.get("os_delta_ja"):
            article["layers_ja"] = res["layers_ja"]
            article["layers_en"] = res.get("layers_en", {})
            article["os_delta_ja"] = res["os_delta_ja"]
            article["os_delta_en"] = res.get("os_delta_en", {})
            path.write_text(json.dumps(article, ensure_ascii=False, indent=2), encoding="utf-8")
            done += 1
            time.sleep(SLEEP_BETWEEN_CALLS)
    return done


def task_update_pillar_logs(api_key: str, start_time: float, master_os: str, limit: int) -> int:
    """優先度3：常設ピラー記事（source_urlsが空）に直近の年表ログから最新状況・改訂ログを追記"""
    if not VAULT_PATH.exists():
        return 0
    vault = json.loads(VAULT_PATH.read_text(encoding="utf-8"))
    recent_logs = vault[:25] if isinstance(vault, list) else []
    if not recent_logs:
        return 0

    today = datetime.date.today().isoformat()
    done = 0
    for path in sorted(ARTICLES_DIR.glob("*.json")):
        if is_time_up(start_time) or (limit > 0 and done >= limit):
            break
        article = json.loads(path.read_text(encoding="utf-8"))
        # 常設ピラー判定（source_urlsが空）
        if article.get("source_urls"):
            continue
        if article.get("last_pillar_checked") == today:
            continue

        prompt = f"""以下の常設ピラー記事（基礎辞書）と、直近のニュース年表ログを照合してください。
この記事のテーマに直接関わる重要な新展開があれば、改訂ログ（1〜2文）を日英で作成してください。
特筆すべき新展開がなければ should_update を false にしてください。

【ピラー記事タイトル】
{article.get("title_ja", "")}

【既存の改訂ログ】
{json.dumps(article.get("revision_logs_ja", []), ensure_ascii=False)}

【直近のニュース年表ログ】
{json.dumps(recent_logs, ensure_ascii=False)[:4000]}

【出力JSON形式】
{{
  "should_update": true,
  "note_ja": "2026-12時点の最新状況：...",
  "note_en": "Update as of Dec 2026: ..."
}}
"""
        print(f"[PILLAR] Checking updates for {path.name}...")
        res = call_gemini_json(api_key, prompt)
        article["last_pillar_checked"] = today
        if res.get("should_update") and res.get("note_ja"):
            article.setdefault("revision_logs_ja", []).append(
                {"date": today, "note": res["note_ja"]}
            )
            article.setdefault("revision_logs_en", []).append(
                {"date": today, "note": res.get("note_en", "")}
            )
            done += 1
        path.write_text(json.dumps(article, ensure_ascii=False, indent=2), encoding="utf-8")
        time.sleep(SLEEP_BETWEEN_CALLS)
    return done


def task_audit_os_drift(api_key: str, start_time: float, master_os: str) -> int:
    """優先度4：master_os.mdと現実（直近ニュース）のズレを検知し、人間向けの提案レポートのみ出力（本体は触らない）"""
    if not VAULT_PATH.exists() or not master_os:
        return 0
    today = datetime.date.today().isoformat()
    existing = DRIFT_REPORT_PATH.read_text(encoding="utf-8") if DRIFT_REPORT_PATH.exists() else ""
    if f"## {today}" in existing:
        return 0

    vault = json.loads(VAULT_PATH.read_text(encoding="utf-8"))
    recent_logs = vault[-30:] if isinstance(vault, list) else []
    if not recent_logs:
        return 0

    prompt = f"""あなたは厳格なファクトチェッカー兼アナリストです。
以下の「現在の思考OS（master_os.md）」の前提や仮説と、「直近のニュース年表」を突き合わせ、現実とのズレや見直し候補があれば抽出してください。
※思考OSの独自性や文体を否定するのではなく、「資金規模・タイムライン・技術進捗などの事実前提が世の中とズレていないか」を冷静に点検してください。

【現在の思考OS】
{master_os[:6000]}

【直近のニュース年表】
{json.dumps(recent_logs, ensure_ascii=False)[:5000]}

【出力JSON形式】
{{
  "has_drift": true,
  "items": [
    {{
      "section": "該当するOSの領域（例：米中AI投資・核融合タイムライン等）",
      "current_os": "現在のOSの前提",
      "new_signal": "直近ニュースから見える現実の動き",
      "proposal": "人間への検討提案（1〜2文）"
    }}
  ]
}}
"""
    print("[DRIFT] Auditing master_os.md against recent news...")
    res = call_gemini_json(api_key, prompt)
    DRIFT_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    header = "# MASTER OS ズレ検知・改訂提案レポート（自動生成・本体は未変更）\n\n" if not existing else ""
    lines = [f"## {today}"]
    items = res.get("items") or []
    if res.get("has_drift") and items:
        for it in items:
            lines.append(f"- **{it.get('section', '全般')}**")
            lines.append(f"  - 現行OS前提: {it.get('current_os', '')}")
            lines.append(f"  - 現実のシグナル: {it.get('new_signal', '')}")
            lines.append(f"  - 改訂提案: {it.get('proposal', '')}")
    else:
        lines.append("- 本日時点での大きな前提ズレは検知されませんでした。")
    lines.append("")
    DRIFT_REPORT_PATH.write_text(header + existing + "\n".join(lines) + "\n", encoding="utf-8")
    time.sleep(SLEEP_BETWEEN_CALLS)
    return len(items)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="各タスクの最大処理件数（0は無制限）")
    args = parser.parse_args()

    api_key = load_api_key()
    if not api_key:
        print("[ERROR] GEMINI_API_KEY is not set.")
        sys.exit(1)

    start_time = time.time()
    master_os = MASTER_OS_PATH.read_text(encoding="utf-8") if MASTER_OS_PATH.exists() else ""

    stats = {"radio": 0, "layers": 0, "pillar": 0, "drift": 0}
    stopped_reason = "completed"

    try:
        stats["radio"] = task_generate_radio_scripts(api_key, start_time, master_os, args.limit)
        if not is_time_up(start_time):
            stats["layers"] = task_add_layers_and_delta(api_key, start_time, master_os, args.limit)
        if not is_time_up(start_time):
            stats["pillar"] = task_update_pillar_logs(api_key, start_time, master_os, args.limit)
        # OSズレ検知は朝6時（07_os_drift_notify.py）へ移管
    except QuotaExhaustedError:
        stopped_reason = "quota_exhausted_429"
        print("[INFO] 429 Quota reached. Exiting cleanly (0) to save progress.")
    except Exception as e:
        print(f"[ERROR] Unexpected error: {e}")
        if sum(stats.values()) == 0:
            sys.exit(1)
        stopped_reason = f"partial_error({type(e).__name__})"

    print(
        f"[SUMMARY] 06_afternoon_batch.py | status={stopped_reason} | "
        f"radio={stats['radio']} layers={stats['layers']} pillar={stats['pillar']} drift={stats['drift']}"
    )
    sys.exit(0)


if __name__ == "__main__":
    main()
