"""4 kV contact discharge (IEC 61000-4-2) into the connector pins: what reaches the AD7190 (LTspice).

    python esd.py
The gun is its standard current waveform. The inputs of the AD7190 are clamps to the rails with 1 ohm
(assumed, not published). Tracks: 0.45 nH/mm from the layout lengths; capacitors: 0.8 nH, 20 mohm.
Each pin is tried as it is, then with a TVS at the connector (6 V + 0.4 ohm, 0.5 nH, a generic 5 V part).
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(HERE, 'run')
sys.path.insert(0, os.path.join(HERE, '..', 'LTspice'))
from ltraw import read_raw  # noqa: E402

LT = os.path.expandvars(r'%LOCALAPPDATA%\Programs\ADI\LTspice\LTspice.exe')
CAP = '.subckt cap a b\n.param c=1u\nC1 a x {c}\nR1 x y 20m\nL1 y b 0.8n Rser=0\n.ends\n'
# name: (rail of the clamp, network between the connector pin p and the ADC pin q)
PINS = {
    'J1 SPI line': ('3.3', 'Lt p a 3n\nR1 a b 100\nLu b q 5n\nCp q 0 5p\n'),
    'J4 signal (OUT)': ('5', 'Lt p a 3.5n\nR1 a b 100\nX1 b 0 cap c=10n\nX2 b m cap c=100n\nX3 m 0 cap c=10n\nRb m 0 450\nLu b q 2.5n\nCp q 0 5p\n'),
    'J4 SENSE+': ('5', 'Lt p b 6n\nX1 b 0 cap c=100n\nX2 b 0 cap c=100n\nX3 b 0 cap c=10n\nLu b q 4n\nCp q 0 5p\nRq b r5 0.19\nVr r5 0 5\n'),
    'J4 SENSE-': ('5', 'Lt p b 8n\nX1 b 0 cap c=10n\nX2 b n cap c=100n\nX3 n 0 cap c=200n\nLu b q 4n\nCp q 0 5p\nRsw q 0 10\n'),
}


def run(name, rail, net, tvs):
    base = 'esd_' + ''.join(c for c in name if c.isalnum()) + {'SENSE+': 'p', 'SENSE-': 'm'}.get(name.split()[-1], '') + ('_tvs' if tvs else '')
    h = lambda i, t1, t2: '%g*((time+1p)/%gn)**1.8/(1+((time+1p)/%gn)**1.8)*exp(-time/%gn)' % (i, t1, t1, t2)
    k = lambda t1, t2: float(np.exp(-(t1 / t2) * (1.8 * t2 / t1) ** (1 / 1.8)))
    cir = '* ' + name + '\n' + CAP + net
    cir += 'Bg 0 p I=%s+%s\nRg p 0 10k\n' % (h(16.6 / k(1.1, 2), 1.1, 2), h(9.3 / k(12, 37), 12, 37))
    cir += 'Dh q vh cl\nVh vh 0 %s\nDl 0 q cl\n.model cl D(Ron=1 Roff=100Meg Vfwd=0.6)\n' % rail
    if tvs:
        cir += 'Lz p z 0.5n Rser=0\nDz z 0 tv\nDy 0 z tn\n.model tv D(Ron=0.4 Roff=100Meg Vfwd=6)\n.model tn D(Ron=0.4 Roff=100Meg Vfwd=0.7)\n'
    cir += '.tran 0 150n 0 20p\n.options plotwinsize=0\n.end\n'
    os.makedirs(RUN, exist_ok=True)
    with open(os.path.join(RUN, base + '.cir'), 'w') as f:
        f.write(cir)
    subprocess.run([LT, '-b', base + '.cir'], cwd=RUN, check=True, timeout=60)
    d = {k.lower(): v for k, v in read_raw(os.path.join(RUN, base + '.raw')).items()}
    i = np.abs(np.real(d['i(dh)'])) + np.abs(np.real(d['i(dl)']))
    t = np.abs(np.real(d['time']))
    return dict(gun=float(np.max(np.real(d['i(bg)']))), vpin=float(np.max(np.abs(np.real(d['v(q)'])))), iclamp=float(i.max()),
                charge_nC=float(np.sum((i[1:] + i[:-1]) / 2 * np.diff(t)) * 1e9))


if __name__ == '__main__':
    res = {n: {'bare': run(n, *p, False), 'tvs': run(n, *p, True)} for n, p in PINS.items()}
    json.dump(res, open(os.path.join(RUN, 'esd.json'), 'w'), indent=1)
    for n, r in res.items():
        print(n, {k: {a: round(b, 3) for a, b in v.items()} for k, v in r.items()})
