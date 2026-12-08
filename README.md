# VizExperts AI Assignment – CAD vs Real part verification

**Submission file (single PDF, < 1 MB):** [`submission/VizExperts_Assignment_Submission.pdf`](submission/VizExperts_Assignment_Submission.pdf)

## Problem Statement 1 – is every CAD part present in the real image?

`part_presence.py` takes a real photo, the CAD render from the same view, the stencil mask and the
part-name → pixel-value JSON, and for **every part in the JSON** reports:

| status | meaning | colour |
|---|---|---|
| PRESENT | visible in the CAD view and found in the real photo | green |
| ABSENT | visible in the CAD view but missing in the real photo | red |
| NOT VISIBLE | (almost) no pixels in the CAD mask: occluded in this view, cannot be verified from one image | listed only |

### Method (classical CV, no training data)
1. Clean the stencil mask (anti-aliasing speckles, fragments < 0.03 % of the image).
2. Register CAD → Real with ECC on gradient-magnitude images (translation).
3. For every visible part, compare the real pixels inside its CAD mask with the surrounding parent surface:
   * **T** texture contrast – Laplacian energy inside vs around (bolt heads, washers and nuts have facets, embossing and edges; a bare plate or an empty hole has none)
   * **L** luminance contrast – fraction of pixels clearly brighter or darker than the surface
   * **E** outline support – fraction of the CAD outline backed by a real image edge
   * **C** colour anomaly – fraction of pixels with a foreign colour (paint, scribble or an object covering the part)
4. Small parts: PRESENT if `(T ≥ 2.5 or (L ≥ 0.4 and E ≥ 0.4)) and C < 0.4`. Large parts (plates, box): PRESENT if `E ≥ 0.3`.
5. Outputs per image (in `outputs/`): `<name>_panel.png` (CAD + Real side by side with a part list),
   `<name>_cad_highlighted.jpg`, `<name>_real_highlighted.jpg`, and `<name>_report.csv/json` with the scores and a reason for every part.

### Results on the provided data
| real image | what was changed | detected ABSENT |
|---|---|---|
| TestCase1 / BG_00 | nothing (original) | none (13 present) |
| TestCase1 / BG_00_TestImage | top-right bolt + washer erased | #10 large_washer_1, #24 bolt head (…BRep_1.021) |
| TestCase1 / BG_00_TestImage2 | top-right bolt + washer **shifted** | none: still present, displacement is the PS-2 case |
| TestCase1 / BG_00_TestImage3 | top-left bolt head scribbled over | #25 bolt head (…BRep_1.017) |
| TestCase2 / BG_00 | top two plate bolts missing | #30 Bolts_M8_2, #31 Bolts_M8_1 |

![TC1 TestImage](outputs/TC1_BG_00_TestImage_panel.png)
![TC2](outputs/TC2_BG_00_panel.png)

## Problem Statement 2 – location and dimension check (architecture)
![architecture](architecture/ps2_architecture.png)

In short: estimate the 6-DoF pose of the assembly (PnP/RANSAC on CAD↔image matches, refined by
render-and-compare), render the expected view (masks, depth, keypoints, mm-per-pixel), detect and segment
the real parts (a model trained on synthetic CAD renders, with this repo's classical cues as a fallback),
match detections to CAD parts (Hungarian), refine each part's pose and fit primitives (hexagon, circle, lines)
to measure dimensions in mm. Then compare actual against CAD pose and nominal dimensions under per-part
tolerances → OK / MISSING / MISPLACED / WRONG ORIENTATION / WRONG SIZE / EXTRA.

## Run
```bash
pip install -r requirements.txt
./download_data.sh      # fetches the shared Drive folder into ./data
./run_all.sh            # runs all test images, redraws the architecture, rebuilds the PDF
```
Single image:
```bash
python3 part_presence.py --real data/TestCase2/BG_00.png --cad data/TestCase2/FG_00.png \
  --mask data/TestCase2/Mask_00_00.bmp --json data/TestCase2/0000.json --out outputs
```
