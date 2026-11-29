#!/usr/bin/env bash
# Render the README images from the HTML sources with headless Chrome (2x, retina).
#   bash assets/src/render.sh
set -euo pipefail
cd "$(dirname "$0")"
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"

shot() {  # shot <html> <theme> <width> <height> <out.png>
  # headless Chrome's viewport is shorter than --window-size, so render taller and crop
  "$CHROME" --headless --disable-gpu --hide-scrollbars --no-sandbox \
    --force-device-scale-factor=2 --window-size="$3,$(( $4 + 200 ))" \
    --screenshot="../$5" "file://$PWD/$1?theme=$2" 2>/dev/null
  python3 crop_png.py "../$5" $(( $4 * 2 ))
  echo "  assets/$5  ($(( $3 * 2 ))x$(( $4 * 2 )))"
}

shot hero.html         light 1280 640 hero-light.png
shot hero.html         dark  1280 640 hero-dark.png
shot format.html       light 1280 700 format-light.png
shot format.html       dark  1280 700 format-dark.png
shot terminal.html     dark  1280 500 terminal.png
shot before-after.html dark  1280 720 before-after.png
