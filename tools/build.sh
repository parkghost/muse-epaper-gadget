#!/usr/bin/env bash
# Build the firmware for every board in boards.json and assemble the install
# page in site/. Runs inside ESP-IDF v6.0.3 with idf.py on PATH (the
# espressif/idf:v6.0.3 image after export.sh).
#
# Usage:
#   tools/build.sh [VERSION]            Build every board and assemble site/
#   tools/build.sh --board BOARD        Build one board into site/firmware/BOARD and dist/BOARD.zip
#   tools/build.sh --assemble [VERSION] Assemble site/ from existing site/firmware/
#
# The images carry no SDK token: the page sends the user's own after
# installing.
#
# A boards.json entry builds the SDK board "sdk_board" (default: its "board")
# with the sdkconfig lines in "fragment" added last, so two entries can be the
# same board built two ways; each fragment line must end up in the build.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK="$ROOT/sdk"
SITE="$ROOT/site"
SDK_URL="https://github.com/parkghost/muse-gadget-sdk"

MODE="all"
ONLY_BOARD=""
VERSION=""

case "${1:-}" in
    --board)
        MODE="board"
        ONLY_BOARD="${2:?usage: tools/build.sh --board BOARD}"
        ;;
    --assemble)
        MODE="assemble"
        VERSION="${2:-$(git -C "$ROOT" rev-parse HEAD)}"
        ;;
    *)
        VERSION="${1:-$(git -C "$ROOT" rev-parse HEAD)}"
        ;;
esac

build_boards() {
    mkdir -p "$SITE/firmware" "$ROOT/dist"
    local found=0
    while IFS='|' read -r board sdk_board fragment name; do
        if [ -n "$ONLY_BOARD" ] && [ "$board" != "$ONLY_BOARD" ]; then
            continue
        fi
        found=1
        # The fragment rides in the token's slot, which board.sh adds last. It
        # holds no token, so no SDK token gets into a published image.
        frag=""
        [ -n "$fragment" ] && frag="$ROOT/$fragment"
        (cd "$SDK/esp32" && rm -rf "build-$sdk_board" &&
            MUSE_SDK_TOKEN_FRAGMENT="$frag" tools/board.sh "$sdk_board" build)
        build="$SDK/esp32/build-$sdk_board"
        if grep -q '^CONFIG_GADGET_SDK_TOKEN="[^"]' "$build/sdkconfig"; then
            echo "error: $board was built with an SDK token" >&2
            exit 1
        fi
        if [ -n "$frag" ]; then
            grep -v '^#' "$frag" | grep -v '^$' | while read -r want; do
                grep -qxF "$want" "$build/sdkconfig" || { echo "error: $board: $want didn't take" >&2; exit 1; }
            done
        fi
        rm -rf "$SITE/firmware/$board"
        python3 "$SDK/web-flasher/make_manifest.py" "$build" "$SITE/firmware/$board" "Muse Gadget ($name)"
        # The same images for esptool, with the offsets to flash them at.
        (cd "$build" && python3 -c 'import sys, zipfile
with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as z:
    for f in sys.argv[2:]: z.write(f)' "$ROOT/dist/$board.zip" flash_args bootloader/bootloader.bin \
            partition_table/partition-table.bin phy_init_data.bin muse-gadget.bin)
    done < <(python3 -c 'import json, sys
for b in json.load(open(sys.argv[1])):
    print(b["board"], b.get("sdk_board", b["board"]), b.get("fragment", ""), b["name"], sep="|")' "$ROOT/boards.json")

    if [ -n "$ONLY_BOARD" ] && [ "$found" -eq 0 ]; then
        echo "error: unknown board '$ONLY_BOARD' in boards.json" >&2
        exit 1
    fi
}

assemble_site() {
    mkdir -p "$SITE"
    cp "$SDK"/web-flasher/index.html "$SDK"/web-flasher/*.js "$SITE/"
    cp "$ROOT/boards.json" "$SITE/"
    cp "$ROOT/page/pair-confirm.js" "$SITE/"
    cp "$ROOT/page/device-tabs.js" "$SITE/"
    cp "$ROOT/page/board-options.js" "$SITE/"
    rm -rf "$SITE/img" "$SITE/vendor"
    cp -R "$ROOT/page/img" "$SITE/"
    mkdir "$SITE/vendor"
    cp -R "$SDK/web-flasher/vendor/esp-web-tools" "$SITE/vendor/"
    python3 "$ROOT/tools/customize_site.py" "$SITE" "$SDK_URL"
    python3 "$SDK/web-flasher/stamp_modules.py" "$SITE" "$VERSION"
    # The footer links the SDK commit the firmware was built from.
    printf '{"commit": "%s"}\n' "$(git -C "$SDK" rev-parse HEAD)" > "$SITE/build.json"
    echo "site ready in $SITE"
}

if [ "$MODE" = "all" ]; then
    rm -rf "$SITE"
    build_boards
    assemble_site
elif [ "$MODE" = "board" ]; then
    build_boards
elif [ "$MODE" = "assemble" ]; then
    assemble_site
fi
