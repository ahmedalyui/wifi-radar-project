"""
build.py - turns shopping_list.html into ../documents/WiFi_Radar_Shopping_List.pdf
with headless Chrome or Edge (Windows or Linux).

    python shopping_list/build.py
"""
import os
import pathlib
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from check_usb import find_browser  # noqa: E402

OUT_PDF = os.path.join(os.path.dirname(HERE), "documents", "WiFi_Radar_Shopping_List.pdf")


def main():
    browser = find_browser()
    if not browser:
        sys.exit("Chrome / Edge not found (needed to print the PDF).")
    os.makedirs(os.path.dirname(OUT_PDF), exist_ok=True)
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-sandbox",
           "--no-pdf-header-footer", "--virtual-time-budget=15000",
           f"--print-to-pdf={OUT_PDF}", pathlib.Path(HERE, "shopping_list.html").as_uri()]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    print("wrote", OUT_PDF)


if __name__ == "__main__":
    main()
