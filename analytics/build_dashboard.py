import html
import json
import os
from datetime import datetime, timezone, timedelta

DATA_DIR = "data"

SITE_URLS = {
    "tsunagaro-portal": "https://tsunagaro-portal.com/",
    "tsunagaro-labo": "https://labo.tsunagaro-portal.com/",
    "rewire-lab": "https://rewire-lab.com/",
}

OUT_HTML = "../public/hub-8f3k9x2m/index.html"
OUT_LINE = "data/line_summary.txt"
DASHBOARD_URL = os.getenv("DASHBOARD_URL", "https://labo.tsunagaro-portal.com/hub-8f3k9x2m/")

def load_json(filename):
    path = os.path.join(DATA_DIR, filename)
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def esc(val):
    return html.escape(str(val))

def fmt_delta(val):
    if val is None:
        return ""
    if val > 0:
        return f' <span class="delta up">+{val}</span>'
    if val < 0:
        return f' <span class="delta down">{val}</span>'
    return ' <span class="delta flat">±0</span>'

def render_table(headers, rows):
    if not rows:
        return '<p class="empty">データがありません</p>'
    th = "".join(f"<th>{esc(h)}</th>" for h in headers)
    trs = []
    for row in rows:
        tds = "".join(f"<td>{cell}</td>" for cell in row)
        trs.append(f"<tr>{tds}</tr>")
    return f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'

def render_daily_bars(daily_7d):
    if not daily_7d:
        return '<p class="empty">データがありません</p>'
    max_pv = max((d.get("pv", 0) for d in daily_7d), default=1) or 1
    bars = []
    for d in daily_7d:
        dt = d.get("date", "")
        label = f"{dt[4:6]}/{dt[6:8]}" if len(dt) == 8 else dt
        pv = d.get("pv", 0)
        users = d.get("users", 0)
        pct = max(int((pv / max_pv) * 100), 2) if pv > 0 else 0
        bars.append(
            f'<div class="bar-row">'
            f'<span class="bar-date">{esc(label)}</span>'
            f'<div class="bar-track"><div class="bar-fill" style="width:{pct}%"></div></div>'
            f'<span class="bar-val">{pv} PV / {users}人</span>'
            f'</div>'
        )
    return f'<div class="bars">{"".join(bars)}</div>'

def render_web_site_tab(site_key, display_name, ga4_sites, gsc_sites, diff_web):
    ga = ga4_sites.get(site_key, {})
    gsc = gsc_sites.get(site_key, {})
    gs = ga.get("summary_28d", {})
    ss = gsc.get("summary_28d", {})
    dw = (diff_web or {}).get(site_key, {})

    cards = f"""
    <div class="cards">
      <div class="card"><div class="label">GA4 ユーザー (28日)</div><div class="val">{gs.get('active_users', 0)}{fmt_delta(dw.get('users'))}</div><div class="sub">新規 {gs.get('new_users', 0)}</div></div>
      <div class="card"><div class="label">GA4 PV (28日)</div><div class="val">{gs.get('page_views', 0)}{fmt_delta(dw.get('pv'))}</div><div class="sub">セッション {gs.get('sessions', 0)}</div></div>
      <div class="card"><div class="label">平均滞在時間</div><div class="val">{gs.get('avg_engagement_sec', 0)}秒</div><div class="sub">イベント {gs.get('events', 0)}</div></div>
      <div class="card"><div class="label">GSC クリック (28日)</div><div class="val">{ss.get('clicks', 0)}{fmt_delta(dw.get('clicks'))}</div><div class="sub">表示 {ss.get('impressions', 0)}{fmt_delta(dw.get('impressions'))} / CTR {ss.get('ctr_pct', 0)}%</div></div>
      <div class="card"><div class="label">GSC 平均順位</div><div class="val">{ss.get('avg_position', 0)}位</div><div class="sub">2日前までの28日</div></div>
    </div>
    """

    daily_html = render_daily_bars(ga.get("daily_7d", []))
    ch_rows = [[esc(c["channel"]), str(c["sessions"]), str(c["users"])] for c in ga.get("channels_28d", [])]
    page_rows = [
        [f'<code>{esc(p["path"])}</code><div class="sub-title">{esc(p["title"])}</div>', str(p["pv"]), str(p["users"])]
        for p in ga.get("top_pages_28d", [])
    ]
    q_rows = [
        [esc(q["query"]), str(q["clicks"]), str(q["impressions"]), f'{q["ctr_pct"]}%', f'{q["position"]}位']
        for q in gsc.get("top_queries_28d", [])
    ]
    gp_rows = [
        [f'<code>{esc(p["page"])}</code>', str(p["clicks"]), str(p["impressions"]), f'{p["position"]}位']
        for p in gsc.get("top_pages_28d", [])
    ]

    return f"""
    <section class="panel" id="tab-{esc(site_key)}">
      <h2><a href="{esc(SITE_URLS.get(site_key, '#'))}" target="_blank" rel="noopener">{esc(display_name)} ↗</a></h2>
      {cards}
      <div class="grid-2">
        <div class="box"><h3>直近7日間の推移 (GA4)</h3>{daily_html}</div>
        <div class="box"><h3>流入チャネル (GA4 / 28日)</h3>{render_table(["チャネル", "セッション", "ユーザー"], ch_rows)}</div>
      </div>
      <div class="box"><h3>人気ページ 上位15 (GA4 / 28日)</h3>{render_table(["ページ", "PV", "ユーザー"], page_rows)}</div>
      <div class="grid-2">
        <div class="box"><h3>検索クエリ 上位20 (GSC / 28日)</h3>{render_table(["検索クエリ", "クリック", "表示", "CTR", "順位"], q_rows)}</div>
        <div class="box"><h3>検索流入ページ 上位20 (GSC / 28日)</h3>{render_table(["URL", "クリック", "表示", "順位"], gp_rows)}</div>
      </div>
    </section>
    """

def render_note_tab(note_data, diff_note):
    users = note_data.get("users", {})
    dn = diff_note or {}
    blocks = []
    for uname, u in users.items():
        cards = f"""
        <div class="cards">
          <div class="card"><div class="label">フォロワー</div><div class="val">{u.get('followers', 0)}{fmt_delta(dn.get('followers'))}</div></div>
          <div class="card"><div class="label">記事数</div><div class="val">{u.get('note_count', 0)}{fmt_delta(dn.get('note_count'))}</div></div>
          <div class="card"><div class="label">総スキ数</div><div class="val">{u.get('total_likes', 0)}{fmt_delta(dn.get('total_likes'))}</div></div>
        </div>
        """
        rows = [
            [f'<a href="{esc(a["url"])}" target="_blank" rel="noopener">{esc(a["title"])}</a>', str(a["likes"]), esc(a["published_at"][:10])]
            for a in u.get("top_articles", [])
        ]
        blocks.append(f'<h2>note: {esc(u.get("nickname", uname))} (@{esc(uname)})</h2>{cards}<div class="box"><h3>スキ数 上位記事</h3>{render_table(["タイトル", "スキ", "公開日"], rows)}</div>')
    return f'<section class="panel" id="tab-note">{"".join(blocks) or "<p>データなし</p>"}</section>'

def render_kakuyomu_tab(kaku_data, diff_kaku):
    users = kaku_data.get("users", {})
    dk = diff_kaku or {}
    blocks = []
    for uname, u in users.items():
        cards = f"""
        <div class="cards">
          <div class="card"><div class="label">累計PV</div><div class="val">{u.get('total_pv', 0)}{fmt_delta(dk.get('total_pv'))}</div></div>
          <div class="card"><div class="label">★合計</div><div class="val">{u.get('total_stars', 0)}{fmt_delta(dk.get('total_stars'))}</div></div>
          <div class="card"><div class="label">作品フォロー合計</div><div class="val">{u.get('total_work_followers', 0)}{fmt_delta(dk.get('total_work_followers'))}</div></div>
        </div>
        """
        rows = [
            [f'<a href="{esc(w["url"])}" target="_blank" rel="noopener">{esc(w["title"])}</a>', str(w["pv"]), f'★{w["stars"]}', str(w["followers"]), str(w["episodes"])]
            for w in u.get("works", [])
        ]
        blocks.append(f'<h2>カクヨム: {esc(u.get("activity_name", uname))} (@{esc(uname)})</h2>{cards}<div class="box"><h3>作品一覧</h3>{render_table(["作品名", "PV", "★", "フォロー", "話数"], rows)}</div>')
    return f'<section class="panel" id="tab-kakuyomu">{"".join(blocks) or "<p>データなし</p>"}</section>'

def main():
    ga4 = load_json("ga4_latest.json")
    gsc = load_json("gsc_latest.json")
    note = load_json("note_latest.json")
    kaku = load_json("kakuyomu_latest.json")
    diff_data = load_json("diff_latest.json")
    audit_data = load_json("ai_audit_latest.json")

    ga4_sites = ga4.get("sites", {})
    gsc_sites = gsc.get("sites", {})
    diff = diff_data.get("diff") or {}
    compared_with = diff_data.get("compared_with")
    diff_badge_note = f"前回比較: {compared_with}" if compared_with else "初回記録（次回から前日比表示）"

    jst = timezone(timedelta(hours=9))
    now = datetime.now(jst)
    updated_str = now.strftime("%Y-%m-%d %H:%M JST")
    date_short = now.strftime("%m/%d")

    # --- 1. 完全無害なLINE用サマリー ---
    def ga_line(key, label):
        gs = ga4_sites.get(key, {}).get("summary_28d", {})
        ss = gsc_sites.get(key, {}).get("summary_28d", {})
        return f"・{label}: {gs.get('active_users', 0)}人 / {gs.get('page_views', 0)}PV (検索 {ss.get('clicks', 0)}cl / {ss.get('impressions', 0)}imp)"

    note_u = next(iter(note.get("users", {}).values()), {})
    kaku_u = next(iter(kaku.get("users", {}).values()), {})

    line_lines = [
        f"📊 デイリー集計 ({date_short})",
        ga_line("tsunagaro-portal", "ポータル"),
        ga_line("tsunagaro-labo", "ラボ"),
        ga_line("rewire-lab", "RW"),
        f"・note: {note_u.get('followers', 0)}人 / {note_u.get('total_likes', 0)}スキ ({note_u.get('note_count', 0)}記事)",
        f"・カクヨム: {kaku_u.get('total_pv', 0)}PV / ★{kaku_u.get('total_stars', 0)}",
        "",
        f"詳細 👉 {DASHBOARD_URL}",
    ]
    with open(OUT_LINE, "w", encoding="utf-8") as f:
        f.write("\n".join(line_lines) + "\n")

    # --- 2. Gemini監査パネル ---
    if audit_data.get("report"):
        audit_body = f'<div class="audit-text">{esc(audit_data["report"])}</div><div class="sub-title">Model: {esc(audit_data.get("model", ""))}</div>'
    else:
        audit_body = f'<p class="empty">AI監査未生成: {esc(audit_data.get("error", "audit_with_gemini.py 未実行"))}</p>'

    # --- 3. 全体サマリータブ ---
    diff_web = diff.get("web") or {}
    diff_note = diff.get("note") or {}
    diff_kaku = diff.get("kakuyomu") or {}

    overview_rows = []
    for key, label in [("tsunagaro-portal", "つながろポータル"), ("tsunagaro-labo", "つながろラボ"), ("rewire-lab", "RW")]:
        gs = ga4_sites.get(key, {}).get("summary_28d", {})
        ss = gsc_sites.get(key, {}).get("summary_28d", {})
        dw = diff_web.get(key, {})
        overview_rows.append([
            f'<strong><a href="{esc(SITE_URLS.get(key, '#'))}" target="_blank" rel="noopener">{esc(label)} ↗</a></strong>',
            f'{gs.get("active_users", 0)}{fmt_delta(dw.get("users"))}',
            f'{gs.get("page_views", 0)}{fmt_delta(dw.get("pv"))}',
            f'{gs.get("avg_engagement_sec", 0)}秒',
            f'{ss.get("clicks", 0)}{fmt_delta(dw.get("clicks"))}',
            f'{ss.get("impressions", 0)}{fmt_delta(dw.get("impressions"))}',
            f'{ss.get("avg_position", 0)}位',
        ])

    overview_html = f"""
    <section class="panel active" id="tab-overview">
      <div class="box audit-box">
        <h3>🤖 Gemini 日次監査レポート</h3>
        {audit_body}
      </div>
      <div class="box">
        <h3>Web 3サイト一覧（過去28日 / {esc(diff_badge_note)}）</h3>
        {render_table(["サイト", "ユーザー", "PV", "平均滞在", "GSCクリック", "GSC表示", "平均順位"], overview_rows)}
      </div>
      <div class="grid-2">
        <div class="box">
          <h3>note</h3>
          <p class="big-stat">{note_u.get('total_likes', 0)}{fmt_delta(diff_note.get('total_likes'))} <span>総スキ</span> / {note_u.get('followers', 0)}{fmt_delta(diff_note.get('followers'))} <span>フォロワー</span> ({note_u.get('note_count', 0)}記事)</p>
        </div>
        <div class="box">
          <h3>カクヨム</h3>
          <p class="big-stat">{kaku_u.get('total_pv', 0)}{fmt_delta(diff_kaku.get('total_pv'))} <span>累計PV</span> / ★{kaku_u.get('total_stars', 0)}{fmt_delta(diff_kaku.get('total_stars'))} / {kaku_u.get('total_work_followers', 0)} <span>フォロー</span></p>
        </div>
      </div>
    </section>
    """

    html_doc = f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<title>My Analytics Hub</title>
<style>
  :root {{ --bg:#0f172a; --card:#1e293b; --line:#334155; --text:#f1f5f9; --muted:#94a3b8; --accent:#38bdf8; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--text); line-height:1.6; }}
  header {{ padding:16px 20px; border-bottom:1px solid var(--line); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; }}
  header h1 {{ margin:0; font-size:1.15rem; }}
  .updated {{ font-size:0.8rem; color:var(--muted); }}
  nav {{ display:flex; gap:6px; padding:12px 20px; overflow-x:auto; border-bottom:1px solid var(--line); background:#111c33; }}
  nav button {{ background:var(--card); color:var(--text); border:1px solid var(--line); padding:8px 14px; border-radius:8px; cursor:pointer; white-space:nowrap; font-size:0.9rem; }}
  nav button.active {{ background:var(--accent); color:#0f172a; border-color:var(--accent); font-weight:700; }}
  main {{ max-width:1200px; margin:0 auto; padding:20px; }}
  .panel {{ display:none; }}
  .panel.active {{ display:block; }}
  h2 {{ margin:0 0 16px; font-size:1.25rem; }}
  h3 {{ margin:0 0 12px; font-size:1rem; color:var(--accent); }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(160px, 1fr)); gap:12px; margin-bottom:20px; }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px; }}
  .card .label {{ font-size:0.78rem; color:var(--muted); }}
  .card .val {{ font-size:1.45rem; font-weight:700; margin:4px 0; }}
  .card .sub {{ font-size:0.78rem; color:var(--muted); }}
  .grid-2 {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(320px, 1fr)); gap:16px; margin-bottom:16px; }}
  .box {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:16px; margin-bottom:16px; }}
  .audit-box {{ border-color:#0284c7; background:linear-gradient(180deg, #172554 0%, #1e293b 100%); }}
  .audit-text {{ white-space:pre-wrap; font-size:0.92rem; line-height:1.7; }}
  .delta {{ font-size:0.75rem; font-weight:700; padding:2px 6px; border-radius:999px; vertical-align:middle; }}
  .delta.up {{ background:#064e3b; color:#6ee7b7; }}
  .delta.down {{ background:#7f1d1d; color:#fca5a5; }}
  .delta.flat {{ background:#334155; color:#cbd5e1; }}
  .table-wrap {{ overflow-x:auto; }}
  table {{ width:100%; border-collapse:collapse; font-size:0.86rem; }}
  th, td {{ text-align:left; padding:8px 10px; border-bottom:1px solid var(--line); vertical-align:top; }}
  th {{ color:var(--muted); font-weight:600; white-space:nowrap; }}
  code {{ color:#7dd3fc; word-break:break-all; font-size:0.82rem; }}
  .sub-title {{ font-size:0.76rem; color:var(--muted); margin-top:4px; }}
  a {{ color:#7dd3fc; text-decoration:none; }}
  a:hover {{ text-decoration:underline; }}
  .bars {{ display:flex; flex-direction:column; gap:8px; }}
  .bar-row {{ display:grid; grid-template-columns:46px 1fr 110px; align-items:center; gap:8px; font-size:0.82rem; }}
  .bar-track {{ background:#0f172a; height:14px; border-radius:7px; overflow:hidden; }}
  .bar-fill {{ background:var(--accent); height:100%; border-radius:7px; }}
  .bar-val {{ text-align:right; color:var(--muted); white-space:nowrap; }}
  .big-stat {{ font-size:1.25rem; font-weight:700; margin:4px 0; }}
  .big-stat span {{ font-size:0.85rem; color:var(--muted); font-weight:400; }}
  .empty {{ color:var(--muted); font-size:0.85rem; }}
</style>
</head>
<body>
<header>
  <h1>My Analytics Hub</h1>
  <div class="updated">更新: {esc(updated_str)}</div>
</header>
<nav>
  <button class="active" data-tab="overview">全体サマリー</button>
  <button data-tab="tsunagaro-portal">ポータル</button>
  <button data-tab="tsunagaro-labo">ラボ</button>
  <button data-tab="rewire-lab">RW</button>
  <button data-tab="note">note</button>
  <button data-tab="kakuyomu">カクヨム</button>
</nav>
<main>
  {overview_html}
  {render_web_site_tab("tsunagaro-portal", "つながろポータル (tsunagaro-portal.com)", ga4_sites, gsc_sites, diff_web)}
  {render_web_site_tab("tsunagaro-labo", "つながろラボ (labo.tsunagaro-portal.com)", ga4_sites, gsc_sites, diff_web)}
  {render_web_site_tab("rewire-lab", "Rewire-Lab", ga4_sites, gsc_sites, diff_web)}
  {render_note_tab(note, diff_note)}
  {render_kakuyomu_tab(kaku, diff_kaku)}
</main>
<script>
  document.querySelectorAll('nav button').forEach(btn => {{
    btn.addEventListener('click', () => {{
      document.querySelectorAll('nav button').forEach(b => b.classList.remove('active'));
      document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById('tab-' + btn.dataset.tab).classList.add('active');
    }});
  }});
</script>
</body>
</html>
"""
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(html_doc)
    print(f"更新完了: {OUT_HTML}")

if __name__ == "__main__":
    main()
