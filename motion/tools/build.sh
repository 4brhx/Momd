#!/usr/bin/env bash
# Full pipeline: cues -> sound design mix -> loudness -> frames (3 sub-frames per frame,
# 180° shutter motion blur) -> H.264/AAC MP4 (1080x1920, 60 fps, BT.709).
#
#   bash tools/build.sh [frames_dir] [out.mp4]
#
#   VOICE=assets/audio/voiceover_clean.wav   use another voice track (default: original)
#   SKIP_RENDER=1                            reuse the frames already in frames_dir
#
# Needs: node + playwright (chromium), ffmpeg, python3 with numpy + scipy.
set -euo pipefail
cd "$(dirname "$0")/.."
FRAMES="${1:-frames}"
OUT="${2:-out/ibstore_reel.mp4}"
VOICE="${VOICE:-assets/audio/voiceover.wav}"
PY="${PYTHON:-python3}"
TAG="$(basename "$OUT" .mp4)"
FPS=60
SUB=3
mkdir -p out "$FRAMES"

echo "== 1/5 sound cues"
node tools/render.js --sfx assets/sfx_cues.json --sfx-only

echo "== 2/5 sound design mix ($VOICE)"
"$PY" -I tools/sfx.py "$VOICE" assets/sfx_cues.json "out/${TAG}_mix_raw.wav" 39.0

echo "== 3/5 loudness (-12.5 LUFS, -1 dBTP)"
M=$(ffmpeg -hide_banner -nostats -i "out/${TAG}_mix_raw.wav" -af loudnorm=I=-12.5:TP=-1.0:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
get() { echo "$M" | sed -n "s/.*\"$1\" : \"\([^\"]*\)\".*/\1/p"; }
ffmpeg -hide_banner -loglevel error -y -i "out/${TAG}_mix_raw.wav" -af \
  "loudnorm=I=-12.5:TP=-1.0:LRA=11:measured_I=$(get input_i):measured_TP=$(get input_tp):measured_LRA=$(get input_lra):measured_thresh=$(get input_thresh):offset=$(get target_offset):linear=true,aresample=48000" \
  -ar 48000 "out/${TAG}_mix.wav"

if [ "${SKIP_RENDER:-0}" != "1" ]; then
  echo "== 4/5 frames ($SUB sub-frames per frame)"
  rm -f "$FRAMES"/*.jpg
  node tools/render.js --out "$FRAMES" --fps $FPS --sub $SUB --workers "${WORKERS:-4}"
else
  echo "== 4/5 frames: reusing $FRAMES"
fi

echo "== 5/5 encode"
ffmpeg -hide_banner -loglevel error -stats -y \
  -framerate $((FPS * SUB)) -i "$FRAMES/%06d.jpg" -i "out/${TAG}_mix.wav" \
  -filter_complex "[0:v]tmix=frames=$SUB,select='eq(mod(n\,$SUB)\,$((SUB - 1)))',setpts=N/$FPS/TB,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]" \
  -map "[v]" -map 1:a -r $FPS \
  -c:v libx264 -preset slow -crf 17 -maxrate 28M -bufsize 56M -profile:v high -level 4.2 -tune animation \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:a aac -b:a 256k -ar 48000 -ac 2 \
  -movflags +faststart -shortest "$OUT"
echo "done -> $OUT"
