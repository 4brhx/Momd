#!/usr/bin/env bash
# Full pipeline: frames -> soundtrack -> MP4 (1080x1920, 24 fps, 10 s loop).
# usage: ./render.sh FONT_DIR IMG1 IMG2 ... IMG11
#   FONT_DIR must contain Marhey.ttf and Vibes.ttf (Google Fonts).
#   IMG1 = planter with the star; IMG2..IMG11 = the other cards, in order.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
fonts="$1"; shift
work="$(mktemp -d)"
python3 "$here/make_reel.py" --images "$@" --fonts "$fonts" --out "$work/frames" --cache "$work/cache"
python3 "$here/make_audio.py" "$work/track.wav"
ffmpeg -v error -y -framerate 12 -i "$work/frames/u_%03d.png" -i "$work/track.wav" \
  -filter_complex "[0:v]fps=24,format=yuv420p[v]" -map "[v]" -map 1:a \
  -c:v libx264 -preset slow -crf 18 -profile:v high -level 4.1 -tag:v avc1 \
  -c:a aac -b:a 192k -ar 48000 -movflags +faststart -t 10 "$here/shababeek_reel.mp4"
echo "wrote $here/shababeek_reel.mp4"
