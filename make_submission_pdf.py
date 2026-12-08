"""Bundles the results + PS-2 architecture into one PDF (< 1 MB) for upload."""
import io
import json
import os

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "submission", "VizExperts_Assignment_Submission.pdf")
NAME = "Rudra Khale"
EMAIL = "rudra.khale2023@vitstudent.ac.in"
REPO = "github.com/RockRK2405/VizExperts_AI_Assignment"

CASES = [
    ("TC1_BG_00", "TestCase1 / BG_00 (original real photo)", "all visible parts present"),
    ("TC1_BG_00_TestImage", "TestCase1 / BG_00_TestImage", "top-right bolt + washer erased"),
    ("TC1_BG_00_TestImage2", "TestCase1 / BG_00_TestImage2", "top-right bolt + washer shifted (still present)"),
    ("TC1_BG_00_TestImage3", "TestCase1 / BG_00_TestImage3", "top-left bolt head scribbled over"),
    ("TC2_BG_00", "TestCase2 / BG_00 (real photo)", "top two bolts of the plate missing"),
]

W, H = landscape(A4)


def jpeg(path, width, q):
    im = Image.open(path).convert("RGB")
    if im.width > width:
        im = im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=q, optimize=True)
    buf.seek(0)
    return ImageReader(buf), im.size


def draw_img(c, path, x, y, maxw, maxh, width=1500, q=62):
    img, (iw, ih) = jpeg(path, width, q)
    s = min(maxw / iw, maxh / ih)
    c.drawImage(img, x + (maxw - iw * s) / 2, y + (maxh - ih * s) / 2, iw * s, ih * s)


def header(c, title, page):
    c.setFillColor(colors.HexColor("#0f172a"))
    c.setFont("Helvetica-Bold", 15)
    c.drawString(28, H - 34, title)
    c.setFont("Helvetica", 8.5)
    c.setFillColor(colors.HexColor("#475569"))
    c.drawString(28, 10, f"{NAME}  |  {EMAIL}")
    c.drawRightString(W - 28, 10, f"page {page}")
    c.setStrokeColor(colors.HexColor("#cbd5e1"))
    c.line(28, H - 42, W - 28, H - 42)


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    c = canvas.Canvas(OUT, pagesize=landscape(A4))
    c.setTitle("VizExperts AI Assignment - CAD vs Real part presence")

    # ---------------- page 1: summary
    header(c, "VizExperts AI Assignment - CAD vs Real part verification", 1)
    y = H - 64
    c.setFont("Helvetica-Bold", 10.5)
    c.setFillColor(colors.black)
    c.drawString(28, y, f"Name: {NAME}")
    c.drawString(200, y, f"Email: {EMAIL}")
    c.setFont("Helvetica", 9.5)
    c.drawString(470, y, f"Code: {REPO}")
    y -= 22
    c.setFont("Helvetica-Bold", 12)
    c.drawString(28, y, "Problem Statement 1 - approach (classical CV, no training data needed)")
    c.setFont("Helvetica", 9.4)
    lines = [
        "1. Load Real photo, CAD render, stencil mask and part-name->pixel JSON. Clean the mask (anti-aliasing speckles, fragments < 0.03 % of image).",
        "2. Register CAD -> Real with ECC on gradient-magnitude images (translation) so the CAD masks sit on the photo.",
        "3. Parts with (almost) no pixels in the CAD mask are reported NOT VISIBLE (occluded in this view - cannot be verified from one image).",
        "4. For every visible part, compare the REAL pixels inside its CAD mask with the surrounding parent surface:",
        "     T  texture contrast  - Laplacian energy inside vs. around (bolt heads/washers/nuts have facets, embossing, edges; bare plate/hole does not)",
        "     L  luminance contrast - fraction of pixels clearly brighter/darker than the surrounding surface",
        "     E  outline support    - fraction of the CAD outline backed by a real image edge",
        "     C  colour anomaly    - fraction of pixels with foreign colour (paint/scribble/object covering the part)",
        "5. Small parts: PRESENT if (T >= 2.5  or  (L >= 0.4 and E >= 0.4))  and  C < 0.4.   Large parts (plates/box): PRESENT if E >= 0.3.",
        "6. Output: CAD and Real images with PRESENT parts in GREEN and ABSENT parts in RED, numbered by JSON id, plus CSV/JSON report.",
    ]
    for ln in lines:
        y -= 14
        c.drawString(34, y, ln)
    y -= 26
    c.setFont("Helvetica-Bold", 12)
    c.drawString(28, y, "Results on the provided data")
    y -= 6
    cols = [28, 220, 420, 470, 520, 590]
    hdr = ["Real image", "What was changed (ground truth)", "Present", "Absent", "Not visible", "Absent parts detected"]
    y -= 16
    c.setFillColor(colors.HexColor("#e2e8f0"))
    c.rect(24, y - 5, W - 48, 17, fill=1, stroke=0)
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 9)
    for x, t in zip(cols, hdr):
        c.drawString(x, y, t)
    c.setFont("Helvetica", 9)
    for stem, label, truth in CASES:
        rep = json.load(open(os.path.join(ROOT, "outputs", f"{stem}_report.json")))
        n = {s: sum(r["status"] == s for r in rep) for s in ("PRESENT", "ABSENT", "NOT VISIBLE")}
        absent = ", ".join(f"#{r['id']} {r['name'] if len(r['name']) < 16 else 'hex_nut ' + r['name'][-5:]}" for r in rep if r["status"] == "ABSENT") or "none"
        y -= 18
        c.drawString(cols[0], y, label)
        c.drawString(cols[1], y, truth)
        c.setFillColor(colors.HexColor("#15803d"))
        c.drawString(cols[2] + 10, y, str(n["PRESENT"]))
        c.setFillColor(colors.HexColor("#b91c1c"))
        c.drawString(cols[3] + 10, y, str(n["ABSENT"]))
        c.setFillColor(colors.HexColor("#64748b"))
        c.drawString(cols[4] + 14, y, str(n["NOT VISIBLE"]))
        c.setFillColor(colors.HexColor("#b91c1c") if n["ABSENT"] else colors.black)
        c.drawString(cols[5], y, absent)
        c.setFillColor(colors.black)
    y -= 26
    c.setFont("Helvetica-Oblique", 9)
    notes = [
        "All 5 images are classified as expected: erased / scribbled / missing parts are RED, everything else visible is GREEN; no false alarms on the original photo.",
        "TestImage2 (bolt shifted, not removed) is correctly PRESENT for PS-1 - detecting that it is MISPLACED is exactly the PS-2 problem (see last page).",
        "Note on ids: in TestCase1 the JSON names 'hex nut style 1 ... BRep_1.0xx' are the five front bolt heads; 'large_washer_1..5' are their washers.",
    ]
    for ln in notes:
        c.drawString(28, y, ln)
        y -= 13
    c.showPage()

    # ---------------- result pages (1 panel / page)
    page = 2
    for stem, label, truth in CASES:
        header(c, f"PS-1 output - {label}", page)
        c.setFont("Helvetica-Bold", 10.5)
        c.setFillColor(colors.HexColor("#b91c1c"))
        c.drawString(28, H - 58, f"Ground truth: {truth}")
        draw_img(c, os.path.join(ROOT, "outputs", f"{stem}_panel.png"), 18, 22, W - 36, H - 86, width=1750, q=55)
        c.showPage()
        page += 1

    # ---------------- PS-2 architecture
    header(c, "Problem Statement 2 - architecture: right LOCATION and right DIMENSIONS vs CAD?", page)
    draw_img(c, os.path.join(ROOT, "architecture", "ps2_architecture.png"), 20, 22, W - 40, H - 70, width=2000, q=66)
    c.showPage()
    c.save()
    print("wrote", OUT, os.path.getsize(OUT) // 1024, "KB")


if __name__ == "__main__":
    main()
