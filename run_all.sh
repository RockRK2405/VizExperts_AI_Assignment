#!/usr/bin/env bash
# Runs the part-presence check on every real image of the dataset and builds the submission PDF.
set -e
D=${1:-data}
for r in BG_00 BG_00_TestImage BG_00_TestImage2 BG_00_TestImage3; do
  python3 part_presence.py --real $D/TestCase1/$r.png --cad $D/TestCase1/FG_00.png \
    --mask $D/TestCase1/Mask_00_00.bmp --json $D/TestCase1/0000.json --out outputs --name TC1_$r
done
python3 part_presence.py --real $D/TestCase2/BG_00.png --cad $D/TestCase2/FG_00.png \
  --mask $D/TestCase2/Mask_00_00.bmp --json $D/TestCase2/0000.json --out outputs --name TC2_BG_00
python3 architecture/make_architecture.py
python3 make_submission_pdf.py
