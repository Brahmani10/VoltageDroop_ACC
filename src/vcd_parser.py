"""Read a VCD file and count signal-bit toggles per clock cycle."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def to_int(bits):
    """Binary string to int; x and z count as 0."""
    return int(bits.replace("x", "0").replace("z", "0").replace("X", "0").replace("Z", "0"), 2)


def parse_vcd(path, scope_prefix="tb.dut."):
    names = {}          # id code -> list of full signal names
    scope = []
    with open(path) as f:
        for line in f:                      # header
            t = line.split()
            if not t:
                continue
            if t[0] == "$scope":
                scope.append(t[2])
            elif t[0] == "$upscope":
                scope.pop()
            elif t[0] == "$var":
                names.setdefault(t[3], []).append(".".join(scope + [t[4]]))
            elif t[0] == "$enddefinitions":
                break

        clk = next(c for c, n in names.items() if any(x.endswith(".clk") for x in n))
        watched = {c for c, n in names.items()
                   if c != clk and any(x.startswith(scope_prefix) for x in n)}

        state, counts = {}, [0]             # counts[k] = toggles in cycle k
        prev_clk = None
        pending = []

        def flush():
            nonlocal prev_clk
            if not pending:
                return
            rose = False
            for code, val in pending:
                if code == clk:
                    if prev_clk == 0 and val == 1:
                        rose = True
                    prev_clk = val
            if rose:
                counts.append(0)
            for code, val in pending:
                if code in watched and code in state:
                    counts[-1] += bin(state[code] ^ val).count("1")
                state[code] = val
            pending.clear()

        for line in f:                      # value changes
            line = line.strip()
            if not line or line[0] == "$":
                continue
            if line[0] == "#":
                flush()
            elif line[0] in "bB":
                bits, code = line[1:].split()
                pending.append((code, to_int(bits)))
            elif line[0] in "01xXzZ":
                pending.append((line[1:], to_int(line[0])))
        flush()

    return pd.DataFrame({"cycle": range(len(counts) - 1), "toggles": counts[1:]})


if __name__ == "__main__":
    vcd = Path(sys.argv[1] if len(sys.argv) > 1 else "sim/activity.vcd")
    df = parse_vcd(vcd)
    Path("results/plots").mkdir(parents=True, exist_ok=True)
    df.to_csv("results/toggles.csv", index=False)

    print(f"Parsed {vcd}: {len(df)} cycles")
    print(f"Toggles per cycle: min {df.toggles.min()}, mean {df.toggles.mean():.1f}, max {df.toggles.max()}")
    print("Busiest cycles:", df.nlargest(3, "toggles").cycle.tolist())

    plt.figure(figsize=(10, 4))
    plt.plot(df.cycle, df.toggles, lw=0.8)
    plt.xlabel("Clock cycle")
    plt.ylabel("Bit toggles")
    plt.title("Switching activity per cycle")
    plt.tight_layout()
    plt.savefig("results/plots/toggles.png", dpi=150)
    print("Saved results/toggles.csv and results/plots/toggles.png")