"""
CAD-vs-Real part presence checker  (VizExperts AI assignment - Problem Statement 1)

Inputs (same camera view):
    real  : photo of the physical assembly                  (<>_Real / BG_00*.png)
    cad   : render of the CAD model from the same viewpoint (<>_CAD  / FG_00.png)
    mask  : stencil mask rendered from the CAD model        (<>_Mask / Mask_00_00.bmp)
    json  : part name -> stencil (pixel) value map          (<>_PartNamesToPixelMap / 0000.json)

For every part listed in the json the tool decides
    PRESENT      - part is visible in the CAD view and found in the real photo
    ABSENT       - part is visible in the CAD view but NOT found in the real photo
    NOT VISIBLE  - part is fully/almost fully occluded in this CAD view, so it
                   cannot be verified from this single image

Pipeline
    1. Clean the stencil mask (anti-aliasing speckles, tiny fragments).
    2. Register CAD -> Real with ECC on gradient-magnitude images (small
       translation / affine correction of the render pose).
    3. Per visible part, measure in the REAL photo:
         * texture contrast  T = interior Laplacian energy / energy of the
           surrounding parent surface (a bolt head / washer / nut has edges,
           facets, embossing; an empty plate or a bare hole does not)
         * colour anomaly    C = fraction of interior pixels whose chroma differs
           strongly from the surrounding surface (paint, scribble, foreign object
           covering the part instead of bare metal)
         * luminance contrast L = fraction of interior pixels clearly brighter /
           darker than the surrounding surface
         * contour support   E = fraction of the part outline backed by an image
           edge in the real photo (used for large parts: plates, box, covers)
    4. Decide PRESENT / ABSENT and render highlighted CAD + Real images and a
       report (PNG panel, CSV, JSON).
"""
import argparse
import csv
import json
import os

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

WORK_W = 1600               # processing width (px)
MIN_VISIBLE_FRAC = 0.0003   # part must cover >= 0.03 % of the image to be "visible"
LARGE_PART_FRAC = 0.01      # parts above 1 % of the image use the contour test
T_PRESENT = 2.5             # texture-contrast threshold (small parts)
C_FOREIGN = 0.40            # colour-anomaly threshold (small parts)
E_PRESENT = 0.30            # contour-support threshold (large parts)
L_DIFF = 0.40               # luminance-contrast threshold (small parts, cue 2)
E_SMALL = 0.40              # contour-support threshold (small parts, cue 2)

GREEN = (40, 200, 40)
RED = (30, 30, 230)
GREY = (150, 150, 150)


# --------------------------------------------------------------------------- io
def load_bgr(path):
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if im is None:
        raise FileNotFoundError(path)
    if im.ndim == 2:
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
    return im[..., :3]


def load_stencil(path):
    m = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if m is None:
        raise FileNotFoundError(path)
    if m.ndim == 3:  # stencil value is stored in one channel (R in these BMPs)
        m = m[..., :3].max(axis=2)
    return m


def load_parts(path):
    data = json.load(open(path))
    parts = list(data.values())[0] if isinstance(data, dict) else data
    if isinstance(parts, dict):  # {"name": value} variant
        return [{"Name": k, "StencilValue": int(v)} for k, v in parts.items()]
    return [{"Name": p["Name"], "StencilValue": int(p["StencilValue"])} for p in parts]


# ----------------------------------------------------------------- utilities
def grad_mag(bgr):
    g = cv2.GaussianBlur(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 2)
    m = cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    return cv2.GaussianBlur(m / (m.max() + 1e-6), (0, 0), 3)


def register(cad, real, mask):
    """ECC (translation) alignment of CAD render onto the real photo. Returns 2x3 warp."""
    a, b = grad_mag(cad), grad_mag(real)
    roi = cv2.dilate((mask > 0).astype(np.uint8), np.ones((41, 41), np.uint8))
    warp = np.eye(2, 3, dtype=np.float32)
    try:
        # translation only: the render pose is already close, a full affine
        # fit can be pulled away by background clutter
        _, warp = cv2.findTransformECC(
            a, b, warp, cv2.MOTION_TRANSLATION,
            (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-5), roi, 5)
    except cv2.error:
        pass
    return warp


def clean_part(mask, value, min_area):
    b = cv2.morphologyEx((mask == value).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(b)
    keep = np.zeros_like(b)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] >= min_area:
            keep[lab == i] = 1
    return keep


# ------------------------------------------------------------------ analysis
def analyse(real_path, cad_path, mask_path, json_path):
    real0, cad0 = load_bgr(real_path), load_bgr(cad_path)
    mask0 = load_stencil(mask_path)
    parts = load_parts(json_path)
    s = WORK_W / mask0.shape[1]
    H, W = int(round(mask0.shape[0] * s)), WORK_W
    mask = cv2.resize(mask0, (W, H), interpolation=cv2.INTER_NEAREST)
    cad = cv2.resize(cad0, (W, H), interpolation=cv2.INTER_AREA)
    real = cv2.resize(real0, (W, H), interpolation=cv2.INTER_AREA)

    warp = register(cad, real, mask)
    mask_r = cv2.warpAffine(mask, warp, (W, H), flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP)

    lab = cv2.cvtColor(real, cv2.COLOR_BGR2LAB).astype(np.float32)
    lap = np.abs(cv2.Laplacian(cv2.GaussianBlur(lab[..., 0], (0, 0), 1), cv2.CV_32F))
    gray = cv2.GaussianBlur(cv2.cvtColor(real, cv2.COLOR_BGR2GRAY), (0, 0), 1.5)
    med = np.median(gray)
    edges = cv2.Canny(gray, int(0.33 * med), int(0.9 * med))
    edges_near = cv2.dilate(edges, np.ones((15, 15), np.uint8)) > 0

    min_area = MIN_VISIBLE_FRAC * H * W
    results = []
    for idx, p in enumerate(parts, 1):
        r = {"id": idx, "name": p["Name"], "stencil": p["StencilValue"]}
        b_cad = clean_part(mask, p["StencilValue"], min_area)
        b = clean_part(mask_r, p["StencilValue"], min_area)
        r["visible_px"] = int(b_cad.sum())
        r["_mask_cad"], r["_mask_real"] = b_cad, b
        if b.sum() == 0:
            r.update(status="NOT VISIBLE", T=None, C=None, E=None, reason="occluded in this CAD view")
            results.append(r)
            continue

        area_frac = b.sum() / (H * W)
        sz = int(np.sqrt(b.sum()))
        inner = cv2.erode(b, np.ones((3, 3), np.uint8)) > 0
        if inner.sum() < 20:
            inner = b > 0
        ring = (cv2.dilate(b, np.ones((sz // 2 * 2 + 1,) * 2, np.uint8)) > 0) & \
               (cv2.dilate(b, np.ones((sz // 4 * 2 + 1,) * 2, np.uint8)) == 0)
        vals, cnt = np.unique(mask_r[ring], return_counts=True)
        parent = vals[np.argmax(cnt)] if len(vals) else 0
        ring &= mask_r == parent
        if ring.sum() < 20:
            ring = (cv2.dilate(b, np.ones((sz // 2 * 2 + 1,) * 2, np.uint8)) > 0) & ~(b > 0)

        ref = np.median(lab[ring], axis=0)
        d = lab[inner] - ref
        T = float(lap[inner].mean() / (lap[ring].mean() + 1e-3))
        C = float((np.hypot(d[:, 1], d[:, 2]) > 8).mean())
        if parent == 0:
            # part seen against scene background (not on another CAD part): colour
            # difference to the background says nothing about foreign material
            C = 0.0
        L = float((np.abs(d[:, 0]) > 15).mean())
        contour = cv2.morphologyEx(b, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
        E = float(edges_near[contour].mean())
        r.update(T=round(T, 2), C=round(C, 2), L=round(L, 2), E=round(E, 2), area_frac=round(float(area_frac), 5))

        if area_frac >= LARGE_PART_FRAC:
            ok = E >= E_PRESENT
            r["reason"] = f"outline edge support {E:.2f} ({'>=' if ok else '<'} {E_PRESENT})"
        else:
            cue_texture = T >= T_PRESENT                    # own texture/facets/embossing
            cue_contrast = L >= L_DIFF and E >= E_SMALL     # stands out + outline backed by edges
            ok = (cue_texture or cue_contrast) and C < C_FOREIGN
            if C >= C_FOREIGN:
                r["reason"] = f"foreign material covers part (colour anomaly {C:.2f})"
            elif ok:
                r["reason"] = f"part found (texture {T:.1f}, contrast {L:.2f}, outline {E:.2f})"
            else:
                r["reason"] = f"region looks like bare surface/hole (texture {T:.1f}, contrast {L:.2f})"
        r["status"] = "PRESENT" if ok else "ABSENT"
        results.append(r)
    return real, cad, results, warp


# ----------------------------------------------------------------- rendering
def short(name, n=26):
    return name if len(name) <= n else name[:12] + "…" + name[-(n - 13):]


def draw(img, results, key):
    out = img.copy()
    over = img.copy()
    W = img.shape[1]
    for r in results:
        b = r[key]
        if r["status"] == "NOT VISIBLE" or b.sum() == 0:
            continue
        col = GREEN if r["status"] == "PRESENT" else RED
        large = b.sum() / b.size >= LARGE_PART_FRAC
        if not large:
            over[b > 0] = col
        cnts, _ = cv2.findContours(b, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(out, cnts, -1, col, 2 if large else 3)
    out = cv2.addWeighted(over, 0.45, out, 0.55, 0)
    # re-draw contours crisp on top
    for r in results:
        b = r[key]
        if r["status"] == "NOT VISIBLE" or b.sum() == 0:
            continue
        col = GREEN if r["status"] == "PRESENT" else RED
        cnts, _ = cv2.findContours(b, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(out, cnts, -1, col, 2)
    # number tags
    fs = W / 1600 * 0.55
    placed = []
    for r in results:
        b = r[key]
        if r["status"] == "NOT VISIBLE" or b.sum() == 0:
            continue
        large = b.sum() / b.size >= LARGE_PART_FRAC
        ys, xs = np.nonzero(b)
        if large:  # tag at top-left of outline
            cx, cy = int(np.percentile(xs, 3)) + 18, int(np.percentile(ys, 3)) + 18
        else:
            cx, cy = int(xs.mean()), int(ys.mean())
        for (px, py) in placed:  # avoid overlapping tags
            if abs(px - cx) < 26 and abs(py - cy) < 20:
                cy += 22
        placed.append((cx, cy))
        txt = str(r["id"])
        (tw, th), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, fs, 2)
        col = GREEN if r["status"] == "PRESENT" else RED
        cv2.rectangle(out, (cx - tw // 2 - 4, cy - th // 2 - 5), (cx + tw // 2 + 4, cy + th // 2 + 5), (255, 255, 255), -1)
        cv2.rectangle(out, (cx - tw // 2 - 4, cy - th // 2 - 5), (cx + tw // 2 + 4, cy + th // 2 + 5), col, 2)
        cv2.putText(out, txt, (cx - tw // 2, cy + th // 2), cv2.FONT_HERSHEY_SIMPLEX, fs, (0, 0, 0), 2, cv2.LINE_AA)
    return out


def crop_box(results, shape, pad=0.08):
    ys, xs = [], []
    for r in results:
        b = r["_mask_cad"]
        if b.sum():
            y, x = np.nonzero(b)
            ys += [y.min(), y.max()]
            xs += [x.min(), x.max()]
    H, W = shape[:2]
    if not xs:
        return 0, 0, W, H
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    px, py = int((x1 - x0) * pad) + 10, int((y1 - y0) * pad) + 10
    return max(0, x0 - px), max(0, y0 - py), min(W, x1 + px), min(H, y1 + py)


def render_panel(real, cad, results, title, out_png):
    cad_a = draw(cad, results, "_mask_cad")
    real_a = draw(real, results, "_mask_real")
    x0, y0, x1, y1 = crop_box(results, real.shape)
    cad_a, real_a = cad_a[y0:y1, x0:x1], real_a[y0:y1, x0:x1]

    n_p = sum(r["status"] == "PRESENT" for r in results)
    n_a = sum(r["status"] == "ABSENT" for r in results)
    n_n = sum(r["status"] == "NOT VISIBLE" for r in results)

    h, w = cad_a.shape[:2]
    fig_h = max(4.5, 6.6 * h / w) + 1.0
    fig = plt.figure(figsize=(18, fig_h), dpi=110)
    gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 0.78], wspace=0.04)
    for k, (im, t) in enumerate([(cad_a, "CAD render (expected parts)"), (real_a, "Real image (detected)")]):
        ax = fig.add_subplot(gs[0, k])
        ax.imshow(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))
        ax.set_title(t, fontsize=13, fontweight="bold")
        ax.axis("off")
    ax = fig.add_subplot(gs[0, 2])
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.text(0, 1.0, f"PRESENT: {n_p}    ABSENT: {n_a}    NOT VISIBLE: {n_n}", fontsize=11.5,
            fontweight="bold", va="top")
    absent = [r for r in results if r["status"] == "ABSENT"]
    present = [r for r in results if r["status"] == "PRESENT"]
    hidden = [r for r in results if r["status"] == "NOT VISIBLE"]
    lines = []
    lines.append(("ABSENT in real image", (0.85, 0.1, 0.1), True))
    lines += [(f"  #{r['id']:<3d}{short(r['name'], 30)}", (0.85, 0.1, 0.1), False) for r in absent] or [("  (none)", (0.3, 0.3, 0.3), False)]
    lines.append(("PRESENT in real image", (0.1, 0.55, 0.1), True))
    lines += [(f"  #{r['id']:<3d}{short(r['name'], 30)}", (0.1, 0.45, 0.1), False) for r in present]
    lines.append(("NOT VISIBLE in this CAD view (occluded)", (0.4, 0.4, 0.4), True))
    hid = [f"#{r['id']}" for r in hidden]
    for i in range(0, len(hid), 9):
        lines.append(("  " + " ".join(hid[i:i + 9]), (0.4, 0.4, 0.4), False))
    y = 0.94
    step = min(0.034, 0.92 / max(len(lines), 1))
    for txt, col, bold in lines:
        ax.text(0, y, txt, fontsize=9.6 if not bold else 10.5, color=col, family="monospace",
                fontweight="bold" if bold else "normal", va="top")
        y -= step
    fig.suptitle(title, fontsize=15, fontweight="bold", y=0.985)
    fig.text(0.01, 0.01, "Green = part present  |  Red = part absent (expected from CAD, missing in real)  |  "
             "numbers = part id from the JSON (see list)", fontsize=10)
    fig.savefig(out_png, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return real_a, cad_a


def save_reports(results, out_dir, stem):
    rows = [{k: v for k, v in r.items() if not k.startswith("_")} for r in results]
    with open(os.path.join(out_dir, f"{stem}_report.json"), "w") as f:
        json.dump(rows, f, indent=2)
    keys = ["id", "name", "stencil", "status", "visible_px", "T", "C", "L", "E", "reason"]
    with open(os.path.join(out_dir, f"{stem}_report.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--real", required=True)
    ap.add_argument("--cad", required=True)
    ap.add_argument("--mask", required=True)
    ap.add_argument("--json", required=True)
    ap.add_argument("--out", default="outputs")
    ap.add_argument("--name", default=None, help="name used for output files / title")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    stem = a.name or os.path.splitext(os.path.basename(a.real))[0]
    real, cad, results, warp = analyse(a.real, a.cad, a.mask, a.json)
    real_a, cad_a = render_panel(real, cad, results, f"Part presence check - {stem}",
                                 os.path.join(a.out, f"{stem}_panel.png"))
    cv2.imwrite(os.path.join(a.out, f"{stem}_real_highlighted.jpg"), real_a, [cv2.IMWRITE_JPEG_QUALITY, 90])
    cv2.imwrite(os.path.join(a.out, f"{stem}_cad_highlighted.jpg"), cad_a, [cv2.IMWRITE_JPEG_QUALITY, 90])
    save_reports(results, a.out, stem)
    print(f"[{stem}] CAD->Real warp: tx={warp[0, 2]:.1f}px ty={warp[1, 2]:.1f}px (at {WORK_W}px width)")
    for r in results:
        if r["status"] != "NOT VISIBLE":
            print(f"  #{r['id']:<3d}{r['name'][:40]:40s} {r['status']:8s} T={r['T']} C={r['C']} L={r['L']} E={r['E']}  {r['reason']}")
    hid = [str(r["id"]) for r in results if r["status"] == "NOT VISIBLE"]
    print(f"  not visible in this view: {', '.join(hid) if hid else '-'}")


if __name__ == "__main__":
    main()
