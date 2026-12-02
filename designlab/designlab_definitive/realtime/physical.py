"""Physical-world boundaries: sensor hysteresis and a runtime safety shield for an agent's speed commands.

Shield: a hypothetical baggage tug must be able to stop before an obstacle: v^2 <= 2 * a_max * (d - margin).
The agent proposes speeds (sometimes unsafe); the shield clamps them. Sensor: a noisy distance reading
drives an "obstacle near" flag; hysteresis prevents flapping.
"""
import math, random

def shield(v_req, d, a_max=1.5, margin=1.0):
    vmax = math.sqrt(max(0.0, 2 * a_max * (d - margin)))
    return min(v_req, vmax)

def drive(n_runs=2_000, seed=53, use_shield=True, dt=0.1, a_max=1.5):
    rng = random.Random(seed); collisions = 0; interventions = 0
    for _ in range(n_runs):
        d = rng.uniform(15, 40); v = 0.0
        for _ in range(400):
            v_req = rng.choice([rng.uniform(0, 3), rng.uniform(3, 6)])   # agent proposals, some aggressive
            v_cmd = shield(v_req, d, a_max) if use_shield else v_req
            interventions += v_cmd < v_req - 1e-9
            dv = max(-a_max * dt, min(a_max * dt, v_cmd - v))           # actuator acceleration limit
            v = max(0.0, v + dv); d -= v * dt
            if d <= 0: collisions += 1; break
            if d < 1.2 and v == 0: break
    return {"runs": n_runs, "collisions": collisions, "shield": use_shield, "interventions": interventions}

def flag_changes(readings, on, off=None):
    off = on if off is None else off; state = False; changes = 0
    for r in readings:
        new = (r < on) if not state else (r < off)
        changes += new != state; state = new
    return changes

def hysteresis_demo(seed=59):
    rng = random.Random(seed)
    xs = [5.0 + 0.4 * math.sin(i / 50) + rng.gauss(0, 0.15) for i in range(2_000)]   # hovering near 5 m
    return {"no_hysteresis": flag_changes(xs, 5.0), "hysteresis_4.7_5.3": flag_changes(xs, 4.7, 5.3)}
