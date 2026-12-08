import asyncio
import json
from pathlib import Path
import edge_tts

BASE_DIR = Path(__file__).resolve().parent.parent
ARTICLES_DIR = BASE_DIR / "data" / "articles"
AUDIO_DIR = BASE_DIR / "public" / "audio"

VOICE = "ja-JP-NanamiNeural"  # 女性声にする場合は "ja-JP-NanamiNeural"
RATE = "+10%"                # 運転中の聞き流し用に少しテンポアップ


async def generate_mp3(text: str, out_path: Path):
    communicate = edge_tts.Communicate(text, VOICE, rate=RATE)
    await communicate.save(str(out_path))


async def main():
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    article_files = sorted(ARTICLES_DIR.glob("*.json"))

    if not article_files:
        print("記事JSONが見つかりません。")
        return

    for path in article_files:
        data = json.loads(path.read_text(encoding="utf-8"))
        mp3_name = f"{path.stem}.mp3"
        out_path = AUDIO_DIR / mp3_name

        if out_path.exists():
            print(f"スキップ（生成済み）: {mp3_name}")
            continue

        script = data.get("audio_script_ja", "").strip()
        if not script:
            print(f"スキップ（台本なし）: {path.name}")
            continue

        print(f"MP3生成中: {mp3_name} ...")
        await generate_mp3(script, out_path)

        # JSONにローカルMP3パスを記録（後でR2のURLに差し替え可能）
        data["mp3_file"] = f"/audio/{mp3_name}"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"完了！保存先: {out_path}")


if __name__ == "__main__":
    asyncio.run(main())
