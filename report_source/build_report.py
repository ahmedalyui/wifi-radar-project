"""
build_report.py - assembles report.html (inlines the SVG figures) and prints it to PDF
with Google Chrome / Edge in headless mode (Windows or Linux).

    python report_source/build_report.py   -> documents/WiFi_Radar_Report.pdf  (Chrome or Edge)
"""
import os
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from check_usb import find_browser  # noqa: E402  (Chrome or Edge, Windows or Linux)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_HTML = os.path.join(HERE, "_built.html")
OUT_PDF = os.path.join(os.path.dirname(HERE), "documents", "WiFi_Radar_Report.pdf")


def inline_svgs(html):
    def repl(match):
        path = os.path.join(HERE, "figures", match.group(1) + ".svg")
        svg = open(path, encoding="utf-8").read()
        svg = re.sub(r"<\?xml[^>]*\?>", "", svg)
        svg = re.sub(r"<!DOCTYPE[^>]*>", "", svg)
        return svg
    return re.sub(r"<!--SVG:([\w-]+)-->", repl, html)


def find_chrome():
    browser = find_browser()
    if not browser:
        sys.exit("Chrome / Edge not found (needed to print the PDF).")
    return browser


def main():
    os.makedirs(os.path.dirname(OUT_PDF), exist_ok=True)
    html = open(os.path.join(HERE, "report.html"), encoding="utf-8").read()
    open(OUT_HTML, "w", encoding="utf-8").write(inline_svgs(html))
    cmd = [find_chrome(), "--headless=new", "--disable-gpu", "--no-sandbox",
           "--no-pdf-header-footer", "--virtual-time-budget=15000",
           f"--print-to-pdf={OUT_PDF}", pathlib.Path(OUT_HTML).as_uri()]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    os.remove(OUT_HTML)
    print("wrote", OUT_PDF)


if __name__ == "__main__":
    main()
