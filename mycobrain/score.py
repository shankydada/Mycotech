"""One definition of 'good', shared by training, tuning and testing."""
import numpy as np


def violation(true, band):
    """Distance outside the band, in band half-widths (CO2: per 300 ppm)."""
    t, h, c = true
    th, hh = (band[1]-band[0])/2, (band[3]-band[2])/2
    return np.stack([np.maximum(0, np.maximum(band[0]-t, t-band[1]))/th,
                     np.maximum(0, np.maximum(band[2]-h, h-band[3]))/hh,
                     np.maximum(0, c-band[4])/300])


def reward(true, band, kwh, litres, film, act, prev):
    v = violation(true, band)
    ok = (v == 0).all(0)
    return (ok-.5*np.minimum(v, 3).sum(0)-.4*kwh-.02*litres
            - .05*np.abs(act-prev).mean(0)-.05*(film > 6))
