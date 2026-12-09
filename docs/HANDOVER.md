# つながろ LABO（labo-site）システム設計書 ＆ 引き継ぎ書

最終更新：2026-12-09
公開URL：https://labo.tsunagaro-portal.com/
リポジトリ：https://github.com/coconeko-sco/labo-site
ローカル環境：Ubuntu Linux (`~/Desktop/labo-site`)

---

## 1. サイトコンセプトと3階建て構造
核融合・南鳥島レアアース・全固体電池の3大テーマを中心に、ニュースの裏構造を冷静に解剖する個人リサーチ＆音声メディア。

1. **1階（常設・基礎辞書／ピラー記事）**
   - 検索流入の柱となる構造解説記事。`scripts/05_make_special.py` で生成。
   - 第1弾（各テーマ単体解説9本）＋ 第2弾（クロス分析・地政学・九州・未来社会5本）＝計14本作成済み。
2. **2階（日々のニュース深掘り＆厳選5分ラジオ）**
   - `scripts/02_analyze.py` で高スコア・重要ニュースを深掘り記事化。
   - 音声（MP3）は**特選回のみ（約5分・2,000〜2,500字の1人語りラジオ台本）**に厳選して生成。
3. **3階（網羅年表 Fact Vault）**
   - `/vault/` および `/en/vault/` に収集したニュースを重要度スコア・テーマ別フィルター付きで全件蓄積。

---

## 2. 技術スタック・自動運用パイプライン
- **ホスティング**：Cloudflare Pages（`main` ブランチへのプッシュで自動デプロイ、`public/` を公開）
- **自動実行**：GitHub Actions（`.github/workflows/daily_update.yml` で毎日自動実行）
- **AI生成**：Gemini API（無料枠運用、`gemini-3.5-flash-lite` 等へフォールバック対応）
- **音声合成**：`edge-tts`（`ja-JP-NanamiNeural`）＋ `ffmpeg`（文末・段落の物理無音結合）
- **アクセス解析**：GA4（`G-6LHJQFWKTQ`）＋ Cloudflare Web Analytics 設置済み
- **SEO / 配信**：日英バイリンガル対応（`/` と `/en/`）、`sitemap.xml`（GSC登録済み）、`podcast.xml`

---

## 3. ディレクトリ・主要ファイル構成
- `config/master_os.md`：思考フレームワーク・最新タイムライン上書きパッチ（v2026.12）
- `config/sources.json`：ニュース収集クエリ（全14クエリ：3大テーマの日英＋主要企業名＋地政学［台湾有事・北朝鮮×ロシア］）
- `scripts/01_fetch_news.py`：ニュース収集 → `data/raw_news.json`
- `scripts/02_analyze.py`：Geminiによる評価・記事化・ラジオ台本生成 → `data/articles/*.json`, `data/vault_logs.json`
- `scripts/03_make_audio.py`：MP3生成 → `public/audio/*.mp3`
- `scripts/04_build_html.py`：日英HTML・Vault・Sitemap・Podcast RSSの一括ビルド → `public/`
- `scripts/05_make_special.py`：常設ピラー記事の量産スクリプト

---

## 4. 現在の到達点（2026-12-09 時点）
- **公開コンテンツ**：記事 19件（うち特選ラジオ 6件）／ 網羅ログ 121件
  - 重複していた初期テスト記事2本と、旧仕様の短いMP3（13本）は整理・削除済み。
- **音声エンジン（`03_make_audio.py`）の最新仕様**：
  - 声：`ja-JP-NanamiNeural` / 速度：`+5%`
  - 間（ま）：文末 `0.35秒`、段落追加 `0.30秒` を `ffmpeg`（`libmp3lame` 再エンコード結合）で挿入
  - 挨拶補正：「皆さんこんにちは」→「こんにちは。」へ自動置換
  - 句点自動補完：句点が極端に少ない台本は文末表現の後ろに自動で「。」を補完（`ますから` 等の誤分割ガード付き）
  - 専門用語の読み仮名辞書（`READING_FIXES`）：最新の誤読修正パターンまで登録済み（**※既存6本のMP3への再反映はまだ。API枠回復後に必要なら実施**）
- **プロンプト修正**：`02_analyze.py`・`05_make_special.py` ともに「マークダウン記号禁止・句点『。』と改行は必須」へ修正済み。
- **GitHub Actions**：手動実行 #1・#2 ともにグリーン通過。

---

## 5. 残タスク・今後のロードマップ
1. **【優先・API不要】GitHub Actions の失敗時通知オン**
   - 毎日自動更新でエラーが起きた日だけメール等で気づけるようにする。
2. **【優先・API不要】母艦ページ（`/map/` 全体相関図）の作成**
   - ヘッダーに「全体相関図」タブを追加し、3大テーマの繋がり図解と基礎辞書（ピラー14本）へ飛べるハブページを `04_build_html.py` に組み込む。
3. **【API不要】Podcast 登録**
   - `https://labo.tsunagaro-portal.com/podcast.xml` を Spotify / Apple Podcasts 等に登録し、運転中の聞き流し環境を完成させる。
4. **【明日以降・任意】既存MP3の辞書反映 or 将来的なTTSエンジンアップグレード**
   - `03_make_audio.py` の最新辞書を既存6本に反映したい場合は `rm -f public/audio/*.mp3 && python3 scripts/03_make_audio.py`（※`edge-tts` なのでGemini APIは消費しない）。
   - 将来、人間レベルの声質にしたくなったら `03_make_audio.py` の `generate_mp3()` を OpenAI TTS 等へ差し替える。

---

## 6. 別スレッドへ引き継ぐときの使い方
新しいスレッドを開いたら、以下をそのまま貼って始めればOK：
> 「`labo-site` の続きをやります。設計書（`docs/HANDOVER.md`）を貼るので、ここから残タスクを進めたいです。」
> （＋ `docs/HANDOVER.md` の中身をコピペ）
