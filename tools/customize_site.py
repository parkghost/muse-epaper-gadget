"""Turn the SDK's web flasher, copied into SITE_DIR, into this project's page.

Usage: customize_site.py SITE_DIR SDK_REPO_URL

Adds page/head.html (the theme) to <head>, page/before.html (navigation,
introduction, hardware) above the flasher and page/after.html (setup, FAQ,
footer) below it, and retitles the page. Every edit must match exactly
once, so a change to the SDK's page fails the build here instead of
shipping a half-edited page.
"""

import json
import re
import sys
from pathlib import Path

PAGE = Path(__file__).resolve().parent.parent / "page"

TITLE_EN = "Muse e-Paper Gadget · 電子紙 Muse 小裝置"
TITLE_JA = "Muse e-Paper Gadget · 電子ペーパー Muse ガジェット"
LEDE_EN = (
    "Install the open source Muse Gadget firmware on a Waveshare ESP32-S3-Zero "
    "(DEPG0420 4.2-inch BWR e-paper) or Nologo ESP32-C3 Super Mini Plus (WFT0290CZ10 / E029A01 "
    "2.9-inch e-paper). An unofficial community build, not made or supported by Meta."
)
LEDE_JA = (
    "Waveshare ESP32-S3-Zero（DEPG0420 4.2インチ 3色電子ペーパー）または "
    "Nologo ESP32-C3 Super Mini Plus（WFT0290CZ10 / E029A01 2.9インチ 電子ペーパー）に、"
    "オープンソースの Muse Gadget ファームウェアを書き込みます。"
    "Meta によるものではない非公式のコミュニティビルドです。"
)


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        sys.exit(f"{path.name}: expected exactly one {old[:60]!r}")
    path.write_text(text.replace(old, new), encoding="utf-8")


def js_string(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def retitle(i18n):
    edit(i18n, '"page.title": "Muse Gadget Web Flasher",', f'"page.title": {js_string(TITLE_EN)},')
    edit(i18n, '"page.title": "Muse Gadget Webフラッシャー",', f'"page.title": {js_string(TITLE_JA)},')
    # The English table comes first, then the Japanese one.
    lines = i18n.read_text(encoding="utf-8").split("\n")
    ledes = [n for n, line in enumerate(lines) if line.lstrip().startswith('"page.lede": ')]
    if len(ledes) != 2:
        sys.exit(f"i18n.js: expected two page.lede lines, found {len(ledes)}")
    for n, value in zip(ledes, (LEDE_EN, LEDE_JA)):
        indent = lines[n][: len(lines[n]) - len(lines[n].lstrip())]
        lines[n] = f'{indent}"page.lede": {js_string(value)},'
    i18n.write_text("\n".join(lines), encoding="utf-8")


def add_chinese(i18n):
    """Add page/i18n-zh-Hant.json as a third language and make it the default:
    a key it lacks falls back to English, as Japanese does."""
    table = json.loads((PAGE / "i18n-zh-Hant.json").read_text(encoding="utf-8"))
    entry = '  "zh-Hant": Object.freeze(' + json.dumps(table, ensure_ascii=False, indent=4) + "),\n"
    edit(i18n, "  ja: Object.freeze({\n", entry + "  ja: Object.freeze({\n")
    # Chinese, like Japanese, runs sentences together without spaces.
    edit(i18n, 'join(current === "ja" ? "" : " ")', 'join(current === "ja" || current === "zh-Hant" ? "" : " ")')
    edit(i18n, '/^ja\\b/i.test(languages[0] ?? "") ? "ja" : "en";', '/^ja\\b/i.test(languages[0] ?? "") ? "ja" : "zh-Hant";')


def main():
    site, sdk_url = Path(sys.argv[1]), sys.argv[2]
    retitle(site / "i18n.js")
    add_chinese(site / "i18n.js")

    index = site / "index.html"
    head = (PAGE / "head.html").read_text(encoding="utf-8")
    before = (PAGE / "before.html").read_text(encoding="utf-8")
    after = (PAGE / "after.html").read_text(encoding="utf-8")
    # The flasher's scripts find their elements by id: a fragment reusing one
    # (as id="install" once did) would take its place without any error.
    ids = lambda html: set(re.findall(r'\bid="([^"]+)"', html))
    clash = ids(before + after) & ids((site / "index.html").read_text(encoding="utf-8"))
    if clash:
        sys.exit(f"page fragments reuse the flasher's ids: {sorted(clash)}")
    # The flasher's footer links the commit the firmware was built from: the fork's.
    edit(index, 'href="https://github.com/meta/muse-gadget-sdk"', f'href="{sdk_url}"')
    edit(index, "<title>Muse Gadget Web Flasher</title>", f"<title>{TITLE_EN}</title>")
    edit(index, '<meta name="color-scheme" content="light dark">', '<meta name="color-scheme" content="light">')
    edit(index, "</head>\n", head + "</head>\n")
    edit(index, "<body>\n", "<body>\n" + before)
    edit(index, "  </main>\n", "  </main>\n" + after)
    edit(index, '<button type="button" data-lang="en" lang="en" aria-pressed="true">EN</button>',
         '<button type="button" data-lang="zh-Hant" lang="zh-Hant" aria-pressed="true">中文</button>\n'
         '        <button type="button" data-lang="en" lang="en" aria-pressed="false">EN</button>')
    # Before page.js, so it takes Web Serial's own requestPort, not the installer's wrapper.
    edit(index, '<script type="module" src="page.js"></script>',
         '<script type="module" src="pair-confirm.js"></script>\n'
         '  <script type="module" src="device-tabs.js"></script>\n'
         '  <script type="module" src="board-options.js"></script>\n'
         '  <script type="module" src="page.js"></script>')


if __name__ == "__main__":
    main()
