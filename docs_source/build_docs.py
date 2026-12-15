"""
build_docs.py - prints the team documents to PDF with headless Chrome or Edge (Windows or Linux).

    python docs_source/build_docs.py            all of them
    python docs_source/build_docs.py usage      only the ones whose name contains "usage"

Output goes to documents/. Figures written as <!--SVG:name--> are inlined from
docs_source/figures/ or report_source/figures/.
"""
import os
import pathlib
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from check_usb import find_browser  # noqa: E402

DOCS = {
    "team_report.html": "Team_Technical_Report.pdf",
    "usage_guide.html": "Usage_Guide.pdf",
    "telegram_guide.html": "Telegram_Setup_Guide.pdf",
    "test_sheet.html": "Remaining_Tests.pdf",
}
FIG_DIRS = [os.path.join(HERE, "figures"), os.path.join(ROOT, "report_source", "figures")]


def inline_svgs(html):
    def repl(match):
        for d in FIG_DIRS:
            path = os.path.join(d, match.group(1) + ".svg")
            if os.path.exists(path):
                svg = open(path, encoding="utf-8").read()
                svg = re.sub(r"<\?xml[^>]*\?>", "", svg)
                return re.sub(r"<!DOCTYPE[^>]*>", "", svg)
        raise FileNotFoundError(match.group(1) + ".svg")
    return re.sub(r"<!--SVG:([\w-]+)-->", repl, html)


def build(src, pdf, browser):
    html = open(os.path.join(HERE, src), encoding="utf-8").read()
    tmp = os.path.join(HERE, "_built_" + src)
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(inline_svgs(html))
    out = os.path.join(ROOT, "documents", pdf)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
           "--virtual-time-budget=15000", f"--print-to-pdf={out}", pathlib.Path(tmp).as_uri()]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    finally:
        os.remove(tmp)
    print("wrote", os.path.relpath(out, ROOT))


def main():
    browser = find_browser()
    if not browser:
        sys.exit("Chrome / Edge not found (needed to print the PDFs).")
    want = sys.argv[1] if len(sys.argv) > 1 else ""
    for src, pdf in DOCS.items():
        if want in src and os.path.exists(os.path.join(HERE, src)):
            build(src, pdf, browser)


if __name__ == "__main__":
    main()
