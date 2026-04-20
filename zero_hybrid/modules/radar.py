import numpy as np
import cv2

RADAR_SIZE = 300

class Radar:
    def __init__(self):
        self.size = RADAR_SIZE

    def draw(self, frame, blobs):
        h, w = frame.shape[:2]

        radar = np.zeros((self.size, self.size, 3), dtype=np.uint8)

        for b in blobs:
            # ✅ FIX: use FULL width/height
            rx = int((b["x"] / w) * self.size)
            ry = int((b["y"] / h) * self.size)

            if 0 <= rx < self.size and 0 <= ry < self.size:
                cv2.circle(radar, (rx, ry), 3, (0, 0, 255), -1)

        return radar