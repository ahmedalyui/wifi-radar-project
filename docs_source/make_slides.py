"""
make_slides.py - builds documents/Slides_WiFi_Radar.pptx (the presentation for Dr. Fatma).

    pip install python-pptx      (only needed to rebuild the slides)
    python docs_source/make_slides.py [folder with PNG renders of the SVG figures]

The diagrams are PNG renders of report_source/figures/*.svg and docs_source/figures/*.svg
(architecture, csi_principle, env_flow). Speaker notes are included on every slide.
"""
import os
import sys

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
IMG = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "slide_images")
OUT = os.path.join(ROOT, "documents", "Slides_WiFi_Radar.pptx")

NAVY = RGBColor(0x0F, 0x17, 0x2A)
NAVY2 = RGBColor(0x1E, 0x29, 0x3B)
INK = RGBColor(0x0F, 0x17, 0x2A)
BODY = RGBColor(0x33, 0x41, 0x55)
MUTED = RGBColor(0x64, 0x74, 0x8B)
TEAL = RGBColor(0x0D, 0x94, 0x88)
TEAL_L = RGBColor(0x5E, 0xEA, 0xD4)
ORANGE = RGBColor(0xEA, 0x58, 0x0C)
RED = RGBColor(0xDC, 0x26, 0x26)
BLUE = RGBColor(0x25, 0x63, 0xEB)
GREEN = RGBColor(0x16, 0xA3, 0x4A)
AMBER = RGBColor(0xD9, 0x77, 0x06)
CARD = RGBColor(0xF1, 0xF5, 0xF9)
LINE = RGBColor(0xE2, 0xE8, 0xF0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
HEAD, FONT = "Arial", "Calibri"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
W = 13.333


def bg(slide, color):
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = color


def text(slide, x, y, w, h, runs, size=16, color=BODY, bold=False, align=PP_ALIGN.LEFT,
         font=FONT, anchor=MSO_ANCHOR.TOP, name=None, spacing_after=0, line=None):
    """runs: a string, or a list of paragraphs; a paragraph is a string or a list of (text, opts)."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        box.name = name
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    paras = [runs] if isinstance(runs, str) else runs
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(spacing_after)
        if line:
            p.line_spacing = line
        parts = [(para, {})] if isinstance(para, str) else para
        for t, o in parts:
            r = p.add_run()
            r.text = t
            r.font.name = o.get("font", font)
            r.font.size = Pt(o.get("size", size))
            r.font.bold = o.get("bold", bold)
            r.font.italic = o.get("italic", False)
            r.font.color.rgb = o.get("color", color)
    return box


def bullets(slide, x, y, w, h, items, size=16, color=BODY, gap=8):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        parts = [(it, {})] if isinstance(it, str) else it
        first = True
        for t, o in parts:
            r = p.add_run()
            r.text = ("•  " if first else "") + t
            first = False
            r.font.name = FONT
            r.font.size = Pt(o.get("size", size))
            r.font.bold = o.get("bold", False)
            r.font.color.rgb = o.get("color", color)
    return box


def rect(slide, x, y, w, h, fill, line=None, radius=0.08, shape=MSO_SHAPE.ROUNDED_RECTANGLE, name=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        s.name = name
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1.25)
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    s.shadow.inherit = False
    s.text_frame.text = ""
    return s


def circle(slide, x, y, d, fill, label, size=16, color=WHITE):
    s = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    s.shadow.inherit = False
    tf = s.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.size, r.font.bold, r.font.name = Pt(size), True, HEAD
    r.font.color.rgb = color
    return s


def picture(slide, path, x, y, w=None, h=None, name=None):
    kw = {}
    if w:
        kw["width"] = Inches(w)
    if h:
        kw["height"] = Inches(h)
    pic = slide.shapes.add_picture(path, Inches(x), Inches(y), **kw)
    if name:
        pic.name = name
    return pic


def title(slide, t, kicker=None, dark=False):
    if kicker:
        text(slide, 0.6, 0.38, 12, 0.3, kicker.upper(), size=11, bold=True,
             color=TEAL_L if dark else TEAL, font=FONT)
    text(slide, 0.6, 0.62, 12.1, 0.8, t, size=32, bold=True, color=WHITE if dark else INK, font=HEAD)


def footer(slide, n, dark=False):
    c = RGBColor(0x94, 0xA3, 0xB8) if dark else MUTED
    text(slide, 0.6, 7.05, 8, 0.25, "WiFi Radar  ·  camera-free sensing + decision support", size=10, color=c)
    text(slide, W - 1.6, 7.05, 1.0, 0.25, str(n), size=10, color=c, align=PP_ALIGN.RIGHT, bold=True)


def tag(slide, x, y, label, real=True):
    fill = RGBColor(0xD1, 0xFA, 0xE5) if real else RGBColor(0xFE, 0xE2, 0xE2)
    col = RGBColor(0x06, 0x5F, 0x46) if real else RGBColor(0x99, 0x1B, 0x1B)
    s = rect(slide, x, y, 1.25, 0.3, fill, radius=0.5)
    tf = s.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.size, r.font.bold, r.font.name = Pt(10), True, FONT
    r.font.color.rgb = col


def stat(slide, x, y, w, big, small, color=INK, dark=False):
    text(slide, x, y, w, 0.75, big, size=38, bold=True, color=color, font=HEAD)
    text(slide, x, y + 0.78, w, 0.6, small, size=13, color=RGBColor(0xCB, 0xD5, 0xE1) if dark else MUTED)


def notes(slide, t):
    slide.notes_slide.notes_text_frame.text = t


def style_chart(chart, size=12):
    chart.font.size = Pt(size)
    chart.font.name = FONT
    chart.font.color.rgb = BODY


n = 0


def new(dark=False):
    global n
    n += 1
    s = prs.slides.add_slide(BLANK)
    bg(s, NAVY if dark else WHITE)
    return s


# ---------------------------------------------------------------- 1 title
s = new(dark=True)
text(s, 0.7, 0.75, 6.4, 0.35, "HARDWARE PROJECT  ·  DR. FATMA  ·  DECEMBER 2026", size=12, bold=True, color=TEAL_L)
text(s, 0.7, 1.2, 6.4, 1.3, [[("WiFi ", {"color": WHITE}), ("Radar", {"color": TEAL_L})]], size=64, bold=True, font=HEAD)
text(s, 0.7, 2.6, 5.9, 1.6, "Detecting people with Wi-Fi signals only: no camera, no microphone. "
     "A decision-support system explains what it sees and what to do.", size=20, color=RGBColor(0xCB, 0xD5, 0xE1), line=1.1)
rect(s, 7.05, 1.0, 5.75, 3.62, NAVY2, radius=0.04)
picture(s, os.path.join(ROOT, "snapshots", "intruder_20261201_121913.png"), 7.15, 1.1, w=5.55, name="Real dashboard")
text(s, 7.1, 4.75, 5.7, 0.3, "Real dashboard, 1 Dec 2026: armed room, someone walks in → INTRUDER, risk 70/100",
     size=11, color=RGBColor(0x94, 0xA3, 0xB8))
for i, (big, small) in enumerate([("≈ 370 EGP", "one ESP32 board + one cable"),
                                   ("0 images", "private by design"),
                                   ("36 tests", "Windows + Linux, one-click setup")]):
    x = 0.7 + i * 4.1
    rect(s, x, 5.45, 3.8, 1.25, NAVY2, radius=0.12)
    text(s, x + 0.3, 5.6, 3.3, 0.55, big, size=26, bold=True, color=WHITE, font=HEAD)
    text(s, x + 0.3, 6.18, 3.3, 0.4, small, size=13, color=RGBColor(0x94, 0xA3, 0xB8))
notes(s, "Good morning Dr. Fatma. Our project is WiFi Radar: it detects people using only the Wi-Fi signal "
         "of a phone hotspot, with no camera. A small ESP32 board measures the signal, and our laptop software "
         "decides what the movement means and what to do, and explains every decision. The picture is a real "
         "alert from our board on 1 December.")

# ---------------------------------------------------------------- 2 idea
s = new()
title(s, "The idea: Wi-Fi itself is the sensor", "Why camera-free sensing")
text(s, 0.6, 1.65, 5.6, 2.2, "Every room with Wi-Fi is full of radio waves bouncing off walls, furniture and people. "
     "When a person moves, the way the signal arrives changes. Measure that change, and you can see movement "
     "without a single image.", size=18, color=BODY, line=1.15)
text(s, 0.6, 4.05, 5.6, 1.6, [[("Uses: ", {"bold": True, "color": INK}),
                               ("security when a lab is closed, switching off lights and AC in empty rooms, "
                                "checking on an elderly person who hasn't moved for a long time.", {})]],
     size=16, line=1.1)
cards = [("☾", BLUE, "Works in the dark", "Radio needs no light. Night security without lamps or infrared."),
         ("▦", TEAL, "Through walls", "Wi-Fi passes through doors and thin walls, so the sensor can be hidden."),
         ("◉", ORANGE, "Private by design", "No camera, no microphone, no images stored: only a motion score.")]
for i, (ic, col, h, b) in enumerate(cards):
    y = 1.65 + i * 1.72
    rect(s, 6.75, y, 6.0, 1.5, CARD, radius=0.1)
    circle(s, 7.0, y + 0.33, 0.84, col, ic, size=24)
    text(s, 8.1, y + 0.25, 4.4, 0.4, h, size=19, bold=True, color=INK, font=HEAD)
    text(s, 8.1, y + 0.7, 4.45, 0.7, b, size=14, color=BODY)
footer(s, n)
notes(s, "The key idea: Wi-Fi is not only for internet. The waves reflect off everything in the room, including "
         "people. A moving person changes those reflections. This gives three advantages over a camera: it works "
         "in the dark, through thin walls, and it never records an image, so it respects privacy.")

# ---------------------------------------------------------------- 3 CSI
s = new()
title(s, "How the board “sees” a moving person", "Channel State Information (CSI)")
picture(s, os.path.join(IMG, "csi_principle.png"), 0.75, 1.55, w=11.8, name="CSI principle")
rect(s, 0.6, 6.15, 12.1, 0.75, CARD, radius=0.15)
text(s, 0.85, 6.27, 11.7, 0.55, [[("Every Wi-Fi packet arrives on 52 small frequencies. ", {"bold": True, "color": INK}),
                                   ("The board measures each one ~100 times per second; when someone moves, the pattern "
                                    "changes. How fast it changes = the motion score, 4 times per second.", {})]], size=15)
footer(s, n)
notes(s, "This is the physics. The phone sends packets; the board receives them through a direct path and through "
         "reflections. Each packet is split into 52 sub-frequencies, and the board measures how strongly each one "
         "arrived: that is the Channel State Information. In an empty room the pattern is stable. When a person moves, "
         "it changes from packet to packet. The open-source ESPectre firmware turns that into a motion score.")

# ---------------------------------------------------------------- 4 hardware
s = new()
title(s, "Three parts, no soldering", "Hardware")
parts = [("1", BLUE, "Phone hotspot", "The Wi-Fi transmitter. Any phone, set to 2.4 GHz."),
         ("2", ORANGE, "ESP32 + ESPectre", "A ≈ 290 EGP board. Open-source firmware measures CSI and sends a motion score over Wi-Fi."),
         ("3", TEAL, "Laptop app (ours)", "Python: rules, risk score, live dashboard, logs, Telegram alerts, classifier.")]
for i, (k, col, h, b) in enumerate(parts):
    x = 0.6 + i * 4.15
    rect(s, x, 1.65, 3.85, 2.55, CARD, radius=0.08)
    circle(s, x + 0.3, 1.9, 0.62, col, k, size=20)
    text(s, x + 0.3, 2.7, 3.3, 0.45, h, size=20, bold=True, color=INK, font=HEAD)
    text(s, x + 0.3, 3.2, 3.3, 0.95, b, size=14, color=BODY)
for i, (big, small) in enumerate([("≈ 370 EGP", "total hardware (board + data cable)"),
                                   ("~100 / s", "Wi-Fi packets measured by the board"),
                                   ("4 / s", "decisions on the laptop (every 250 ms)"),
                                   ("3–8 m", "best phone-to-board distance")]):
    stat(s, 0.6 + i * 3.1, 4.95, 2.9, big, small, color=[ORANGE, BLUE, TEAL, INK][i])
footer(s, n)
notes(s, "The hardware is deliberately simple. The phone hotspot is the transmitter. The ESP32 runs ESPectre, an "
         "open-source firmware we flash from the browser, which measures the signal. Everything that decides and "
         "explains runs on the laptop, and that part is our own work. Total cost about 370 Egyptian pounds.")

# ---------------------------------------------------------------- 5 architecture
s = new()
title(s, "System architecture", "Who does what")
picture(s, os.path.join(IMG, "architecture.png"), 1.67, 1.45, w=10.0, name="Architecture")
text(s, 0.6, 6.42, 12.1, 0.55, [[("Orange", {"bold": True, "color": ORANGE}), (": sensing on the ESP32 (ESPectre).   ", {}),
                                 ("Blue", {"bold": True, "color": BLUE}), (": deciding on the laptop (our code).   ", {}),
                                 ("Green", {"bold": True, "color": GREEN}),
                                 (": simulator and fake board, so everything was built and tested before the hardware arrived.", {})]],
     size=14)
footer(s, n)
notes(s, "The board and the laptop talk over the same hotspot with a simple web API: the board streams a motion "
         "reading four times a second. On the laptop, a background thread receives it, and the main loop runs the "
         "decision rules, updates the dashboard, writes logs and sends alerts. The green parts are a simulator and a "
         "fake board: they let us develop and test all of the software without the hardware, and they are our Plan B "
         "for the demo.")

# ---------------------------------------------------------------- 6 rules
s = new()
title(s, "The decision support system: five rules", "Perception → meaning → advice")
rules = [("R1", RED, "INTRUDER", "IF armed AND motion for 3 s", "ALERT: check the room · Telegram + photo"),
         ("R2", BLUE, "ROOM EMPTY", "IF no motion for 5 min", "INFO: switch off lights and AC"),
         ("R3", GREEN, "ROOM IN USE", "IF motion while disarmed", "OK: occupancy is logged"),
         ("R4", AMBER, "SENSOR FAULT", "IF no data for 5 s", "WARNING: check the sensor"),
         ("R5", AMBER, "LONG STILLNESS", "IF a still person for 10 min", "WARNING: check on the person")]
for i, (r, col, h, cond, then) in enumerate(rules):
    y = 1.6 + i * 0.93
    rect(s, 0.6, y, 8.1, 0.8, CARD, radius=0.15)
    circle(s, 0.75, y + 0.11, 0.58, col, r, size=14)
    text(s, 1.55, y + 0.1, 2.3, 0.6, h, size=16, bold=True, color=INK, font=HEAD, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 3.85, y + 0.08, 4.75, 0.35, cond, size=14, color=BODY)
    text(s, 3.85, y + 0.42, 4.75, 0.35, then, size=14, bold=True, color=col)
rect(s, 9.05, 1.6, 3.7, 4.52, NAVY, radius=0.06)
text(s, 9.35, 1.8, 3.2, 0.4, "How it reasons", size=18, bold=True, color=WHITE, font=HEAD)
bullets(s, 9.35, 2.35, 3.2, 3.7, [
    [("Timers: ", {"bold": True, "color": TEAL_L}), ("a condition must last, not just appear", {})],
    [("Grace period: ", {"bold": True, "color": TEAL_L}), ("one calm reading doesn't reset it", {})],
    [("Alarm latch: ", {"bold": True, "color": TEAL_L}), ("R1 stays 10 s after the movement", {})],
    [("Most severe wins: ", {"bold": True, "color": TEAL_L}), ("ALERT › WARNING › INFO › OK", {})],
    [("Cool-down: ", {"bold": True, "color": TEAL_L}), ("same alert max once a minute", {})]],
    size=14, color=RGBColor(0xE2, 0xE8, 0xF0), gap=7)
text(s, 0.6, 6.35, 12, 0.4, "Rule-based on purpose: every rule can be read, unit-tested and defended. All numbers are in one settings file.",
     size=14, color=MUTED)
footer(s, n)
notes(s, "The board only says motion or idle. Our decision support system turns that into meaning and advice, with "
         "five rules. Intruder when the system is armed and motion lasts three seconds; room empty to save energy; "
         "room in use; sensor fault when the board goes silent, so the system knows when it is blind; and long "
         "stillness, experimental, for elderly care. The inference engine uses persistence timers, a grace period, "
         "an alarm latch and a cool-down so it is not fooled by one noisy reading and does not flood the phone.")

# ---------------------------------------------------------------- 7 explanation + risk
s = new()
title(s, "Every decision explains itself, with a risk score", "Explanation facility + multi-criteria risk")
rect(s, 0.6, 1.6, 5.9, 3.0, NAVY, radius=0.05)
text(s, 0.9, 1.8, 5.4, 2.7, [
    [("ALERT · R1 · INTRUDER", {"bold": True, "color": RGBColor(0xFC, 0xA5, 0xA5), "size": 16})],
    [("→ Check the room now (alert sent)", {"color": WHITE})],
    [("Why:", {"bold": True, "color": TEAL_L})],
    [("• system is ARMED (nobody should be here)", {"color": RGBColor(0xE2, 0xE8, 0xF0)})],
    [("• motion score 1.00 > threshold 0.50", {"color": RGBColor(0xE2, 0xE8, 0xF0)})],
    [("• motion for 3.0 s (rule needs 3 s)", {"color": RGBColor(0xE2, 0xE8, 0xF0)})],
    [("Risk: 70/100 (HIGH)", {"bold": True, "color": WHITE})]], size=15, font="Consolas", spacing_after=4)
tag(s, 0.6, 4.78, "REAL DATA")
text(s, 1.95, 4.8, 4.6, 0.3, "the reasons sent to Telegram on 1 Dec, 12:19:13", size=12, color=MUTED)
text(s, 0.6, 5.35, 5.9, 1.4, "Weighted Sum Model: five criteria, each scaled 0–1, weights add to 100. "
     "LOW < 40 ≤ MEDIUM < 65 ≤ HIGH.", size=14, color=BODY)
cd = CategoryChartData()
cd.categories = ["armed", "intensity", "persistence", "night", "blind"]
cd.add_series("points in the real alert", (35, 20, 15, 0, 0))
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(6.9), Inches(1.55), Inches(5.85), Inches(4.4), cd)
gf.name = "Risk breakdown chart"
ch = gf.chart
style_chart(ch, 13)
ch.has_legend = False
ch.has_title = True
ch.chart_title.text_frame.text = "Risk points in the real alert (total 70)"
tp = ch.chart_title.text_frame.paragraphs[0]
tp.runs[0].font.size, tp.runs[0].font.bold, tp.runs[0].font.color.rgb = Pt(15), True, INK
plot = ch.plots[0]
plot.gap_width = 60
plot.has_data_labels = True
plot.data_labels.font.size, plot.data_labels.font.bold = Pt(13), True
plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
ser = plot.series[0]
ser.format.fill.solid()
ser.format.fill.fore_color.rgb = TEAL
va = ch.value_axis
va.maximum_scale, va.minimum_scale = 40, 0
va.has_major_gridlines = True
va.major_gridlines.format.line.color.rgb = LINE
va.format.line.fill.background()
va.tick_labels.font.size = Pt(11)
ca = ch.category_axis
ca.reverse_order = True
ca.tick_labels.font.size = Pt(13)
ca.format.line.color.rgb = LINE
text(s, 6.9, 6.05, 5.85, 0.7, "35·armed + 20·intensity + 15·persistence + 10·night + 20·blind",
     size=14, bold=True, color=INK, font="Consolas", align=PP_ALIGN.CENTER)
footer(s, n)
notes(s, "A decision support system must explain itself. Every decision carries its reasons with the real numbers, "
         "on the screen and in the Telegram message. This is the exact message from our real test. The risk score is "
         "a Weighted Sum Model, a multi-criteria decision method: armed 35 points, intensity 20, persistence 15, "
         "night 10, and 20 if the sensor is blind. In the real alert: 35 plus 20 plus 15 equals 70, which is HIGH.")

# ---------------------------------------------------------------- 8 dashboard
s = new()
title(s, "The live dashboard", "What the operator sees")
picture(s, os.path.join(ROOT, "snapshots", "intruder_20261201_121913.png"), 0.6, 1.5, w=8.4, name="Real dashboard large")
tag(s, 0.6, 6.68, "REAL DATA")
text(s, 1.95, 6.7, 7, 0.3, "Board on the phone hotspot, 1 Dec 2026, 12:19:13", size=12, color=MUTED)
callouts = [("Motion score", "from the Wi-Fi signal, last 60 s, with the threshold and MOTION periods"),
            ("Decision + advice", "colour = level; big and readable on a projector"),
            ("Why", "the reasons with the numbers"),
            ("Risk bar", "coloured by what adds to the risk"),
            ("Keys", "a arm · s snapshot · t Telegram test · q quit")]
for i, (h, b) in enumerate(callouts):
    y = 1.55 + i * 1.02
    circle(s, 9.35, y + 0.05, 0.46, TEAL, str(i + 1), size=14)
    text(s, 9.95, y, 2.8, 0.35, h, size=16, bold=True, color=INK, font=HEAD)
    text(s, 9.95, y + 0.36, 2.8, 0.6, b, size=13, color=BODY)
footer(s, n)
notes(s, "This is the real dashboard at the moment of the alert. On the left, the motion score from the Wi-Fi signal "
         "with the threshold. On the right, the decision in red with the advice and its reasons. Below, the risk bar "
         "split by criterion. Every alert also saves this picture and sends it to Telegram.")

# ---------------------------------------------------------------- 9 classifier
s = new()
title(s, "Pattern recognition: empty, still or walking?", "Optional extra · Random Forest on the laptop")
cd = CategoryChartData()
cd.categories = ["Overall accuracy", "Still person recognised"]
cd.add_series("ESPectre alone (motion / idle)", (48, 0))
cd.add_series("Our Random Forest (3 classes)", (65, 88))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(1.55), Inches(6.9), Inches(4.75), cd)
gf.name = "Classifier accuracy chart"
ch = gf.chart
style_chart(ch, 13)
ch.has_title = True
ch.chart_title.text_frame.text = "Real recordings, 30 Nov (132 test windows), %"
tp = ch.chart_title.text_frame.paragraphs[0]
tp.runs[0].font.size, tp.runs[0].font.bold, tp.runs[0].font.color.rgb = Pt(14), True, INK
ch.has_legend = True
ch.legend.position = XL_LEGEND_POSITION.BOTTOM
ch.legend.include_in_layout = False
ch.legend.font.size = Pt(12)
plot = ch.plots[0]
plot.gap_width, plot.overlap = 70, -10
plot.has_data_labels = True
plot.data_labels.font.size, plot.data_labels.font.bold = Pt(14), True
plot.data_labels.number_format, plot.data_labels.number_format_is_linked = '0"%"', False
plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
for ser, col in zip(plot.series, (RGBColor(0x94, 0xA3, 0xB8), TEAL)):
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = col
va = ch.value_axis
va.maximum_scale, va.minimum_scale = 100, 0
va.major_gridlines.format.line.color.rgb = LINE
va.format.line.fill.background()
va.tick_labels.font.size = Pt(11)
ch.category_axis.tick_labels.font.size = Pt(13)
ch.category_axis.format.line.color.rgb = LINE
tag(s, 0.6, 6.45, "REAL DATA")
text(s, 7.9, 1.6, 4.85, 0.4, "Why it matters", size=19, bold=True, color=INK, font=HEAD)
text(s, 7.9, 2.05, 4.85, 1.4, "The board says only motion or idle. A person sitting still looks “idle”, like an empty "
     "room. The classifier separates the two, so the DSS doesn't switch off the lights on a student who is reading.",
     size=14, color=BODY, line=1.05)
text(s, 7.9, 3.55, 4.85, 0.4, "Method", size=19, bold=True, color=INK, font=HEAD)
bullets(s, 7.9, 4.0, 4.85, 2.2, ["3-second windows of the score, every second",
                                 "10 features: mean, spread, peaks, changes, share of MOTION…",
                                 "Random Forest, 200 trees; trained on the first 70 % of each recording, tested on the last 30 %",
                                 "On SIMULATED data: 99 %. Real rooms are harder."], size=14, gap=5)
footer(s, n)
notes(s, "For the pattern recognition part: the board only answers motion or idle, so a person sitting still looks like "
         "an empty room. We recorded two minutes of each situation with the real board, extracted ten features from "
         "three-second windows, and trained a Random Forest. Tested honestly on later data: 65 percent overall against "
         "48 for the board alone, and the still person is recognised 88 percent of the time instead of never. The "
         "simulator gave 99 percent, which shows why real recordings matter.")

# ---------------------------------------------------------------- 10 rooms
s = new()
title(s, "Train it for any room in 8 minutes", "New: room profiles")
picture(s, os.path.join(IMG, "env_flow.png"), 0.75, 1.5, w=11.8, name="Room training flow")
cards = [("Why", "Walls, furniture and distances change the signal. A model made at home is weaker in a classroom."),
         ("How", "Menu → “Train for a new room”: leave, sit still, walk (2 min each). It trains and tunes itself."),
         ("Use", "Choose the room in the menu, or --env classroom. Every log records which room profile was used.")]
for i, (h, b) in enumerate(cards):
    x = 0.6 + i * 4.15
    rect(s, x, 5.45, 3.85, 1.35, CARD, radius=0.1)
    text(s, x + 0.25, 5.57, 3.4, 0.35, h, size=16, bold=True, color=TEAL, font=HEAD)
    text(s, x + 0.25, 5.95, 3.4, 0.8, b, size=13, color=BODY)
footer(s, n)
notes(s, "Every room reflects Wi-Fi differently, so we added room profiles. In about eight minutes the program records "
         "the empty room, a still person and someone walking, trains a classifier for that room, and tunes the "
         "still-person rule automatically, choosing the value that best separates a still person from an empty room. "
         "Then we just choose the room. Our home recordings are already the first profile.")

# ---------------------------------------------------------------- 11 usability
s = new()
title(s, "Ready for anyone: Windows and Linux", "Setup, menu, tests, documents")
steps = [("1", "Install once", "SETUP_WINDOWS.bat  ·  ./setup_linux.sh", "checks Python, installs everything, repairs models, runs the tests"),
         ("2", "Start", "START_WINDOWS.bat  ·  ./start_linux.sh", "a numbered menu: simulator, live demo, train a room, Telegram…"),
         ("3", "Settings", "config.py", "every number in one file, with explanations")]
for i, (k, h, cmd, b) in enumerate(steps):
    y = 1.6 + i * 1.5
    circle(s, 0.6, y + 0.1, 0.7, TEAL, k, size=22)
    text(s, 1.55, y, 5.8, 0.4, h, size=19, bold=True, color=INK, font=HEAD)
    text(s, 1.55, y + 0.42, 5.8, 0.35, cmd, size=14, bold=True, color=BLUE, font="Consolas")
    text(s, 1.55, y + 0.8, 5.8, 0.5, b, size=14, color=BODY)
rect(s, 7.75, 1.6, 5.0, 4.35, CARD, radius=0.06)
for i, (big, small, col) in enumerate([("36", "automated tests, 8 seconds, no hardware", TEAL),
                                        ("2", "operating systems from one folder", BLUE),
                                        ("5", "documents: usage, Telegram, team report, tests, full report", ORANGE)]):
    y = 1.85 + i * 1.33
    text(s, 8.05, y, 1.4, 0.9, big, size=44, bold=True, color=col, font=HEAD)
    text(s, 9.45, y + 0.18, 3.1, 0.8, small, size=14, color=BODY)
text(s, 0.6, 6.3, 12.1, 0.45, "Honest status: everything was run on Ubuntu; the Windows version is ready but still to be tried on a Windows laptop (test W1–W4).",
     size=13, color=MUTED)
footer(s, n)
notes(s, "We made the project easy to hand over. One setup file per operating system installs and checks everything "
         "and runs the 36 automated tests. A menu replaces all commands. All settings are in one file. There is a "
         "usage guide, a Telegram guide, a technical report for the team and printable test sheets. To be honest, "
         "we ran everything on Ubuntu; the Windows version is ready but still has to be tried on a Windows laptop.")

# ---------------------------------------------------------------- 12 results
s = new()
title(s, "Results so far, with the real board", "Evidence")
rows = [("30 Nov", "Board flashed and on the phone hotspot", "found automatically by the app"),
        ("30 Nov", "Recordings: empty, still, walking", "classifier 65 % vs 48 % for the board alone"),
        ("1 Dec", "Armed, someone walks in", "INTRUDER 3.6 s after arming, risk 70 HIGH"),
        ("1 Dec", "Board stops sending", "SENSOR FAULT: the system knows it is blind"),
        ("1 Dec", "Room profile “home”", "still person 96 % caught, empty room 82 % clean")]
rect(s, 0.6, 1.55, 7.9, 0.45, NAVY, radius=0.1)
for x, h in ((0.8, "Date"), (1.95, "What we did"), (5.15, "Result")):
    text(s, x, 1.62, 3, 0.3, h, size=13, bold=True, color=WHITE)
for i, (d, w_, r) in enumerate(rows):
    y = 2.1 + i * 0.78
    rect(s, 0.6, y, 7.9, 0.68, CARD if i % 2 == 0 else WHITE, radius=0.1)
    text(s, 0.8, y + 0.17, 1.1, 0.35, d, size=14, bold=True, color=TEAL)
    text(s, 1.95, y + 0.08, 3.1, 0.55, w_, size=14, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 5.15, y + 0.08, 3.25, 0.55, r, size=14, bold=True, color=BODY, anchor=MSO_ANCHOR.MIDDLE)
tag(s, 0.6, 6.12, "REAL DATA")
rect(s, 8.85, 1.55, 3.9, 4.9, RGBColor(0xFF, 0xF7, 0xED), radius=0.06)
text(s, 9.1, 1.75, 3.4, 0.4, "Honest limits", size=19, bold=True, color=RGBColor(0x9A, 0x34, 0x12), font=HEAD)
bullets(s, 9.1, 2.3, 3.45, 4.0, ["A perfectly still person can look like an empty room (like a PIR sensor)",
                                 "A busy classroom can show motion all the time: place the link in a doorway",
                                 "65 % comes from one room and one day; more data will help",
                                 "Range and walls not measured yet"], size=14, gap=7)
footer(s, n)
notes(s, "These results are all from the real board. The intruder alert came 3.6 seconds after arming with a risk of "
         "70. When the board stopped sending, the sensor-fault rule took over. We also want to be clear about the "
         "limits: a person sitting perfectly still is hard for any motion sensor, a busy classroom moves all the time, "
         "and our classifier numbers come from one room on one day.")

# ---------------------------------------------------------------- 13 next
s = new()
title(s, "Before the demo", "Remaining tests (printable sheets ready)")
steps = [("Windows laptop", "setup, simulator, USB driver, live board", "W1–W4"),
         ("Range and walls", "3 m, 5 m, 8 m and through a wall, 5 tries each", "H9–H11"),
         ("Classroom profile", "train the room, compare with and without it", "E1–E3"),
         ("Classroom + rehearsal", "busy room, freeze test, timed 5-minute demo, Plan B", "C1–C7"),
         ("Telegram on the demo phone", "alert with photo over the hotspot", "T1–T2")]
for i, (h, b, code) in enumerate(steps):
    x = 0.6 + i * 2.475
    circle(s, x + 0.78, 1.75, 0.7, TEAL, str(i + 1), size=20)
    if i < 4:
        ln = s.shapes.add_connector(1, Inches(x + 1.55), Inches(2.1), Inches(x + 3.2), Inches(2.1))
        ln.line.color.rgb = LINE
        ln.line.width = Pt(2)
    rect(s, x, 2.7, 2.25, 2.6, CARD, radius=0.08)
    text(s, x + 0.2, 2.85, 1.95, 0.75, h, size=16, bold=True, color=INK, font=HEAD)
    text(s, x + 0.2, 3.65, 1.95, 1.1, b, size=13, color=BODY)
    text(s, x + 0.2, 4.85, 1.95, 0.3, code, size=12, bold=True, color=TEAL)
rect(s, 0.6, 5.65, 12.15, 1.05, NAVY, radius=0.12)
text(s, 0.95, 5.8, 11.5, 0.8, [[("Demo after 15 December: ", {"bold": True, "color": TEAL_L}),
                                ("live board in the classroom, an armed room, a real intruder alert on the phone, "
                                 "and the simulator ready as Plan B.", {"color": WHITE})]], size=17, anchor=MSO_ANCHOR.MIDDLE)
footer(s, n)
notes(s, "What remains is measurement, not programming: try the Windows version, measure range and walls, train a "
         "profile in the classroom, rehearse the five-minute demo there, and test Telegram on the demo phone. "
         "Each test has a printable sheet. The demo is after the 15th of December.")

# ---------------------------------------------------------------- 14 close
s = new(dark=True)
text(s, 0.7, 1.4, 12, 0.4, "LIVE DEMO  ·  QUESTIONS", size=14, bold=True, color=TEAL_L)
text(s, 0.7, 1.9, 12, 1.2, "Thank you", size=60, bold=True, color=WHITE, font=HEAD)
for i, (h, b) in enumerate([("Senses", "people with Wi-Fi only: dark, walls, no images"),
                            ("Decides", "five explainable rules + a risk score"),
                            ("Adapts", "trains itself for a new room in 8 minutes")]):
    x = 0.7 + i * 4.1
    rect(s, x, 3.75, 3.8, 1.7, NAVY2, radius=0.1)
    text(s, x + 0.3, 3.95, 3.3, 0.5, h, size=24, bold=True, color=TEAL_L, font=HEAD)
    text(s, x + 0.3, 4.55, 3.3, 0.8, b, size=15, color=RGBColor(0xCB, 0xD5, 0xE1))
text(s, 0.7, 6.1, 12, 0.5, "Sensing firmware: ESPectre by Francesco Pace (open source, GPLv3). Laptop software, DSS, classifier, "
     "room profiles, tests and documents: this project.", size=12, color=RGBColor(0x94, 0xA3, 0xB8))
notes(s, "To summarise: it senses people with Wi-Fi only, it decides with explainable rules and a risk score, and it "
         "adapts to a new room in minutes. Now we can show it live. Thank you, we are happy to answer questions.")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
prs.core_properties.title = "WiFi Radar"
prs.core_properties.subject = "Camera-free people sensing with Wi-Fi + decision support"
prs.save(OUT)
print("wrote", OUT, f"({n} slides)")
