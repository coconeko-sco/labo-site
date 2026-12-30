import json
import urllib.request
from datetime import datetime, timezone, timedelta

USERS = ["monyoriita"]  # 複数アカウントを増やすときはここに追加
HEADERS = {"User-Agent": "Mozilla/5.0"}

def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as res:
        return json.loads(res.read().decode("utf-8"))

def fetch_note_user(username):
    profile_raw = fetch_json(f"https://note.com/api/v2/creators/{username}")
    d = profile_raw.get("data", {})

    articles = []
    page = 1
    while page <= 10:  # 最大10ページまで巡回
        c_raw = fetch_json(f"https://note.com/api/v2/creators/{username}/contents?kind=note&page={page}")
        cd = c_raw.get("data", {})
        contents = cd.get("contents", [])
        for item in contents:
            articles.append({
                "title": item.get("name", ""),
                "likes": item.get("likeCount", 0),
                "published_at": item.get("publishAt", ""),
                "url": item.get("noteUrl") or f"https://note.com/{username}/n/{item.get('key', '')}",
            })
        if cd.get("isLastPage", True) or not contents:
            break
        page += 1

    total_likes = sum(a["likes"] for a in articles)
    top_articles = sorted(articles, key=lambda x: x["likes"], reverse=True)[:15]

    return {
        "nickname": d.get("nickname", username),
        "followers": d.get("followerCount", 0),
        "following": d.get("followingCount", 0),
        "note_count": d.get("noteCount", len(articles)),
        "total_likes": total_likes,
        "top_articles": top_articles,
    }

def main():
    jst = timezone(timedelta(hours=9))
    output = {"fetched_at": datetime.now(jst).isoformat(), "users": {}}

    print("=== note レポート ===")
    for u in USERS:
        data = fetch_note_user(u)
        output["users"][u] = data
        print(
            f"\n■ {data['nickname']} (@{u})\n"
            f"  フォロワー: {data['followers']} / 記事数: {data['note_count']} / 総スキ数: {data['total_likes']}"
        )
        if data["top_articles"]:
            top = data["top_articles"][0]
            print(f"  スキ1位: 「{top['title']}」 ({top['likes']} スキ)")

    out_path = "data/note_latest.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"\n保存完了: {out_path}")

if __name__ == "__main__":
    main()
