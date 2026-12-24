"""Turn the SDK's web flasher, copied into SITE_DIR, into this project's page.

Usage: customize_site.py SITE_DIR SDK_REPO_URL RELEASE [PAGE]

Adds page/head.html (the theme) to <head>, page/before.html (navigation,
introduction, hardware) above the flasher and page/after.html (setup, FAQ,
footer) below it, and retitles the page. Every edit must match exactly
once, so a change to the SDK's page fails the build here instead of
shipping a half-edited page.

PAGE is the "path" of a pages.json entry: one device's own page, whose
visitors choose no board. Without it, the result is the entry page, which
only links to those pages. In the fragments, text between
"<!--@ TAG... -->" and "<!--@ end -->" is kept only on pages with one of the
tags: "all" is the entry page, and a device's page has its path. Blocks
can nest. "{{RELEASE}}" becomes the firmware's version, RELEASE, with a link
to its release notes.
"""

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "page"
RELEASES = "https://github.com/parkghost/muse-epaper-gadget/releases/tag/"

TITLE = "Muse e-Paper Gadget · 電子紙 Muse 小裝置"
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


MARKER = re.compile(r"<!--@ (.+?) -->\n?")


def fragment(name, tags):
    """page/NAME with only the blocks for a page that has `tags`."""
    text = (PAGE / name).read_text(encoding="utf-8")
    kept, open_blocks, at = [], [], 0
    for m in MARKER.finditer(text):
        if all(open_blocks):
            kept.append(text[at : m.start()])
        at = m.end()
        if m[1] != "end":
            open_blocks.append(bool(tags & set(m[1].split())))
        elif open_blocks:
            open_blocks.pop()
        else:
            sys.exit(f"{name}: <!--@ end --> without a block")
    if open_blocks:
        sys.exit(f"{name}: a block has no <!--@ end -->")
    return "".join(kept) + text[at:]


def release_link(version):
    """The version, linked if it is a release's: a build between releases
    ("1.0.0+g51b32769") has no notes to link."""
    if re.fullmatch(r"\d+\.\d+\.\d+", version):
        return f'<a href="{RELEASES}{version}">{version}</a>'
    return html.escape(version)


def retitle(i18n, title_en, title_ja):
    edit(i18n, '"page.title": "Muse Gadget Web Flasher",', f'"page.title": {js_string(title_en)},')
    edit(i18n, '"page.title": "Muse Gadget Webフラッシャー",', f'"page.title": {js_string(title_ja)},')
    # The English table comes first, then the Japanese one.
    lines = i18n.read_text(encoding="utf-8").split("\n")
    ledes = [n for n, line in enumerate(lines) if line.lstrip().startswith('"page.lede": ')]
    if len(ledes) != 2:
        sys.exit(f"i18n.js: expected two page.lede lines, found {len(ledes)}")
    for n, value in zip(ledes, (LEDE_EN, LEDE_JA)):
        indent = lines[n][: len(lines[n]) - len(lines[n].lstrip())]
        lines[n] = f'{indent}"page.lede": {js_string(value)},'
    i18n.write_text("\n".join(lines), encoding="utf-8")


def add_chinese(i18n, title_zh):
    """Add page/i18n-zh-Hant.json as a third language and make it the default:
    a key it lacks falls back to English, as Japanese does."""
    table = json.loads((PAGE / "i18n-zh-Hant.json").read_text(encoding="utf-8"))
    table["page.title"] = title_zh
    entry = '  "zh-Hant": Object.freeze(' + json.dumps(table, ensure_ascii=False, indent=4) + "),\n"
    edit(i18n, "  ja: Object.freeze({\n", entry + "  ja: Object.freeze({\n")
    # Chinese, like Japanese, runs sentences together without spaces.
    edit(i18n, 'join(current === "ja" ? "" : " ")', 'join(current === "ja" || current === "zh-Hant" ? "" : " ")')
    edit(i18n, '/^ja\\b/i.test(languages[0] ?? "") ? "ja" : "en";', '/^ja\\b/i.test(languages[0] ?? "") ? "ja" : "zh-Hant";')


def entry_page(index):
    """Make the page at the site's root: what this is and a link to each
    device's page, with the SDK page's styles but none of its flasher."""
    text = index.read_text(encoding="utf-8")
    for part in (r"  <main>\n.*?  </main>\n", r"(?:  <script\b[^>]*></script>\n)+", r"  <!-- ESP Web Tools .*?-->\n"):
        text, found = re.subn(part, "", text, flags=re.S)
        if not found:
            sys.exit(f"index.html: nothing matches {part!r}")
    if "<script" in text:
        sys.exit("index.html: the entry page still has a script")
    index.write_text(text, encoding="utf-8")
    tags = {"all"}
    edit(index, '<html lang="en">', '<html lang="zh-Hant">')
    edit(index, "<title>Muse Gadget Web Flasher</title>", f"<title>{TITLE}</title>")
    edit(index, '<meta name="color-scheme" content="light dark">', '<meta name="color-scheme" content="light">')
    edit(index, "</head>\n", fragment("head.html", tags) + "</head>\n")
    edit(index, "<body>\n", "<body>\n" + fragment("before.html", tags) + fragment("after.html", tags))


def main():
    site, sdk_url, release = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    if len(sys.argv) < 5:
        entry_page(site / "index.html")
        return
    pages = json.loads((ROOT / "pages.json").read_text(encoding="utf-8"))
    page = next(p for p in pages if p["path"] == sys.argv[4])
    tags = {page["path"]}
    titles = tuple(f"Muse e-Paper Gadget · {page['title'][lang]}" for lang in ("zh-Hant", "en", "ja"))
    # The page's scripts read boards.json next to it, so this page can
    # only ever install this device's firmware.
    boards = json.loads((site / "boards.json").read_text(encoding="utf-8"))
    mine = [b for b in boards if b["board"] in page["boards"]]
    if len(mine) != len(page["boards"]):
        sys.exit(f"pages.json: {page['path']} names a board that boards.json lacks")
    (site / "boards.json").write_text(json.dumps(mine, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    retitle(site / "i18n.js", *titles[1:])
    add_chinese(site / "i18n.js", titles[0])

    index = site / "index.html"
    head = fragment("head.html", tags)
    before = fragment("before.html", tags).replace("{{RELEASE}}", release_link(release))
    after = fragment("after.html", tags)
    # The flasher's scripts find their elements by id: a fragment reusing one
    # (as id="install" once did) would take its place without any error.
    ids = lambda text: set(re.findall(r'\bid="([^"]+)"', text))
    clash = ids(before + after) & ids((site / "index.html").read_text(encoding="utf-8"))
    if clash:
        sys.exit(f"page fragments reuse the flasher's ids: {sorted(clash)}")
    # The flasher's footer links the commit the firmware was built from: the fork's.
    edit(index, 'href="https://github.com/meta/muse-gadget-sdk"', f'href="{sdk_url}"')
    edit(index, "<title>Muse Gadget Web Flasher</title>", f"<title>{titles[0]}</title>")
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
         '  <script type="module" src="board-options.js"></script>\n'
         '  <script type="module" src="page.js"></script>')


if __name__ == "__main__":
    main()
