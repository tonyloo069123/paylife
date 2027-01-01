"""대본의 문장을 AI 음성으로 읽어 voices/에 저장한다. 내 컴퓨터에서만 돌리고, 결과를 대본과 함께 커밋한다.

python voice.py scripts/2026-12-28-car-tax.json   ->  voices/2026-12-28-car-tax.ogg, .json
"""
import json
import re
import subprocess
import sys
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
import soundfile
import torch
from faster_whisper import WhisperModel
from qwen_tts import Qwen3TTSModel

from make import load
from speech import to_speech

HERE = Path(__file__).parent
RATE = 48000
SPEED = 1.06
TRIES = 5
# voice.wav는 AI로 디자인한 목소리다. 매번 이 소리를 본떠서 같은 사람처럼 들리게 한다
SAMPLE_TEXT = to_speech("자동차세를 1월에 한 번에 내면, 1,998cc 차는 18,280원을 덜 내요. 원래는 6월과 12월에 나눠 내는 세금인데, 미리 내면 그만큼 깎아 줘요!")


def digits(text):
    """받아쓴 글과 대본의 숫자를 같은 꼴로 맞춘다. 예: 1만8,280원 -> 18280"""
    text = re.sub(r"(?<=\d)[,\s]+(?=\d{3}(?!\d))", "", text)
    text = re.sub(r"(한|두|세|네|석) ?(?=시간|가지|곳|번|달|명)", lambda m: {"한": "1", "두": "2", "네": "4"}.get(m[1], "3"), text)
    text = re.sub(r"(?<!\S)만\s*(?=\d)", "1만", text)
    text = re.sub(r"(\d+0)([일이삼사오육칠팔구])(?=로)", lambda m: str(int(m[1]) + "일이삼사오육칠팔구".index(m[2]) + 1), text)
    text = re.sub(r"(?<!\S)([일이삼사오육칠팔구])(?=로 )", lambda m: str("일이삼사오육칠팔구".index(m[1]) + 1), text)
    text = re.sub(r"(?<!\d)([1-9])천", r"\g<1>000", text)
    text = re.sub(r"(\d+)만\s*(\d*)", lambda m: str(int(m[1]) * 10000 + int(m[2] or 0)), text)
    return sorted(re.findall(r"\d+(?:\.\d+)?", text))


def letters(text):
    return re.sub(r"[^가-힣]", "", text)


def resample(wav, rate, speed):
    command = ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "-",
               "-af", f"atempo={speed}", "-ar", str(RATE), "-f", "f32le", "-"]
    result = subprocess.run(command, input=wav.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(result.stdout, np.float32)


def trim(wav):
    loud = np.flatnonzero(np.abs(wav) > 0.01)
    return wav[max(0, loud[0] - RATE // 30):loud[-1] + RATE // 15]


class Narrator:
    def __init__(self):
        self.tts = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cpu", dtype=torch.bfloat16)
        self.prompt = self.tts.create_voice_clone_prompt(ref_audio=str(HERE / "voice.wav"), ref_text=SAMPLE_TEXT)
        self.ears = WhisperModel("small", device="cpu", compute_type="int8")

    def hear(self, wav):
        segments, _ = self.ears.transcribe(resample(wav, RATE, 1)[::3], language="ko", beam_size=2)
        return "".join(s.text for s in segments)

    def read(self, texts):
        """받아쓰기가 대본의 숫자와 맞을 때까지, 틀린 문장만 모아서 다시 읽는다."""
        best = {}
        for seed in range(TRIES):
            left = [t for t in texts if t not in best or best[t][0] <= 0.8]
            if not left:
                break
            torch.manual_seed(seed)
            wavs, rate = self.tts.generate_voice_clone(
                text=[to_speech(t) for t in left], language=["Korean"] * len(left), voice_clone_prompt=self.prompt * len(left))
            for text, raw in zip(left, wavs):
                wav = trim(resample(raw, rate, SPEED))
                heard = self.hear(wav)
                score = SequenceMatcher(None, letters(text), letters(heard)).ratio() - (digits(text) != digits(heard))
                if text not in best or score > best[text][0]:
                    best[text] = (score, wav, heard)
        for text in texts:
            score, _, heard = best[text]
            print(f"{'확인 필요' if score <= 0.8 else '좋음'} | {text} | {heard}", flush=True)
        return [best[t][1] for t in texts]


def main(path, narrator):
    script = load(path)
    clips, lines, at = [], [], 0
    texts = [t for scene in script["scenes"] for t in scene["say"]]
    for text, wav in zip(texts, narrator.read(texts)):
        lines.append({"text": text, "from": at / RATE, "to": (at + len(wav)) / RATE})
        clips.append(wav)
        at += len(wav)
    out = HERE / "voices"
    out.mkdir(exist_ok=True)
    name = Path(path).stem
    soundfile.write(out / f"{name}.ogg", np.concatenate(clips), RATE, format="OGG", subtype="OPUS")
    (out / f"{name}.json").write_text(json.dumps(lines, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    voice = Narrator()
    for script_path in sys.argv[1:]:
        main(script_path, voice)
