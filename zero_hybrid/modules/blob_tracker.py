import time
import math

# =========================
# GLOBAL MEMORY
# =========================
type_memory = {}
enemy_shot_memory = {}  # position → last seen shot time

BULLET_SPEED = 1200  # pixels/sec (tune this)

# =========================
# BLOB
# =========================
class Blob:
    def __init__(self, x, y, area, w, h):
        self.x=x; self.y=y
        self.area=area; self.w=w; self.h=h

        self.vx=0; self.vy=0
        self.first_seen=time.time()
        self.last_seen=time.time()

        self.shots=0
        self.cluster=1
        self.group_id=None

        self.size_bucket=self.get_size()
        self.shape_bucket=self.get_shape()
        self.type_id=(self.size_bucket,self.shape_bucket)

    def update(self,x,y,area,w,h):
        self.vx=x-self.x
        self.vy=y-self.y

        self.x=x; self.y=y
        self.area=area; self.w=w; self.h=h
        self.last_seen=time.time()

        self.size_bucket=self.get_size()
        self.shape_bucket=self.get_shape()
        self.type_id=(self.size_bucket,self.shape_bucket)

    def get_size(self):
        a=self.area
        if a<50: return 0
        elif a<120: return 1
        elif a<250: return 2
        elif a<450: return 3
        elif a<800: return 4
        else: return 5

    def get_shape(self):
        if self.w==0 or self.h==0: return 0
        aspect=self.w/self.h
        fill=self.area/(self.w*self.h)

        if aspect>1.6: return 0
        if aspect<0.6: return 1
        if fill>0.7: return 2
        return 3

# =========================
# LEARNING
# =========================
def learn(type_id, shots):
    if type_id not in type_memory:
        type_memory[type_id]={"hp":shots}
    else:
        old=type_memory[type_id]["hp"]
        type_memory[type_id]["hp"]=(old*0.7)+(shots*0.3)

def estimate_hp(type_id):
    return max(1,type_memory.get(type_id,{"hp":3})["hp"])

# =========================
# VALUE
# =========================
def value(b):
    hp=estimate_hp(b.type_id)
    return (b.cluster*2)+(6-b.size_bucket)-hp

def is_red(b):
    return value(b) >= 5

def will_be_red(b):
    future_cluster = b.cluster + (1 if abs(b.vx)+abs(b.vy) > 2 else 0)
    hp=estimate_hp(b.type_id)
    return (future_cluster*2)+(6-b.size_bucket)-hp >= 5

# =========================
# TRACKER
# =========================
class BlobTracker:
    def __init__(self):
        self.blobs=[]

    def update(self,detections):
        new=[]
        now=time.time()

        for (x,y,a,w,h) in detections:
            found=False
            for b in self.blobs:
                if abs(b.x-x)<40 and abs(b.y-y)<40:
                    b.update(x,y,a,w,h)
                    new.append(b)
                    found=True
                    break
            if not found:
                new.append(Blob(x,y,a,w,h))

        # kill learning
        for b in self.blobs:
            if b not in new and b.shots>0:
                learn(b.type_id,b.shots)

        self.blobs=new

        # cluster calc
        for b in self.blobs:
            b.cluster=sum(
                1 for o in self.blobs
                if abs(b.x-o.x)<80 and abs(b.y-o.y)<80
            )

        self.group_trajectories()

        return self.blobs

    def group_trajectories(self):
        gid=0
        for b in self.blobs:
            b.group_id=None

        for b in self.blobs:
            if b.group_id is not None:
                continue

            b.group_id=gid

            for o in self.blobs:
                if o is b: continue
                if abs(b.vx-o.vx)<3 and abs(b.vy-o.vy)<3:
                    o.group_id=gid

            gid+=1

# =========================
# 🎯 BULLET INTERCEPT
# =========================
def intercept_point(b, origin=(960,1080)):
    dx = b.x - origin[0]
    dy = b.y - origin[1]

    dist = math.hypot(dx, dy)
    if dist == 0:
        return b.x, b.y

    travel_time = dist / BULLET_SPEED

    # lead target
    px = b.x + b.vx * travel_time
    py = b.y + b.vy * travel_time

    return int(px), int(py)

# =========================
# 🎯 CLUSTER INTERCEPT
# =========================
def intercept_cluster(group, origin=(960,1080)):
    xs=ys=0

    for b in group:
        px,py = intercept_point(b, origin)
        xs+=px
        ys+=py

    n=len(group)
    return int(xs/n), int(ys/n)

# =========================
# 🧠 ENEMY SHOT LEARNING
# =========================
def observe_enemy_shots(blobs):
    now=time.time()

    for b in blobs:
        key=(int(b.x/50), int(b.y/50))

        # if blob suddenly loses HP (simulated via velocity change / jitter)
        if abs(b.vx)+abs(b.vy) > 8:
            enemy_shot_memory[key]=now

def is_being_shot(b):
    key=(int(b.x/50), int(b.y/50))
    t=enemy_shot_memory.get(key,0)
    return (time.time()-t) < 1.0

# =========================
# 🔥 FIRE LOGIC (FULL SYSTEM)
# =========================
def decide_fire(blobs, shoot, bank, shot_cost):

    observe_enemy_shots(blobs)

    groups={}
    for b in blobs:
        groups.setdefault(b.group_id, []).append(b)

    for group in groups.values():

        group = sorted(group, key=lambda b: b.size_bucket)

        # =========================
        # 🔥 CLUSTER BURST + TIMING
        # =========================
        if len(group) >= 2:

            valuable=[b for b in group if is_red(b) or will_be_red(b)]

            if len(valuable) >= 2:

                px,py = intercept_cluster(group)

                # delay slightly if enemy already shooting (steal kill)
                if any(is_being_shot(b) for b in group):
                    time.sleep(0.05)

                for i in range(3):
                    cost = shot_cost * (2 if i==1 else 1)

                    if bank <= cost:
                        return

                    shoot(px,py)
                    bank -= cost

                    for b in group:
                        b.shots += 1

                continue

        # =========================
        # 🎯 SINGLE TARGET (HEADSHOT)
        # =========================
        b = group[0]

        if not (is_red(b) or will_be_red(b)):
            continue

        px,py = intercept_point(b)

        # steal logic (wait for others to weaken)
        if is_being_shot(b):
            time.sleep(0.03)

        if bank <= shot_cost:
            continue

        shoot(px,py)
        bank -= shot_cost
        b.shots += 1


# =========================
# COMPAT
# =========================
_tracker = BlobTracker()

def update_blobs(detections):
    return _tracker.update(detections)