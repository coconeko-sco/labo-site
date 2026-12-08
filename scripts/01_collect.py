import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SOURCES_FILE = BASE_DIR / "config" / "sources.json"
OUTPUT_FILE = BASE_DIR / "data" / "raw_news.json"

MAX_ITEMS_PER_FEED = 8  # 1キーワードあたり取得する最新件数


def build_google_news_rss_url(query: str, lang: str) -> str:
    encoded_q = urllib.parse.quote(query)
    if lang == "ja":
        return f"https://news.google.com/rss/search?q={encoded_q}&hl=ja&gl=JP&ceid=JP:ja"
    return f"https://news.google.com/rss/search?q={encoded_q}&hl=en-US&gl=US&ceid=US:en"


def fetch_rss(url: str) -> list[dict]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; LaboCollector/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=15) as res:
        xml_data = res.read()

    root = ET.fromstring(xml_data)
    items = []
    for item in root.findall(".//item")[:MAX_ITEMS_PER_FEED]:
        title = item.findtext("title", default="").strip()
        link = item.findtext("link", default="").strip()
        pub_date = item.findtext("pubDate", default="").strip()
        source_el = item.find("source")
        source_name = source_el.text.strip() if source_el is not None and source_el.text else ""
        items.append(
            {
                "title": title,
                "link": link,
                "pub_date": pub_date,
                "source": source_name,
            }
        )
    return items


def main():
    with open(SOURCES_FILE, "r", encoding="utf-8") as f:
        sources = json.load(f)

    all_news = []
    seen_titles = set()

    for src in sources:
        theme = src["theme"]
        lang = src["lang"]
        query = src["query"]
        url = build_google_news_rss_url(query, lang)
        print(f"取得中: [{theme} / {lang}] {query}")

        try:
            items = fetch_rss(url)
            for it in items:
                if it["title"] in seen_titles:
                    continue
                seen_titles.add(it["title"])
                all_news.append(
                    {
                        "theme": theme,
                        "lang": lang,
                        "title": it["title"],
                        "link": it["link"],
                        "pub_date": it["pub_date"],
                        "source": it["source"],
                    }
                )
        except Exception as e:
            print(f"  エラー: {e}")

    payload = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "count": len(all_news),
        "items": all_news,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"\n完了: {len(all_news)} 件を {OUTPUT_FILE} に保存しました。")


if __name__ == "__main__":
    main()
