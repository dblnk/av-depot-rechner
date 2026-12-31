"""German tax and social-insurance rules used by the model.

Everything in this module works in "2026 euros". The model assumes the tariff is
indexed with inflation, so nominal amounts are deflated before they get here.
"""
import numpy as np

# --- § 32a EStG, tariff 2026 -------------------------------------------------
def income_tax(zve):
    x = np.floor(np.maximum(np.asarray(zve, dtype=float), 0.0))
    y = (x - 12348) / 1e4
    z = (x - 17799) / 1e4
    return np.select(
        [x <= 12348, x <= 17799, x <= 69878, x <= 277825],
        [0.0, (914.51 * y + 1400) * y, (173.10 * z + 2397) * z + 1034.87, 0.42 * x - 11135.63],
        0.45 * x - 19470.38,
    )

SOLI_FREE = 20350.0  # income tax up to which no Soli is due (single)

CHILD_ALLOWANCE = 9756.0      # including care/education allowance, both parents, 2026
CHILD_BENEFIT = 259.0 * 12

def total_tax(zve, church=0.0, children=0.0):
    """Single assessment; children = sum of this parent's allowance shares.

    § 31 Günstigerprüfung includes the corresponding Kindergeld entitlement.
    Soli and church tax always use child allowances (§ 51a, § 3 SolzG).
    """
    t = income_tax(zve)
    reduced = income_tax(np.asarray(zve) - CHILD_ALLOWANCE * children)
    assessed = np.minimum(t, reduced + CHILD_BENEFIT * children)
    soli = np.minimum(0.055 * reduced, 0.119 * np.maximum(reduced - SOLI_FREE, 0))
    return assessed + soli + church * reduced

def flat_rate(church=0.0):
    """Abgeltungsteuer incl. Soli and church tax, § 32d (1) EStG."""
    e = 1.0 / (4.0 + church)
    return e * (1 + 0.055 + church)

# --- Social insurance 2026 (rates as in the supplied TVöD payslip) ------------
BBG_KV, BBG_RV = 69750.0, 101400.0
JAEG = 77400.0                            # salary above which employees may insure privately
KV_FULL, PV_FULL = 0.1705, 0.042          # total KV incl. Zusatzbeitrag; PV childless
KV_BAV_FREE = 197.75 * 12                 # KV allowance on company pensions

def care_rate(parent=False, under25=0):
    return 0.036 - 0.0025 * max(min(under25, 5) - 1, 0) if parent else PV_FULL

def zve_working(gross, other=0.0, pkv=None, pv_rate=PV_FULL):
    """Annual gross salary -> taxable income (single, flat-rate allowances).

    pkv: deductible private health + care premium per month after the employer's share; None = GKV.
    """
    rv = 0.093 * min(gross, BBG_RV)
    kv = 0.96 * KV_FULL / 2 * min(gross, BBG_KV)
    pv = (pv_rate - 0.018) * min(gross, BBG_KV)
    health = kv + pv if pkv is None else 12 * pkv
    return max(gross - 1230 - rv - health - 36, 0) + other

PKV_EMPLOYER_MAX = 508.59 + 104.63         # employer's maximum share 2026, health + care, per month
PKV_PENSION_SUBSIDY = 0.0875               # § 106 SGB VI, share of the statutory pension

AKTIVRENTE, REGELALTER = 2000.0, 67        # tax-free employee wages per month, from the regular retirement age

def gig_taxable_share(gig, kind, age):
    """Employees past 67: first 2,000 EUR a month tax-free (§ 3 Nr. 21 EStG). Self-employed: fully taxable."""
    if kind != "employee" or age < REGELALTER or gig <= 0: return 1.0
    return max(gig - AKTIVRENTE, 0) / gig

def pkv_deductible(total, basic, employer=True, stat=0.0):
    """Deductible private premium per month: basic-cover share minus the tax-free subsidy.

    The subsidy is half the premium up to a cap. It is set off in full against the basic cover.
    """
    cap = PKV_EMPLOYER_MAX if employer else PKV_PENSION_SUBSIDY * stat
    return max(total * basic - min(total / 2, cap), 0.0)

def pension_tax_share(year):
    """Besteuerungsanteil of the statutory pension, § 22 Nr. 1 EStG (84 % in 2026, +0.5 pp/yr)."""
    return min(1.0, 0.84 + 0.005 * (year - 2026))

def zve_retired(stat, company, rent, gig, ret_year, company_share=1.0, gig_share=1.0, pkv=None,
                pv_rate=PV_FULL, years_retired=0, inflation=0.0):
    """Monthly gross incomes in retirement -> annual taxable income without AV payouts.

    pkv: deductible private premium per month after the pension insurer's subsidy; None = GKV.
    """
    s, c = stat * 12, company * 12
    kv = KV_FULL / 2 * s + KV_FULL * max(c - KV_BAV_FREE, 0)
    pv = pv_rate * (s + c)
    cap = min(1.0, BBG_KV / max(s + c, 1.0))
    # The pension's tax-free euro amount is fixed at retirement; regular rises are taxable.
    exempt = s * (1 - pension_tax_share(ret_year)) / (1 + inflation) ** years_retired
    taxable = s - exempt + c * company_share + rent * 12 + gig * 12 * gig_share
    health = (kv + pv) * cap if pkv is None else 12 * pkv
    return max(taxable - health - 102 - 36, 0)

# --- AV-Depot subsidies (§§ 10a, 84 EStG as of 2027) --------------------------
def grundzulage(own):
    return 0.5 * min(own, 360) + 0.25 * max(min(own, 1800) - 360, 0)

def kinderzulage(own, eligible):
    return min(own, 300) * eligible if own >= 120 else 0.0

def _assessed(zve, children):
    """Income tax after the child comparison, and the Soli/church-tax base with child allowances."""
    t = income_tax(zve)
    reduced = income_tax(np.asarray(zve) - CHILD_ALLOWANCE * children)
    return np.minimum(t, reduced + CHILD_BENEFIT * children), reduced

def _surcharges(base, church):
    return np.minimum(0.055 * base, 0.119 * np.maximum(base - SOLI_FREE, 0)) + church * base

def extra_refund(zve, own, zulage, idx=1.0, church=0.0, children=0.0):
    """Günstigerprüfung § 10a (2): tax saved by deducting own + Zulage, minus the Zulage.

    The comparison uses income tax only. If the deduction applies, the income tax
    is increased by the Zulage entitlement (§ 10a (2) S. 1, § 2 (6) EStG), so Soli
    and church tax are levied on tax-after-deduction plus Zulage, not on the lower
    amount. Only the surcharge on the excess saving is refunded.
    """
    ded = (min(own, 1800) + zulage) / idx
    z = zulage / idx
    a0, r0 = _assessed(zve, children)
    a1, r1 = _assessed(zve - ded, children)
    income_saved = float(a0 - a1) - z
    if income_saved <= 0: return 0.0
    surcharge_saved = float(_surcharges(r0, church) - _surcharges(r1 + z, church))
    return max(income_saved + surcharge_saved, 0.0) * idx
