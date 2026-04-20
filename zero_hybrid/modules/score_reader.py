import cv2
import numpy as np
import pytesseract

# =========================
# CONFIG (adjust these)
# =========================
# 6 regions (you said bottom 3 are yours)
SCORE_REGIONS = [
    (800, 900, 300, 120),
    (1100, 900, 300, 120),
    (1400, 900, 300, 120),
    (800, 1020, 300, 120),
    (1100, 1020, 300, 120),  # <-- likely yours
    (1400, 1020, 300, 120)
]

def preprocess(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _,th = cv2.threshold(gray, 150,255,cv2.THRESH_BINARY)
    th = cv2.resize(th, None, fx=2, fy=2)
    return th

def read_region(frame, region):
    x,y,w,h = region
    crop = frame[y:y+h, x:x+w]

    if crop.size == 0:
        return 0

    proc = preprocess(crop)

    text = pytesseract.image_to_string(
        proc,
        config="--psm 7 -c tessedit_char_whitelist=0123456789"
    )

    try:
        return int("".join(filter(str.isdigit, text)))
    except:
        return 0

def read_all_scores(frame):
    return [read_region(frame, r) for r in SCORE_REGIONS]

def get_player_score(scores):
    # pick highest stable one (your slot)
    return max(scores)