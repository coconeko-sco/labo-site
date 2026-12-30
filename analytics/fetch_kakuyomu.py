import json
import re
import urllib.request
from datetime import datetime, timezone, timedelta

USERS = ["yuppa-"]  # 複数アカウントを増やすときはここに追加
HEADERS = {"User-Agent": "Mozilla/5.0"}

def fetch_next_data(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as res:
        html = res.read().decode("utf-8", errors="ignore")
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
    if not m:
        return {}
    return json.loads(m.group(1))

def fetch_kakuyomu_user(username):
    data = fetch_next_data(f"https://kakuyomu.jp/users/{username}/works")
    apollo = data.get("props", {}).get("pageProps", {}).get("__APOLLO_STATE__", {})

    user_info = {}
    works = []

    for key, val in apollo.items():
        if not isinstance(val, dict):
            continue
        if key.startswith("User:") and val.get("name") == username:
            user_info = {
                "activity_name": val.get("activityName", username),
                "followers": val.get("totalFollowerCount") or val.get("followersCount") or 0,
            }
        elif key.startswith("Work:") and val.get("title"):
            works.append({
                "id": val.get("id", ""),
                "title": val.get("title", ""),
                "pv": val.get("totalReadCount", 0),
                "stars": val.get("totalReviewPoint", 0),
                "followers": val.get("totalFollowers", 0),
                "episodes": val.get("publicEpisodeCount") or val.get("totalPublicEpisodeCount") or 0,
                "url": f"https://kakuyomu.jp/works/{val.get('id', '')}",
            })

    works.sort(key=lambda x: x["pv"], reverse=True)
    return {
        "activity_name": user_info.get("activity_name", username),
        "user_followers": user_info.get("followers", 0),
        "total_pv": sum(w["pv"] for w in works),
        "total_stars": sum(w["stars"] for w in works),
        "total_work_followers": sum(w["followers"] for w in works),
        "works": works,
    }

def main():
    jst = timezone(timedelta(hours=9))
    output = {"fetched_at": datetime.now(jst).isoformat(), "users": {}}

    print("=== カクヨム レポート ===")
    for u in USERS:
        data = fetch_kakuyomu_user(u)
        output["users"][u] = data
        print(
            f"\n■ {data['activity_name']} (@{u})\n"
            f"  累計PV: {data['total_pv']} / ★合計: {data['total_stars']} / 作品フォロー合計: {data['total_work_followers']}"
        )
        for w in data["works"]:
            print(f"  - 「{w['title']}」: {w['pv']} PV / ★{w['stars']} / フォロー {w['followers']}")

    out_path = "data/kakuyomu_latest.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"\n保存完了: {out_path}")

if __name__ == "__main__":
    main()
