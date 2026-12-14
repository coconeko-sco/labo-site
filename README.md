# つながろ LABO (`labo-site`) 運用・仕様メモ

公開URL: https://labo.tsunagaro-portal.com

## 1. 自動更新パイプライン（毎日 06:23 JST）
ワークフロー: `.github/workflows/daily_update.yml`

1. `scripts/01_collect.py` — ニュース収集（`config/sources.json` のクエリから `data/raw_news.json` / `data/vault_logs.json` を更新）
2. `scripts/02_analyze.py` — 記事生成（`config/master_os.md` を参照し `data/articles/*.json` を生成）
3. `scripts/07_os_drift_notify.py` — `vault_logs.json` と `master_os.md` のズレを検知し、`docs/os_drift_report.md` に記録＋LINEプッシュ通知
4. `scripts/06_afternoon_batch.py` — 記事の3層整理（一次事実／構造予測／独自仮説）や構造化バッチ
5. `scripts/03_make_audio.py` — `audio_script_ja` から Edge-TTS で `public/audio/*.mp3` を生成（※既存MP3はスキップ）
6. `scripts/04_build_html.py` — 日本語・英語HTML、全体相関図、網羅年表、Podcast RSS、Sitemapを一括ビルド

## 2. 主要ファイルと役割
| パス | 役割 |
|---|---|
| `config/master_os.md` | 分析スタンス・前提・仮説のマスター指示書（自動上書き禁止・手動更新のみ） |
| `config/sources.json` | 収集クエリ定義（核融合・レアアース・全固体電池・地政学・AI開発） |
| `data/articles/*.json` | 記事本体（`body_ja` / `body_en` / `audio_script_ja` 等） |
| `docs/os_drift_report.md` | OSとのズレ検知レポート（内部確認用） |
| `public/` | Cloudflare Pages 公開ディレクトリ |

## 3. 2026-12-14 改修内容（誇張・内部用語の露出対策）
- **ヘッダー2段組み化（`scripts/04_build_html.py`）**: サイト名とナビゲーションリンクを改行し視認性を改善。
- **`os_delta` の記事非表示（`scripts/04_build_html.py`）**: OSとのズレは公開記事には出さず、`docs/os_drift_report.md` とLINE通知に分離。
- **誇張・強引合体の防止（`scripts/02_analyze.py`）**: 一次ソースにない規模誇張や無関係テーマ（九州精錬ハブ等）の勝手な連結、内部用語（`MASTER OS` / `OSの死角` / `3大テーマ`）の記事出力を禁止。
- **`config/master_os.md` の整理と信頼度ラベル化**:
  - `[確定事実]` `[構造予測]` `[独自仮説]` を明記し、仮説を公式事実のように断定しないルールを追加。
  - 熊本TSMC（第1工場22〜28nm主力／第2工場は2026年10月に一部3nm認定・規模限定的）と北海道ラピダス（2nm）の前提を最新化。
- **既存記事クリーンアップ**: 誇張が強かったTSMC記事（`2026-10-16-kyushu-silicon-shield-2026`）を削除し、他記事の内部用語・過激表現を置換、12/13記事へ前提注記を追記。

## 4. 音声とページ内容の仕様メモ
- 音声（MP3）は記事本文（`body_ja`）の朗読ではなく、各記事JSON内の `audio_script_ja`（ラジオ用台本）から生成。
- 記事修正後に音声を作り直したい場合は、対象の `public/audio/<stem>.mp3` を削除してから `python3 scripts/03_make_audio.py` を実行する。
