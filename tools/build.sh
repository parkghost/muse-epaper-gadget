#!/usr/bin/env bash
# Build the firmware for every board in boards.json and assemble the install
# page in site/. Runs inside ESP-IDF v6.0.3 with idf.py on PATH (the
# espressif/idf:v6.0.3 image after export.sh).
#
# Usage: tools/build.sh [VERSION]   (VERSION stamps the page's module URLs)
#
# The images carry no SDK token: the page sends the user's own after
# installing.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK="$ROOT/sdk"
SITE="$ROOT/site"
SDK_URL="https://github.com/parkghost/muse-gadget-sdk"
VERSION="${1:-$(git -C "$ROOT" rev-parse HEAD)}"

rm -rf "$SITE"
mkdir -p "$SITE/firmware" "$ROOT/dist"

python3 -c 'import json, sys
for b in json.load(open(sys.argv[1])): print(b["board"], b["name"], sep="\t")' "$ROOT/boards.json" |
while IFS=$'\t' read -r board name; do
    # No SDK token in a published image, whatever this machine has.
    (cd "$SDK/esp32" && rm -rf "build-$board" &&
        MUSE_SDK_TOKEN_FRAGMENT= tools/board.sh "$board" build)
    build="$SDK/esp32/build-$board"
    if grep -q '^CONFIG_GADGET_SDK_TOKEN="[^"]' "$build/sdkconfig"; then
        echo "error: $board was built with an SDK token" >&2
        exit 1
    fi
    python3 "$SDK/web-flasher/make_manifest.py" "$build" "$SITE/firmware/$board" "Muse Gadget ($name)"
    # The same images for esptool, with the offsets to flash them at.
    (cd "$build" && python3 -c 'import sys, zipfile
with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as z:
    for f in sys.argv[2:]: z.write(f)' "$ROOT/dist/$board.zip" flash_args bootloader/bootloader.bin \
        partition_table/partition-table.bin phy_init_data.bin muse-gadget.bin)
done

cp "$SDK"/web-flasher/index.html "$SDK"/web-flasher/*.js "$SITE/"
cp "$ROOT/boards.json" "$SITE/"
cp "$ROOT/page/pair-confirm.js" "$SITE/"
cp -R "$ROOT/page/img" "$SITE/"
mkdir "$SITE/vendor"
cp -R "$SDK/web-flasher/vendor/esp-web-tools" "$SITE/vendor/"
python3 "$ROOT/tools/customize_site.py" "$SITE" "$SDK_URL"
python3 "$SDK/web-flasher/stamp_modules.py" "$SITE" "$VERSION"
# The footer links the SDK commit the firmware was built from.
printf '{"commit": "%s"}\n' "$(git -C "$SDK" rev-parse HEAD)" > "$SITE/build.json"
echo "site ready in $SITE"
