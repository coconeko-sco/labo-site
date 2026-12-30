import json
from datetime import datetime, timezone, timedelta
from google.oauth2 import service_account
from googleapiclient.discovery import build

KEY_PATH = "credentials/ga_sc_key.json"
SCOPES = ["https://www.googleapis.com/auth/webmasters.readonly"]

# 取得対象3サイト（page_prefixを指定するとそのURL配下だけで分離集計）
SITES = [
    {
        "name": "tsunagaro-portal",
        "site_url": "sc-domain:tsunagaro-portal.com",
        "page_prefix": "https://tsunagaro-portal.com/",
    },
    {
        "name": "tsunagaro-labo",
        "site_url": "sc-domain:tsunagaro-portal.com",
        "page_prefix": "https://labo.tsunagaro-portal.com/",
    },
    {
        "name": "rewire-lab",
        "site_url": "sc-domain:rewire-lab.com",
        "page_prefix": None,
    },
]

def build_filter_groups(page_prefix):
    if not page_prefix:
        return None
    return [
        {
            "filters": [
                {
                    "dimension": "page",
                    "operator": "contains",
                    "expression": page_prefix,
                }
            ]
        }
    ]

def query_gsc(service, site_url, start_date, end_date, dimensions=None, page_prefix=None, row_limit=20):
    body = {
        "startDate": start_date,
        "endDate": end_date,
        "rowLimit": row_limit,
    }
    if dimensions:
        body["dimensions"] = dimensions
    fg = build_filter_groups(page_prefix)
    if fg:
        body["dimensionFilterGroups"] = fg

    res = service.searchanalytics().query(siteUrl=site_url, body=body).execute()
    return res.get("rows", [])

def fetch_site_gsc(service, site_url, page_prefix, start_date, end_date):
    # 1. 全体サマリー
    rows_sum = query_gsc(service, site_url, start_date, end_date, dimensions=None, page_prefix=page_prefix, row_limit=1)
    if rows_sum:
        r = rows_sum[0]
        summary = {
            "clicks": int(r.get("clicks", 0)),
            "impressions": int(r.get("impressions", 0)),
            "ctr_pct": round(r.get("ctr", 0) * 100, 2),
            "avg_position": round(r.get("position", 0), 1),
        }
    else:
        summary = {"clicks": 0, "impressions": 0, "ctr_pct": 0.0, "avg_position": 0.0}

    # 2. 検索クエリ上位20件
    rows_q = query_gsc(service, site_url, start_date, end_date, dimensions=["query"], page_prefix=page_prefix, row_limit=20)
    top_queries = [
        {
            "query": r["keys"][0],
            "clicks": int(r.get("clicks", 0)),
            "impressions": int(r.get("impressions", 0)),
            "ctr_pct": round(r.get("ctr", 0) * 100, 2),
            "position": round(r.get("position", 0), 1),
        }
        for r in rows_q
    ]

    # 3. ページ別上位20件
    rows_p = query_gsc(service, site_url, start_date, end_date, dimensions=["page"], page_prefix=page_prefix, row_limit=20)
    top_pages = [
        {
            "page": r["keys"][0],
            "clicks": int(r.get("clicks", 0)),
            "impressions": int(r.get("impressions", 0)),
            "ctr_pct": round(r.get("ctr", 0) * 100, 2),
            "position": round(r.get("position", 0), 1),
        }
        for r in rows_p
    ]

    return {
        "site_url": site_url,
        "page_prefix": page_prefix or "all",
        "summary_28d": summary,
        "top_queries_28d": top_queries,
        "top_pages_28d": top_pages,
    }

def main():
    creds = service_account.Credentials.from_service_account_file(KEY_PATH, scopes=SCOPES)
    service = build("searchconsole", "v1", credentials=creds)

    jst = timezone(timedelta(hours=9))
    now = datetime.now(jst)
    end_dt = (now - timedelta(days=2)).date()
    start_dt = end_dt - timedelta(days=27)
    start_str, end_str = start_dt.isoformat(), end_dt.isoformat()

    output = {
        "fetched_at": now.isoformat(),
        "date_range": {"start": start_str, "end": end_str},
        "sites": {},
    }

    print(f"=== Search Console 3サイト一括レポート（{start_str} 〜 {end_str}） ===")
    for site in SITES:
        data = fetch_site_gsc(service, site["site_url"], site["page_prefix"], start_str, end_str)
        output["sites"][site["name"]] = data

        s = data["summary_28d"]
        print(
            f"\n■ {site['name']} ({site['page_prefix'] or 'all'})\n"
            f"  クリック: {s['clicks']} / 表示回数: {s['impressions']} / "
            f"CTR: {s['ctr_pct']}% / 平均順位: {s['avg_position']}位"
        )
        if data["top_queries_28d"]:
            top_q = data["top_queries_28d"][0]
            print(f"  検索ワード1位: 「{top_q['query']}」 (クリック {top_q['clicks']} / 表示 {top_q['impressions']} / {top_q['position']}位)")

    out_path = "data/gsc_latest.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"\n保存完了: {out_path}")

if __name__ == "__main__":
    main()
