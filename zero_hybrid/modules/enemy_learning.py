# 🔥 VERY LIGHT enemy damage inference

def apply_enemy_damage(blobs):

    for b in blobs:
        # if blob has existed for a while and not dead → assume others hit it
        if b.cluster >= 2:
            b.hp_estimate = max(1, b.hp_estimate - 0.3)
            