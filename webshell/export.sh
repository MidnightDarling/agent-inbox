#!/bin/sh
# Trial tooling: turn one canvas board into a page that stands on its own.
# Usage: export.sh <canvas folder> [board name] [state as JSON]
# The canvas folder holds render.js, marks/ and project/<board>.dc.html.
set -e
CANVAS="$1"
BOARD="${2:-Panel}"
STATE="$3"
[ -n "$STATE" ] || STATE="{}"
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/page"
mkdir -p "$OUT/marks"
cp "$CANVAS"/marks/*.png "$OUT/marks/"
node "$CANVAS/render.js" "$CANVAS/project/$BOARD.dc.html" "$OUT/panel.html" "$STATE"
# The canvas serves images from /_blob/<id>; here they are plain files.
sed -i '' "s#/_blob/b6d54aa07fa15ea1d70be318b6254a86#marks/claude.png#g; s#/_blob/f9f89877f11023f319306437d247eb9f#marks/gpt.png#g; s#/_blob/a64c29e85e86ac4e289cb58f5b497baa#marks/kimi.png#g; s#/_blob/8221d380151fa7fc3402a6372e741454#marks/ag.png#g; s#/_blob/f949c38d44ac9b09b6b0fe50732c7354#marks/zcode.png#g; s#/_blob/f9405084b169100fe7a9feea613eafe3#marks/noise-a.png#g; s#/_blob/f21dd979f50c33aa2e47b3a6474b9f4b#marks/noise-b.png#g; s#/_blob/6879b19b4d72d40561eee22a20561fe8#marks/hermes.png#g; s#/_blob/37acda3889a4282a0a861f5f09d974ec#marks/hermes-mask.png#g; s#/_blob/bcb9e71a18e0e4a9c43fa89da75a6288#marks/hermes-girl.png#g" "$OUT/panel.html"
# A floating panel has no room around it: drop the board's backdrop and let the desktop show through.
sed -i '' 's#</head>#<link rel="stylesheet" href="../floating.css"><link rel="stylesheet" href="../trial.css"><link rel="stylesheet" href="../rail.css"></head>#; s#</body>#<script src="../trial.js"></script><script src="../rail.js"></script></body>#' "$OUT/panel.html"
if grep -q "/_blob/" "$OUT/panel.html"; then echo "unmapped image left in page" >&2; exit 1; fi
echo "exported $OUT/panel.html"
