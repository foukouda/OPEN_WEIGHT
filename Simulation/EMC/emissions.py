"""Pre-compliance estimate of the radiated emissions of OPEN_WEIGHT with its cables (openEMS + LTspice).

    python emissions.py --drive loop|sw|cable    one field run (about 10 min), far field per unit of source
    python emissions.py --report                 combine with the sources, compare with EN 55011 class B, group 1

Model: ground plane of the board, one 1 m cable on J1 and one on J4 pulled straight on opposite sides (worst
case), free space. Cable conductors are one wire each, tied to GND for J4 (shield on the shell) and for J1.
Drives, one at a time:
    loop   1 A in the commutation loop IC2 - D3 - C19/C20 (equivalent loop of the same area)
    sw     1 V between the plane and the switch node copper plus the half of L1 that sits on it
    cable  1 V between the board and the J1 cable: what any noisy wire of J1 does, through its imbalance
Not a compliance test: see ASSUMPTIONS, expect +/-10 dB.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(HERE, 'run')
sys.path.insert(0, os.path.join(HERE, '..', 'LTspice'))
F_SW, R = 1.2e6, 10.0
FREQ = np.arange(30e6, 301e6, 3e6)
MARGIN = 1200.0      # air before the PML, mm. openEMS asks for lambda/4 (2500 at 30 MHz): checked with --margin 2500
LOOP_MM2 = 0.6 * 9.0         # commutation loop: 9 mm of path from IC2 to C19/C20, 0.6 mm above the plane
W, H, CABLE = 54.0, 48.0, 1000.0
ASSUMPTIONS = dict(edge_ns=5.0, cw_pF=10.0, esl_nH=0.4, imbalance=1 / 7, spi_hz=1e6, spi_edge_ns=10.0, spi_v=3.3)


def graded(fine_lo, fine_hi, step, stops, ratio=1.45):
    """Lines every step in the fine window, growing outside: stops = (distance, largest cell), from the inside out."""
    up, down = [], []
    for out, edge, sign in ((up, fine_hi, 1), (down, fine_lo, -1)):
        x, d = edge, step
        for dist, cell in stops:
            while abs(x - edge) < dist:
                d = min(d * ratio, cell)
                x += sign * d
                out.append(x)
    n = int(round((fine_hi - fine_lo) / step))
    return np.array(sorted(down + list(np.linspace(fine_lo, fine_hi, n + 1)) + up))


def simulate(drive, threads, margin=MARGIN, tag=''):
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS
    f0, fc = 200e6, 150e6        # almost nothing at DC, where the cables would stay charged
    # loop and sw store far more energy at the source than in the cables: no early stop on energy, the cables must ring down
    fdtd = openEMS(EndCriteria=1e-5 if drive == 'cable' else 1e-9, MaxTime=100e-9)
    fdtd.SetGaussExcite(f0, fc)
    fdtd.SetBoundaryCond(['PML_8'] * 6)
    csx = ContinuousStructure()
    fdtd.SetCSX(csx)
    g = csx.GetGrid()
    g.SetDeltaUnit(1e-3)
    # 3 mm on the board, up to 65 mm = lambda/15 at 300 MHz, neighbours within a ratio of 1.5, PML (8 cells) beyond
    # the margin. Finer cells on the board would only shrink the time step: the cables radiate, not the board.
    far = margin + 8 * 65
    mx = graded(-27, 27, 3.0, [(far, 65)])
    my = graded(-24, 24, 3.0, [(CABLE, 50), (CABLE + far, 65)])
    mz = graded(0, 3.0, 3.0, [(far, 65)])
    for a, m in zip('xyz', (mx, my, mz)):
        g.AddLine(a, m)
    s = lambda m, v: float(m[np.abs(m - v).argmin()])
    P = lambda x, y, z: [s(mx, x), s(my, y), s(mz, z)]
    pcb = csx.AddMetal('pcb')
    pcb.AddBox(P(-27, -24, 0), P(27, 24, 0), priority=10)
    wire = csx.AddMetal('cables')
    gap = 1 if drive == 'cable' else 0
    jy = int(np.abs(my + 24).argmin())
    x1, x4 = 7.5, 10.5
    wire.AddBox([s(mx, x1), float(my[jy - gap]), 0], P(x1, -24 - CABLE, 0), priority=10)
    wire.AddBox(P(x4, 24, 0), P(x4, 24 + CABLE, 0), priority=10)
    if drive == 'cable':
        port = fdtd.AddLumpedPort(1, 50, [s(mx, x1), float(my[jy - 1]), 0], [s(mx, x1), float(my[jy]), 0], 'y', excite=1.0, priority=20)
    else:
        src = csx.AddMetal('source')
        # loop: 6 x 3 mm standing on the plane, brought back below to the area of the real one (LOOP_MM2)
        # sw:   the half of L1 and the copper at the switch node potential, as a plate at the height of L1
        x0, y0 = -21, -9
        port = fdtd.AddLumpedPort(1, 50, P(x0, y0, 0), P(x0, y0, 3), 'z', excite=1.0, priority=20)
        if drive == 'loop':
            src.AddBox(P(x0, y0, 3), P(x0, y0 + 6, 3), priority=10)
            src.AddBox(P(x0, y0 + 6, 0), P(x0, y0 + 6, 3), priority=10)
        else:
            src.AddBox(P(x0 - 3, y0 - 6, 3), P(x0, y0, 3), priority=10)
    box = fdtd.CreateNF2FFBox()
    sim = os.path.join(RUN, drive + tag)
    os.makedirs(RUN, exist_ok=True)
    print(drive, 'cells', len(mx) * len(my) * len(mz), flush=True)
    fdtd.Run(sim, cleanup=True, verbose=1, numThreads=threads)
    port.CalcPort(sim, FREQ)
    ff = box.CalcNF2FF(sim, FREQ, np.arange(0, 181, 15.), np.arange(0, 360, 15.), radius=R)
    e = np.array([np.max(x) for x in ff.E_norm])
    z = port.uf_tot / port.if_tot
    h = e / np.abs(port.if_tot / (LOOP_MM2 / 18) if drive == 'loop' else port.uf_tot)
    last = max(1, len(port.ut_tot) // 20)
    tail = float(np.abs(port.ut_tot[-last:]).max() / np.abs(port.ut_tot).max())
    json.dump(dict(f=FREQ.tolist(), h=h.tolist(), zr=z.real.tolist(), zi=z.imag.tolist(), tail=tail,
                   prad=np.ravel(ff.Prad).tolist(), pin=(0.5 * np.real(port.uf_tot * np.conj(port.if_tot))).tolist()),
              open(os.path.join(RUN, drive + tag + '.json'), 'w'))
    for k in range(0, len(FREQ), 6):
        print('%6.0f MHz  E/src %.3g  Z %.1f%+.1fj  Prad/Pin %.2f' % (FREQ[k] / 1e6, h[k], z[k].real, z[k].imag, np.ravel(ff.Prad)[k] / (0.5 * np.real(port.uf_tot[k] * np.conj(port.if_tot[k])))))


def limit(f):
    """EN 55011 class B group 1, quasi-peak, 10 m, dBuV/m."""
    return np.where(f < 230e6, 30.0, 37.0)


def spectra(a):
    """Peak amplitudes at the harmonics of 1.2 MHz: V(SW) and diode current, with a finite edge."""
    from ltraw import read_raw
    d = read_raw(os.path.join(HERE, '..', 'LTspice', '03_Power_Ripple.raw'))
    t = np.arange(2e-3, 4e-3, 0.5e-9)
    v, il = (np.interp(t, d['time'], d[k]) for k in ('v(sw)', 'i(l1)'))
    idio = np.where(v > 3.3 + 2.5, il, 0.0)      # the inductor current goes through D3 while SW is above +6V
    n = np.arange(25, 250)
    f, k = n * F_SW, np.round(n * F_SW * t.size * 0.5e-9).astype(int)
    edge = 1 / np.sqrt(1 + (np.pi * f * a['edge_ns'] * 1e-9) ** 2)
    out = []
    for y in (v, idio):
        s = np.abs(np.fft.rfft(y)) * 2 / t.size
        out.append(np.array([s[i - 3:i + 4].max() for i in k]) * edge)
    return f, out[0], out[1]


def levels(a):
    """dBuV/m rms at 10 m per mechanism, ground reflection counted as +6 dB. Returns {name: (f, level)}."""
    T = {}
    for d in ('loop', 'sw', 'cable'):
        r = json.load(open(os.path.join(RUN, d + '.json')))
        T[d] = lambda f, r=r: np.exp(np.interp(f, r['f'], np.log(r['h'])))
    db = lambda e: 20 * np.log10(np.maximum(e, 1e-12) * 2 / np.sqrt(2) * 1e6)
    f, v, i = spectra(a)
    w = 2 * np.pi * f
    ripple = v * w * a['cw_pF'] * 1e-12 * np.hypot(w * a['esl_nH'] * 1e-9, 5e-3)     # through L1's own capacitance into C21/C22
    res = {'Boost loop current (D3)': (f, db(i * T['loop'](f))), 'Switch node voltage + L1 body': (f, db(v * T['sw'](f))),
           '+3.3V ripple on the J1 cable': (f, db(ripple * a['imbalance'] * T['cable'](f)))}
    n = np.arange(1, 1001, 2)
    fs = n * a['spi_hz']
    n, fs = n[(fs >= 30e6) & (fs <= 300e6)], fs[(fs >= 30e6) & (fs <= 300e6)]
    vs = 2 * a['spi_v'] / (np.pi * n) / np.sqrt(1 + (np.pi * fs * a['spi_edge_ns'] * 1e-9) ** 2)
    res['SPI clock/data on the J1 cable'] = (fs, db(vs * a['imbalance'] * T['cable'](fs)))
    return res


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--drive', choices=('loop', 'sw', 'cable'))
    ap.add_argument('--threads', type=int, default=5)
    ap.add_argument('--margin', type=float, default=MARGIN, help='mm of air before the PML (convergence check)')
    ap.add_argument('--report', action='store_true')
    o = ap.parse_args()
    if o.drive:
        simulate(o.drive, o.threads, o.margin, '' if o.margin == MARGIN else '_m%g' % o.margin)
    if o.report:
        import report
        report.main()
