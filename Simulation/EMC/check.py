"""Sanity checks of the field runs: half-wave resonance, power balance, distance to the PML."""
import json, os
import numpy as np
from emissions import RUN
g = lambda n: json.load(open(os.path.join(RUN, n + '.json')))
a = g('cable')
f, x, zr = (np.array(a[k]) for k in ('f', 'zi', 'zr'))
i = int(np.flatnonzero((x[:-1] < 0) & (x[1:] >= 0))[0])
f0 = f[i] - x[i] * (f[i + 1] - f[i]) / (x[i + 1] - x[i])
print('first resonance %.0f MHz, %.0f ohm (dipole of 2.05 m: about 70 MHz, 73 ohm centre fed)' % (f0 / 1e6, np.interp(f0, f, zr)))
ratio = np.divide(a['prad'], a['pin'])
bad = f[np.abs(ratio - 1) > 0.1]
print('radiated / injected power within 10 %% of 1, except at: %s MHz' % (', '.join('%.0f' % (v / 1e6) for v in bad) or 'none'))
print('left over at the end of the run: ' + ', '.join('%s %.1e' % (d, g(d)['tail']) for d in ('cable', 'loop', 'sw') if os.path.exists(os.path.join(RUN, d + '.json'))))
if os.path.exists(os.path.join(RUN, 'cable_m2500.json')):
    d = 20 * np.log10(np.divide(g('cable_m2500')['h'], a['h']))
    print('PML moved from 1.2 to 2.5 m: field changes by %.1f to %.1f dB' % (d.min(), d.max()))
