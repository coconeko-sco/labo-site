import asyncio
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
import edge_tts

BASE_DIR = Path(__file__).resolve().parent.parent
ARTICLES_DIR = BASE_DIR / "data" / "articles"
AUDIO_DIR = BASE_DIR / "public" / "audio"

VOICE = "ja-JP-NanamiNeural"
RATE = "+5%"

# edge-tts が誤読・イントネーション崩れしやすい語句の置換辞書
READING_FIXES = [
    ("皆さん、こんにちは。", "こんにちは。"),
    ("皆さんこんにちは。", "こんにちは。"),
    ("皆さん、こんにちは、", "こんにちは。"),
    ("皆さんこんにちは、", "こんにちは。"),
    ("皆さんこんにちは", "こんにちは。"),
    ("みなさん、こんにちは。", "こんにちは。"),
    ("みなさんこんにちは", "こんにちは。"),
    ("全固体電池", "ぜんこたいでんち"),
    ("3大テーマ", "さんだいテーマ"),
    ("３大テーマ", "さんだいテーマ"),
    ("三大テーマ", "さんだいテーマ"),
    ("完全デカップリング", "かんぜんデカップリング"),
    ("南鳥島", "みなみとりしま"),
    ("商用初号機", "しょうようしょごうき"),
    ("相関図", "そうかんず"),
    ("随伴金属", "ずいはんきんぞく"),
    ("揚泥", "ようでい"),
    ("精錬", "せいれん"),
    ("炉壁", "ろへき"),
    ("超伝導", "ちょうでんどう"),
    ("ヘリカル型", "ヘリカル方式"),
    ("トカマク型", "トカマク方式"),
    ("突貫炉", "とっかんろ"),
    ("鎖国要塞", "さこくようさい"),
    ("茹でガエル", "ゆでガエル"),
    ("経済ナチス化", "けいざいナチスか"),
    ("膨れ上が", "ふくれあが"),
    ("生まれ変わ", "うまれかわ"),
    ("試されて", "ためされて"),
    ("試される", "ためされる"),
    ("語られ", "かたられ"),
    ("混ざって", "まざって"),
    ("取れる", "とれる"),
    ("勢いで", "いきおいで"),
    ("書き換わ", "かきかわ"),
    ("分かれて", "わかれて"),
    ("隠れ家的な", "かくれがてきな"),
    ("お話でした", "おはなしでした"),
    ("ステルス粗利", "ステルス、あらり"),
    ("力技", "ちからわざ"),
    ("生き残る", "いきのこる"),
    ("築く", "きずく"),
    ("後手に回る", "ごてにまわる"),
    ("今中国", "いま、ちゅうごく"),
    ("働き方", "はたらきかた"),
    ("何百万人", "なんびゃくまんにん"),
    ("作れる", "つくれる"),
    ("超高級品", "ちょうこうきゅうひん"),
    ("1つ", "ひとつ"),
    ("2つ", "ふたつ"),
    ("3つ", "みっつ"),
]


CLOSING_LINE = "本日の考察は以上です。詳しくはサイトの記事もあわせてご覧ください。"

def clean_opening_and_closing(text: str) -> str:
    t = text.strip()
    # 冒頭の挨拶・名乗り・運転中フレーズを除去（複数文続く場合にも対応）
    opening_patterns = [
        r"^(?:皆さん|みなさん)?[、,・\s]*こんにちは[。！!\s]*",
        r"^(?:編集長|当ラボ|つながろラボ|リサーチメディアのパーソナリティ)です[。！!\s]*",
        r"^[^。\n]*(?:運転中|運転しながら|ドライブ中|耳を傾けている|パーソナリティ|編集長です)[^。\n]*[。！!\n\s]*",
    ]
    for _ in range(4):
        prev = t
        for pat in opening_patterns:
            t = re.sub(pat, "", t).lstrip()
        if t == prev:
            break

    # 末尾のバラバラな締め・安全運転フレーズを除去
    closing_patterns = [
        r"[\n\s]*[^。\n]*(?:安全運転|いってらっしゃい|お気をつけて|また次回|次回の放送|現場からは以上)[^。\n]*[。！!\s]*$",
        r"[\n\s]*(?:本日の(?:解説|考察|お話|内容)は)?以上です[。！!\s]*$",
        r"[\n\s]*詳しくはサイトの記事もあわせてご覧ください[。！!\s]*$",
    ]
    for _ in range(4):
        prev = t
        for pat in closing_patterns:
            t = re.sub(pat, "", t).rstrip()
        if t == prev:
            break

    if t and not t.endswith(("。", "！", "？", "!", "?")):
        t += "。"
    return f"{t}\n\n{CLOSING_LINE}"


def normalize_for_tts(text: str) -> str:
    text = clean_opening_and_closing(text)
    t = text.replace("「", "、").replace("」", "、").replace("（", "、").replace("）", "、")
    t = re.sub(r"[#*_`]", "", t)
    for src, dst in READING_FIXES:
        t = t.replace(src, dst)
    t = re.sub(r"、{2,}", "、", t)
    # 句点「。」が極端に少ない台本は、文末表現の後ろに自動で「。」を補完する
    if t.count("。") < max(3, len(t) // 150):
        t = re.sub(r"(でした|ですね|ですよ|ますね|ですよ|んです|ません|ます|です)(?![。？！?!、ねよがけどか])", r"\1。", t)
    return t


async def generate_mp3(text: str, out_path: Path):
    normalized = normalize_for_tts(text)

    if not shutil.which("ffmpeg"):
        communicate = edge_tts.Communicate(normalized, VOICE, rate=RATE)
        await communicate.save(str(out_path))
        return

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        sil_short = tmp_dir / "sil_short.mp3"
        sil_long = tmp_dir / "sil_long.mp3"

        # 文末用(0.35秒)と段落追加用(0.3秒)の無音MP3を作成
        for dur, target in [("0.35", sil_short), ("0.30", sil_long)]:
            subprocess.run(
                ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", dur, "-b:a", "48k", str(target)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
            )

        lines = []
        part_idx = 0
        paragraphs = [p.strip() for p in normalized.splitlines() if p.strip()]

        for p_idx, para in enumerate(paragraphs):
            # 。？！ のすべてで確実に文分割する
            raw_sents = [s.strip() for s in re.split(r"(?<=[。？！?!])", para) if s.strip()]
            for s in raw_sents:
                if not re.search(r"[ぁ-んァ-ヶ一-龥a-zA-Z0-9]", s):
                    continue
                sentence = s if s.endswith(("。", "？", "！", "?", "!")) else s + "。"
                part = tmp_dir / f"part_{part_idx}.mp3"
                part_idx += 1
                ok = False
                for attempt in range(3):
                    try:
                        await edge_tts.Communicate(sentence, VOICE, rate=RATE).save(str(part))
                        ok = True
                        break
                    except Exception as e:
                        if attempt < 2:
                            await asyncio.sleep(1.5)
                        else:
                            print(f"  [WARN] 音声生成スキップ: {sentence[:30]} ({e})")
                if not ok:
                    continue
                lines.append(f"file '{part}'")
                lines.append(f"file '{sil_short}'")
            if p_idx < len(paragraphs) - 1:
                lines.append(f"file '{sil_long}'")

        if not lines:
            return

        list_file = tmp_dir / "list.txt"
        list_file.write_text("\n".join(lines), encoding="utf-8")
        # 無音が潰れないように再エンコードして綺麗に結合
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c:a", "libmp3lame", "-b:a", "48k", str(out_path)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
        )


async def main():
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    article_files = sorted(ARTICLES_DIR.glob("*.json"))

    if not article_files:
        print("記事JSONが見つかりません。")
        return

    generated = 0
    for path in article_files:
        data = json.loads(path.read_text(encoding="utf-8"))
        mp3_name = f"{path.stem}.mp3"
        out_path = AUDIO_DIR / mp3_name

        if out_path.exists():
            print(f"スキップ（生成済み）: {mp3_name}")
            continue

        script = data.get("audio_script_ja", "").strip()
        if not script:
            continue

        print(f"MP3生成中: {mp3_name} ...")
        await generate_mp3(script, out_path)

        data["mp3_file"] = f"/audio/{mp3_name}"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"完了！保存先: {out_path}")
        generated += 1

    print(f"[SUMMARY] 音声生成完了 / 新規生成:{generated}件")


if __name__ == "__main__":
    asyncio.run(main())
