#!/usr/bin/env bash
# Downloads the assignment data (shared Google Drive folder) into ./data
set -e
dl(){ mkdir -p "$(dirname "$2")"; curl -sL -o "$2" "https://drive.usercontent.google.com/download?id=$1&export=download&confirm=t"; echo "  $2"; }
dl 1j58bQJIvpvjqwRE-OqF_8GFm7xmH5VED data/TestCase1/0000.json
dl 1FoyeL1-CCWrfo8AIzgkm7DhaMUv3Nv2n data/TestCase1/BG_00.png
dl 1LABFDi7aqt-AArt68iDhYX1XZYzeenc7 data/TestCase1/BG_00_TestImage.png
dl 1-zwhrEx7JGM6NksUczDsUkYtTdojjEfS data/TestCase1/BG_00_TestImage2.png
dl 1SV93Zq0g_FiJMqRjGrTEptd9lphyaluV data/TestCase1/BG_00_TestImage3.png
dl 1-kz9jp5E3gVlBzFuvSuOEHW4zqd3Ifur data/TestCase1/FG_00.png
dl 18ywrVtY_LgAHO7naFKOe37HOOBfjJLCB data/TestCase1/Mask_00_00.bmp
dl 1k-Z-Qy4__dIzWJnrF-r5aGUI7VPbfavp data/TestCase2/0000.json
dl 16t11SzFyiB4rmQlFkLihqcMoU9g-MjPB data/TestCase2/BG_00.png
dl 1Uoyi_rKFePkZwQnrTcfOYTpBH7ZlYJ7e data/TestCase2/FG_00.png
dl 1uBn2Z63moakDKBsAExBr62wPmPqSbYjn data/TestCase2/Mask_00_00.bmp
