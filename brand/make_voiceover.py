#!/usr/bin/env python3
"""The Iraqi-dialect voice-over of the "من فكرة لموقع شغّال" ad: audio/vo/idea_{i}.wav, one clip per line.

The voice is Habibi-TTS, the Specialized/IRQ model (F5-TTS trained on Iraqi Arabic, Apache-2.0: free,
commercial use allowed), run locally on the CPU. F5-TTS speaks in the voice of a reference clip:
audio/vo/ref_irq.wav, a synthetic voice (the Chatterbox Multilingual voice, MIT, re-spoken by the IRQ
model), so no real person's voice is copied. Each line below is the take that a Whisper check heard
word for word and that an Arabic dialect classifier placed in the Gulf/Iraqi group.
build.py places the clips (ID_VO) and ducks the music under them.

  # 1. generate the takes (needs: pip install torch==2.6.0 torchaudio==2.6.0 f5-tts habibi-tts==0.1.3)
  python3 make_voiceover.py --generate TAKES_DIR
  # 2. clean them into audio/vo/ (needs ffmpeg)
  python3 make_voiceover.py --process TAKES_DIR

Processing: pauses over 0.22 s squeezed to 0.16 s, silence trimmed (0.1 s kept before the
voice), 90 Hz high-pass, light compression, sped up only as far as the line's slot needs
(atempo keeps the pitch), 48 kHz, levelled to the same loudness, then short pauses where a
word has to wait for its picture.
"""
import argparse
import os
import subprocess
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, 'audio', 'vo', 'ref_irq.wav')
REF_TEXT = 'إحنا نحوّلها لويب سايت شغّال. موقع، متجر، لو نظام إدارة.'
# (text, seed, slot in seconds, pauses added after processing: [(near this time in s, seconds of silence)])
LINES = [('عندك مشروع؟ والفكرة بعدها على الورق؟', 102, 2.75, []),
         ('إحنا نحوّلها لويب سايت شغّال.', 1100, 2.6, []),
         ('نسمع فكرتك، نصمّم، نبني، ونطلقه.', 2100, 3.3, [(1.28, 0.14), (1.58, 0.30)]),  # one word per step
         ('موقع، متجر، لو نظام إدارة.', 3100, 2.6, []),
         ('دز رسالة، واحچيلنا عن مشروعك.', 4102, 3.1, [])]


def generate(takes):
    import soundfile as sf
    import torch
    from importlib.resources import files
    from cached_path import cached_path
    from omegaconf import OmegaConf
    from f5_tts.infer.utils_infer import load_model, load_vocoder, preprocess_ref_audio_text
    from f5_tts.model import DiT
    from habibi_tts.infer.utils_infer import infer_process
    os.makedirs(takes, exist_ok=True)
    cfg = OmegaConf.load(str(files('f5_tts').joinpath('configs/F5TTS_v1_Base.yaml')))
    ckpt = str(cached_path('hf://SWivid/Habibi-TTS/Specialized/IRQ/model_100000.safetensors'))
    vocab = str(cached_path('hf://SWivid/Habibi-TTS/Specialized/IRQ/vocab.txt'))
    model = load_model(DiT, cfg.model.arch, ckpt, mel_spec_type='vocos', vocab_file=vocab, device='cpu')
    vocoder = load_vocoder(vocoder_name='vocos', device='cpu')
    ref_audio, ref_text = preprocess_ref_audio_text(REF, REF_TEXT)
    for i, (text, seed, _, _) in enumerate(LINES):
        torch.manual_seed(seed)
        wav, sr, _ = infer_process(ref_audio, ref_text, text, model, vocoder, nfe_step=32,
                                   cfg_strength=2.0, device='cpu', show_info=lambda *a: None)
        sf.write(os.path.join(takes, f'idea_{i}.wav'), wav, sr)


def ffmpeg(src, dst, af):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-af', af, '-ac', '1', '-ar', '48000', dst], check=True)


def read(path):
    with wave.open(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32767.0, w.getframerate()


def add_pauses(y, sr, pauses):
    """Silence inserted at the quietest 10 ms within 80 ms of each time, with 5 ms fades."""
    for t, dur in sorted(pauses, reverse=True):
        hop, lo, hi = int(0.005 * sr), int((t - 0.08) * sr), int((t + 0.08) * sr)
        rms = [np.sqrt(np.mean(y[k:k + 2 * hop] ** 2)) for k in range(lo, hi, hop)]
        cut = lo + hop * int(np.argmin(rms)) + hop
        y = y.copy()
        y[cut - hop:cut] *= np.linspace(1, 0, hop)
        y[cut:cut + hop] *= np.linspace(0, 1, hop)
        y = np.concatenate([y[:cut], np.zeros(int(dur * sr)), y[cut:]])
    return y


def process(takes):
    dst_dir = os.path.join(HERE, 'audio', 'vo')
    os.makedirs(dst_dir, exist_ok=True)
    squeeze = ('silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.1:stop_periods=-1:'
               'stop_duration=0.22:stop_threshold=-45dB:stop_silence=0.16')
    for i, (_, _, slot, pauses) in enumerate(LINES):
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
        y = add_pauses(y, sr, pauses)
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
