"""Bayesian estimate of the long-run equity return and its uncertainty."""
import numpy as np

# MSCI World, gross total return, USD, calendar years 1970-2025 (Wikipedia "MSCI World", retrieved 2026-12)
MSCI = [-1.98, 19.56, 23.55, -14.51, -24.48, 34.5, 14.71, 5.0, 18.22, 12.67, 27.72, -3.3, 11.27, 23.28, 5.77, 41.77,
        42.8, 16.76, 23.95, 17.19, -16.52, 18.97, -4.66, 23.13, 5.58, 21.32, 14.0, 16.23, 24.8, 25.34, -12.92, -16.52,
        -19.54, 33.76, 15.25, 10.02, 20.65, 9.57, -40.33, 30.79, 12.34, -5.02, 16.54, 27.37, 5.5, -0.32, 8.15, 23.07,
        -8.2, 28.4, 16.5, 22.35, -17.73, 24.42, 19.19, 21.6]
US_INFLATION = 0.038          # average log change of US CPI-U over the same period (approximate)
PRIOR = (0.040, 0.015)        # sceptical prior on the real log return: mean, sd

def posterior(inflation=0.02):
    x = np.log1p(np.array(MSCI) / 100)
    sd = x.std(ddof=1); se = sd / np.sqrt(len(x)); real = x.mean() - US_INFLATION
    w0, w1 = 1 / PRIOR[1] ** 2, 1 / se ** 2
    m = (w0 * PRIOR[0] + w1 * real) / (w0 + w1)
    return dict(n=len(x), hist_geo=float(np.expm1(x.mean())), hist_real=float(np.expm1(real)), vol=float(sd), se=float(se),
                lag1=float(np.corrcoef(x[:-1], x[1:])[0, 1]), post_real=float(np.expm1(m)),
                post_nominal=float(np.expm1(m) + 1) * (1 + inflation) - 1, post_sd=float((w0 + w1) ** -0.5))
