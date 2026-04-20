import cv2, numpy as np, time, mss, json, pytesseract

print("ELITE AI (FULL HYBRID STABLE)")

# =========================
# CONFIG
# =========================
SCALE = 0.4
SHOT_COST = 1
SAFE_RESERVE = 5
MIN_BANKROLL = 3
STOP_LOSS = -20
MEMORY_DECAY = 0.995

RADAR_SIZE = 300

# OCR (set if needed)
# pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

SCORE_REGIONS = [
    (800,900,1100,1020),
    (1100,900,1400,1020),
    (1400,900,1700,1020),
]

# =========================
# INIT
# =========================
sct = mss.mss()
monitor = sct.monitors[1]

score_bank = 10
profit = 0
last_score = None

# =========================
# OCR (SCORE ONLY)
# =========================
def read_score(frame):
    global last_score

    scores=[]

    for (x1,y1,x2,y2) in SCORE_REGIONS:
        crop = frame[y1:y2, x1:x2]
        if crop.size == 0:
            continue

        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        _,th = cv2.threshold(gray,150,255,cv2.THRESH_BINARY)

        txt = pytesseract.image_to_string(
            th,
            config='--psm 7 -c tessedit_char_whitelist=0123456789'
        )

        txt = ''.join([c for c in txt if c.isdigit()])

        if txt:
            scores.append(int(txt))

    if not scores:
        return None

    current = max(scores)

    if last_score is not None:
        delta = current - last_score
        last_score = current
        if delta > 0:
            return delta

    last_score = current
    return None

# =========================
# MEMORY (HP LEARNING)
# =========================
hp_memory = {}

def estimate_hp(mult):
    return float(hp_memory.get(str(mult), 3))

def update_memory(mult, shots):
    key=str(mult)
    old = hp_memory.get(key, shots)
    hp_memory[key] = (old*0.7)+(shots*0.3)

def decay_memory():
    for k in hp_memory:
        hp_memory[k] = max(1, hp_memory[k]*MEMORY_DECAY)

# =========================
# TRACKING
# =========================
class Fish:
    def __init__(self,x,y,m):
        self.x=x; self.y=y
        self.vx=0; self.vy=0
        self.mult=m
        self.last_seen=time.time()
        self.shots=0
        self.persistence=1

fish_list=[]

def update_fish(dets):
    global fish_list

    new=[]
    now=time.time()

    for cx,cy,m,_ in dets:
        found=False

        for f in fish_list:
            if abs(f.x-cx)<30 and abs(f.y-cy)<30:
                f.vx=cx-f.x
                f.vy=cy-f.y
                f.x=cx; f.y=cy
                f.last_seen=now
                f.persistence+=1
                new.append(f)
                found=True
                break

        if not found:
            new.append(Fish(cx,cy,m))

    fish_list=new
    return fish_list

# =========================
# DETECTION (WITH NOISE FILTER)
# =========================
def detect(frame):
    gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
    _,th=cv2.threshold(gray,180,255,cv2.THRESH_BINARY)

    cnts,_=cv2.findContours(th,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)

    out=[]

    for c in cnts:
        area=cv2.contourArea(c)

        # 🔥 NOISE FILTER
        if area < 60 or area > 5000:
            continue

        x,y,w,h=cv2.boundingRect(c)

        # remove bullets / thin shapes
        if w < 5 or h < 5:
            continue

        aspect = w/h if h!=0 else 0
        if aspect > 4 or aspect < 0.2:
            continue

        cx=x+w//2
        cy=y+h//2

        mult = max(1,int(area/120))

        out.append((cx,cy,mult,area))

    return out[:15]

# =========================
# CLUSTER
# =========================
def cluster_info(f, fs):
    xs=ys=vxs=vys=count=0

    for o in fs:
        if abs(f.x-o.x)<80 and abs(f.y-o.y)<80:
            xs+=o.x; ys+=o.y
            vxs+=o.vx; vys+=o.vy
            count+=1

    if count==0:
        return f.x,f.y,f.vx,f.vy,1

    return xs//count,ys//count,vxs/count,vys/count,count

def predict(cx,cy,vx,vy):
    return int(cx+vx*5), int(cy+vy*5-5)

# =========================
# 🔥 SPLASH / HIT DETECTION
# =========================
def detect_splash(frame):
    hsv=cv2.cvtColor(frame,cv2.COLOR_BGR2HSV)

    # bright yellow/orange detection
    lower = np.array([15,150,150])
    upper = np.array([35,255,255])

    mask=cv2.inRange(hsv,lower,upper)

    cnts,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)

    events=[]

    for c in cnts:
        area=cv2.contourArea(c)
        if area < 200:
            continue

        x,y,w,h=cv2.boundingRect(c)
        cx=x+w//2
        cy=y+h//2

        events.append((cx,cy,area))

    return events

# =========================
# LOGIC
# =========================
def opportunity_score(f, splash_events):

    base = f.mult - estimate_hp(f.mult)

    # 🔥 splash boost
    for sx,sy,a in splash_events:
        if abs(f.x-sx)<100 and abs(f.y-sy)<100:
            base += 3

    return base

def decide_shots(score,hp,bank,cluster):

    if bank <= MIN_BANKROLL or score <= 0:
        return 0

    max_afford=min(bank-SAFE_RESERVE,hp)
    if max_afford<=0:
        return 0

    if cluster>=3:
        return min(3,int(max_afford))
    elif cluster==2:
        return min(2,int(max_afford))

    return 1

# =========================
# SHOOT
# =========================
def shoot(x,y):
    pass

# =========================
# RADAR
# =========================
def draw_radar(fs, frame_shape):
    h,w,_=frame_shape
    radar=np.zeros((RADAR_SIZE,RADAR_SIZE,3),dtype=np.uint8)

    for f in fs:
        if f.persistence < 2:
            continue

        rx=int((f.x/(w/2))*RADAR_SIZE)
        ry=int((f.y/h)*RADAR_SIZE)

        if 0<=rx<RADAR_SIZE:
            col=(0,min(255,f.mult*25),255-min(255,f.mult*25))
            cv2.circle(radar,(rx,ry),3,col,-1)

    cv2.imshow("RADAR",radar)

# =========================
# MAIN LOOP
# =========================
frame_count=0

while True:

    frame_count+=1
    if frame_count%2!=0:
        continue

    frame=np.array(sct.grab(monitor))
    frame=cv2.cvtColor(frame,cv2.COLOR_BGRA2BGR)

    # OCR SCORE
    delta = read_score(frame)
    if delta:
        score_bank += delta
        profit += delta

    # SPLASH DETECTION
    splash_events = detect_splash(frame)

    small=cv2.resize(frame,(0,0),fx=SCALE,fy=SCALE)

    detections=detect(small)
    scaled=[(int(x/SCALE),int(y/SCALE),m,a) for x,y,m,a in detections]

    fs=update_fish(scaled)
    decay_memory()

    draw_radar(fs, frame.shape)

    targets=sorted(fs, key=lambda f: opportunity_score(f,splash_events), reverse=True)

    for f in targets[:3]:

        if f.persistence < 2:
            continue

        score = opportunity_score(f,splash_events)
        hp = estimate_hp(f.mult)

        cx,cy,vx,vy,c = cluster_info(f,fs)

        shots = decide_shots(score,hp,score_bank,c)
        if shots<=0:
            continue

        if c>=2:
            px,py=predict(cx,cy,vx,vy)
        else:
            px=int(f.x+f.vx*4)
            py=int(f.y+f.vy*4-5)

        for _ in range(shots):
            shoot(px,py)

        score_bank -= shots
        profit -= shots
        f.shots += shots

    if profit <= STOP_LOSS:
        print("STOP LOSS")
        break

    print("bank:",score_bank,"profit:",profit)

    if cv2.waitKey(1)==27:
        break

cv2.destroyAllWindows()