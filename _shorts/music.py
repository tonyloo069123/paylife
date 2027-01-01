"""끄리상점 배경음악을 직접 합성한다. 남의 음원을 쓰지 않아서 저작권 신고를 받을 일이 없다."""
import numpy as np

RATE = 48000
BEAT = 60 / 108
CHORDS = [(48, 64, 67, 72), (45, 64, 69, 72), (41, 65, 69, 72), (43, 62, 67, 71)]
MELODY = [76, None, 79, 76, 72, None, 74, None, 72, None, 76, 74, 69, None, 72, None,
          69, 72, None, 77, 76, None, 72, None, 74, None, 71, 74, 79, None, 74, None]


def background(seconds, seed):
    size = int(seconds * RATE)
    track = np.zeros(size + 4 * RATE)
    shift = (0, 2, -3, 4, -1)[seed % 5]  # 글마다 조를 바꾼다

    def pluck(at, note, volume, decay=0.35, tones=(1, 0.35, 0.12)):
        pitch = 440 * 2 ** ((note + shift - 69) / 12)
        t = np.arange(int(RATE * decay * 4)) / RATE
        sound = sum(a * np.sin(2 * np.pi * pitch * (i * 3 + 1) * t) * np.exp(-t / decay * (1 + i * 2)) for i, a in enumerate(tones))
        start = int(at * RATE)
        track[start:start + len(sound)] += volume * sound * np.minimum(1, t / 0.004)

    for beat in range(int((seconds - 1.6) / BEAT) + 1):
        chord, at = CHORDS[beat // 4 % 4], beat * BEAT
        pluck(at, chord[0], 0.30 if beat % 2 == 0 else 0.16, 0.4, (1, 0.1))
        for note in chord[1:]:
            pluck(at + BEAT / 2, note, 0.055, 0.18)
        for half in (0, 1):
            note = MELODY[(beat * 2 + half) % len(MELODY)]
            if note and beat >= 4:
                pluck(at + half * BEAT / 2, note, 0.13, 0.28)
    for note in (60, 64, 67, 72):
        pluck(seconds - 1.5, note, 0.12, 0.6)
    track = track[:size]
    fade = int(0.6 * RATE)
    track[-fade:] *= np.linspace(1, 0, fade)
    return track / np.abs(track).max()


def mix(voice, seed):
    """말할 때는 음악을 낮추고, 쉬는 사이에는 살짝 올린다."""
    window = int(0.25 * RATE)
    total = np.concatenate([[0], np.cumsum(np.abs(voice), dtype=np.float64)])
    end = np.arange(len(voice)) + (window - 1) // 2 + 1
    level = (total[np.minimum(end, len(voice))] - total[np.maximum(end - window, 0)]) / window
    speaking = np.clip(level / (0.15 * np.abs(voice).max()), 0, 1)
    speech_rms = np.sqrt(np.mean(voice[np.abs(voice) > 0.01] ** 2))
    music = background(len(voice) / RATE, seed)
    music *= speech_rms / np.sqrt(np.mean(music ** 2))
    volume = 10 ** ((-13 - 7 * speaking) / 20)  # 목소리보다 13~20dB 작게
    mixed = voice + music * volume
    return (mixed / max(1, np.abs(mixed).max() / 0.98)).astype(np.float32)
