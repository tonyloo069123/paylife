"""대본(scripts/*.json)과 음성(voices/*)을 자막이 들어간 세로 영상과 커버로 만든다.

python make.py scripts/2026-12-28-car-tax.json   ->  out/2026-12-28-car-tax.mp4, .png
"""
import asyncio
import json
import os
import re
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
import soundfile

from music import mix

HERE = Path(__file__).parent
FPS = 30
RATE = 48000
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
TYPES = {"number", "text", "bars", "columns", "steps", "versus", "checks", "months", "formula", "end"}
AI_NOTICE = "이 영상은 AI의 도움을 받아 만들었고, 음성은 AI가 만든 목소리예요."


def numbers(text):
    return {n.replace(",", "") for n in NUMBER.findall(text)}


def shown_text(script):
    """영상과 게시글에 나오는 모든 글자."""
    parts = [script["title"], script["description"]]
    parts += script["cover"].values()
    for scene in script["scenes"]:
        parts += [scene.get(k, "") for k in ("title", "value", "after", "note")]
        parts += scene["say"] + scene.get("lines", [])
        parts += [str(i.get(k, "")) for i in scene.get("items", []) for k in ("label", "value")]
        parts += [f"{m}월" for m in scene.get("months", [])]
    return "\n".join(parts)


def load(path):
    script = json.loads(Path(path).read_text(encoding="utf-8"))
    post = (HERE.parent / script["post"]).read_text(encoding="utf-8")
    script["section"] = re.search(r"^section:\s*([^#\n]+)", post, re.M)[1].strip()

    problems = []
    unknown = {s["type"] for s in script["scenes"]} - TYPES
    if unknown:
        problems.append(f"모르는 장면 종류: {sorted(unknown)}")
    # 글에서 확인한 숫자만 영상에 쓴다
    made_up = numbers(shown_text(script)) - numbers(post)
    if made_up:
        problems.append(f"글에 없는 숫자: {sorted(made_up)}")
    if len(script["title"]) > 100:
        problems.append("제목이 유튜브 한도 100자를 넘음")
    if problems:
        sys.exit(f"{path}\n- " + "\n- ".join(problems))
    return script


def narrate(script, name, wav_path):
    """voices/에 저장된 문장들을 장면에 맞춰 이어 붙이고 배경음악을 깐다."""
    voice, _ = soundfile.read(HERE / "voices" / f"{name}.ogg", dtype="float32")
    cues = json.loads((HERE / "voices" / f"{name}.json").read_text(encoding="utf-8"))
    if [c["text"] for c in cues] != [t for s in script["scenes"] for t in s["say"]]:
        sys.exit("음성이 대본과 달라요. voice.py를 다시 돌리세요.")
    audio, lines, at = [], [], 0.0

    def add(samples):
        nonlocal at
        audio.append(samples)
        at += len(samples) / RATE

    def pause(seconds):
        add(np.zeros(int(seconds * RATE), dtype=np.float32))

    cues = iter(cues)
    for scene in script["scenes"]:
        scene["start"] = at
        for _ in scene["say"]:
            cue = next(cues)
            lines.append({"text": cue["text"], "start": at})
            add(voice[round(cue["from"] * RATE):round(cue["to"] * RATE)])
            pause(0.12)
        pause(0.2)
        scene["length"] = at - scene["start"]
    pause(0.5)
    # 글마다 다른 배경음악이 나오도록 글 이름으로 고른다
    soundfile.write(wav_path, mix(np.concatenate(audio), zlib.crc32(script["post"].encode())), RATE)
    return {"section": script["section"], "scenes": script["scenes"], "lines": lines, "length": at}


def keep_inside(outside, where):
    if outside:
        sys.exit(f"{where}에 안전 영역 밖으로 나간 요소가 있어요: {outside}")


def cover(script, image_path):
    """인스타 커버. 1:1로 잘려도 글자가 다 보인다."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.goto((HERE / "video.html").as_uri())
        page.evaluate("c => cover(c)", script["cover"])
        keep_inside(page.evaluate("outside(135, 945)"), "커버")
        page.screenshot(path=image_path)
        browser.close()


def film(plan, wav_path, video_path):
    from playwright.async_api import async_playwright

    ffmpeg = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(FPS), "-i", "-",
         "-i", str(wav_path), "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p",
         "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "48000", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-c:v", "libx264", "-crf", "18", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(video_path)],
        stdin=subprocess.PIPE)
    async def render():
        async with async_playwright() as p:
            browser = await p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
            pages = [await browser.new_page(viewport={"width": 1080, "height": 1920}) for _ in range(3)]
            for page in pages:
                await page.goto((HERE / "video.html").as_uri())
                layout = await page.evaluate("plan => setup(plan)", plan)
            if layout["small"] or layout["long"]:
                sys.exit(f"내용이 너무 많은 장면: {layout['small']}, 너무 긴 자막: {layout['long']}")

            async def shoot(page, frame):
                await page.evaluate("t => seek(t)", frame / FPS)
                keep_inside(await page.evaluate("outside(0, 1080)"), f"{frame / FPS:.1f}초")
                return await page.screenshot(type="jpeg", quality=93)

            total = int(plan["length"] * FPS)
            for first in range(0, total, len(pages)):
                frames = range(first, min(first + len(pages), total))
                for image in await asyncio.gather(*map(shoot, pages, frames)):
                    ffmpeg.stdin.write(image)
            await browser.close()

    asyncio.run(render())
    ffmpeg.stdin.close()
    if ffmpeg.wait():
        sys.exit("ffmpeg 인코딩 실패")


def main(path):
    script = load(path)
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    name = Path(path).stem
    cover(script, out / f"{name}.png")
    plan = narrate(script, name, out / f"{name}.wav")
    film(plan, out / f"{name}.wav", out / f"{name}.mp4")
    print(f"out/{name}.mp4 ({plan['length']:.1f}초)")


if __name__ == "__main__":
    for script_path in sys.argv[1:]:
        main(script_path)
