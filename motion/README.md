# IB Store — Promo Reel (Motion Graphics)

إعلان موشن جرافيك عمودي (1080×1920، 60fps) لموقع **[ibstore.online](https://www.ibstore.online)**،
مبني على نفس ألوان وخطوط وواجهة الموقع، ومركّز على نتفلكس، ومتزامن كلمة بكلمة مع التعليق الصوتي.

A vertical (9:16, 60 fps) motion-graphics reel for IB Store, built from the site's own design
tokens, fonts and product images, with the Netflix offer as the hero, synced word-by-word
to the supplied voice-over.

## Output

`dist/ibstore_reel.mp4` — H.264 High / AAC 256k, 1080×1920, 60 fps, BT.709, ~39 s,
loudness −12.5 LUFS (true peak ≤ −1 dBTP), real motion blur (3 sub-frames per frame, 180° shutter).

## How it is made

| Piece | What |
|---|---|
| `index.html` | Stage (1080×1920), CSS using the site tokens (`--bg #F5F4F7`, `--ink #121116`, `--muted #6E6B76`, `--line #E6E4EA`…) and a pixel-faithful recreation of the store UI (header, search, hero banner, tabs, chips, product cards, product page, bottom nav). |
| `js/main.js` | One paused GSAP timeline. Every scene is keyed to word timings from the voice-over; `window.__seek(t)` renders any frame deterministically. Also exports the sound-effect cue list. |
| `tools/render.js` | Serves the page, opens N headless Chromium workers and screenshots every sub-frame. |
| `tools/sfx.py` | Synthesises all effects from scratch (whooshes, pops, typing, impacts, chime, logo sting), adds a short reverb and mixes them under the voice. |
| `tools/build.sh` | Whole pipeline → `out/ibstore_reel.mp4`. |
| `tools/cutout.py` | Cuts the product logos out of the store's product tiles (border flood-fill, edge choke, colour decontamination). |
| `assets/voice_words.json` | Word timestamps of the voice-over (Whisper large-v3). |

Fonts: **SA Hazm** + **Thmanyah Sans** (the site's own fonts, used for all recreated UI) and
**IBM Plex Sans Arabic** (OFL) for the big kinetic headlines. Product images come from the store.

## Rebuild

```bash
npm install                          # gsap (already vendored in vendor/)
pip install numpy scipy              # for tools/sfx.py
bash tools/build.sh                  # → out/ibstore_reel.mp4
```

Preview in a browser: serve the folder (`npx serve .`) and open `index.html` (plays in real
time; `index.html?t=12.5` freezes a frame).

## Scene map (seconds)

| t | Voice | Visual |
|---|---|---|
| 0.0 | مو كل اشتراك رخيص… يعني مضمون | Product-shot hook: a black IB Store card enters in 3D under studio light while the statement lands above it; on "يعني" it flips and a guarantee seal draws itself on "مضمون" (ink highlight in sync) |
| 2.3 | احنا نوفر لك الاثنين | 3D two-card shot: the card splits into two solid cards — "مضمون" (seal) and "رخيص" — that fan out in depth while the camera orbits; on "الاثنين" they slam into one card that flips to the IB Store side and shrinks into the IB logo |
| 3.7 | بموقع واحد | One camera pull-back: the logo becomes the store's header logo while the site materialises around it |
| 4.4 | نتفلكس، شاهد، كابكات، دولينغو | Netflix card lifts → dark iris → Netflix hero (red light), Shahid / CapCut / Duolingo dock around it |
| 7.1 | كل التطبيقات اللي ببالك واللي تعجبك | 3D wall of every app in the store, Netflix tile in front |
| 9.5 | بأسعار تنافسية | Netflix product page: prices count up, "وفّر" badges |
| 10.8 | وتفعيل سريع ومباشر | "أضف للسلة" tapped → progress → "تم التفعيل" |
| 12.5 | والأهم… ضمان حقيقي بعد الشراء | Dark: shield draws, check, "بعد الشراء" |
| 15.0 | وإذا صار عندك سؤال… فريقنا موجود | Support chat, typing indicator, reply, "بأسرع وقت" |
| 19.9 | وعروضنا مو بس للتطبيقات | Store category tabs |
| 21.5 | بلايستيشن، Xbox، ألعاب Steam، أونلاين وأوفلاين | Dark: PS Plus / Game Pass / Steam cards, online ↔ offline toggle |
| 26.1 | يعني كل اشتراكاتك بمكان واحد وبأسعار تنافسية | Apps glide into the phone, real price tags appear |
| 29.2 | موقع IB Store هو الحل الحقيقي… | Mirror of the opening: one camera push into the store's header logo, then "IB Store" and "الحل الحقيقي" (ink highlight) |
| 33.9 | زور موقعنا والرابط موجود بالبايو | Calm end card: the link as clean text with a drawn underline, "الرابط بالبايو ↑", one soft light pass over the logo |
