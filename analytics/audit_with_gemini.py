import glob
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

load_dotenv()

DATA_DIR = "data"
HIST_DIR = os.path.join(DATA_DIR, "history")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
]

def load_json(path):
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def extract_snapshot(ga4, gsc, note, kaku):
    snap = {"web": {}, "note": {}, "kakuyomu": {}}
    ga4_sites = ga4.get("sites", {})
    gsc_sites = gsc.get("sites", {})

    for key in ["tsunagaro-portal", "tsunagaro-labo", "rewire-lab"]:
        gs = ga4_sites.get(key, {}).get("summary_28d", {})
        ss = gsc_sites.get(key, {}).get("summary_28d", {})
        snap["web"][key] = {
            "users": gs.get("active_users", 0),
            "pv": gs.get("page_views", 0),
            "clicks": ss.get("clicks", 0),
            "impressions": ss.get("impressions", 0),
        }

    note_u = next(iter(note.get("users", {}).values()), {})
    snap["note"] = {
        "followers": note_u.get("followers", 0),
        "note_count": note_u.get("note_count", 0),
        "total_likes": note_u.get("total_likes", 0),
    }

    kaku_u = next(iter(kaku.get("users", {}).values()), {})
    snap["kakuyomu"] = {
        "total_pv": kaku_u.get("total_pv", 0),
        "total_stars": kaku_u.get("total_stars", 0),
        "total_work_followers": kaku_u.get("total_work_followers", 0),
    }
    return snap

def calc_diff(curr, prev):
    if not prev:
        return None
    diff = {"web": {}, "note": {}, "kakuyomu": {}}
    for key, vals in curr["web"].items():
        pvals = prev.get("web", {}).get(key, {})
        diff["web"][key] = {k: vals[k] - pvals.get(k, 0) for k in vals}
    for sec in ["note", "kakuyomu"]:
        pvals = prev.get(sec, {})
        diff[sec] = {k: curr[sec][k] - pvals.get(k, 0) for k in curr[sec]}
    return diff

def call_gemini(prompt):
    if not GEMINI_API_KEY:
        return None, "GEMINI_API_KEY が .env に未設定です"
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 1200},
    }).encode("utf-8")

    last_err = ""
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=45) as res:
                body = json.loads(res.read().decode("utf-8"))
                text = body["candidates"][0]["content"]["parts"][0]["text"]
                return text.strip(), model
        except Exception as e:
            last_err = f"{model}: {e}"
            continue
    return None, f"全モデル失敗 ({last_err})"

def main():
    jst = timezone(timedelta(hours=9))
    now = datetime.now(jst)
    today_str = now.strftime("%Y-%m-%d")

    ga4 = load_json(os.path.join(DATA_DIR, "ga4_latest.json"))
    gsc = load_json(os.path.join(DATA_DIR, "gsc_latest.json"))
    note = load_json(os.path.join(DATA_DIR, "note_latest.json"))
    kaku = load_json(os.path.join(DATA_DIR, "kakuyomu_latest.json"))

    curr_snap = extract_snapshot(ga4, gsc, note, kaku)

    # 今日より前の最新スナップショットを探す
    hist_files = sorted(glob.glob(os.path.join(HIST_DIR, "*.json")))
    prev_files = [p for p in hist_files if os.path.basename(p) < f"{today_str}.json"]
    prev_date = None
    prev_snap = None
    if prev_files:
        prev_path = prev_files[-1]
        prev_date = os.path.basename(prev_path).replace(".json", "")
        prev_snap = load_json(prev_path)

    diff = calc_diff(curr_snap, prev_snap)

    # 今日のスナップショットを保存
    today_path = os.path.join(HIST_DIR, f"{today_str}.json")
    with open(today_path, "w", encoding="utf-8") as f:
        json.dump(curr_snap, f, ensure_ascii=False, indent=2)

    diff_out = {
        "date": today_str,
        "compared_with": prev_date,
        "current": curr_snap,
        "diff": diff,
    }
    with open(os.path.join(DATA_DIR, "diff_latest.json"), "w", encoding="utf-8") as f:
        json.dump(diff_out, f, ensure_ascii=False, indent=2)

    # Geminiに渡すコンパクトなデータ
    compact = {
        "date": today_str,
        "compared_with": prev_date or "初回（比較なし）",
        "snapshot": curr_snap,
        "diff": diff,
        "top_queries": {
            k: gsc.get("sites", {}).get(k, {}).get("top_queries_28d", [])[:8]
            for k in ["tsunagaro-portal", "tsunagaro-labo", "rewire-lab"]
        },
        "top_pages": {
            k: ga4.get("sites", {}).get(k, {}).get("top_pages_28d", [])[:5]
            for k in ["tsunagaro-portal", "tsunagaro-labo", "rewire-lab"]
        },
    }

    prompt = f"""あなたは個人開発者・Web運営者の優秀な専属アナリストです。
以下の複数サイト（つながろポータル、つながろラボ、Rewire-Lab、note、カクヨム）の最新データと前回比を見て、簡潔で実践的な日次監査レポートを日本語で作成してください。

ルール:
- 結論ファースト、前置き・挨拶なし、箇条書き中心で読みやすく。
- 無理やり欠点を探さず、データから実際に言えることだけを書く。
- 以下の3見出し（【全体所感】【注目ポイント・チャンス】【今日のおすすめアクション】）で400〜600字程度に収める。

データ:
{json.dumps(compact, ensure_ascii=False)}
"""

    print("Gemini監査を実行中...")
    report_text, info = call_gemini(prompt)
    audit_out = {
        "generated_at": now.isoformat(),
        "model": info if report_text else None,
        "error": None if report_text else info,
        "report": report_text or "",
    }
    with open(os.path.join(DATA_DIR, "ai_audit_latest.json"), "w", encoding="utf-8") as f:
        json.dump(audit_out, f, ensure_ascii=False, indent=2)

    if report_text:
        print(f"Gemini監査完了 ({info})\n")
        print(report_text)
    else:
        print(f"[WARN] Gemini監査スキップ: {info}")

if __name__ == "__main__":
    main()
