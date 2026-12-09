import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"
MASTER_OS_FILE = BASE_DIR / "config" / "master_os.md"
ARTICLES_DIR = BASE_DIR / "data" / "articles"

MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
    "gemini-3.1-flash-lite-preview",
]

PILLAR_TOPICS = [
    # 核融合（3本）
    {
        "slug": "pillar-fusion-tokamak-vs-helical-vs-laser",
        "theme": "核融合",
        "topic": "トカマク型 vs ヘリカル型 vs レーザー型：方式ごとの構造と「日本がヘリカル型に賭ける理由」",
        "angle": "米中の突貫トカマク型（消耗交換前提）と、日本の連続運転・保守性重視のヘリカル型、さらにレーザー方式の物理的・経済的構造を比較し、なぜ日本が2040年前後の商用化でヘリカル型の胴元を狙うのかを解説する。"
    },
    {
        "slug": "pillar-fusion-superconducting-coil-supply-chain",
        "theme": "核融合",
        "topic": "核融合の真のボトルネック：超伝導コイル・炉壁素材と日本のサプライチェーン覇権",
        "angle": "核融合炉の建設ラッシュで誰が儲かるのか。高温超伝導線材、タングステン炉壁、トリチウム増殖ブランケットなど、日本企業が握る急所パーツと「下請けの王様」から「規格の胴元」への転換構造を解説する。"
    },
    {
        "slug": "pillar-fusion-ai-datacenter-power-timeline",
        "theme": "核融合",
        "topic": "AIデータセンター電力爆発と核融合タイムライン：2030年代の電力覇権を握るのは誰か",
        "angle": "生成AIとデータセンターの爆発的な電力需要が、なぜ核融合開発を「クリーンエネルギー実験」から「国家の生存賭博」へ変えたのか。2030年代のSMR・再エネ・核融合の現実的なタイムラインを整理する。"
    },
    # 南鳥島レアアース（3本）
    {
        "slug": "pillar-rare-earth-minamitorishima-6000m-mining",
        "theme": "南鳥島レアアース",
        "topic": "水深6,000mからの揚泥技術：南鳥島レアアース開発の物理的ハードルと採算ライン",
        "angle": "水深6,000mという極限環境からレアアース泥を吸い上げる物理的・工学的ハードル（揚泥管・水圧・船上処理）と、商業ベースに乗せるための採算ライン・国家投資の損益分岐点を解剖する。"
    },
    {
        "slug": "pillar-rare-earth-china-refining-bottleneck",
        "theme": "南鳥島レアアース",
        "topic": "中国レアアース覇権の正体：採掘ではなく「精錬・分離プロセス」を握る構造と日本の突破口",
        "angle": "レアアースは世界中に埋蔵されているのに、なぜ中国が世界を握れるのか。環境負荷とコストを押し付ける精錬・分離プロセスの急所と、ダンピング攻撃を跳ね返すための日本の技術的・政策的突破口を解説する。"
    },
    {
        "slug": "pillar-rare-earth-self-sufficiency-impact",
        "theme": "南鳥島レアアース",
        "topic": "レアアース完全自給の衝撃：EV・半導体・防衛産業のサプライチェーンはどう書き換わるか",
        "angle": "もし日本が南鳥島から重希土類（ジスプロシウム・テルビウム等）を安定供給できるようになったら何が起きるか。EVモーター・半導体・防衛装備の地政学リスク激減と、同盟国への供給カード化シナリオを描く。"
    },
    # 全固体電池（3本）
    {
        "slug": "pillar-solid-state-sulfide-vs-oxide",
        "theme": "全固体電池",
        "topic": "硫化物系 vs 酸化物系：全固体電池の素材戦争と「量産化の壁」の正体",
        "angle": "全固体電池の本命とされる硫化物系（高出力だが水分で硫化水素発生・ドライルーム必須）と酸化物系（安全だが界面抵抗が高い）の構造的な違いと、実験室から工場ラインへ移す「量産化の死の谷」を解説する。"
    },
    {
        "slug": "pillar-solid-state-toyota-idemitsu-vs-china",
        "theme": "全固体電池",
        "topic": "トヨタ・出光 vs 中国勢（CATL/BYD）：特許網とサプライチェーンから見る2027〜2030年決戦",
        "angle": "液系リチウムイオン電池で圧勝した中国勢に対し、なぜ全固体電池では「お金の暴力」が通じにくいのか。トヨタ・出光興産などの特許網と固体電解質サプライチェーン、中国勢の半固体電池による時間稼ぎ戦略を比較する。"
    },
    {
        "slug": "pillar-solid-state-beyond-ev-drones-robots",
        "theme": "全固体電池",
        "topic": "全固体電池が変える世界：EVだけでなくドローン・AIロボット・定置用蓄電池への波及",
        "angle": "全固体電池は単なる「充電が速いEV」で終わらない。高エネルギー密度・不燃性・極寒/高温耐性がもたらす、人型AIロボット・長距離ドローン・空飛ぶクルマ・次世代インフラへの波及構造を掘り下げる。"
    },
    # 第2弾：クロス分析・地政学・未来社会（5本）
    {
        "slug": "pillar-cross-three-themes-master-map",
        "theme": "クロス分析",
        "topic": "なぜ3大テーマは「1つの話」なのか：核融合×南鳥島レアアース×全固体電池の全体相関図",
        "angle": "核融合（無限電力）、南鳥島（精錬ハブとコバルト・金銀の随伴金属）、全固体電池（エッジAIとロボットの物理制約破壊）が、バラバラの技術ではなく「中国に頼らない完全デカップリング経済圏」を作る1つの連動システムである全体像を初心者にもわかるように解説する。"
    },
    {
        "slug": "pillar-cross-taiwan-deterrence-death-game",
        "theme": "クロス分析",
        "topic": "台湾有事の「確率低下」逆転仮説：核融合・AIデスゲームとシリコンの盾のリアル",
        "angle": "日米の3大テーマ巨額投資に焦った中国が、戦争より核融合・AIレースへリソースを吸い寄せられたことで、皮肉にも核融合が台湾有事の抑止力になり始めている逆転仮説と、TSMC（台湾・熊本）・ラピダスの棲み分け、グレーゾーン戦略の限界を解剖する。"
    },
    {
        "slug": "pillar-cross-kyushu-decoupling-fortress",
        "theme": "クロス分析",
        "topic": "九州「完全デカップリング要塞」計画：熊本・大牟田・宗像周辺のインフラと衣食住はどう書き換わるか",
        "angle": "台湾有事のバックアップである熊本（TSMC）に、南鳥島レアアースの陸揚げ・一次処理（宗像周辺）〜先端精錬（大牟田・三井金属等）のラインが合流する構造と、メディアが見落とす地域の土地・飲食・賃貸などのローカル商機を掘り下げる。"
    },
    {
        "slug": "pillar-cross-co2-lego-efuel-food-revolution",
        "theme": "クロス分析",
        "topic": "CO2の「万能レゴブロック」化と人工ガソリン・食の革命：作れるもの／作れないものの二極化",
        "angle": "核融合の無限電力がDAC（大気直接回収）のコスト壁を壊し、CO2と海水からプラスチック・人工ガソリン（ステルス粗利の罠）・食料原料を作るカーボン・リサイクル時代と、それでも化学合成できない金属・レアメタルの別格の価値、30〜40年後の食の分離を描く。"
    },
    {
        "slug": "pillar-cross-ai-employment-geopolitics-north-korea",
        "theme": "クロス分析",
        "topic": "AI雇用崩壊・デフレの罠と「裏の引き金（北朝鮮・ロシア）」：10〜40年後の日本サバイバル構造",
        "angle": "デスクワーク代替による隠れ失業ゾーン、電気・工場野菜の激安化と人間サービスの高級品化という価格二極化に加え、ロシアへの物資供給で裏から漁夫の利を得る北朝鮮の立ち回りなど、日本のインフラ自立のタイムリミットを縮める地政学圧力を総括する。"
    },
]


def load_api_key() -> str:
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("GEMINI_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("GEMINI_API_KEY が見つかりません")


def call_gemini_json(api_key: str, prompt: str) -> dict:
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }).encode("utf-8")

    last_err = None
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        for attempt in range(2):
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=120) as res:
                    data = json.loads(res.read().decode("utf-8"))
                text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                text = re.sub(r"^```json\s*|\s*```$", "", text)
                return json.loads(text)
            except urllib.error.HTTPError as e:
                last_err = f"{model} HTTP {e.code}"
                if e.code in (429, 503):
                    print(f"  [待機] {model} レート制限(429) -> 20秒待機してリトライ...")
                    time.sleep(20)
                    continue
                break
            except Exception as e:
                last_err = f"{model} {e}"
                break
    raise RuntimeError(f"全モデルで生成失敗: {last_err}")


def main():
    api_key = load_api_key()
    master_os = MASTER_OS_FILE.read_text(encoding="utf-8") if MASTER_OS_FILE.exists() else ""
    ARTICLES_DIR.mkdir(parents=True, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")

    created = 0
    for idx, item in enumerate(PILLAR_TOPICS, 1):
        slug = item["slug"]
        if list(ARTICLES_DIR.glob(f"*-{slug}.json")):
            print(f"[{idx}/{len(PILLAR_TOPICS)}] スキップ（作成済み）: {slug}")
            continue

        print(f"[{idx}/{len(PILLAR_TOPICS)}] 生成中: [{item['theme']}] {item['topic']}")
        prompt = f"""
あなたは「labo」の編集長です。以下のMASTER OS（最新タイムライン上書きパッチと文体ルール）を厳守し、検索流入の柱となる「常設・構造解説記事（ピラー記事）」と「運転中の聞き流し用ラジオ台本」を作成してください。

【MASTER OS】
{master_os}

【テーマ】{item['theme']}
【記事タイトル案】{item['topic']}
【切り口・必須論点】{item['angle']}

【構成ルール】
- 記事は「全体像の整理 → なぜこうなっている？（物理・経済の裏構造） → こうなったらどうなる？（成功シナリオ） → ならなかったら？（代替・リスク）」の順で展開する。
- 日本語記事（body_ja）は 1,500〜2,000字程度、見出し（###）を使って読みやすく構成する。
- 英語記事（body_en）は海外読者向けに要点をしっかり伝える自然な英語（400〜600 words程度）にする。
- 音声台本（audio_script_ja）は車の運転中に耳だけで聴いて面白い1人語りラジオ調（**約5分・2,000〜2,500字**、マークダウン記号やURLは一切入れず、自然な話し言葉にする）。
- 記事タイトル・本文・ラジオ台本では「3大テーマ」という内輪表現を使わず、「核融合・レアアース・全固体電池」「日本の次世代インフラ」など読者に伝わる自然な言葉に言い換えること。
- X投稿用（x_post_ja）は120字以内のパワーワード＋要約。

【出力JSONスキーマ】
{{
  "theme": "{item['theme']}",
  "title_ja": "日本語タイトル",
  "title_en": "English Title",
  "body_ja": "日本語記事本文（Markdown）",
  "body_en": "English article body (Markdown)",
  "audio_script_ja": "音声読み上げ用の話し言葉台本（マークダウン記号禁止・句点「。」と改行は必須）",
  "x_post_ja": "X投稿用テキスト（120字以内）"
}}
"""
        article = call_gemini_json(api_key, prompt)
        article["slug"] = slug
        article["theme"] = item["theme"]
        article["date"] = today
        article["source_urls"] = []

        out_path = ARTICLES_DIR / f"{today}-{slug}.json"
        out_path.write_text(json.dumps(article, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  -> 保存完了: {out_path.name} / {article.get('title_ja', '')}")
        created += 1
        time.sleep(5)

    print(f"\n常設ピラー記事の量産完了！新規作成: {created}件")


if __name__ == "__main__":
    main()
