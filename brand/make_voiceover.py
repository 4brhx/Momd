#!/usr/bin/env python3
"""The voice-over of the "من فكرة لموقع شغّال" ad: audio/vo/idea_{i}.wav, one clip per line.

The voice is Chatterbox Multilingual (Resemble AI, MIT licence: free, commercial use allowed),
run locally on the CPU. Each line below is the take that a Whisper check heard word for word,
with the settings and seed that made it. build.py places the clips (ID_VO) and ducks the music.

  # 1. generate the takes (needs: pip install torch==2.6.0 torchaudio==2.6.0 chatterbox-tts==0.1.7)
  python3 make_voiceover.py --generate TAKES_DIR
  # 2. clean them into audio/vo/ (needs ffmpeg)
  python3 make_voiceover.py --process TAKES_DIR

Processing: pauses over 0.22 s squeezed to 0.16 s, silence trimmed (0.1 s kept before the
voice), 90 Hz high-pass, light compression, sped up only as far as the line's slot needs
(atempo keeps the pitch), 48 kHz, levelled to the same loudness.
"""
import argparse
import os
import subprocess
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
# (text, exaggeration, cfg weight, seed, slot in seconds)
LINES = [('عندك مشروع؟ والفكرة بعدها على ورق؟', 0.7, 0.5, 2, 2.75),
         ('نحوّلها لموقع شَغّال.', 0.7, 0.5, 3001, 2.6),
         ('نسمع فكرتك، نصمم، نبني، ونطلقه.', 0.5, 0.5, 2000, 3.3),
         ('موقع، متجر، أو نظام إدارة.', 0.7, 0.5, 5002, 2.6),
         ('دز رسالة، وكلّمنا عن مشروعك.', 0.7, 0.5, 6001, 3.1)]


def generate(takes):
    import torch
    import torchaudio as ta
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    os.makedirs(takes, exist_ok=True)
    model = ChatterboxMultilingualTTS.from_pretrained(device='cpu')
    for i, (text, exag, cfg, seed, _) in enumerate(LINES):
        torch.manual_seed(seed)
        wav = model.generate(text, language_id='ar', exaggeration=exag, cfg_weight=cfg)
        ta.save(os.path.join(takes, f'idea_{i}.wav'), wav, model.sr)


def ffmpeg(src, dst, af):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-af', af, '-ac', '1', '-ar', '48000', dst], check=True)


def read(path):
    with wave.open(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32767.0, w.getframerate()


def process(takes):
    dst_dir = os.path.join(HERE, 'audio', 'vo')
    os.makedirs(dst_dir, exist_ok=True)
    squeeze = ('silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.1:stop_periods=-1:'
               'stop_duration=0.22:stop_threshold=-45dB:stop_silence=0.16')
    for i, (_, _, _, _, slot) in enumerate(LINES):
        src, dst = os.path.join(takes, f'idea_{i}.wav'), os.path.join(dst_dir, f'idea_{i}.wav')
        ffmpeg(src, dst + '.tmp.wav', squeeze)
        y, sr = read(dst + '.tmp.wav')
        speed = min(1.25, max(1.0, len(y) / sr / slot))
        ffmpeg(src, dst + '.tmp.wav', f'{squeeze},highpass=f=90,'
               'acompressor=threshold=-22dB:ratio=3:attack=6:release=90:makeup=2,'
               f'atempo={speed:.4f}')
        y, sr = read(dst + '.tmp.wav')
        os.remove(dst + '.tmp.wav')
        y = y * 10 ** (-17 / 20) / (np.sqrt(np.mean(y ** 2)) + 1e-9)       # -17 dBFS RMS
        y = np.tanh(y / 0.95) * 0.95                                       # no peak past -0.4 dBFS
        fade = int(0.01 * sr)
        y[:fade] *= np.linspace(0, 1, fade)
        y[-fade:] *= np.linspace(1, 0, fade)
        with wave.open(dst, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes((y * 32767).astype(np.int16).tobytes())
        print(f'idea_{i}.wav  {len(y) / sr:.2f} s  (x{speed:.2f})')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--generate', metavar='TAKES_DIR')
    ap.add_argument('--process', metavar='TAKES_DIR')
    A = ap.parse_args()
    if A.generate:
        generate(A.generate)
    if A.process:
        process(A.process)
