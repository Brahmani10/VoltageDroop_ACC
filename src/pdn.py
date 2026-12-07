"""Shared models: power-delivery network (PDN), workload generator, gate-delay model."""
import numpy as np
from scipy.signal import cont2discrete

# ---------- PDN parameters (same as droop_model.py) ----------
VDD = 1.0          # nominal supply [V]
R = 3e-3           # series resistance [ohm]
L = 50e-12         # package inductance [H]
C = 100e-9         # on-die decap [F]
DT = 0.5e-9        # sample time [s]

# ---------- Gate-delay model (alpha-power law) ----------
VT = 0.35          # threshold voltage [V]
ALPHA = 1.3
D_NOM = 0.85e-9    # critical-path delay at nominal Vdd [s]


def simulate_pdn(i_load, dt=DT):
    """Die voltage for a sampled load-current trace (exact discretisation, zero-order hold)."""
    A = np.array([[-R / L, -1 / L], [1 / C, 0.0]])
    B = np.array([[1 / L, 0.0], [0.0, -1 / C]])
    Ad, Bd, _, _, _ = cont2discrete((A, B, np.eye(2), np.zeros((2, 2))), dt, method="zoh")
    x = np.array([i_load[0], VDD - R * i_load[0]])
    v = np.empty(len(i_load))
    for k, il in enumerate(i_load):
        v[k] = x[1]
        x = Ad @ x + Bd @ np.array([VDD, il])
    return v


def random_workload(n, rng):
    """Random piecewise-constant load current: 0.5-4 A levels lasting 2-30 ns."""
    i = np.empty(n)
    k = 0
    while k < n:
        dur = int(rng.integers(4, 60))
        i[k:k + dur] = rng.uniform(0.5, 4.0)
        k += dur
    return i


def gate_delay(v):
    """Critical-path delay [s] at die voltage v [V]."""
    v = np.asarray(v, dtype=float)
    return D_NOM * (v / (v - VT) ** ALPHA) / (VDD / (VDD - VT) ** ALPHA)