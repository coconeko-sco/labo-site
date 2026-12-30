import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"
MASTER_OS_FILE = BASE_DIR / "config" / "master_os.md"
RAW_NEWS_FILE = BASE_DIR / "data" / "raw_news.json"
VAULT_FILE = BASE_DIR / "data" / "vault_logs.json"
ARTICLES_DIR = BASE_DIR / "data" / "articles"

MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
    "gemini-3.1-flash-lite-preview",
]

BATCH_SIZE = 15  # 1回のAPI呼び出しで処理する件数
CROSS_THRESHOLD = 18  # 全テーマ合算で串刺し記事を発動する閾値
PODCAST_MIN_SCORE = 7  # 特選回（可変長ラジオ化）の最低スコア


def load_api_key() -> str:
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("GEMINI_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("GEMINI_API_KEY が見つかりません。.env に設定してください。")


def parse_pub_date(pub_date: str) -> str:
    try:
        return parsedate_to_datetime(pub_date).strftime("%Y-%m-%d")
    except Exception:
        return datetime.now().strftime("%Y-%m-%d")


def call_gemini_json(api_key: str, prompt: str):
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.3,
        },
    }
    data_bytes = json.dumps(payload).encode("utf-8")

    for round_num in range(1, 3):
        for model in MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            print(f"  -> モデル試行中 ({round_num}周目): {model}")
            req = urllib.request.Request(
                url, data=data_bytes, headers={"Content-Type": "application/json"}, method="POST"
            )
            try:
                with urllib.request.urlopen(req, timeout=120) as res:
                    data = json.loads(res.read().decode("utf-8"))
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(text)
            except urllib.error.HTTPError as e:
                wait_sec = 20 if e.code in (429, 503) else 5
                print(f"     HTTP {e.code} ({model}) - {wait_sec}秒待機...")
                time.sleep(wait_sec)
                continue
            except Exception as e:
                print(f"     通信エラー ({model}): {e} - 5秒待機...")
                time.sleep(5)
                continue
        if round_num == 1:
            print("  全モデル混雑中。20秒待ってからもう1周試します...")
            time.sleep(20)

    raise RuntimeError("全モデルで失敗しました。少し時間を置いて再実行してください。")


def load_vault() -> list:
    if not VAULT_FILE.exists() or VAULT_FILE.stat().st_size == 0:
        return []
    return json.loads(VAULT_FILE.read_text(encoding="utf-8"))


def save_vault(items: list):
    items.sort(key=lambda x: x.get("date", "0000-00-00"), reverse=True)
    VAULT_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def get_recent_article_titles(limit: int = 10) -> list:
    if not ARTICLES_DIR.exists():
        return []
    files = sorted(ARTICLES_DIR.glob("*.json"), reverse=True)[:limit]
    titles = []
    for f in files:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            if d.get("title_ja"):
                titles.append(f"- {d.get('date', '')} [{d.get('theme', '')}] {d['title_ja']}")
        except Exception:
            pass
    return titles


def main():
    api_key = load_api_key()
    master_os = MASTER_OS_FILE.read_text(encoding="utf-8")
    raw_news = json.loads(RAW_NEWS_FILE.read_text(encoding="utf-8"))["items"]
    vault_logs = load_vault()

    # URL重複のみ除外（拾った新規ニュースは1件も漏らさず全件載せる）
    existing_urls = {item.get("url") for item in vault_logs if item.get("url")}
    candidates = [n for n in raw_news if n.get("link") and n["link"] not in existing_urls]

    total_added = 0
    if not candidates:
        print("新規ニュースはありませんでした。")
    else:
        print(f"新規候補 {len(candidates)} 件を {BATCH_SIZE} 件ずつ【強制全件収録】で処理します...")

        for i in range(0, len(candidates), BATCH_SIZE):
            batch = candidates[i : i + BATCH_SIZE]
            indexed_batch = [
                {
                    "idx": idx,
                    "theme": n["theme"],
                    "title": n["title"],
                    "pub_date": n["pub_date"],
                    "source": n.get("source", ""),
                }
                for idx, n in enumerate(batch)
            ]
            print(f"\n[バッチ {i // BATCH_SIZE + 1}] {len(batch)} 件を採点中...")

            filter_prompt = f"""
あなたは「labo」の専属リサーチャーです。渡されたニュース全件（idx 0〜{len(batch)-1}）を**1件も漏らさず**採点・日本語化してください。

【MASTER OS（参考）】
{master_os[:3500]}

【厳守ルール】
- 重要度が低くても（1〜2点でも）絶対に省略せず、渡されたすべての idx を出力する。
- score は 1〜10点（株価の単発動き・宣伝・薄い記事は1〜2点、小規模な続報は3〜5点、大きな進展は6〜7点、国家予算級・歴史的転換点は8〜10点）。
- title_ja・summary（2行以内）・labo_memo（1行ツッコミ）は**必ず日本語**にする（英語見出しのそのままコピー厳禁）。

【対象ニュース一覧】
{json.dumps(indexed_batch, ensure_ascii=False)}

【出力JSONスキーマ】
{{
  "items": [
    {{
      "idx": 0,
      "score": 2,
      "title_ja": "日本語の見出し",
      "summary": "事実の要約（2行以内）",
      "labo_memo": "ラボの一言メモ（1行）"
    }}
  ]
}}
"""
            result = call_gemini_json(api_key, filter_prompt)
            raw_items = result if isinstance(result, list) else result.get("items", [])

            scored_map = {}
            for item in raw_items:
                if isinstance(item, dict) and "idx" in item:
                    try:
                        scored_map[int(item["idx"])] = item
                    except (ValueError, TypeError):
                        pass

            batch_added = 0
            for idx, orig in enumerate(batch):
                url = orig["link"]
                if url in existing_urls:
                    continue

                g = scored_map.get(idx, {})
                score = int(g.get("score") or 1)
                title_ja = str(g.get("title_ja") or orig["title"]).strip()
                summary = str(g.get("summary") or "（自動収録：詳細は元記事を参照）").strip()
                labo_memo = str(g.get("labo_memo") or "（記録用ログ）").strip()

                entry = {
                    "date": parse_pub_date(orig.get("pub_date", "")),
                    "theme": orig["theme"],
                    "score": score,
                    "title": title_ja,
                    "summary": summary,
                    "labo_memo": labo_memo,
                    "url": url,
                    # 1〜2点は年表には必ず載せるが、深掘り記事の発動対象外(analyzed=True)にする
                    "analyzed": True if score <= 2 else False,
                }
                vault_logs.append(entry)
                existing_urls.add(url)
                batch_added += 1
                total_added += 1
                print(f"  + [{score}点] {entry['date']} ({entry['theme']}) {title_ja}")

            save_vault(vault_logs)
            print(f"  -> バッチ保存完了（+{batch_added}件 / 網羅合計 {len(vault_logs)}件）")
            time.sleep(2)

        print(f"\n全バッチ完了！新規 {total_added} 件を網羅年表に追加しました（総数 {len(vault_logs)} 件）。")

    # --- STEP 2: 発動条件チェック（単体テーマ OR 全テーマ合算の串刺し） ---
    pending = [x for x in vault_logs if not x.get("analyzed", False) and int(x.get("score", 0)) >= 3]
    if not pending:
        print("深掘り対象の未消化ニュース（3点以上）はありません。")
        print(f"[SUMMARY] 新規年表:+{total_added}件 / 記事生成:0件 / 特選ラジオ:0件")
        return

    by_theme = {}
    for x in pending:
        by_theme.setdefault(x["theme"], []).append(x)

    best_theme, best_items = max(
        by_theme.items(),
        key=lambda kv: (max(int(i["score"]) for i in kv[1]), sum(int(i["score"]) for i in kv[1])),
    )
    max_score = max(int(x["score"]) for x in best_items)
    theme_total_score = sum(int(x["score"]) for x in best_items)
    all_total_score = sum(int(x["score"]) for x in pending)

    print(
        f"\n最注目テーマ: [{best_theme}] 合計 {theme_total_score}点（最高単発 {max_score}点） / 全テーマ合算: {all_total_score}点"
    )

    if max_score >= 8 or theme_total_score >= 15:
        target_theme = best_theme
        top_items = sorted(best_items, key=lambda x: int(x["score"]), reverse=True)[:5]
        mode_desc = f"単体テーマ深掘り（{target_theme}）"
    elif all_total_score >= CROSS_THRESHOLD:
        target_theme = "クロス分析"
        top_items = sorted(pending, key=lambda x: int(x["score"]), reverse=True)[:5]
        mode_desc = "全テーマ合算・串刺しクロス分析"
    else:
        print(
            f"発動条件（単発8点以上 / テーマ15点以上 / 全合算{CROSS_THRESHOLD}点以上）に未達のためスキップします。"
        )
        print(f"[SUMMARY] 新規年表:+{total_added}件 / 記事生成:0件 / 特選ラジオ:0件")
        return

    print(f"発動条件クリア！【{mode_desc}】の記事を生成中（第1段階：記事本文）...")
    recent_titles = get_recent_article_titles(15)
    recent_titles_text = "\n".join(recent_titles) if recent_titles else "（なし）"

    article_prompt = f"""
あなたは「labo」の編集長です。以下のMASTER OS（特に最上部の最新タイムライン上書きパッチと文体ルール）を厳守し、渡されたニュースを繋げて「深掘り記事」を作成してください。

【MASTER OS】
{master_os}

【今回のモード】
{mode_desc}

【今回扱うニュース】
{json.dumps(top_items, ensure_ascii=False)}

【直近の記事タイトル一覧（同じ切り口・同じオチの使い回し厳禁）】
{recent_titles_text}

【記事の構成ルール】
1. 展開順：「事実の整理」→「なぜこうなっている？（裏構造）」→「他テーマ・地政学・国内への影響」→「今後の分岐点・リスク」→「こうなったら / ならなかったら」の5部構成。
2. 事実厳守・誇張禁止（最重要）：一次ソースに記載された規模・時期・範囲（一部変更か全面転換か、実証か量産か等）を誇張・断定しないこと。根拠となる一次ソースに記載のない別地域や別プロジェクト（南鳥島レアアースや九州精錬ハブ等）を、推測で勝手に連結して断定しないこと。
3. 横串のルール：全部乗せ（金太郎飴化）は厳禁。一次ソースと明確な接点がある切り口だけを**1〜2個**厳選して繋げること。記事本文の中に「MASTER OS」「OSの死角」などの内部用語は書かないこと（OSとのズレ検知は別バッチで行う）。
4. 日本語記事は1,300〜1,600字程度（noteへそのまま転用できる自然な文体）。「3大テーマ」という内輪表現は使わず、「核融合・レアアース・全固体電池」「日本の次世代インフラ」「エネルギー・資源・電池」など読者に伝わる自然な言葉に言い換えること。

【特選ラジオ（Podcast）採点ルール】
- 出来上がった記事の面白さ・深さを `podcast_score`（1〜10点）で採点する（7点以上でラジオ台本を別途生成する）。
  - 1〜6点：当たり障りのないニュース解説・既出の繰り返し・情報密度が薄い回。
  - 7〜10点（確定トリガー）：以下のいずれかに該当し、運転中に耳で聴く価値がある回。
    1. 構造的な転換点（国家予算・規制・量産・地政学の潮目が変わる動き）がある
    2. MASTER OSの前提との明確なズレや予想外の死角が刺さっている
    3. クロス分析、または個別テーマ（核融合・南鳥島レアアース・全固体電池・AI開発等）の深掘りとして強い納得感・学びがある

【重複・焼き直し厳禁ルール（最優先）】
- 「直近の記事タイトル一覧」と今回扱うニュースを厳密に比較すること。
- すでに記事化済みの同一案件（別メディアの報道・わずかな続報・同じ予算額やロードマップの焼き直し）であれば、絶対に新規記事を書かず `"is_duplicate": true` と `"duplicate_reason"` だけを返すこと。
- 本当に新しい事実・明確な進展がある場合のみ `"is_duplicate": false` として記事を作成すること。

【出力JSONスキーマ】
{{
  "is_duplicate": false,
  "duplicate_reason": "重複時のみ理由を1行で記載（新規なら空文字）",
  "slug": "英数字とハイフンの短いスラッグ（例: battery-solid-state-update）",
  "theme": "{target_theme}",
  "title_ja": "日本語タイトル",
  "title_en": "English Title",
  "body_ja": "日本語記事本文（Markdown）",
  "body_en": "English article body (Markdown)",
  "podcast_score": 7,
  "x_post_ja": "X投稿用テキスト（120字以内、要点＋要約）"
}}
"""
    article = call_gemini_json(api_key, article_prompt)
    if article.get("is_duplicate"):
        reason = article.get("duplicate_reason", "直近記事と同一案件")
        print(f"[SKIP] 重複案件のため新規記事生成を中止: {reason}")
        used_urls = {x.get("url") for x in top_items}
        for x in vault_logs:
            if not x.get("analyzed", False) and x.get("url") in used_urls:
                x["analyzed"] = True
                x["article_slug"] = "skipped_duplicate"
        save_vault(vault_logs)
        print(f"[SUMMARY] 新規年表:+{total_added}件 / 記事生成:0件(重複スキップ) / 特選ラジオ:0件")
        return
    today = datetime.now().strftime("%Y-%m-%d")
    source_dates = [x.get("date", "") for x in top_items if re.match(r"^\d{4}-\d{2}-\d{2}$", x.get("date", ""))]
    article_date = max(source_dates) if source_dates else today
    slug = re.sub(r"[^a-zA-Z0-9\-]", "", article.get("slug", "update")) or "update"
    article["date"] = article_date
    article["source_urls"] = [x["url"] for x in top_items if x.get("url")]

    p_score = int(article.get("podcast_score") or 0)
    article["podcast_score"] = p_score
    article["audio_script_ja"] = ""

    # --- STEP 3: 第2段階API（7点以上のみ可変長ラジオ台本を専用生成） ---
    if p_score >= PODCAST_MIN_SCORE:
        print(f"Podcast評価 {p_score}点（閾値{PODCAST_MIN_SCORE}点クリア）！第2段階：可変長ラジオ台本を生成中...")
        time.sleep(5)
        radio_prompt = f"""
あなたは「labo」のパーソナリティです。以下の記事をもとに、車の運転中に耳だけで聴いて面白い1人語りラジオ台本を作成してください。

【MASTER OS（文体・視点の基準）】
{master_os[:3500]}

【元記事タイトル】
{article.get("title_ja", "")}

【元記事本文】
{article.get("body_ja", "")}

【可変長・密度ルール（水増し厳禁）】
- 5分固定にはせず、元記事の情報密度と重さに合わせて最適な長さを自律的に選ぶこと。
  - サクッと回（約3分 / 1,000〜1,400字）：論点が明快でスパッと刺さる単発・速報系
  - 標準回（約4〜5分 / 1,500〜2,400字）：背景構造と足元への影響を丁寧に解き明かす通常深掘り
  - じっくり回（約6〜8分 / 2,500〜3,500字）：複数テーマの串刺しや歴史的転換点など、削ると惜しい超濃厚回
- 水増し・引き延ばし・同じ結論の繰り返しは絶対にしない。

【音声読み上げ（TTS）厳守ルール】
- マークダウン記号（#、*、-、**、``` など）やURLは一切禁止。
- 句点「。」と段落ごとの改行は必ず入れる（読み上げの間を作るため）。
- 「3大テーマ」という内輪表現は使わず、「核融合・レアアース・全固体電池」「日本の次世代インフラ」など耳で聞いて自然な言葉にする。
- 冒頭の挨拶（こんにちは等）や締めの挨拶は入れず、そのまま本題から始めて本題で終える。

【出力JSONスキーマ】
{{
  "audio_script_ja": "ラジオ台本本文（マークダウン記号禁止・句点と改行必須）"
}}
"""
        radio_res = call_gemini_json(api_key, radio_prompt)
        article["audio_script_ja"] = str(radio_res.get("audio_script_ja") or "").strip()

    out_path = ARTICLES_DIR / f"{article_date}-{slug}.json"
    out_path.write_text(json.dumps(article, ensure_ascii=False, indent=2), encoding="utf-8")

    # 実際に記事へ使った上位ニュース（top_items）のみ消化済みにする
    used_urls = {x.get("url") for x in top_items}
    for x in vault_logs:
        if not x.get("analyzed", False) and x.get("url") in used_urls:
            x["analyzed"] = True
            x["article_slug"] = f"{article_date}-{slug}"
    save_vault(vault_logs)

    has_audio = 1 if article.get("audio_script_ja", "").strip() else 0
    print(f"\n記事生成完了！保存先: {out_path}")
    print(f"タイトル: {article['title_ja']} (Podcast評価: {p_score}点 / 音声化: {'あり' if has_audio else 'なし'})")
    print(f"[SUMMARY] 新規年表:+{total_added}件 / 記事生成:1件 / 特選ラジオ:{has_audio}件")


if __name__ == "__main__":
    main()
