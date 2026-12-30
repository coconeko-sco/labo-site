import json
import os
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    RunReportRequest,
    DateRange,
    Dimension,
    Metric,
    OrderBy,
    FilterExpression,
    Filter,
)

load_dotenv()
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = "credentials/ga_sc_key.json"

# 取得対象3サイト（hostnameを指定するとそのドメインだけで分離集計）
SITES = [
    {
        "name": "tsunagaro-portal",
        "property_id": os.getenv("GA4_PROPERTY_ID"),
        "hostname": "tsunagaro-portal.com",
    },
    {
        "name": "tsunagaro-labo",
        "property_id": os.getenv("GA4_PROPERTY_ID"),
        "hostname": "labo.tsunagaro-portal.com",
    },
    {
        "name": "rewire-lab",
        "property_id": os.getenv("GA4_PROPERTY_ID_REWIRE"),
        "hostname": None,  # 単独プロパティなのでフィルタなし
    },
]

def build_host_filter(hostname):
    if not hostname:
        return None
    return FilterExpression(
        filter=Filter(
            field_name="hostName",
            string_filter=Filter.StringFilter(
                match_type=Filter.StringFilter.MatchType.EXACT,
                value=hostname,
            ),
        )
    )

def fetch_site_ga4(client, property_id, hostname=None, days="28daysAgo"):
    prop = f"properties/{property_id}"
    date_range = [DateRange(start_date=days, end_date="today")]
    dim_filter = build_host_filter(hostname)

    # 1. 全体サマリー（過去28日）
    res_summary = client.run_report(RunReportRequest(
        property=prop,
        date_ranges=date_range,
        dimension_filter=dim_filter,
        metrics=[
            Metric(name="activeUsers"),
            Metric(name="newUsers"),
            Metric(name="sessions"),
            Metric(name="screenPageViews"),
            Metric(name="eventCount"),
            Metric(name="userEngagementDuration"),
        ],
    ))
    summary = {}
    if res_summary.rows:
        vals = [v.value for v in res_summary.rows[0].metric_values]
        users = int(vals[0]) or 1
        summary = {
            "active_users": int(vals[0]),
            "new_users": int(vals[1]),
            "sessions": int(vals[2]),
            "page_views": int(vals[3]),
            "events": int(vals[4]),
            "avg_engagement_sec": round(float(vals[5]) / users, 1),
        }

    # 2. 日別推移（直近7日）
    res_daily = client.run_report(RunReportRequest(
        property=prop,
        date_ranges=[DateRange(start_date="7daysAgo", end_date="today")],
        dimension_filter=dim_filter,
        dimensions=[Dimension(name="date")],
        metrics=[Metric(name="activeUsers"), Metric(name="screenPageViews")],
        order_bys=[OrderBy(dimension=OrderBy.DimensionOrderBy(dimension_name="date"))],
    ))
    daily_7d = [
        {
            "date": r.dimension_values[0].value,
            "users": int(r.metric_values[0].value),
            "pv": int(r.metric_values[1].value),
        }
        for r in res_daily.rows
    ]

    # 3. 流入チャネル別（過去28日）
    res_ch = client.run_report(RunReportRequest(
        property=prop,
        date_ranges=date_range,
        dimension_filter=dim_filter,
        dimensions=[Dimension(name="sessionDefaultChannelGroup")],
        metrics=[Metric(name="sessions"), Metric(name="activeUsers")],
        order_bys=[OrderBy(metric=OrderBy.MetricOrderBy(metric_name="sessions"), desc=True)],
    ))
    channels = [
        {
            "channel": r.dimension_values[0].value,
            "sessions": int(r.metric_values[0].value),
            "users": int(r.metric_values[1].value),
        }
        for r in res_ch.rows
    ]

    # 4. 上位ページ（過去28日・上位15件）
    res_pages = client.run_report(RunReportRequest(
        property=prop,
        date_ranges=date_range,
        dimension_filter=dim_filter,
        dimensions=[Dimension(name="pagePath"), Dimension(name="pageTitle")],
        metrics=[Metric(name="screenPageViews"), Metric(name="activeUsers")],
        order_bys=[OrderBy(metric=OrderBy.MetricOrderBy(metric_name="screenPageViews"), desc=True)],
        limit=15,
    ))
    top_pages = [
        {
            "path": r.dimension_values[0].value,
            "title": r.dimension_values[1].value,
            "pv": int(r.metric_values[0].value),
            "users": int(r.metric_values[1].value),
        }
        for r in res_pages.rows
    ]

    return {
        "property_id": property_id,
        "hostname": hostname or "all",
        "summary_28d": summary,
        "daily_7d": daily_7d,
        "channels_28d": channels,
        "top_pages_28d": top_pages,
    }

def main():
    client = BetaAnalyticsDataClient()
    jst = timezone(timedelta(hours=9))
    output = {
        "fetched_at": datetime.now(jst).isoformat(),
        "sites": {},
    }

    print("=== GA4 3サイト一括レポート（過去28日） ===")
    for site in SITES:
        pid = site["property_id"]
        if not pid:
            print(f"[SKIP] {site['name']}: プロパティID未設定")
            continue
        data = fetch_site_ga4(client, pid, site["hostname"])
        output["sites"][site["name"]] = data

        s = data["summary_28d"]
        print(
            f"\n■ {site['name']} ({site['hostname'] or 'all'})\n"
            f"  ユーザー: {s.get('active_users', 0)} (新規 {s.get('new_users', 0)}) / "
            f"PV: {s.get('page_views', 0)} / セッション: {s.get('sessions', 0)} / "
            f"平均滞在: {s.get('avg_engagement_sec', 0)}秒"
        )
        if data["top_pages_28d"]:
            top = data["top_pages_28d"][0]
            print(f"  人気1位: {top['path']} ({top['pv']} PV)")

    out_path = "data/ga4_latest.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"\n保存完了: {out_path}")

if __name__ == "__main__":
    main()
