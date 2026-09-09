"""
Doypack flip physics — B3 double-check belt -> weighing pan.

Question (Lukas, 2026-08-09): when a 1 g doypack drops off the end of the
double-check belt onto the pan, can it land label-down?

Model, in three phases:
  1  SUPPORTED   flat on the belt at speed v, no rotation.
  2  PIVOT       the CG passes the belt nose; the bag pitches nose-down while
                 its underside still rides the nose edge (frictionless point
                 contact, solved with a Lagrange multiplier = normal force).
                 Contact ends the instant the normal force goes negative.
  3  FREE FLIGHT no torque in the air -> theta grows LINEARLY at the omega
                 the bag carried off the edge. Drop height only buys time.

Landing angle |theta| >= 90 deg  ==>  the bag is committed to the wrong face.

ponytail: frictionless nose, rigid slab, no air. Air drag is a named
correction at the end, not modelled - see AIR section of the report.
"""
import numpy as np

G = 9.81

# ---- 1 g doypack, laid flat -------------------------------------------------
# format 85 x 50 x 145 mm (Schemas_by_step_CBDOO_EN.md); 1 g of flower leaves
# the gusset almost unopened, so lying flat it is ~10 mm thick.
# tare: the 1 g shares the 4 g film format, tare 3.667 g -> total ~4.7 g.
BAG = dict(L=0.145, W=0.085, t=0.010, m=0.0047)


def inertia(L, t, m):
    return m * (L**2 + t**2) / 12.0


def pivot_accel(s, L, t, m, I):
    """Return (xdd, ydd, thdd, lam) on the nose edge. lam = normal force."""
    X, Y, th, Xd, Yd, thd = s
    c, sn = np.cos(th), np.sin(th)
    A = X * c + Y * sn
    R = 2 * Xd * thd * c - X * thd**2 * sn + 2 * Yd * thd * sn + Y * thd**2 * c
    M = np.array([
        [m,   0.0, 0.0,  sn],
        [0.0, m,   0.0, -c],
        [0.0, 0.0, I,    A],
        [-sn, c,  -A,   0.0],
    ])
    b = np.array([0.0, -m * G, 0.0, R])
    xdd, ydd, thdd, lam = np.linalg.solve(M, b)
    return xdd, ydd, thdd, lam


def corners(s, L, t):
    X, Y, th = s[0], s[1], s[2]
    c, sn = np.cos(th), np.sin(th)
    out = []
    for cx in (-L / 2, L / 2):
        for cy in (-t / 2, t / 2):
            out.append((X + cx * c - cy * sn, Y + cx * sn + cy * c))
    return out


_PIVOT_CACHE = {}


def separation(v, bag=BAG, dt=1e-5):
    """Phase 2: integrate the nose pivot, return the state at lift-off."""
    key = (v, bag["L"], bag["t"], bag["m"], dt)
    if key in _PIVOT_CACHE:
        return _PIVOT_CACHE[key]
    L, t, m = bag["L"], bag["t"], bag["m"]
    I = inertia(L, t, m)
    s = np.array([1e-4, t / 2, 0.0, v, 0.0, 0.0])
    why, traj = "clear", [s.copy()]
    while True:
        xdd, ydd, thdd, lam = pivot_accel(s, L, t, m, I)
        if lam <= 0.0:
            why = "liftoff"
            break
        # the nose is behind the bag once the REAR bottom corner passes it
        c, sn = np.cos(s[2]), np.sin(s[2])
        if s[0] - (L / 2) * c + (t / 2) * sn > 0.0:
            why = "clear"
            break
        s = s + np.array([s[3], s[4], s[5], xdd, ydd, thdd]) * dt
        traj.append(s.copy())
    E = 0.5 * m * (s[3]**2 + s[4]**2) + 0.5 * I * s[5]**2 + m * G * s[1]
    _PIVOT_CACHE[key] = (s.copy(), I, E, why, np.array(traj))
    return _PIVOT_CACHE[key]


def _flight_state(s0, tau):
    X, Y, th, Xd, Yd, thd = s0
    return np.array([X + Xd * tau, Y + Yd * tau - 0.5 * G * tau**2,
                     th + thd * tau, Xd, Yd - G * tau, thd])


def run(v, h_drop, bag=BAG, dt=1e-5):
    """v = belt speed m/s, h_drop = pan surface below belt top, m.
    Phase 3 is torque-free and closed-form, so only the pivot is integrated."""
    s0, I, E, why, traj = separation(v, bag, dt)
    L, t = bag["L"], bag["t"]
    low = lambda st: min(c[1] for c in corners(st, L, t))

    # did the pan intercept the bag while it was still riding the nose?
    lows = np.array([low(st) for st in traj])
    if lows.min() <= -h_drop:
        i = int(np.argmax(lows <= -h_drop))
        s = traj[i]
        return dict(th_sep=s0[2], w_sep=s0[5], t_flight=0.0, th_land=s[2],
                    v_land=-s[4], I=I, E_sep=E, s=s, why="hit-during-pivot")

    lo, hi = 0.0, 1e-4
    while low(_flight_state(s0, hi)) + h_drop > 0 and hi < 3.0:
        hi *= 1.6
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if low(_flight_state(s0, mid)) + h_drop > 0:
            lo = mid
        else:
            hi = mid
    tf = 0.5 * (lo + hi)
    s = _flight_state(s0, tf)
    return dict(th_sep=s0[2], w_sep=s0[5], t_flight=tf, th_land=s[2],
                v_land=-s[4], I=I, E_sep=E, s=s, why=why)


def h_for_angle(v, deg, bag=BAG):
    """Drop height at which the landing angle first reaches `deg`."""
    lo, hi = 0.0, 3.0
    if abs(np.degrees(run(v, hi, bag)["th_land"])) < deg:
        return None
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if abs(np.degrees(run(v, mid, bag)["th_land"])) < deg:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def landing_tumble(r, I, m, th, w):
    """After a nose-first landing, does stored spin carry it over the edge?
    Zero-restitution, zero-loss upper bound: if this says no, it cannot."""
    barrier = r - (BAG["L"] / 2 * abs(np.sin(th)) + BAG["t"] / 2 * np.cos(th))
    I_corner = I + m * r**2
    return 0.5 * I_corner * w**2, m * G * max(barrier, 0.0)


# ---------------------------------------------------------------- self-check
def _check():
    L, t, m = BAG["L"], BAG["t"], BAG["m"]
    I = inertia(L, t, m)

    # 1. mass-independence: alpha = g*X/(k^2+X^2), m cancels out of the pivot.
    a = run(0.20, 0.06)["th_land"]
    heavy = dict(BAG, m=BAG["m"] * 10)
    b = run(0.20, 0.06, heavy)["th_land"]
    assert abs(a - b) < 1e-6, (a, b)

    # 2. frictionless fixed-point contact does no work -> energy conserved.
    r = run(0.20, 0.06)
    E0 = 0.5 * m * 0.20**2 + m * G * t / 2
    assert abs(r["E_sep"] - E0) / E0 < 2e-3, (r["E_sep"], E0)

    # 3. free flight is torque-free: theta must be linear in flight time.
    for rr in (run(0.20, 0.20), run(0.20, 0.60)):
        assert rr["t_flight"] > 0
        pred = rr["th_sep"] + rr["w_sep"] * rr["t_flight"]
        assert abs(pred - rr["th_land"]) < 1e-3, (pred, rr["th_land"])

    # 4. more height must mean more rotation, never less.
    seq = [abs(run(0.20, hh)["th_land"]) for hh in (0.02, 0.05, 0.10, 0.30)]
    assert seq == sorted(seq), seq

    # 5. analytic peak pitch acceleration g/(2k) at X = k.
    k = np.sqrt((L**2 + t**2) / 12)
    s = np.array([k, t / 2, 0.0, 0.2, 0.0, 0.0])
    _, _, thdd, _ = pivot_accel(s, L, t, m, I)
    assert abs(abs(thdd) - G / (2 * k)) / (G / (2 * k)) < 1e-9, thdd
    print("self-check: 5/5 pass\n")


if __name__ == "__main__":
    _check()
    L, t, m = BAG["L"], BAG["t"], BAG["m"]
    I = inertia(L, t, m)
    k = np.sqrt((L**2 + t**2) / 12)
    r = np.hypot(L / 2, t / 2)

    print("=== 1 g doypack, flat, long axis along travel ===")
    print(f"L {L*1000:.0f} mm   t {t*1000:.0f} mm   m {m*1000:.1f} g")
    print(f"I(cg)          = {I*1e6:.3f} g.mm^2 x1e3  ({I:.3e} kg.m^2)")
    print(f"gyradius k     = {k*1000:.1f} mm")
    print(f"peak pitch acc = g/2k = {G/(2*k):.0f} rad/s^2  (mass-independent)\n")

    print("=== FLIP THRESHOLD (what it takes) ===")
    for h in (0.02, 0.05, 0.10, 0.20):
        tfall = np.sqrt(2 * h / G)
        w90 = (np.pi / 2) / tfall
        print(f"  drop {h*1000:5.0f} mm | t_air {tfall*1000:5.1f} ms | "
              f"omega for 90 deg = {w90:6.1f} rad/s = {w90/2/np.pi:4.2f} rev/s "
              f"| angular impulse {I*w90*1e6:6.1f} uN.m.s "
              f"| = {I*w90/(L/2)/0.010/9.81*1000:5.2f} gf at the edge for 10 ms")

    print("\n=== WHAT THE BELT ACTUALLY GIVES IT (state at lift-off) ===")
    print("  v(m/s)  exit    theta_sep  omega_sep  nose already   h(90deg)  h(180deg)")
    for v in (0.05, 0.10, 0.15, 0.20, 0.30, 0.50):
        s0, _, _, why, _ = separation(v)
        depth = -min(c[1] for c in corners(s0, L, t)) * 1000
        h90, h180 = h_for_angle(v, 90), h_for_angle(v, 180)
        f90 = f"{h90*1000:6.0f} mm" if h90 else "   none"
        f180 = f"{h180*1000:6.0f} mm" if h180 else "   none"
        print(f"  {v:5.2f}  {why:8s} {np.degrees(s0[2]):7.1f}  {abs(s0[5]):8.1f}  "
              f"{depth:7.0f} mm down  {f90} {f180}")

    print("\n=== LANDING ANGLE vs PAN DROP (v = 0.20 m/s) ===")
    print("  drop     t_air    theta_land   impact   verdict")
    for h in (0.020, 0.040, 0.060, 0.100, 0.150, 0.200, 0.250, 0.300, 0.500):
        rr = run(0.20, h)
        deg = abs(np.degrees(rr["th_land"]))
        ke, pe = landing_tumble(r, I, m, rr["th_land"], rr["w_sep"])
        if deg >= 180:
            vd = "FLIPPED (full 180)"
        elif deg >= 90:
            vd = "FLIPPED (past vertical)"
        elif ke > pe:
            vd = "lands nose-first, spin CAN tip it over"
        else:
            vd = "lands nose-first, stays label-up"
        print(f"  {h*1000:4.0f} mm  {rr['t_flight']*1000:5.0f} ms  "
              f"{deg:8.1f} deg  {rr['v_land']:5.2f} m/s   {vd}")

    print("\n=== CROSSWISE (85 mm side leading) ===")
    cross = dict(BAG, L=0.085)
    for v in (0.10, 0.20, 0.30):
        h90 = h_for_angle(v, 90, cross)
        print(f"  v {v:.2f} m/s -> h(90 deg) = "
              f"{h90*1000:.0f} mm" if h90 else f"  v {v:.2f} m/s -> none")

    print("\n=== WHERE IT ACTUALLY LANDS (skid on the pan) ===")
    for v in (0.10, 0.20, 0.30, 0.50):
        for mu in (0.3, 0.5):
            print(f"  v {v:.2f} m/s, mu {mu} -> skids {v**2/(2*mu*G)*1000:5.1f} mm "
                  f"past the touchdown point", end="")
        print()

    print("\n=== AIR (order-of-magnitude, not modelled above) ===")
    A = BAG["L"] * BAG["W"]
    vt = np.sqrt(2 * m * G / (1.2 * 1.2 * A))
    vl = run(0.20, 0.060)["v_land"]
    print(f"  face area {A*1e4:.0f} cm^2, terminal speed {vt:.2f} m/s")
    print(f"  at 60 mm the bag is at {vl/vt*100:.0f}% of terminal -> drag is "
          f"{(vl/vt)**2*100:.0f}% of its weight at touchdown")
