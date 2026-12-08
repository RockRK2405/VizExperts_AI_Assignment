"""Draws the Problem-Statement-2 architecture diagram -> architecture/ps2_architecture.png"""
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ps2_architecture.png")

C_IN = "#e8eef7"
C_REG = "#fff2d9"
C_DET = "#e6f4ea"
C_MEAS = "#fde8e8"
C_OUT = "#efe7f8"
EDGE = "#334155"

fig, ax = plt.subplots(figsize=(16, 11), dpi=130)
ax.set_xlim(0, 160)
ax.set_ylim(-1, 102)
ax.axis("off")


def box(x, y, w, h, title, body, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.6",
                                fc=color, ec=EDGE, lw=1.4))
    ax.text(x + w / 2, y + h - 2.3, title, ha="center", va="top", fontsize=10.5, fontweight="bold", color="#0f172a")
    ax.text(x + 1.6, y + h - 6.4, body, ha="left", va="top", fontsize=8.6, color="#1e293b", linespacing=1.4, family="DejaVu Sans")


def arrow(x0, y0, x1, y1, label=None, rad=0.0):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=16, lw=1.6,
                                 color=EDGE, connectionstyle=f"arc3,rad={rad}"))
    if label:
        ax.text((x0 + x1) / 2, (y0 + y1) / 2 + 1.2, label, ha="center", fontsize=7.6, style="italic", color="#475569")


ax.text(80, 100.5, "Problem Statement 2 - Architecture: verify part LOCATION and DIMENSIONS against CAD",
        ha="center", va="top", fontsize=15, fontweight="bold")


# ---- row 1: knowledge + registration
R1, H1 = 70, 26
box(2, R1, 36, H1, "1. Inputs",
    "- Real image(s) of assembly (RGB,\n  optionally RGB-D / multi-view)\n- CAD model (STEP/mesh) + part tree\n"
    "- Part-name -> stencil map (JSON)\n- Camera intrinsics (calibrated once)\n- Tolerances / GD&T per part", C_IN)
box(44, R1, 36, H1, "2. CAD knowledge base",
    "Per part:\n- 3-D pose in assembly frame\n- nominal dims (L/W/H, hole, hex size)\n"
    "- 3-D keypoints (corners, hole centres)\n- appearance + mating relations\nRendered on demand from any pose.", C_IN)
box(86, R1, 36, H1, "3. Global pose estimation",
    "CAD <-> Real 6-DoF registration:\n- fiducials (ArUco) or learned matching\n  (SuperPoint + LightGlue vs CAD renders)\n"
    "- PnP + RANSAC on 2D-3D matches\n- refine by render-and-compare on\n  edges / silhouettes (ICP if depth)", C_REG)
box(128, R1, 30, H1, "4. Expected-view render",
    "At the estimated pose render:\n- per-part masks (stencil)\n- depth + surface normals\n"
    "- projected keypoints / boxes\n- mm-per-pixel scale map", C_REG)

# ---- row 2: perception + measurement
R2, H2 = 37, 27
box(2, R2, 36, H2, "5. Part detection / segmentation",
    "Instance segmentation of real image\n(YOLOv8-seg / Mask R-CNN, SAM prompted\nwith CAD boxes for fine masks).\n"
    "Trained on SYNTHETIC CAD renders with\ndomain randomisation + few real shots.\n"
    "Fallback: PS-1 classical cues (texture,\ncontrast, outline) from this repo.", C_DET)
box(44, R2, 36, H2, "6. CAD <-> detection matching",
    "Hungarian assignment of detections to\nexpected parts (from 4): class, mask IoU,\ncentroid distance, appearance.\n\n"
    "Unmatched expected part -> MISSING\nUnmatched detection -> EXTRA / FOREIGN", C_DET)
box(86, R2, 36, H2, "7. Per-part pose refinement",
    "For each matched part: local 6-DoF\nrefinement (render-and-compare or\nkeypoint PnP in a small window).\n\n"
    "-> ACTUAL pose of the part in the\n   assembly frame vs its CAD pose.", C_MEAS)
box(128, R2, 30, H2, "8. Dimension measurement",
    "Sub-pixel edges in part region;\nfit hexagon / circle / ellipse /\nlines / rectangles.\n"
    "px -> mm via the part plane\nhomography or depth.\n-> measured vs nominal dims", C_MEAS)

# ---- row 3 (flows right -> left)
R3, H3 = 6, 25
box(100, R3, 58, H3, "9. Deviation metrics",
    "Location : dT = |t_actual - t_CAD| (mm), dR = angle(R_act, R_CAD) (deg)\n"
    "           2-D fallback: centroid offset (px) x scale map -> mm\n"
    "Shape    : mask IoU, Chamfer / Hausdorff distance of contours\n"
    "Dimension: dD_k = measured_k - nominal_k for each key dimension\n"
    "Confidence = detector score x registration residual x\n"
    "             measurement uncertainty (pixel size, blur, view angle)", C_MEAS)
box(50, R3, 44, H3, "10. Decision engine (tolerances)",
    "Per-part status:\n  OK | MISSING | MISPLACED (dT > tol)\n  WRONG ORIENTATION (dR > tol)\n"
    "  WRONG SIZE (|dD| > tol) | EXTRA\n\nLow confidence -> request another view\n(multi-view fusion)", C_OUT)
box(2, R3, 42, H3, "11. Outputs & feedback loop",
    "- Overlay: CAD ghost vs real, colour by\n  status, arrows show displacement\n- Report JSON / PDF / dashboard / MES\n"
    "- Operator confirms / rejects -> labels\n  feed retraining (active learning)\n- Trend analytics per station / part", C_OUT)

# ---- arrows (all straight)
y1 = R1 + H1 / 2
arrow(38, y1, 44, y1)
arrow(80, y1, 86, y1)
arrow(122, y1, 128, y1)
arrow(20, R1, 20, R2 + H2)
arrow(143, R1, 143, R2 + H2)
arrow(62, R1, 62, R2 + H2)
y2 = R2 + H2 / 2
arrow(38, y2, 44, y2)
arrow(80, y2, 86, y2)
arrow(122, y2, 128, y2)
arrow(104, R2, 104, R3 + H3)
arrow(143, R2, 143, R3 + H3)
arrow(62, R2, 62, R3 + H3)
y3 = R3 + H3 / 2
arrow(100, y3, 94, y3)
arrow(50, y3, 44, y3)
ax.add_patch(FancyArrowPatch((30, R3 + H3), (30, R2), arrowstyle="-|>", mutation_scale=14, lw=1.3, ls="--", color="#64748b"))
for x, y, t in [(21, (R1 + R2 + H2) / 2, "image"), (144, (R1 + R2 + H2) / 2, "nominal dims, scale"),
                (63, (R1 + R2 + H2) / 2, "expected parts"), (105, (R2 + R3 + H3) / 2, "actual vs CAD pose"),
                (144, (R2 + R3 + H3) / 2, "measured vs nominal"), (63, (R2 + R3 + H3) / 2, "MISSING / EXTRA"),
                (31, (R2 + R3 + H3) / 2, "feedback / retraining")]:
    ax.text(x, y, t, fontsize=7.8, style="italic", color="#475569", va="center")

ax.text(2, 2.6,
        "Key idea: once the assembly pose is known, every CAD part has an expected pose and nominal size in mm. "
        "Location error = actual pose - CAD pose; dimension error = measured - nominal; both checked against per-part tolerances.",
        fontsize=9, color="#0f172a")
ax.text(2, 0.2,
        "Example from the data: TC1 'TestImage2' has the top-right bolt + washer shifted. PS-1 correctly reports it PRESENT; "
        "the PS-2 pipeline would flag it MISPLACED with its offset in mm.", fontsize=9, color="#b91c1c")

fig.savefig(OUT, bbox_inches="tight", facecolor="white")
print("wrote", OUT)
