"""배경음악을 직접 만든다. 남의 음원을 쓰지 않아서 저작권 신고를 받을 일이 없다."""
import numpy as np

RATE = 48000
BEAT = 60 / 88
# 코드마다 (베이스, 기타 음 네 개). 글마다 다른 진행을 고른다
PROGRESSIONS = [
    [(48, (60, 64, 67, 72)), (45, (57, 60, 64, 69)), (41, (57, 60, 65, 69)), (43, (59, 62, 67, 71))],
    [(43, (59, 62, 67, 71)), (40, (59, 64, 67, 71)), (48, (60, 64, 67, 72)), (50, (57, 62, 66, 69))],
    [(41, (57, 60, 65, 69)), (43, (59, 62, 67, 71)), (40, (59, 64, 67, 71)), (45, (57, 60, 64, 69))],
]
PATTERN = (0, 2, 1, 3, 2, 1, 3, 2)  # 여덟 번 뜯는 순서


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def pluck(note, seconds, rng):
    """나일론 기타처럼 부드럽게 뜯는 소리: 높은 배음일수록 약하고 빨리 사라진다."""
    t = np.arange(int(seconds * RATE)) / RATE
    tone = sum(np.sin(2 * np.pi * hz(note) * k * t + rng.uniform(0, 6)) * np.exp(-t * (1.8 + 1.5 * k)) / k ** 1.7
               for k in range(1, 7))
    return tone * np.minimum(1, t / 0.006) * np.minimum(1, (seconds - t) / 0.05)


def bass(note, seconds):
    t = np.arange(int(seconds * RATE)) / RATE
    return (np.sin(2 * np.pi * hz(note) * t) + 0.25 * np.sin(4 * np.pi * hz(note) * t)) * np.exp(-1.2 * t) * np.minimum(1, t / 0.02) * np.minimum(1, (seconds - t) / 0.05)


def background(seconds, seed):
    rng = np.random.default_rng(seed)
    chords = PROGRESSIONS[seed % len(PROGRESSIONS)]
    track = np.zeros(int((seconds + 5) * RATE), dtype=np.float32)

    def put(sound, at, volume):
        start = int(at * RATE)
        track[start:start + len(sound)] += (sound * volume)[:max(0, len(track) - start)]

    for bar in range(int(seconds / (4 * BEAT)) + 1):
        root, notes = chords[bar % 4]
        at = bar * 4 * BEAT
        put(bass(root, 1.9 * BEAT), at, 0.5)
        put(bass(root, 1.9 * BEAT), at + 2 * BEAT, 0.35)
        for step, string in enumerate(PATTERN):
            volume = (0.34 if step % 4 == 0 else 0.24) * rng.uniform(0.85, 1.1)
            put(pluck(notes[string], 1.6, rng), at + step * BEAT / 2 + rng.uniform(0, 0.012), volume)
    track = track[:int(seconds * RATE)]
    fade = int(1.5 * RATE)
    track[-fade:] *= np.linspace(1, 0, fade)
    return track / np.abs(track).max()


def mix(voice, seed):
    """말할 때는 음악을 낮추고, 쉬는 사이에는 살짝 올린다."""
    window = int(0.25 * RATE)
    level = np.convolve(np.abs(voice), np.ones(window) / window, "same")
    speaking = np.clip(level / (0.15 * np.abs(voice).max()), 0, 1)
    speech_rms = np.sqrt(np.mean(voice[np.abs(voice) > 0.01] ** 2))
    music = background(len(voice) / RATE, seed)
    music *= speech_rms / np.sqrt(np.mean(music ** 2))
    volume = 10 ** ((-13 - 7 * speaking) / 20)  # 목소리보다 13~20dB 작게
    mixed = voice + music * volume
    return (mixed / max(1, np.abs(mixed).max() / 0.98)).astype(np.float32)
