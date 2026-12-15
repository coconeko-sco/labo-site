import json, os, shutil, time, urllib.request, urllib.error
from pathlib import Path

# .env 読み込み
env_path = Path(".env")
if env_path.exists():
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

API_KEY = os.environ.get("GEMINI_API_KEY", "")
assert API_KEY, "GEMINI_API_KEY が見つかりません"

MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
    "gemini-3.1-flash-lite-preview",
]

MASTER_OS = Path("config/master_os.md").read_text(encoding="utf-8")
ARTICLES_DIR = Path("data/articles")
BACKUP_DIR = Path("data/articles_backup_20261215")
DONE_FILE = Path("data/.rewrite_done.txt")

if not BACKUP_DIR.exists():
    shutil.copytree(ARTICLES_DIR, BACKUP_DIR)
    print(f"バックアップ作成: {BACKUP_DIR}")

done = set(DONE_FILE.read_text(encoding="utf-8").splitlines()) if DONE_FILE.exists() else set()

def call_gemini(prompt: str) -> dict:
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    data = json.dumps(payload).encode("utf-8")
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={API_KEY}"
        for attempt in range(3):
            req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=120) as res:
                    body = json.loads(res.read().decode("utf-8"))
                    text = body["candidates"][0]["content"]["parts"][0]["text"]
                    return json.loads(text)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    break
                if e.code in (429, 503):
                    wait = 15 * (attempt + 1)
                    print(f"  [{model}] HTTP {e.code} -> {wait}秒待機")
                    time.sleep(wait)
                    continue
                raise
            except Exception as e:
                print(f"  [{model}] エラー: {e} -> リトライ")
                time.sleep(10)
    raise RuntimeError("全モデルで失敗しました")

TARGET_KEYS = ["title_ja", "summary_ja", "body_ja", "title_en", "summary_en", "body_en", "audio_script_ja"]

files = sorted(ARTICLES_DIR.glob("*.json"))
print(f"対象: {len(files)}件（完了済み: {len(done)}件）")

for idx, p in enumerate(files, 1):
    if p.name in done:
        continue
    d = json.loads(p.read_text(encoding="utf-8"))
    subset = {k: d[k] for k in TARGET_KEYS if k in d and d[k]}

    prompt = f"""あなたは冷静で知的なリサーチメディアの編集長です。
以下の「MASTER OS（最新ルール）」に従い、既存記事JSONの各フィールドを全面的にリライトしてください。

【厳守ルール】
1. 強い口調・煽り系パワーワード（デスゲーム、お金の暴力、要塞、経済ナチス、ブチ切れ、完全デカップリング要塞等）と難解なカタカナ語を排除し、落ち着いた平易な日本語（英語フィールドは自然な英語）に直す。
2. 確定事実と構造予測・独自仮説を明確に分ける。仮説や予測を「公式に確定した真実」のように断定せず、「〜と見られる」「〜の可能性がある」「当ラボの仮説としては〜」と書き分ける。
3. 元の記事テーマと無関係な地域・テーマ（例：核融合や電池の記事に九州・宗像・大牟田の精錬ハブを強引に繋げる等）が混入している場合は削るか、最小限の注記にとどめる。
4. 内部用語（MASTER OS、OSの死角、OSの予測、3大テーマ等）は一切出さない。
5. 記事の情報量・構成・Markdown見出しや、音声台本（audio_script_ja）の自然なラジオ調は維持する。
6. 出力は入力と同じキーを持つ純粋なJSONオブジェクトのみ返すこと。

=== MASTER OS（最新ルール） ===
{MASTER_OS}

=== リライト対象JSON ===
{json.dumps(subset, ensure_ascii=False)}
"""
    print(f"[{idx}/{len(files)}] リライト中: {p.name}")
    rewritten = call_gemini(prompt)
    for k in subset:
        if k in rewritten and rewritten[k]:
            d[k] = rewritten[k]
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    done.add(p.name)
    DONE_FILE.write_text("\n".join(sorted(done)) + "\n", encoding="utf-8")
    time.sleep(3)

print("全記事のリライトが完了しました！")
