import datetime
import html
import json
import os
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "radar_candidates.json"
OUT_HTML = BASE_DIR / "public" / "radar" / "index.html"
ENV_PATH = BASE_DIR / ".env"

MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
    "gemini-3.1-flash-lite-preview",
]

# 技術名ではなく「新しい技術が生まれる上流ソース」を監視
RADAR_FEEDS = [
    ("MIT News (Research)", "https://news.mit.edu/rss/research"),
    ("ScienceDaily (Energy)", "https://www.sciencedaily.com/rss/matter_energy/energy_technology.xml"),
    ("ScienceDaily (Materials)", "https://www.sciencedaily.com/rss/matter_energy/materials_science.xml"),
    ("Phys.org (Technology)", "https://phys.org/rss-feed/technology-news/"),
    ("Phys.org (Energy)", "https://phys.org/rss-feed/technology-news/energy-green-tech/"),
    ("ARPA-E (News)", "https://arpa-e.energy.gov/rss.xml"),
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


def fetch_rss_items(limit_per_feed: int = 6) -> list:
    items = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; LaboTechRadar/1.0)"}
    for source_name, url in RADAR_FEEDS:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as res:
                xml_data = res.read()
            root = ET.fromstring(xml_data)
            count = 0
            # RSS 2.0 (<item>) と Atom (<entry>) の両方に対応
            for node in root.findall(".//item") + root.findall(".//{http://www.w3.org/2005/Atom}entry"):
                title = (node.findtext("title") or node.findtext("{http://www.w3.org/2005/Atom}title") or "").strip()
                link = (node.findtext("link") or "").strip()
                if not link:
                    link_el = node.find("{http://www.w3.org/2005/Atom}link")
                    if link_el is not None:
                        link = (link_el.attrib.get("href") or "").strip()
                desc = (
                    node.findtext("description")
                    or node.findtext("{http://www.w3.org/2005/Atom}summary")
                    or ""
                ).strip()
                if title and link:
                    items.append({
                        "source": source_name,
                        "title": title[:200],
                        "url": link,
                        "summary": desc[:400],
                    })
                    count += 1
                    if count >= limit_per_feed:
                        break
            print(f"[OK] {source_name}: {count}件取得")
        except Exception as e:
            print(f"[SKIP] {source_name}: {e}")
    return items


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
                    return json.loads(body["candidates"][0]["content"]["parts"][0]["text"])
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


def build_radar_html(records: list):
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    updated = datetime.date.today().isoformat()
    cards = []
    for r in records[:40]:
        stage = r.get("stage", "研究段階")
        badge_bg = "#1e3a5f" if "研究" in stage else ("#4a3210" if "実証" in stage else "#154734")
        title = html.escape(r.get("title_ja", ""))
        domain = html.escape(r.get("domain", "技術全般"))
        score = html.escape(str(r.get("wonder_score", "-")))
        date = html.escape(r.get("discovered_date", ""))
        source = html.escape(r.get("source", ""))
        url = html.escape(r.get("url", "#"))
        what = html.escape(r.get("what_is_it", ""))
        bottleneck = html.escape(r.get("bottleneck_broken", ""))
        impact = html.escape(r.get("potential_impact", ""))
        japan = html.escape(r.get("japan_connection", ""))

        cards.append(f"""
        <article class="card">
          <div class="meta">
            <span class="badge" style="background:{badge_bg}">{html.escape(stage)}</span>
            <span class="tag">{domain}</span>
            <span class="score">注目度 {score}/10</span>
            <span class="date">{date}</span>
          </div>
          <h2>{title}</h2>
          <p class="lead">{what}</p>
          <dl class="grid">
            <div><dt>壊すボトルネック</dt><dd>{bottleneck}</dd></div>
            <div><dt>実現時の構造変化</dt><dd>{impact}</dd></div>
            <div><dt>日本との接点</dt><dd>{japan}</dd></div>
          </dl>
          <div class="src">一次ソース：<a href="{url}" target="_blank" rel="noopener noreferrer">{source} ↗</a></div>
        </article>""")

    cards_html = "\n".join(cards) if cards else "<p>まだ候補データがありません。</p>"
    page = f"""<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>世界の技術発見レーダー（お試し公開） | つながろ LABO</title>
  <style>
    body {{ margin:0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background:#0f172a; color:#e2e8f0; line-height:1.7; }}
    header {{ background:#020617; border-bottom:1px solid #1e293b; padding:16px 20px; position:sticky; top:0; z-index:10; }}
    .wrap {{ max-width:920px; margin:0 auto; padding:0 16px; }}
    .nav {{ display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; }}
    .nav a {{ color:#38bdf8; text-decoration:none; font-weight:600; }}
    main {{ padding:28px 0 80px; }}
    h1 {{ font-size:1.6rem; margin:0 0 8px; }}
    .desc {{ color:#94a3b8; font-size:0.95rem; margin:0 0 24px; }}
    .card {{ background:#1e293b; border:1px solid #334155; border-radius:12px; padding:20px; margin-bottom:18px; }}
    .meta {{ display:flex; gap:8px; align-items:center; flex-wrap:wrap; font-size:0.82rem; margin-bottom:10px; }}
    .badge {{ color:#fff; padding:2px 10px; border-radius:999px; font-weight:700; }}
    .tag {{ background:#334155; color:#cbd5e1; padding:2px 10px; border-radius:999px; }}
    .score {{ color:#fbbf24; font-weight:700; }}
    .date {{ color:#94a3b8; margin-left:auto; }}
    .card h2 {{ font-size:1.2rem; margin:0 0 8px; color:#f8fafc; }}
    .lead {{ margin:0 0 14px; color:#cbd5e1; }}
    .grid {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:12px; margin:0 0 12px; }}
    .grid div {{ background:#0f172a; padding:12px; border-radius:8px; border:1px solid #1e293b; }}
    dt {{ font-size:0.78rem; color:#38bdf8; font-weight:700; margin-bottom:4px; }}
    dd {{ margin:0; font-size:0.9rem; color:#e2e8f0; }}
    .src {{ font-size:0.85rem; color:#94a3b8; }}
    .src a {{ color:#38bdf8; word-break:break-all; }}
  </style>
</head>
<body>
  <header>
    <div class="wrap nav">
      <strong>📡 世界の技術発見レーダー（Beta）</strong>
      <a href="/">← つながろ LABO トップへ戻る</a>
    </div>
  </header>
  <main class="wrap">
    <h1>まだ有名ではない「次の大きな技術」の種</h1>
    <p class="desc">一般ニュースになる前の海外大学・研究機関・助成情報から、産業構造を変える可能性のある未知の技術を収集・評価しています（最終更新：{updated} / 全{len(records)}件）。※研究段階と商用化段階を明確に分けて掲載しています。</p>
    {cards_html}
  </main>
</body>
</html>
"""
    OUT_HTML.write_text(page, encoding="utf-8")
    print(f"[OK] お試し公開ページ生成完了: {OUT_HTML} ({len(records)}件)")


def main():
    api_key = load_env("GEMINI_API_KEY")
    if not api_key:
        print("[ERROR] GEMINI_API_KEY is not set.")
        sys.exit(1)

    existing = json.loads(DATA_PATH.read_text(encoding="utf-8")) if DATA_PATH.exists() else []
    seen_urls = {x.get("url") for x in existing}

    raw_items = fetch_rss_items(limit_per_feed=6)
    fresh = [x for x in raw_items if x["url"] not in seen_urls][:24]
    if not fresh:
        print("[INFO] 新着候補なし。既存データでHTMLのみ再生成します。")
        build_radar_html(existing)
        return

    today = datetime.date.today().isoformat()
    prompt = f"""あなたは次世代技術の目利きリサーチャーです。本日は {today} です。
以下の海外研究機関・技術系RSSの新着一覧から、まだ日本の一般ニュースでは有名ではないが「なんだこれ？実現したら産業や生活の構造が変わるのでは」と知的好奇心を刺激する技術の種を最大5件厳選し、日本語で構造評価してください。

【厳守ルール】
- 誇張表現（「無限」「100%」「確実」等）は禁止。落ち着いた解説トーンにする。
- 実用化の段階を必ず「研究段階」「実証段階」「商用化初期」の3つに厳密分類し、実験室レベルを商用化と混同しない。
- エネルギー・素材・食料・医療・宇宙・AI・製造業など幅広く拾う（単なるガジェット紹介や薄いPRは除外）。

【新着一覧】
{json.dumps(fresh, ensure_ascii=False)[:14000]}

【出力JSON形式】
{{
  "picks": [
    {{
      "url": "元のURL（完全一致）",
      "source": "元のsource名",
      "title_ja": "日本語タイトル（35字以内・煽り禁止）",
      "domain": "エネルギー | 素材 | 食料 | 医療 | 宇宙 | AI | 製造業",
      "stage": "研究段階 | 実証段階 | 商用化初期",
      "wonder_score": 8,
      "what_is_it": "何を解決しようとしている技術か・従来との違い（2文以内）",
      "bottleneck_broken": "従来のどの物理・コスト制約を壊そうとしているか（1〜2文）",
      "potential_impact": "実現したら産業や生活がどう変わるか（1〜2文）",
      "japan_connection": "日本の研究・企業・産業構造との接点や意味（1〜2文）"
    }}
  ]
}}
"""
    res = call_gemini_json(api_key, prompt)
    picks = res.get("picks") or []
    added = []
    for p in picks:
        if p.get("url") and p["url"] not in seen_urls:
            p["discovered_date"] = today
            added.append(p)
            seen_urls.add(p["url"])

    merged = added + existing
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_PATH.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    build_radar_html(merged)

    print(f"\n=== 本日の発見（新規 {len(added)}件） ===")
    for i, a in enumerate(added, 1):
        print(f"{i}. [{a.get('stage')}] [{a.get('domain')}] ({a.get('wonder_score')}/10) {a.get('title_ja')}")


if __name__ == "__main__":
    main()
