#!/usr/bin/env bash
# Build the firmware for every board in boards.json and assemble the install
# pages in site/. Building runs inside ESP-IDF v6.0.3 with idf.py on PATH (the
# espressif/idf:v6.0.3 image after export.sh); --pack, --fetch and --assemble
# need only Python (and gh, for --fetch).
#
# Usage:
#   tools/build.sh [VERSION]               Build every board, pack and assemble site/
#   tools/build.sh --board BOARD [VERSION] Build one board into dist/
#   tools/build.sh --pack [VERSION]        Pack the boards in dist/ into dist/installer.zip
#   tools/build.sh --fetch [TAG]           Unpack a release's installer.zip (default: the latest) into dist/
#   tools/build.sh --missing               List the boards the pages need and dist/installer/ lacks
#   tools/build.sh --assemble              Assemble site/ from dist/installer/
#
# dist/installer/ holds everything of a release the install pages need: each
# board's firmware, the web flasher of the SDK it was built from (another
# SDK's flasher can refuse its manifests) and release.json. So the pages can
# change and deploy without building any firmware.
#
# VERSION is a release's, X.Y.Z: the firmware reports it. Without one it
# reports the SDK's own version, X.Y.Z+g<commit>.
#
# The images carry no SDK token: the page sends the user's own after
# installing.
#
# A boards.json entry builds the SDK board "sdk_board" (default: its "board")
# with the sdkconfig lines in "fragment" added last, so two entries can be the
# same board built two ways; each fragment line must end up in the build.
#
# Each pages.json entry gets its own install page, site/PATH/, with only its
# boards; site/index.html links to them. The paths and the panel_key values in
# boards.json are public links (short URLs): don't rename them.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK="$ROOT/sdk"
SITE="$ROOT/site"
DIST="$ROOT/dist"
INSTALLER="$DIST/installer"
FLASHER="$INSTALLER/web-flasher"
SDK_URL="https://github.com/parkghost/muse-gadget-sdk"

MODE="all"
ONLY_BOARD=""
VERSION=""
TAG=""

case "${1:-}" in
    --board)
        MODE="board"
        ONLY_BOARD="${2:?usage: tools/build.sh --board BOARD [VERSION]}"
        VERSION="${3:-}"
        ;;
    --pack)
        MODE="pack"
        VERSION="${2:-}"
        ;;
    --fetch)
        MODE="fetch"
        TAG="${2:-}"
        ;;
    --missing)
        MODE="missing"
        ;;
    --assemble)
        MODE="assemble"
        ;;
    -*)
        echo "error: unknown option $1" >&2
        exit 2
        ;;
    *)
        VERSION="${1:-}"
        ;;
esac
if [ -n "$VERSION" ] && ! [[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "error: version '$VERSION' isn't X.Y.Z" >&2
    exit 2
fi

build_boards() {
    mkdir -p "$INSTALLER/firmware"
    if [ -n "$VERSION" ]; then
        # board.sh has no option for the version: hand it to its idf.py calls.
        export MUSE_RELEASE_VERSION="$VERSION"
        idf.py() { command idf.py "-DPROJECT_VER=$MUSE_RELEASE_VERSION" "$@"; }
        export -f idf.py
    fi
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
        rm -rf "$INSTALLER/firmware/$board"
        python3 "$SDK/web-flasher/make_manifest.py" "$build" "$INSTALLER/firmware/$board" "Muse Gadget ($name)"
        # The same images for esptool, with the offsets to flash them at.
        # flash_args lists them, "OFFSET FILE" a line after the options: boards
        # with two app slots have ota_data_initial.bin too.
        (cd "$build" && python3 -c 'import sys, zipfile
images = [line.split()[1] for line in open("flash_args") if line.startswith("0x")]
with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as z:
    for f in ["flash_args", *images]: z.write(f)' "$DIST/$board.zip")
    done < <(python3 -c 'import json, sys
for b in json.load(open(sys.argv[1])):
    print(b["board"], b.get("sdk_board", b["board"]), b.get("fragment", ""), b["name"], sep="|")' "$ROOT/boards.json")

    if [ -n "$ONLY_BOARD" ] && [ "$found" -eq 0 ]; then
        echo "error: unknown board '$ONLY_BOARD' in boards.json" >&2
        exit 1
    fi
}

# Complete dist/installer/ around the boards' firmware, and zip it.
pack() {
    rm -rf "$FLASHER"
    mkdir -p "$FLASHER/vendor"
    cp "$SDK"/web-flasher/index.html "$SDK"/web-flasher/*.js "$SDK"/web-flasher/stamp_modules.py "$FLASHER/"
    cp -R "$SDK/web-flasher/vendor/esp-web-tools" "$FLASHER/vendor/"
    python3 - "$ROOT/boards.json" "$INSTALLER" "$(git -C "$SDK" rev-parse HEAD)" "$VERSION" <<'EOF'
import json, sys
from pathlib import Path
boards, installer, commit, wanted = json.load(open(sys.argv[1])), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
versions = {}
for b in boards:
    manifest = installer / "firmware" / b["board"] / "manifest.json"
    if not manifest.is_file():
        sys.exit(f"error: {b['board']} isn't built")
    versions[b["board"]] = json.loads(manifest.read_text())["version"]
if len(set(versions.values())) != 1 or (wanted and wanted not in versions.values()):
    sys.exit(f"error: expected one firmware version{' ' + wanted if wanted else ''}, found {versions}")
release = {"version": versions[boards[0]["board"]], "sdk_commit": commit}
(installer / "release.json").write_text(json.dumps(release, indent=2) + "\n")
EOF
    rm -f "$DIST/installer.zip"
    (cd "$INSTALLER" && python3 -m zipfile -c "$DIST/installer.zip" firmware web-flasher release.json)
    echo "packed $DIST/installer.zip"
}

# Unpack the installer.zip of release TAG, or of the one GitHub marks as latest.
fetch() {
    mkdir -p "$DIST"
    (cd "$ROOT" && gh release download ${TAG:+"$TAG"} --pattern installer.zip --dir "$DIST" --clobber)
    rm -rf "$INSTALLER"
    python3 -m zipfile -e "$DIST/installer.zip" "$INSTALLER"
    echo "fetched firmware $(release_field version)"
}

release_field() {
    python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$INSTALLER/release.json" "$1"
}

# assemble_page DIR PAGE: the install page of PAGE, a pages.json path, in DIR
# next to its firmware/.
assemble_page() {
    local dir="$1" page="$2"
    cp "$FLASHER"/index.html "$FLASHER"/*.js "$dir/"
    cp "$ROOT/boards.json" "$dir/"
    cp "$ROOT/page/pair-confirm.js" "$dir/"
    cp "$ROOT/page/board-options.js" "$dir/"
    cp -R "$ROOT/page/img" "$FLASHER/vendor" "$dir/"
    python3 "$ROOT/tools/customize_site.py" "$dir" "$SDK_URL" "$RELEASE" "$page"
    python3 "$FLASHER/stamp_modules.py" "$dir" "$STAMP"
    # The footer links the SDK commit the firmware was built from.
    printf '{"commit": "%s"}\n' "$(release_field sdk_commit)" > "$dir/build.json"
}

# A board added since the release in dist/installer/ was built.
missing_boards() {
    python3 -c 'import json, os, sys
for page in json.load(open(sys.argv[1])):
    for board in page["boards"]:
        if not os.path.isdir(os.path.join(sys.argv[2], board)): print(board)' "$ROOT/pages.json" "$INSTALLER/firmware"
}

assemble_site() {
    RELEASE="$(release_field version)"
    # In the scripts' URLs: changes with the page's commit and the release.
    STAMP="$(git -C "$ROOT" rev-parse --short=12 HEAD)-${RELEASE//+/-}"
    rm -rf "$SITE"
    # The entry page: links to the devices' pages, installs nothing itself.
    mkdir -p "$SITE"
    cp "$FLASHER/index.html" "$SITE/"
    cp -R "$ROOT/page/img" "$SITE/"
    python3 "$ROOT/tools/customize_site.py" "$SITE" "$SDK_URL" "$RELEASE"
    # The flasher finds its files relative to the page, so each device's page
    # is a complete copy with only that device's firmware.
    local path boards board
    while IFS='|' read -r path boards; do
        mkdir -p "$SITE/$path/firmware"
        for board in $boards; do
            if [ ! -d "$INSTALLER/firmware/$board" ]; then
                echo "error: firmware $RELEASE has no $board: publish a release that has it first" >&2
                exit 1
            fi
            cp -R "$INSTALLER/firmware/$board" "$SITE/$path/firmware/"
        done
        assemble_page "$SITE/$path" "$path"
    done < <(python3 -c 'import json, sys
for p in json.load(open(sys.argv[1])):
    print(p["path"], " ".join(p["boards"]), sep="|")' "$ROOT/pages.json")
    echo "site ready in $SITE, firmware $RELEASE"
}

case "$MODE" in
    all) rm -rf "$INSTALLER"; build_boards; pack; assemble_site ;;
    board) build_boards ;;
    pack) pack ;;
    missing) missing_boards ;;
    fetch) fetch ;;
    assemble) assemble_site ;;
esac
