"""Brand-free variant of the voice-over.

Splits the voice-over into vocals and music bed with Demucs (htdemucs), then
mutes ONLY the vocals inside the windows where third-party brand names are
spoken, so the music bed keeps playing underneath.  Windows come from the
Whisper word timestamps in assets/voice_words.json.

usage: python clean_voice.py <voiceover.wav> <out.wav> [stems_dir]
"""
import sys
import wave

import numpy as np
import torch
from demucs.apply import apply_model
from demucs.pretrained import get_model

# seconds — brand names in the voice-over:
#   4.76–7.16  نتفلكس، شاهد، كابكات، دولينغو
#   22.68–24.04 بلايستيشن وXbox
#   24.56–25.04 Steam
WINDOWS = [(4.74, 7.14), (22.64, 24.03), (24.53, 25.03)]
FADE = 0.035


def read_wav(path):
    with wave.open(path) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768
    return x.reshape(-1, ch).T, sr                       # [ch, n]


def write_wav(path, x, sr):
    x = np.clip(x, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def main():
    src, out = sys.argv[1], sys.argv[2]
    stems_dir = sys.argv[3] if len(sys.argv) > 3 else None
    x, sr = read_wav(src)
    assert sr == 44100, "htdemucs expects 44.1 kHz"
    if x.shape[0] == 1:
        x = np.repeat(x, 2, axis=0)
    wav = torch.from_numpy(x)
    ref = wav.mean(0)
    mean, std = ref.mean(), ref.std()
    model = get_model("htdemucs")
    model.eval()
    with torch.no_grad():
        est = apply_model(model, ((wav - mean) / std)[None], device="cpu", split=True, overlap=0.25, progress=False)[0]
    est = est * std + mean                                 # [sources, ch, n]
    vocals = est[model.sources.index("vocals")].mean(0).numpy()
    music = (est.sum(0).mean(0).numpy() - vocals)

    # gain envelope for the vocals: 0 inside the brand windows, cosine fades at the edges
    t = np.arange(len(vocals)) / sr
    g = np.ones_like(vocals)
    for a, b in WINDOWS:
        inside = (t >= a) & (t <= b)
        g[inside] = 0
        fin = (t > a - FADE) & (t < a)
        g[fin] = np.minimum(g[fin], 0.5 + 0.5 * np.cos(np.pi * (t[fin] - (a - FADE)) / FADE))
        fout = (t > b) & (t < b + FADE)
        g[fout] = np.minimum(g[fout], 0.5 - 0.5 * np.cos(np.pi * (t[fout] - b) / FADE))
    clean = music + vocals * g
    write_wav(out, clean, sr)
    if stems_dir:
        write_wav(f"{stems_dir}/vocals.wav", vocals, sr)
        write_wav(f"{stems_dir}/music.wav", music, sr)
    print(f"wrote {out}; muted vocals in {WINDOWS}")


if __name__ == "__main__":
    main()
