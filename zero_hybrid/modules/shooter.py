import time

def shoot(x,y):
    pass

def shoot_burst(x,y,n):
    for i in range(n):
        shoot(x,y)
        if i < n-1:
            time.sleep(0.03)