# IB Store — Promo Reel (Motion Graphics)

إعلان موشن جرافيك عمودي (1080×1920، 60fps) لموقع **[ibstore.online](https://www.ibstore.online)**،
بنفس ألوان وخطوط وواجهة الموقع، متزامن كلمة بكلمة مع التعليق الصوتي — ونسخة **آمنة للإعلانات**:
بدون أي شعار أو اسم أو هوية بصرية لشركة ثانية (كل المنتجات معروضة بفئات وأيقونات أصلية).

A vertical (9:16, 60 fps) motion-graphics reel for IB Store, built from the site's own design
tokens and fonts, synced word-by-word to the supplied voice-over. The visuals contain **no
third-party logos, names or brand styling** — products are shown as original category art.

## Output

| File | Visuals | Voice |
|---|---|---|
| `dist/ibstore_reel_ads.mp4` | brand-free | brand names removed from the voice (music bed kept) — **for paid ads** |
| `dist/ibstore_reel.mp4` | brand-free | original voice-over |

H.264 High / AAC 256k, 1080×1920, 60 fps, BT.709, 39 s, −12.5 LUFS (true peak ≤ −1 dBTP),
real motion blur (3 sub-frames per frame, 180° shutter).

## How it is made

| Piece | What |
|---|---|
| `index.html` | Stage (1080×1920), CSS using the site tokens (`--bg #F5F4F7`, `--ink #121116`, `--muted #6E6B76`, `--line #E6E4EA`…), a recreation of the store UI with neutral content. |
| `js/main.js` | One paused GSAP timeline keyed to the voice-over word timings; `window.__seek(t)` renders any frame deterministically. `CAT` + `catArt()` draw the original category tiles (movies, music, games, design, AI, languages…). Exports the sound-effect cue list. |
| `tools/render.js` | Serves the page, opens N headless Chromium workers and screenshots every sub-frame. |
| `tools/sfx.py` | Synthesises all effects from scratch (whooshes, pops, glitch, impacts, chime, logo sting), short reverb, mix under the voice. |
| `tools/clean_voice.py` | Demucs vocal/music split; mutes the vocals only where brand names are spoken, keeps the music bed. |
| `tools/build.sh` | Whole pipeline → MP4 (`VOICE=…` picks the voice track, `SKIP_RENDER=1` reuses frames). |
| `assets/voice_words.json` | Word timestamps of the voice-over (Whisper large-v3). |

Fonts: **SA Hazm** + **Thmanyah Sans** (the site's own fonts, for the recreated UI) and
**IBM Plex Sans Arabic** (OFL) for the big kinetic headlines.

## Rebuild

```bash
npm install                                   # gsap (already vendored in vendor/)
pip install numpy scipy                       # tools/sfx.py
bash tools/build.sh frames out/ibstore_reel.mp4
VOICE=assets/audio/voiceover_clean.wav SKIP_RENDER=1 bash tools/build.sh frames out/ibstore_reel_ads.mp4
```

Preview: serve the folder (`npx serve .`) and open `index.html` (real time; `index.html?t=12.5`
freezes a frame).

## Scene map (seconds)

| t | Voice | Visual |
|---|---|---|
| 0.0 | مو كل اشتراك رخيص… يعني مضمون | Dark scroll-stopper: words slam in on the beat, "رخيص" glitches, a flash flips to the bright brand theme on "مضمون" (ink highlight) |
| 2.3 | احنا نوفر لك الاثنين | "مضمون + رخيص" on one line; the ink box stretches across both, then morphs into the IB logo square |
| 3.9 | بموقع واحد | Camera pulls back from the logo into the store (neutral products) |
| 4.6 | (list of apps) | Dark iris into a movies & series hero (original violet play tile), three more categories dock on the beats |
| 7.1 | كل التطبيقات اللي ببالك واللي تعجبك | 3D wall of category tiles, IB logo tile in front |
| 9.5 | بأسعار تنافسية | Product page: prices count up, "وفّر" badges |
| 10.8 | وتفعيل سريع ومباشر | "أضف للسلة" → progress → "تم التفعيل" |
| 12.5 | والأهم… ضمان حقيقي بعد الشراء | Dark: shield draws, check, "بعد الشراء" |
| 15.0 | وإذا صار عندك سؤال… فريقنا موجود | Support chat, typing indicator, reply, "بأسرع وقت" |
| 19.9 | وعروضنا مو بس للتطبيقات | Store category tabs |
| 21.5 | (gaming) أونلاين وأوفلاين | Dark: console / online / PC game cards, online ↔ offline toggle |
| 26.1 | يعني كل اشتراكاتك بمكان واحد وبأسعار تنافسية | Categories glide into the phone, price tags appear |
| 29.2 | موقع IB Store هو الحل الحقيقي… | One camera push into the store's logo, "IB Store", "الحل الحقيقي" |
| 33.9 | زور موقعنا والرابط موجود بالبايو | Calm end card: the link with a drawn underline, "الرابط بالبايو ↑" |
