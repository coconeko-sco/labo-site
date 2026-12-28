from urllib.parse import urlparse
import html
import json
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
VAULT_FILE = BASE_DIR / "data" / "vault_logs.json"
ARTICLES_DIR = BASE_DIR / "data" / "articles"
PUBLIC_DIR = BASE_DIR / "public"

SITE_TITLE = "つながろ LABO"
SITE_TITLE_EN = "TSUNAGARO LABO"
SITE_URL = "https://labo.tsunagaro-portal.com"

THEME_EN_MAP = {
    "南鳥島レアアース": "Minamitorishima Rare Earths",
    "核融合": "Nuclear Fusion",
    "全固体電池": "Solid-State Batteries",
    "クロス分析": "Cross-Theme Analysis",
}


def theme_class(theme: str) -> str:
    if "レアアース" in theme or "南鳥島" in theme:
        return "theme-rare"
    if "核融合" in theme:
        return "theme-fusion"
    if "電池" in theme:
        return "theme-battery"
    if "AI" in theme:
        return "theme-cross"
    if "クロス" in theme:
        return "theme-cross"
    return "theme-default"


def theme_label(theme: str, lang: str) -> str:
    if lang == "en":
        return THEME_EN_MAP.get(theme, theme)
    return theme


def md_to_html(md_text: str) -> str:
    lines = md_text.splitlines()
    out = []
    in_list = False
    for line in lines:
        s = line.strip()
        if not s:
            if in_list:
                out.append("</ul>")
                in_list = False
            continue
        if s.startswith("### "):
            if in_list:
                out.append("</ul>")
                in_list = False
            out.append(f"<h3>{html.escape(s[4:])}</h3>")
        elif s.startswith("## "):
            if in_list:
                out.append("</ul>")
                in_list = False
            out.append(f"<h2>{html.escape(s[3:])}</h2>")
        elif s.startswith("# "):
            if in_list:
                out.append("</ul>")
                in_list = False
            out.append(f"<h1>{html.escape(s[2:])}</h1>")
        elif s.startswith("- ") or s.startswith("* "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            item = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(s[2:]))
            out.append(f"<li>{item}</li>")
        else:
            if in_list:
                out.append("</ul>")
                in_list = False
            p = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(s))
            out.append(f"<p>{p}</p>")
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def base_layout(title: str, content: str, lang: str = "ja", switch_url: str = "/en/") -> str:
    site_name = SITE_TITLE_EN if lang == "en" else SITE_TITLE
    home_href = "/en/" if lang == "en" else "/"
    vault_href = "/en/vault/" if lang == "en" else "/vault/"
    map_href = "/en/map/" if lang == "en" else "/map/"
    nav_home = "Analysis" if lang == "en" else "最新考察"
    nav_map = "System Map" if lang == "en" else "全体相関図"
    nav_vault = "Fact Vault" if lang == "en" else "網羅年表 (Fact Vault)"
    nav_radar = "Tech Radar" if lang == "en" else "技術レーダー"
    lang_btn_label = "🌐 日本語" if lang == "en" else "🌐 EN"
    footer_links = (
        '<div class="footer-links"><a href="/privacy/">Privacy Policy</a><a href="/terms/">Terms of Use</a></div>'
        if lang == "en"
        else '<div class="footer-links"><a href="/privacy/">プライバシーポリシー</a><a href="/terms/">利用規約</a></div>'
    )
    footer_text = (
        f"{SITE_TITLE_EN} — Independent Research Lab (Nuclear Fusion / Minamitorishima Rare Earths / Solid-State Batteries)"
        if lang == "en"
        else f"{SITE_TITLE} — 運営者の個人的なリサーチ・実験室（核融合・南鳥島レアアース・全固体電池）"
    )

    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(title)} | {site_name}</title>
<style>
  :root {{
    --bg:#0f172a; --card:#1e293b; --text:#e2e8f0; --muted:#94a3b8;
    --accent:#38bdf8; --border:#334155;
    --c-rare:#38bdf8; --c-fusion:#fb923c; --c-battery:#34d399; --c-cross:#c084fc;
  }}
  body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.8; }}
  header {{ background:#020617; border-bottom:1px solid var(--border); padding:16px 20px; }}
  .wrap {{ max-width:860px; margin:0 auto; padding:0 16px; }}
  nav {{ display:flex; gap:16px; align-items:center; flex-wrap:wrap; }}
  nav a {{ color:var(--text); text-decoration:none; font-weight:600; font-size:0.95rem; }}
  nav a:hover {{ color:var(--accent); }}
  .header-brand {{ margin-bottom:6px; }}
  .brand {{ font-size:1.2rem; font-weight:700; color:var(--accent) !important; text-decoration:none; }}
  .lang-switch {{ margin-left:auto; background:#0ea5e922; color:var(--accent) !important; border:1px solid #38bdf888; padding:4px 12px; border-radius:999px; font-size:0.85rem !important; font-weight:700 !important; }}
  .lang-switch:hover {{ background:var(--accent); color:#020617 !important; text-decoration:none !important; }}
  main {{ padding:28px 0 60px; }}

  .card {{ background:var(--card); border:1px solid var(--border); border-left:4px solid var(--border); border-radius:10px; padding:20px; margin-bottom:18px; }}
  .card.theme-rare {{ border-left-color:var(--c-rare); }}
  .card.theme-fusion {{ border-left-color:var(--c-fusion); }}
  .card.theme-battery {{ border-left-color:var(--c-battery); }}
  .card.theme-cross {{ border-left-color:var(--c-cross); }}

  .meta {{ display:flex; align-items:center; gap:8px; flex-wrap:wrap; color:var(--muted); font-size:0.85rem; margin-bottom:10px; }}
  .date-badge {{ color:#cbd5e1; font-family:monospace; font-size:0.9rem; font-weight:600; }}
  .tag {{ display:inline-block; padding:2px 10px; border-radius:999px; font-size:0.78rem; font-weight:700; border:1px solid transparent; }}
  .theme-rare .tag {{ background:#38bdf822; color:var(--c-rare); border-color:#38bdf866; }}
  .theme-fusion .tag {{ background:#fb923c22; color:var(--c-fusion); border-color:#fb923c66; }}
  .theme-battery .tag {{ background:#34d39922; color:var(--c-battery); border-color:#34d39966; }}
  .theme-cross .tag {{ background:#c084fc22; color:var(--c-cross); border-color:#c084fc66; }}
  .theme-default .tag {{ background:#94a3b822; color:#cbd5e1; border-color:#94a3b866; }}

  .audio-badge {{ padding:2px 9px; border-radius:999px; font-size:0.76rem; font-weight:700; background:#f59e0b22; color:#fde047; border:1px solid #f59e0b88; }}
  .score-badge {{ padding:2px 8px; border-radius:6px; font-size:0.78rem; font-weight:700; background:#0f172a; color:#94a3b8; border:1px solid var(--border); }}
  .score-badge.mid {{ color:#e2e8f0; border-color:#64748b; }}
  .score-badge.high {{ color:#fde047; border-color:#eab30888; background:#eab3081a; }}

  h1,h2,h3 {{ color:#f8fafc; line-height:1.4; }}
  h1 {{ font-size:1.6rem; margin-top:8px; }}
  h2 {{ font-size:1.25rem; border-left:4px solid var(--accent); padding-left:10px; margin-top:28px; }}
  .card h2 {{ border-left:none; padding-left:0; margin-top:4px; }}
  .card h3 {{ margin:6px 0 10px; font-size:1.15rem; }}

  .theme-rare h1, .theme-rare h2, .theme-rare h2 a, .theme-rare h3 {{ color:var(--c-rare); }}
  .theme-fusion h1, .theme-fusion h2, .theme-fusion h2 a, .theme-fusion h3 {{ color:var(--c-fusion); }}
  .theme-battery h1, .theme-battery h2, .theme-battery h2 a, .theme-battery h3 {{ color:var(--c-battery); }}
  .theme-cross h1, .theme-cross h2, .theme-cross h2 a, .theme-cross h3 {{ color:var(--c-cross); }}

  a {{ color:var(--accent); text-decoration:none; }}
  a:hover {{ text-decoration:underline; }}
  audio {{ width:100%; margin:12px 0; }}
  .os-delta {{ margin:14px 0; padding:12px 14px; border-radius:8px; background:#f9731618; border-left:4px solid #f97316; font-size:0.93rem; }}
  .os-delta-badge {{ display:inline-block; padding:2px 8px; border-radius:4px; font-size:0.75rem; font-weight:700; background:#f97316; color:#fff; margin-right:8px; }}
  .layers-box {{ margin:16px 0; display:grid; gap:10px; }}
  .layer-item {{ padding:10px 14px; border-radius:8px; background:#ffffff08; font-size:0.92rem; }}
  .layer-fact {{ border-left:4px solid #38bdf8; }}
  .layer-proj {{ border-left:4px solid #facc15; }}
  .layer-hypo {{ border-left:4px solid #fb923c; }}
  .layer-title {{ font-weight:700; font-size:0.82rem; margin-bottom:4px; letter-spacing:0.03em; }}
  .layer-fact .layer-title {{ color:#38bdf8; }}
  .layer-proj .layer-title {{ color:#facc15; }}
  .layer-hypo .layer-title {{ color:#fb923c; }}
  .layer-item ul {{ margin:4px 0 0 18px; padding:0; }}
  .rev-logs {{ margin:18px 0; padding:12px 14px; border-radius:8px; background:#ffffff06; border:1px solid #ffffff1a; font-size:0.9rem; }}
  .memo {{ background:#020617; border-left:3px solid #f59e0b; padding:10px 14px; margin:10px 0; font-size:0.92rem; color:#fde68a; }}

  .filter-bar {{ background:#020617; border:1px solid var(--border); border-radius:10px; padding:14px 16px; margin-bottom:20px; }}
  .filter-row {{ display:flex; gap:8px; flex-wrap:wrap; align-items:center; margin-bottom:10px; }}
  .filter-row:last-child {{ margin-bottom:0; }}
  .filter-label {{ color:var(--muted); font-size:0.82rem; font-weight:700; min-width:56px; }}
  .filter-bar button {{ background:var(--card); color:var(--text); border:1px solid var(--border); padding:5px 12px; border-radius:6px; cursor:pointer; font-size:0.85rem; font-weight:600; }}
  .filter-bar button.active {{ background:var(--accent); color:#020617; font-weight:700; border-color:var(--accent); }}
  .filter-bar button.btn-rare.active {{ background:var(--c-rare); border-color:var(--c-rare); }}
  .filter-bar button.btn-fusion.active {{ background:var(--c-fusion); border-color:var(--c-fusion); }}
  .filter-bar button.btn-battery.active {{ background:var(--c-battery); border-color:var(--c-battery); }}
  .filter-bar button.btn-score.active {{ background:#facc15; border-color:#facc15; color:#020617; }}
  .count-info {{ margin-left:auto; color:var(--muted); font-size:0.82rem; font-family:monospace; }}

  a {{ overflow-wrap: anywhere; word-break: break-word; }}
  .map-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(240px,1fr)); gap:14px; margin:18px 0 26px; }}
  .map-box {{ background:#020617; border:1px solid var(--border); border-top:3px solid var(--accent); border-radius:10px; padding:16px; }}
  .map-box.fusion {{ border-top-color:var(--c-fusion); }}
  .map-box.rare {{ border-top-color:var(--c-rare); }}
  .map-box.battery {{ border-top-color:var(--c-battery); }}
  .map-box.cross {{ border-top-color:var(--c-cross); }}
  .map-step {{ font-size:0.76rem; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:0.05em; }}
  .map-box h3 {{ margin:4px 0 8px; font-size:1.05rem; }}
  .map-box p {{ margin:0; font-size:0.9rem; color:#cbd5e1; }}
  .timeline-list {{ list-style:none; padding:0; margin:14px 0 24px; }}
  .timeline-list li {{ background:#020617; border-left:3px solid var(--accent); padding:10px 14px; margin-bottom:10px; border-radius:0 8px 8px 0; font-size:0.93rem; }}
  .pillar-list {{ list-style:none; padding:0; margin:10px 0 22px; }}
  .pillar-list li {{ padding:8px 0; border-bottom:1px solid var(--border); display:flex; gap:10px; align-items:baseline; flex-wrap:wrap; }}
  footer {{ border-top:1px solid var(--border); padding:24px 0; color:var(--muted); font-size:0.82rem; text-align:center; }}
  .footer-links {{ margin-top:8px; display:flex; justify-content:center; gap:16px; flex-wrap:wrap; }}
  .footer-links a {{ color:var(--muted); text-decoration:underline; }}
  header {{ position:sticky; top:0; z-index:100; background:rgba(15,23,42,0.94); backdrop-filter:blur(8px); }}
  footer {{ position:fixed; bottom:0; left:0; right:0; z-index:100; padding:10px 0; background:rgba(15,23,42,0.94); backdrop-filter:blur(8px); }}
  .footer-links {{ margin-top:4px; }}
  main {{ padding-bottom:88px; }}
</style>
<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-6LHJQFWKTQ"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
  gtag('config', 'G-6LHJQFWKTQ');
</script>
<!-- Cloudflare Web Analytics -->
<script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{{"token": "333dd88ea4ac44de832274ceb5fe3767"}}'></script>
<!-- End Cloudflare Web Analytics -->
</head>
<body>
<header>
  <div class="wrap">
    <div class="header-brand"><a class="brand" href="{home_href}">{site_name}</a></div>
    <nav>
      <a href="{home_href}">{nav_home}</a>
      <a href="{map_href}">{nav_map}</a>
      <a href="{vault_href}">{nav_vault}</a>
          <a href="/radar/">{nav_radar}</a>
      <a class="lang-switch" href="{switch_url}">{lang_btn_label}</a>
    </nav>
  </div>
</header>
<main class="wrap">
{content}
</main>
<footer>
  <div class="wrap">
    <div>{footer_text}</div>
    {footer_links}
  </div>
</footer>
</body>
</html>"""


def build_vault_page(vault_logs: list, lang: str):
    is_en = (lang == "en")
    out_dir = (PUBLIC_DIR / "en" / "vault") if is_en else (PUBLIC_DIR / "vault")
    out_dir.mkdir(parents=True, exist_ok=True)
    switch_url = "/vault/" if is_en else "/en/vault/"

    vault_items_html = ""
    for v in vault_logs:
        tcls = theme_class(v.get("theme", ""))
        score = int(v.get("score", 0))
        score_cls = "score-badge high" if score >= 8 else ("score-badge mid" if score >= 5 else "score-badge")

        title = (v.get("title_en") or v.get("title", "")) if is_en else v.get("title", "")
        summary = (v.get("summary_en") or v.get("summary", "")) if is_en else v.get("summary", "")
        memo = (v.get("labo_memo_en") or v.get("labo_memo", "")) if is_en else v.get("labo_memo", "")
        t_label = theme_label(v.get("theme", ""), lang)
        score_txt = f"Impact {score}/10" if is_en else f"重要度 {score}/10"
        memo_prefix = "💡 Labo Note: " if is_en else "💡 ラボの一言："

        if v.get("article_slug"):
            art_href = f"/en/articles/{v['article_slug']}/" if is_en else f"/articles/{v['article_slug']}/"
            art_label = "📄 Deep-Dive Analysis" if is_en else "📄 深掘り考察へ"
            art_link = f' ／ <a href="{art_href}">{art_label}</a>'
        else:
            art_link = ""

        if v.get("url"):
            src_label = "🔗 Source" if is_en else "🔗 元記事リンク"
            url_link = f'<a href="{html.escape(v["url"])}" target="_blank" rel="noopener">{src_label}</a>'
        else:
            base_label = "📌 Base Timeline Data" if is_en else "📌 ベース年表データ"
            url_link = f'<span style="color:#64748b;">{base_label}</span>'

        vault_items_html += f"""
<div class="card vault-item {tcls}" data-theme="{html.escape(v['theme'])}" data-score="{score}">
  <div class="meta">
    <span class="date-badge">{html.escape(v['date'])}</span>
    <span class="tag">{html.escape(t_label)}</span>
    <span class="{score_cls}">{score_txt}</span>
  </div>
  <h3>{html.escape(title)}</h3>
  <p>{html.escape(summary)}</p>
  <div class="memo">{memo_prefix}{html.escape(memo)}</div>
  <div class="meta">{url_link}{art_link}</div>
</div>
"""

    total_cnt = len(vault_logs)
    if is_en:
        h1_txt = "Fact Vault (Complete Timeline)"
        desc_txt = "Comprehensive chronological log of all developments, from minor updates to major turning points."
        lbl_theme, lbl_score = "Theme", "Impact"
        b_all, b_rare, b_fusion, b_bat = "All", "Rare Earths", "Nuclear Fusion", "Solid-State"
        s_all, s_mid, s_high = "Show All", "★5+ (Notable)", "★8+ (Major)"
        cnt_fmt_init = f"Showing: {total_cnt} / {total_cnt}"
        cnt_fmt_js = "Showing: ${shown} / ${items.length}"
        page_title = "Fact Vault"
    else:
        h1_txt = "網羅年表（Fact Vault）"
        desc_txt = "重要度の低い細かい動きも含め、新しい出来事が一番上に積み上がっていく完全網羅ログ。"
        lbl_theme, lbl_score = "テーマ", "重要度"
        b_all, b_rare, b_fusion, b_bat = "すべて", "南鳥島レアアース", "核融合", "全固体電池"
        s_all, s_mid, s_high = "全件表示", "★5以上（注目）", "★8以上（重要）"
        cnt_fmt_init = f"表示中: {total_cnt} / {total_cnt} 件"
        cnt_fmt_js = "表示中: ${shown} / ${items.length} 件"
        page_title = "網羅年表 (Fact Vault)"

    vault_content = f"""
<h1>{h1_txt}</h1>
<p class="meta">{desc_txt}</p>
<div class="filter-bar">
  <div class="filter-row">
    <span class="filter-label">{lbl_theme}</span>
    <button class="active" data-group="theme" onclick="setTheme('ALL', this)">{b_all}</button>
    <button class="btn-rare" data-group="theme" onclick="setTheme('南鳥島レアアース', this)">{b_rare}</button>
    <button class="btn-fusion" data-group="theme" onclick="setTheme('核融合', this)">{b_fusion}</button>
    <button class="btn-battery" data-group="theme" onclick="setTheme('全固体電池', this)">{b_bat}</button>
  </div>
  <div class="filter-row">
    <span class="filter-label">{lbl_score}</span>
    <button class="btn-score active" data-group="score" onclick="setMinScore(0, this)">{s_all}</button>
    <button class="btn-score" data-group="score" onclick="setMinScore(5, this)">{s_mid}</button>
    <button class="btn-score" data-group="score" onclick="setMinScore(8, this)">{s_high}</button>
    <span class="count-info" id="vault-count">{cnt_fmt_init}</span>
  </div>
</div>
{vault_items_html}
<script>
let curTheme = 'ALL';
let curMinScore = 0;

function applyFilters() {{
  const items = document.querySelectorAll('.vault-item');
  let shown = 0;
  items.forEach(el => {{
    const okTheme = (curTheme === 'ALL' || el.dataset.theme === curTheme);
    const okScore = (parseInt(el.dataset.score || '0', 10) >= curMinScore);
    const show = okTheme && okScore;
    el.style.display = show ? 'block' : 'none';
    if (show) shown++;
  }});
  document.getElementById('vault-count').textContent = `{cnt_fmt_js}`;
}}

function setTheme(theme, btn) {{
  curTheme = theme;
  document.querySelectorAll('[data-group="theme"]').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  applyFilters();
}}

function setMinScore(score, btn) {{
  curMinScore = score;
  document.querySelectorAll('[data-group="score"]').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  applyFilters();
}}
</script>
"""
    (out_dir / "index.html").write_text(base_layout(page_title, vault_content, lang, switch_url), encoding="utf-8")



def build_map_page(articles: list, lang: str = "ja") -> str:
    pillars = [a for a in articles if "pillar" in a.get("file_stem", "")]
    base_art = "/en/articles" if lang == "en" else "/articles"

    def render_pillar_links(items):
        if not items:
            return "<p class='meta'>準備中</p>" if lang == "ja" else "<p class='meta'>Coming soon</p>"
        lis = []
        for a in items:
            title = html.escape(a["title_en"] if lang == "en" else a["title_ja"])
            badge = ' <span class="audio-badge">🎧 Radio</span>' if (lang == "en" and a.get("mp3_file")) else (' <span class="audio-badge">🎧 特選ラジオ</span>' if a.get("mp3_file") else "")
            lis.append(f'<li><span class="tag">{html.escape(a.get("theme", ""))}</span><a href="{base_art}/{a["file_stem"]}/">{title}</a>{badge}</li>')
        return '<ul class="pillar-list">' + "".join(lis) + '</ul>'

    if lang == "en":
        content = f"""
<div class="card theme-cross">
  <h1>System Map: How Energy, Resources &amp; Batteries Connect</h1>
  <p>Nuclear fusion, Minamitorishima rare earths, and all-solid-state batteries are not separate future technologies—they form a single national survival system designed for complete supply-chain decoupling.</p>
  <div class="map-grid">
    <div class="map-box fusion">
      <div class="map-step">STEP 1: HEART (ENERGY)</div>
      <h3>Nuclear Fusion</h3>
      <p>Near-zero-cost baseload power unlocks energy-intensive refining, DAC carbon recycling, and autonomous factories.</p>
    </div>
    <div class="map-box rare">
      <div class="map-step">STEP 2: BLOOD (MATERIALS)</div>
      <h3>Minamitorishima &amp; Refining Hub</h3>
      <p>Deep-sea rare earths + byproduct gold/silver/copper refined in Northern Kyushu (Munakata–Omuta), breaking China's refining monopoly.</p>
    </div>
    <div class="map-box battery">
      <div class="map-step">STEP 3: MUSCLE (HARDWARE)</div>
      <h3>All-Solid-State Batteries</h3>
      <p>Eliminates weight, heat, and charging bottlenecks, allowing Edge AI, drones, and robots to run at full power.</p>
    </div>
    <div class="map-box cross">
      <div class="map-step">RESULT: FORTRESS</div>
      <h3>Decoupling &amp; Geopolitics</h3>
      <p>Reshapes Taiwan deterrence, Kyushu's semiconductor-refining corridor, and post-AI industrial structures.</p>
    </div>
  </div>
  <h2>Master Timeline (2026.12 Baseline)</h2>
  <ul class="timeline-list">
    <li><strong>~2035 (10 yrs):</strong> US AI-dedicated tokamaks &amp; Chinese brute-force reactors go online; Japan profits as the critical component supplier.</li>
    <li><strong>~2040 (15 yrs):</strong> Japan launches commercial helical reactors (e.g., Helix KANATA) for 24/7 steady-state power &amp; refining infrastructure.</li>
    <li><strong>~2045–2050 (20–25 yrs):</strong> Entry into snowball mass-production; gradual transition toward broader civilian &amp; industrial adoption.</li>
  </ul>
  <h2>Core Knowledge Base (Pillar Articles)</h2>
  {render_pillar_links(pillars)}
</div>
"""
        return base_layout("System Map", content, "en", "/map/")
    else:
        content = f"""
<div class="card theme-cross">
  <h1>全体相関図：エネルギー・資源・電池がつながる1つの構造</h1>
  <p>核融合、南鳥島レアアース、全固体電池はバラバラの未来技術ではありません。地政学リスクと資源依存から脱却し、日本が自前で生き残るための「1つの巨大インフラ」として噛み合っています。</p>
  <div class="map-grid">
    <div class="map-box fusion">
      <div class="map-step">STEP 1：心臓部（安価で潤沢な電力）</div>
      <h3>核融合発電</h3>
      <p>極めて低コストな電力が手に入ることで、これまで電気代が高すぎて不可能だった精錬・CO2回収・完全自動工場が一気に現実化する。</p>
    </div>
    <div class="map-box rare">
      <div class="map-step">STEP 2：血液（素材の供給自立化）</div>
      <h3>南鳥島レアアース＆精錬ハブ</h3>
      <p>深海泥からレアアースと随伴金属（金・銀・銅・コバルト）を引き上げ、北部九州（宗像周辺〜大牟田）で精錬。中国の独占を無効化する。</p>
    </div>
    <div class="map-box battery">
      <div class="map-step">STEP 3：筋肉（物理制約の破壊）</div>
      <h3>全固体電池</h3>
      <p>重さ・発熱・充電時間の壁を破壊し、エッジAI・ドローン・自律ロボットが本来のフルパワーで動き続ける時代を開く。</p>
    </div>
    <div class="map-box cross">
      <div class="map-step">着地：日本の生存戦略</div>
      <h3>九州の供給網構想＆地政学の転換</h3>
      <p>熊本の半導体網と精錬ラインが合流。台湾有事の抑止力や、AIによる雇用構造の大転換・デフレ後の新しい社会構造へと直結する。</p>
    </div>
  </div>
  <h2>最新タイムライン基準（2026年12月改定）</h2>
  <ul class="timeline-list">
    <li><strong>約10年後（2035年前後）：</strong>米国がAIデータセンター直結の消耗型トカマク炉を初稼働。中国も力技の巨大炉へ。日本は超伝導コイル・炉壁パーツ供給で外貨を稼ぐ。</li>
    <li><strong>約15年後（2040年前後）：</strong>日本が24時間定常運転の本命「ヘリカル型（Helix KANATA等）」商用初号機を稼働。精錬・国家インフラ向けから段階投入。</li>
    <li><strong>約20〜25年後（2045〜2050年頃）：</strong>スノーボール効果（自己複製的量産）の入り口。一般民間への本格普及はまだ過渡期。</li>
  </ul>
  <h2>基礎辞書（常設ピラー記事一覧）</h2>
  {render_pillar_links(pillars)}
</div>
"""
        return base_layout("全体相関図", content, "ja", "/en/map/")


def render_os_delta(art: dict, lang: str) -> str:
    d = art.get("os_delta_en" if lang == "en" else "os_delta_ja") or {}
    status, summary = d.get("status", ""), d.get("summary", "")
    if not summary:
        return ""
    label = "OS Update" if lang == "en" else "考察の変化"
    return (
        f'<div class="os-delta">'
        f'<span class="os-delta-badge">{html.escape(status or label)}</span>'
        f'<span>{html.escape(summary)}</span></div>'
    )


def render_layers(art: dict, lang: str) -> str:
    ly = art.get("layers_en" if lang == "en" else "layers_ja") or {}
    if not any(ly.get(k) for k in ("fact", "projection", "hypothesis")):
        return ""
    defs = (
        [("fact", "layer-fact", "FACT / Primary Info"), ("projection", "layer-proj", "PROJECTION / Structural Outlook"), ("hypothesis", "layer-hypo", "HYPOTHESIS / Labo OS View")]
        if lang == "en"
        else [("fact", "layer-fact", "一次事実（Fact）"), ("projection", "layer-proj", "構造予測（Projection）"), ("hypothesis", "layer-hypo", "独自仮説（Hypothesis）")]
    )
    blocks = []
    for key, cls, title in defs:
        items = ly.get(key) or []
        if not items:
            continue
        lis = "".join(f"<li>{html.escape(str(x))}</li>" for x in items)
        blocks.append(f'<div class="layer-item {cls}"><div class="layer-title">{title}</div><ul>{lis}</ul></div>')
    return f'<div class="layers-box">{"".join(blocks)}</div>' if blocks else ""


def render_revision_logs(art: dict, lang: str) -> str:
    logs = art.get("revision_logs_en" if lang == "en" else "revision_logs_ja") or []
    if not logs:
        return ""
    title = "Revision & Latest Updates" if lang == "en" else "最新状況・改訂ログ"
    lis = "".join(
        f'<li><strong>{html.escape(str(x.get("date", "")))}</strong>: {html.escape(str(x.get("note", "")))}</li>'
        for x in logs if x.get("note")
    )
    return f'<div class="rev-logs"><h3>{title}</h3><ul>{lis}</ul></div>' if lis else ""


def main():
    vault_logs = json.loads(VAULT_FILE.read_text(encoding="utf-8")) if VAULT_FILE.exists() and VAULT_FILE.stat().st_size > 0 else []
    articles = []
    for p in sorted(ARTICLES_DIR.glob("*.json"), reverse=True):
        d = json.loads(p.read_text(encoding="utf-8"))
        d["file_stem"] = p.stem
        articles.append(d)

    # 1. 個別記事ページ（日本語・英語）
    audio_count = 0
    for art in articles:
        stem = art["file_stem"]
        tcls = theme_class(art.get("theme", ""))
        has_mp3 = bool(art.get("mp3_file"))
        if has_mp3:
            audio_count += 1
        mp3_html = f'<audio controls src="{art["mp3_file"]}"></audio>' if has_mp3 else ""
        audio_badge_ja = ' <span class="audio-badge">🎧 特選ラジオ</span>' if has_mp3 else ""
        sources_html = "".join(
            f'<li><a href="{html.escape(u)}" target="_blank" rel="noopener" title="{html.escape(u)}">一次ソース #{idx} ({html.escape(urlparse(u).netloc or u)})</a></li>'
            for idx, u in enumerate(art.get("source_urls", []), 1)
        )

        ja_dir = PUBLIC_DIR / "articles" / stem
        ja_dir.mkdir(parents=True, exist_ok=True)
        ja_content = f"""
<div class="card {tcls}">
  <div class="meta"><span class="date-badge">{art['date']}</span> <span class="tag">{html.escape(art['theme'])}</span>{audio_badge_ja}</div>
  <h1>{html.escape(art['title_ja'])}</h1>
  {mp3_html}
  {render_layers(art, 'ja')}
  {md_to_html(art['body_ja'])}
  {render_revision_logs(art, 'ja')}
  {f"<h2>一次ソース</h2><ul>{sources_html}</ul>" if sources_html else ""}
</div>
<p><a href="/">← トップへ戻る</a></p>
"""
        (ja_dir / "index.html").write_text(
            base_layout(art["title_ja"], ja_content, "ja", f"/en/articles/{stem}/"), encoding="utf-8"
        )

        en_dir = PUBLIC_DIR / "en" / "articles" / stem
        en_dir.mkdir(parents=True, exist_ok=True)
        en_content = f"""
<div class="card {tcls}">
  <div class="meta"><span class="date-badge">{art['date']}</span> <span class="tag">{html.escape(theme_label(art['theme'], 'en'))}</span></div>
  <h1>{html.escape(art['title_en'])}</h1>
  {render_layers(art, 'en')}
  {md_to_html(art['body_en'])}
  {render_revision_logs(art, 'en')}
  {f"<h2>Sources</h2><ul>{sources_html}</ul>" if sources_html else ""}
</div>
<p><a href="/en/">← Back to Top</a></p>
"""
        (en_dir / "index.html").write_text(
            base_layout(art["title_en"], en_content, "en", f"/articles/{stem}/"), encoding="utf-8"
        )

    # 2. トップページ（日本語 / 英語）
    cards_ja, cards_en = "", ""
    for art in articles:
        stem = art["file_stem"]
        tcls = theme_class(art.get("theme", ""))
        has_mp3 = bool(art.get("mp3_file"))
        mp3_html = f'<audio controls src="{art["mp3_file"]}"></audio>' if has_mp3 else ""
        audio_badge_ja = ' <span class="audio-badge">🎧 特選ラジオ</span>' if has_mp3 else ""
        cards_ja += f"""
<div class="card {tcls}">
  <div class="meta"><span class="date-badge">{art['date']}</span> <span class="tag">{html.escape(art['theme'])}</span>{audio_badge_ja}</div>
  <h2><a href="/articles/{stem}/">{html.escape(art['title_ja'])}</a></h2>
  {mp3_html}
  <p><a href="/articles/{stem}/">記事を読む →</a></p>
</div>
"""
        cards_en += f"""
<div class="card {tcls}">
  <div class="meta"><span class="date-badge">{art['date']}</span> <span class="tag">{html.escape(theme_label(art['theme'], 'en'))}</span></div>
  <h2><a href="/en/articles/{stem}/">{html.escape(art['title_en'])}</a></h2>
  <p><a href="/en/articles/{stem}/">Read Analysis →</a></p>
</div>
"""

    if not cards_ja:
        cards_ja = '<div class="card"><p>まだ記事がありません。</p></div>'
        cards_en = '<div class="card"><p>No articles yet.</p></div>'

    top_ja = f"""
<h1>最新の深掘り考察＆ラジオ</h1>
<p class="meta">ニュースの「なんで？」を構造から読み解く、核融合・南鳥島レアアース・全固体電池のリサーチログ。</p>
{cards_ja}
"""
    (PUBLIC_DIR / "index.html").write_text(base_layout("トップ", top_ja, "ja", "/en/"), encoding="utf-8")

    en_root = PUBLIC_DIR / "en"
    en_root.mkdir(parents=True, exist_ok=True)
    top_en = f"""
<h1>Latest Deep-Dive Analysis</h1>
<p class="meta">Structural analysis of Nuclear Fusion, Minamitorishima Rare Earths, and Solid-State Batteries.</p>
{cards_en}
"""
    (en_root / "index.html").write_text(base_layout("Top", top_en, "en", "/"), encoding="utf-8")

    # 3. 網羅ページ（日本語 / 英語）
    build_vault_page(vault_logs, "ja")
    build_vault_page(vault_logs, "en")

    # 4. Podcast用RSS（podcast.xml）
    rss_items = ""
    for art in articles:
        if not art.get("mp3_file"):
            continue
        mp3_url = f"{SITE_URL}{art['mp3_file']}"
        rss_items += f"""    <item>
      <title>{html.escape(art['title_ja'])}</title>
      <link>{SITE_URL}/articles/{art['file_stem']}/</link>
      <enclosure url="{mp3_url}" type="audio/mpeg" />
      <guid>{SITE_URL}/articles/{art['file_stem']}/</guid>
    </item>\n"""

    podcast_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
  <channel>
    <title>{SITE_TITLE} ラジオ</title>
    <link>{SITE_URL}</link>
    <description>核融合・南鳥島レアアース・全固体電池の構造分析ラジオ</description>
    <language>ja</language>
{rss_items}  </channel>
</rss>
"""
    (PUBLIC_DIR / "podcast.xml").write_text(podcast_xml, encoding="utf-8")

    # 5. sitemap.xml & robots.txt
    # 全体相関図（母艦ページ）の出力
    (PUBLIC_DIR / "map").mkdir(parents=True, exist_ok=True)
    (PUBLIC_DIR / "map" / "index.html").write_text(build_map_page(articles, "ja"), encoding="utf-8")
    (PUBLIC_DIR / "en" / "map").mkdir(parents=True, exist_ok=True)
    (PUBLIC_DIR / "en" / "map" / "index.html").write_text(build_map_page(articles, "en"), encoding="utf-8")

    urls = [
        f"{SITE_URL}/",
        f"{SITE_URL}/vault/",
        f"{SITE_URL}/en/",
        f"{SITE_URL}/en/vault/",
        f"{SITE_URL}/map/",
        f"{SITE_URL}/en/map/",
    ]
    for art in articles:
        urls.append(f"{SITE_URL}/articles/{art['file_stem']}/")
        urls.append(f"{SITE_URL}/en/articles/{art['file_stem']}/")

    sitemap_items = "\n".join(f"  <url><loc>{u}</loc></url>" for u in urls)
    sitemap_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{sitemap_items}
</urlset>
'''
    (PUBLIC_DIR / "sitemap.xml").write_text(sitemap_xml, encoding="utf-8")

    robots_txt = f'''User-agent: *
Allow: /
Sitemap: {SITE_URL}/sitemap.xml
'''
    (PUBLIC_DIR / "robots.txt").write_text(robots_txt, encoding="utf-8")

    # 6. ビルド後の最低限の検品（サイレントバグ防止）
    index_path = PUBLIC_DIR / "index.html"
    if not index_path.exists() or index_path.stat().st_size < 1000:
        raise RuntimeError("ビルド検品エラー: public/index.html が異常に小さいか存在しません。")


    # プライバシーポリシー / 利用規約ページ（LINE Developers申請・運営表記用）
    privacy_html = """
<div class="card">
  <h1>プライバシーポリシー</h1>
  <p>つながろLABO（https://labo.tsunagaro-portal.com/、以下「当サイト」）は、利用者の個人情報の取り扱いについて以下の通り定めます。</p>
  <h2>1. アクセス解析ツールについて</h2>
  <p>当サイトでは、Google Analytics（GA4）およびCloudflare Web Analyticsを利用しています。これらはトラフィックデータ収集のためにCookie等を使用する場合がありますが、匿名で収集されており個人を特定するものではありません。</p>
  <h2>2. 個人情報の利用目的</h2>
  <p>お問い合わせやLINE連携機能を通じて取得した情報は、ご依頼への回答・通知配信・サービス改善の目的にのみ利用し、法令に基づく場合を除き第三者へ提供しません。</p>
  <h2>3. 改定</h2>
  <p>本ポリシーは必要に応じて予告なく改定することがあります。</p>
</div>
<p><a href="/">← トップへ戻る</a></p>
"""
    terms_html = """
<div class="card">
  <h1>利用規約</h1>
  <p>本規約は、つながろLABO（https://labo.tsunagaro-portal.com/、以下「当サイト」）が提供する記事・音声・関連ツールの利用条件を定めるものです。</p>
  <h2>1. 免責事項</h2>
  <p>当サイトに掲載するニュース分析・予測・独自仮説は情報提供を目的としたものであり、正確性・完全性・将来性を保証するものではありません。当サイトの情報を利用したことにより生じた損害について、運営者は一切の責任を負いません。</p>
  <h2>2. 著作権</h2>
  <p>当サイトに掲載されている文章・音声・構成の著作権は運営者に帰属します。引用の範囲を超える無断転載を禁じます。</p>
  <h2>3. 規約の変更</h2>
  <p>運営者は必要と判断した場合、事前の通知なく本規約を変更できるものとします。</p>
</div>
<p><a href="/">← トップへ戻る</a></p>
"""
    (PUBLIC_DIR / "privacy").mkdir(parents=True, exist_ok=True)
    (PUBLIC_DIR / "privacy" / "index.html").write_text(
        base_layout("プライバシーポリシー", privacy_html, "ja", "/"), encoding="utf-8"
    )
    (PUBLIC_DIR / "terms").mkdir(parents=True, exist_ok=True)
    (PUBLIC_DIR / "terms" / "index.html").write_text(
        base_layout("利用規約", terms_html, "ja", "/"), encoding="utf-8"
    )

    print(f"[SUMMARY] HTMLビルド完了 / 記事:{len(articles)}件（うち特選ラジオ:{audio_count}件） / 網羅ログ:{len(vault_logs)}件")


if __name__ == "__main__":
    main()
