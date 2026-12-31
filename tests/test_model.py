from dataclasses import replace
import numpy as np, pytest
from fastapi.testclient import TestClient
from app import tax
from app.main import app
from app.model import Child, Params, Portfolio, Etf, simulate, advantage, av_cancel, breakeven_cost, salary_at, family_at

# Keep the reference scenario explicit when the app's example defaults change.
P = Params(cost_av=0.005, cost_etf=0.002, health="pkv", pkv_ret=800,
           stat_pension=3200, company_pension=1300, rent=700, gig=1000, gig_until=100, refund_target="side", paths=1500,
           gross=85774.10, gross_later=89579.84, salary_mode="step")

def test_tariff_2026_matches_published_rates():
    # average rates from the supplied abbIII21a.pdf
    for x, avg in [(15000, 2.9), (40000, 18.0), (60000, 23.7), (100000, 30.9)]:
        assert tax.income_tax(x) / x * 100 == pytest.approx(avg, abs=0.06)
    for edge in (12348, 17799, 69878, 277825):      # no jumps between the zones
        assert abs(tax.income_tax(edge + 1) - tax.income_tax(edge)) < 1

def test_salary_income_tax():
    # Fixed reference salary with statutory health insurance, independent of example defaults.
    assert tax.income_tax(tax.zve_working(85774.10)) == pytest.approx(17907, rel=0.002)

def test_private_insurance():
    assert tax.pkv_deductible(1000, .8) == pytest.approx(300)                      # employer pays 500
    assert tax.pkv_deductible(1600, .8) == pytest.approx(1280 - 613.22)            # employer share capped
    assert tax.pkv_deductible(800, .8, False, 3200) == pytest.approx(640 - 280)    # pension subsidy
    assert tax.zve_working(Params().gross, 0, 300) == pytest.approx(Params().gross * 0.907 - 1266 - 3600)
    pension_share = tax.pension_tax_share(P.start_year + P.retire_age - P.age)
    assert simulate(P, True)[2]["zve_ret"] == pytest.approx(3200 * 12 * pension_share + 3000 * 12 - 360 * 12 - 138)

def test_side_job():
    assert tax.gig_taxable_share(1000, "self", 70) == 1
    assert tax.gig_taxable_share(1000, "employee", 70) == 0 and tax.gig_taxable_share(1000, "employee", 66) == 1
    assert tax.gig_taxable_share(2500, "employee", 67) == pytest.approx(0.2)
    assert advantage(replace(P, gig_type="employee"))[0] > advantage(P)[0]

def test_salary_step():
    q = replace(P, health="kvdr"); i = simulate(q, True)[2]
    idx = (1+q.inflation)**q.step_after
    step_income_in_base_euros = tax.zve_working(q.gross_later)
    expected_later = tax.extra_refund(step_income_in_base_euros, q.own, 540, idx, q.church)
    assert i["refund"] == pytest.approx(427.4, abs=1)
    assert i["refund_later"] == pytest.approx(expected_later)
    assert simulate(replace(q, step_after=45), True)[2]["sum_refund"] < i["sum_refund"]

@pytest.mark.parametrize("salary_mode", ["step", "recurring"])
def test_later_refund_includes_reinvested_av_topups(monkeypatch, salary_mode):
    p = replace(P, own=600, refund_target="av", salary_mode=salary_mode)
    calculated = []
    original = tax.extra_refund

    def record_refund(zve, own, *args, **kwargs):
        refund = original(zve, own, *args, **kwargs)
        calculated.append((own, refund))
        return refund

    monkeypatch.setattr(tax, "extra_refund", record_refund)
    info = simulate(p, True)[2]
    later = p.step_after if salary_mode == "step" else p.raise_every
    own, refund = calculated[later]
    assert own > p.own
    assert info["refund_later"] == pytest.approx(refund)


def test_subsidy():
    assert tax.grundzulage(1800) == 540 and tax.grundzulage(360) == 180 and tax.grundzulage(5000) == 540
    assert tax.extra_refund(74054, 1800, 540) == pytest.approx(0.42 * 2340 - 540, abs=0.1)
    assert tax.extra_refund(15000, 1800, 540) == 0          # Zulage is better at low income

def test_surcharges_on_refund_use_tax_plus_zulage():
    # § 10a (2): income tax is raised by the Zulage, so Soli/church tax are not reduced by it.
    ded, z = 2340, 540
    for zve, church in ((60000, .09), (90000, 0), (90000, .09)):
        t0, t1 = float(tax.income_tax(zve)), float(tax.income_tax(zve - ded))
        soli = lambda b: min(.055 * b, .119 * max(b - tax.SOLI_FREE, 0))
        expected = (t0 - t1 - z) + soli(t0) - soli(t1 + z) + church * (t0 - t1 - z)
        assert tax.extra_refund(zve, 1800, z, 1, church) == pytest.approx(expected)
        naive = float(tax.total_tax(zve, church) - tax.total_tax(zve - ded, church)) - z
        assert tax.extra_refund(zve, 1800, z, 1, church) < naive - 40

def test_no_growth_no_cost_is_plain_addition():
    p = replace(P, ret=0, cost_av=0, cost_etf=0, inflation=0)
    _, o, i = simulate(p, True); years_saved = p.retire_age - p.age; k = years_saved
    assert o["av_pot"][k, 0] == pytest.approx(years_saved * 2340)
    assert o["etf_exit"][k, 0] == pytest.approx(years_saved * 1800)   # no gain, no tax
    assert o["side_pot"][k, 0] == pytest.approx(i["sum_refund"])
    assert o["etf_cash"][p.plan_end - p.age, 0] == pytest.approx(years_saved * 1800)

def monthly_fifo(p, sell_all):
    """Independent month-by-month ETF depot with individual lots, sold first-in-first-out."""
    g = ((1 + p.ret) * (1 - p.cost_etf)) ** (1 / 12); flat = 0.25 * 1.055
    lots, price, bz, cash = [], 1.0, p.basiszins0, 0.0       # lot = [shares, cost, vorab per share]
    vor = []
    def sell(amount, allow):
        tax_, got = 0.0, 0.0
        while amount > 1e-9 and lots:
            s = min(lots[0][0], amount / price); l = lots[0]
            inc = 0.7 * s * (price - l[1] - l[2]); use = min(max(inc, 0), allow); allow -= use
            tax_ += flat * (inc - use); got += s * price; amount -= s * price; l[0] -= s
            if l[0] < 1e-12: lots.pop(0)
        return got, tax_, allow
    for y in range(p.plan_end - p.age):
        allow = p.allowance; p0 = price
        v = 0.0
        for l, x in zip(lots, vor): v += l[0] * x; l[2] += x
        inc = 0.7 * v; use = min(inc, allow); allow -= use; due = flat * (inc - use)
        while due > 1e-9:                                  # selling shares to pay tax (tax on that sale folded in)
            got, t, allow = sell(due, allow); due = t
        a = p.age + y
        if a >= p.retire_age:
            tot = sum(l[0] for l in lots) * price
            got, t, allow = sell(tot if sell_all else tot / (p.plan_end - a), allow)
            cash += (got - t) / (1 + p.inflation) ** y
            if sell_all: return cash
        new = len(lots); first = []
        for m in range(12):
            if a < p.retire_age: lots.append([p.own / 12 / price, price, 0.0]); first.append((price, m))
            price *= g
        b = min(0.7 * bz, price / p0 - 1)
        vor = [b * p0] * new + [b * p0 * (12 - m) / 12 for _, m in first]
        bz = p.basiszins_mean + 0.85 * (bz - p.basiszins_mean)
    return cash

def test_etf_depot_against_independent_monthly_fifo_model():
    _, o, _ = simulate(P, True)
    assert o["etf_exit"][P.retire_age - P.age, 0] == pytest.approx(monthly_fifo(P, True), rel=0.01)
    assert o["etf_cash"][P.plan_end - P.age, 0] == pytest.approx(monthly_fifo(P, False), rel=0.015)

def test_av_payout_by_hand():
    """Full AV chain recomputed with a closed formula."""
    p = replace(P, invest_refund=False); g = (1 + p.ret) * (1 - p.cost_av)
    _, o, i = simulate(p, True)
    years_saved = p.retire_age - p.age; payout_years = p.plan_end - p.retire_age
    pot = sum(1800 * g ** (j + .5) + 540 * g ** j for j in range(years_saved))
    assert o["av_pot"][years_saved, 0] * (1 + p.inflation) ** years_saved == pytest.approx(pot)
    cash = 0; z = i["zve_ret"]
    for j in range(payout_years):
        pay = pot / (payout_years - j); pot = (pot - pay) * g; real = pay / (1 + p.inflation) ** (years_saved + j)
        cash += real - (tax.total_tax(z + real) - tax.total_tax(z))
    assert o["av_cash"][p.plan_end - p.age, 0] == pytest.approx(cash)

def test_cancellation_halves_taxable_gain_only_from_62_and_12_years():
    a = lambda age, yrs: float(av_cancel(np.array([100000.]), 30000, 9000, 7000, 80000, 1.0, age, yrs, replace(P, half_rule=True), None)[0])
    full = 100000 - 16000 - float(tax.total_tax(80000 + 61000) - tax.total_tax(80000))
    half = 100000 - 16000 - float(tax.total_tax(80000 + 30500) - tax.total_tax(80000))
    assert a(61, 23) == pytest.approx(full) and a(62, 11) == pytest.approx(full) and a(62, 12) == pytest.approx(half)
    assert not Params().half_rule
    assert av_cancel(np.array([100000.]), 30000, 9000, 7000, 80000, 1., 70, 30, Params(), None)[0] == pytest.approx(full)

def test_directions():
    b = advantage(P)[0]
    assert advantage(replace(P, cost_av=0.01))[0] < b < advantage(replace(P, cost_av=0.002))[0]
    assert advantage(replace(P, invest_refund=False))[0] < b
    assert advantage(replace(P, stat_pension=1500, company_pension=300, rent=0, gig=0))[0] > b
    assert abs(advantage(replace(P, cost_av=breakeven_cost(P)))[0]) < 20

def test_same_net_pays_same_income_until_empty():
    _, o, _ = simulate(replace(P, etf_rule="same_net"))
    k = slice(P.retire_age - P.age, P.plan_end - P.age); ok = o["etf_pot"][k] > o["etf_income"][k] * 2
    assert np.allclose(o["etf_income"][k][ok], o["av_income"][k][ok], rtol=1e-3)

@pytest.mark.parametrize("over", [{}, dict(mode="annuity"), dict(mode="break"), dict(health="kvdr"), dict(gig=0, gig_type="employee"), dict(health="voluntary", stat_pension=1000),
    dict(age=60, retire_age=65), dict(etf_rule="same_net", lump=.3, plan_end=100), dict(gross=12000, own=120, glide=True)])
def test_api(over):
    c = TestClient(app)
    for e in ("simulate", "explore"):
        x = c.post(f"/api/{e}", json=over); assert x.status_code == 200, x.text
        assert "NaN" not in x.text
    assert c.post("/api/simulate", json=dict(age=20)).status_code == 422

def test_german_dictionary():
    """Every static text, every form text and every label sent by the server has a German entry."""
    import json, re
    from app.main import STATIC
    de = json.loads((STATIC / "de.json").read_text()); html = (STATIC / "index.html").read_text()
    keys = {k.strip() for _, k in re.findall(r"<(\w+)[^>]* data-t>(.*?)</\1>", html, re.S)}
    keys |= {k.replace("\\'", "'") for k in re.findall(r"\bt\('((?:[^'\\]|\\.)+)'", html)}
    info = json.loads((STATIC / "info.json").read_text()); keys |= set(info) | set(info.values())
    served = html + (STATIC.parent / "main.py").read_text()
    for k in info: assert k in served or k.replace("'", "\\'") in served, k
    form = html[html.index("const G="):html.index("let P={}")]
    keys |= {k for k in re.findall(r"'([^']+)'", form) if " " in k or k[0].isupper()}
    x = TestClient(app).post("/api/explore", json={}).json()["sens"]
    keys |= {k for s in x for k in (s["name"], s["a"]["label"], s["b"]["label"])}
    assert len(keys) > 120 and not keys - set(de), keys - set(de)
    for k, v in de.items():
        assert set(re.findall(r"{\w+}", k)) == set(re.findall(r"{\w+}", v)), k

def test_money_switch():
    """Future euros = today's money times the price level, year by year; contributions add up by hand."""
    _, r, i = simulate(P, True); _, n, j = simulate(replace(P, nominal=True), True); lvl = (1 + P.inflation) ** np.arange(len(r["etf_pot"]))
    for k in ("av_pot", "etf_pot", "av_exit", "etf_exit", "av_income", "etf_income"):
        assert np.allclose(n[k][:, 0], r[k][:, 0] * lvl)
    assert np.allclose(n["av_cash"][1:, 0], np.cumsum(r["av_income"][:, 0] * lvl)[:-1])
    years_saved = P.retire_age - P.age
    assert j["shown_own"] == pytest.approx(years_saved * 1800) and j["shown_zulage"] == pytest.approx(years_saved * 540)
    assert i["shown_own"] == pytest.approx(sum(1800 / (1 + P.inflation) ** (k + .5) for k in range(years_saved)))

def test_marginal_rate_with_soli_phase_in():
    """Taxable income of about 75,000 to 117,000: 42 % income tax plus 11.9 % Soli on it = 47 %."""
    i = simulate(replace(Params(), health="pkv", gross=89579.84), True)[2]
    assert i["marginal_work"] == pytest.approx(0.42 * 1.119, abs=1e-3) and i["marginal_work_soli"] == pytest.approx(0.42 * 0.119, abs=1e-3)
    assert tax.total_tax(74900) == pytest.approx(tax.income_tax(74900)) and tax.total_tax(130000) == pytest.approx(1.055 * tax.income_tax(130000))


def test_nominal_salary_raises_include_inflation_and_start_after_interval():
    p = Params()
    assert p.salary_mode == 'recurring' and p.raise_percent == .10 and p.raise_every == 5
    assert salary_at(p, 0) == 54000
    assert salary_at(p, 4) * 1.02 ** 4 == pytest.approx(54000)
    assert salary_at(p, 5) * 1.02 ** 5 == pytest.approx(59400)
    assert salary_at(p, 10) * 1.02 ** 10 == pytest.approx(65340)
    assert salary_at(replace(p, inflation=0), 10) == pytest.approx(65340)


def test_child_subsidy_expires_and_is_separate_from_tax_allowance():
    p = replace(P, has_children=True, child_count=2,
                children=(Child(age=16), Child(age=20, eligible_until=25, subsidy_to_you=False, tax_share=1)))
    assert family_at(p, 0) == pytest.approx((1, 1.5, .0335))
    assert family_at(p, 2) == pytest.approx((0, 1, .0335))
    assert family_at(p, 5) == pytest.approx((0, 0, .036))
    # Subsidy is paid for two years, not for the full savings period.
    no = simulate(replace(p, has_children=False), True)[2]
    yes = simulate(p, True)[2]
    assert yes['sum_zulage'] - no['sum_zulage'] == 600
    assert tax.kinderzulage(120, 2) == 240
    assert tax.kinderzulage(1800, 2) == 600
    assert family_at(replace(p, has_children=False), 0) == (0, 0, .042)


def test_child_tax_comparison_uses_kindergeld_and_ancillary_allowances():
    # Below the allowance's break-even, Kindergeld wins; at a high salary the deduction wins.
    for z in [25000, 90000, 180000]:
        half = 4878
        expected_est = min(float(tax.income_tax(z)), float(tax.income_tax(z-half)) + 1554)
        reduced = float(tax.income_tax(z-half))
        expected = expected_est + min(.055*reduced, .119*max(reduced-20350, 0)) + .09*reduced
        assert tax.total_tax(z, .09, .5) == pytest.approx(expected)
    assert tax.care_rate(True, 0) == .036
    assert tax.care_rate(True, 8) == pytest.approx(.026)


def test_child_subsidy_reduces_extra_refund_instead_of_double_counting_support():
    p = replace(P, has_children=True, children=(Child(age=0),))
    info = simulate(p, True)[2]
    z = info['zve_work']
    expected = max(float(tax.total_tax(z, children=.5)-tax.total_tax(z-2640, children=.5))-840, 0)
    assert info['zulage'] == 840
    assert info['refund'] == pytest.approx(expected)


def test_pension_exemption_is_fixed_in_nominal_euros():
    # 2030 cohort: 86 % taxable initially. Gross pension rises with inflation;
    # its original €3,360 exemption does not rise with it.
    z0 = tax.zve_retired(2000, 0, 0, 0, 2030, pkv=0)
    z10 = tax.zve_retired(2000, 0, 0, 0, 2030, pkv=0, years_retired=10, inflation=.02)
    assert z0 == pytest.approx(24000-3360-138)
    assert z10 == pytest.approx(24000-3360/1.02**10-138)
    assert tax.zve_retired(2000, 0, 0, 0, 2058, pkv=0) == pytest.approx(24000-138)


def test_matching_glide_has_identical_growth_before_tax():
    p = replace(P, cost_etf=0, allowance=1e9)
    e = Portfolio(1, p); e.add(10000)
    av = 10000.
    for w, r, safe in [(1, .1, .02), (.5, -.3, .01), (.3, .2, -.01), (.3, -.1, .03)]:
        e.new_year(80000, 1, None)
        e.grow(np.array([r]), np.array([safe]), np.array([0]), 0, w, 80000, 1, None)
        av *= 1+w*r+(1-w)*safe
        assert e.v[0] == pytest.approx(av)


def test_glide_rebalancing_tax_is_paid_and_bond_fund_has_no_equity_exemption():
    p = replace(P, cost_etf=0, allowance=0)
    e = Portfolio(1, p); e.add(10000)
    e.equity.v = np.array([20000.])
    e.grow(np.array([0.]), np.array([0.]), np.array([0.]), 0, .5, 80000, 1, None)
    effective = .5 * .7 * .26375
    sale = 10000 / (1 - .5*effective)
    assert e.v[0] == pytest.approx(20000 - sale*effective, abs=.01)
    assert e.equity.v[0] / e.v[0] == pytest.approx(.5)
    assert e.safe.p.teilfreistellung == 0
    assert e.safe._tax(np.array([1000.]), 80000, 1, None)[0][0] == pytest.approx(263.75)


def test_advance_tax_sale_also_pays_tax_on_realised_gains():
    e = Etf(1, replace(P, allowance=0))
    e.v = np.array([10000.]); e.b = np.array([5000.]); e.vorab = np.array([100.])
    due = 100*.7*.26375
    # Basis rises to 5,100 before the tax-funding sale.
    gross = due/(1-.49*.7*.26375)
    e.new_year(80000, 1, None)
    assert e.v[0] == pytest.approx(10000-gross, abs=.001)


def test_harvesting_consumes_losses_before_allowance_and_pays_health_levy():
    e = Etf(1, replace(P, allowance=500))
    e.v = np.array([10000.]); e.b = np.array([5000.]); e.loss = np.array([200.])
    e.do_harvest(80000, 1, None)
    assert e.v[0] == 10000
    assert e.b[0] == pytest.approx(6000)
    assert e.loss[0] == pytest.approx(0)
    assert e.allow[0] == pytest.approx(0)
    h = Etf(1, replace(P, allowance=1000))
    h.v = np.array([10000.]); h.b = np.array([5000.])
    h.do_harvest(20000, 1, 20000)
    assert h.v[0] < 10000  # Tax-free gains can still attract voluntary health contributions.


def test_before_retirement_total_equals_liquidation_on_every_market_path():
    p = replace(P, paths=100, glide=True)
    _, out, _ = simulate(p)
    before = slice(0, p.retire_age-p.age+1)
    np.testing.assert_allclose(out['av_total'][before], (out['av_exit']+out['side_exit'])[before])
    np.testing.assert_allclose(out['etf_total'][before], out['etf_exit'][before])


def test_cancellation_keeps_repayment_liabilities_visible():
    result = av_cancel(np.array([1000.]), 3000, 1000, 500, 20000, 1, 40, 5, P, None)
    assert result[0] == -500


def test_new_input_validation_and_default_roundtrip():
    from app.main import Query
    from pydantic import ValidationError
    c = TestClient(app)
    defaults = c.get('/api/defaults').json()['params']
    q = Query(**defaults)
    assert q.params() == Params()
    for override in [dict(raise_every=0), dict(child_count=2), dict(children=[dict(age=-1)]),
                     dict(children=[dict(tax_share=.3)]), dict(children=[dict(eligible_until=40)])]:
        with pytest.raises(ValidationError): Query(**override)


def test_personal_rate_check_aggregates_capital_income_across_sales_and_funds():
    p = replace(P, allowance=0, teilfreistellung=0)
    e = Portfolio(1, p)
    e.equity.v = np.array([10000.]); e.equity.b = np.array([0.])
    e.safe.v = np.array([10000.]); e.safe.b = np.array([0.])
    received = e.sell(np.array([20000.]), 15000, 1, None)[0]
    due = min(20000*.26375, float(tax.total_tax(35000)-tax.total_tax(15000)))
    assert received == pytest.approx(20000-due)


def test_health_ceiling_is_shared_across_equity_and_bond_sales():
    p = replace(P, allowance=0, teilfreistellung=0)
    e = Portfolio(1, p)
    for f in (e.equity, e.safe): f.v, f.b = np.array([10000.]), np.array([0.])
    received = e.sell(np.array([20000.]), 80000, 1, tax.BBG_KV-5000)[0]
    assert received == pytest.approx(20000*(1-.26375)-5000*(tax.KV_FULL+tax.PV_FULL))


def test_full_cancellation_settles_subsidies_and_refunds_only_once():
    p = replace(P, mode='break', paths=10)
    _, out, _ = simulate(p, True)
    after = p.retire_age-p.age+1
    assert np.all(out['av_exit'][after:] == 0)
    assert np.all(out['av_total'][after:] == out['av_cash'][after:])
    assert np.all(out['av_total'][after:] == out['av_total'][after])


def test_cancellation_and_refund_etf_use_combined_personal_tax_base():
    p = replace(P, gross=25000, gross_later=25000, stat_pension=1000, company_pension=0,
                rent=0, gig=0, pkv_ret=0, mode='break', paths=10)
    _, out, _ = simulate(p, True)
    k = p.retire_age-p.age
    # On a full liquidation, the hypothetical snapshot and executed combined
    # cancellation/ETF payout must agree, including the personal-rate interaction.
    assert out['av_cash'][k+1, 0] == pytest.approx(out['av_exit'][k, 0]+out['side_exit'][k, 0], abs=.01)


def test_comparison_summary_aggregates_pairs_before_taking_medians():
    from app.main import comparison_stats
    # Difference of medians is 99, but median of the paired differences is 1.
    av = np.array([0., 100., 101.])
    etf = np.array([0., 1., 100.])
    stats = comparison_stats(av, etf)
    assert np.median(av)-np.median(etf) == 99
    assert stats['diff'][1] == 1
    # Median percentage is 1%, not 99 / median(ETF) = 9,900%.
    assert stats['rel'][1] == 1
    assert comparison_stats(av, etf, positive_baseline=True)['rel'] is None


@pytest.mark.parametrize('overrides', [
    dict(nominal=True), dict(nominal=False),
    dict(invest_refund=False, etf_rule='same_net', plan_end=90),
    dict(mode='break', half_rule=True), dict(mode='annuity', modal_death=80),
    dict(has_children=True, glide=True),
])
def test_every_displayed_comparison_uses_shared_path_medians(overrides):
    import json, shutil, subprocess
    from pathlib import Path
    from app.main import Query
    client = TestClient(app)
    q = Query(**overrides)
    p = q.params()
    result = client.post('/api/simulate', json=q.model_dump()).json()
    _, out, info = simulate(p)
    pairs = {
        'total': (out['av_total'], out['etf_total']),
        'balance': (out['av_pot']+out['side_pot'], out['etf_pot']),
        'liquidation': (out['av_exit']+out['side_exit'], out['etf_exit']),
        'cash': (out['av_cash'], out['etf_cash']),
    }
    for name, (av, etf) in pairs.items():
        actual = result['comparisons'][name]
        np.testing.assert_allclose(actual['diff'], np.percentile(av-etf, [10, 50, 90], axis=1), atol=.000051, rtol=0)
        np.testing.assert_allclose(actual['rel'], np.percentile((av-etf)/np.maximum(etf, 1)*100,
                                                              [10, 50, 90], axis=1), atol=.000051, rtol=0)
    k = result['horizon']-p.age
    metric = 'cash' if p.mode == 'annuity' else 'total'
    assert result['comparison_metric'] == metric
    assert result['series']['diff'] == result['comparisons'][metric]['diff']
    assert result['series']['rel'] == result['comparisons'][metric]['rel']
    assert result['head']['diff'] == result['series']['diff'][1][k]
    assert result['head']['rel'] == result['series']['rel'][1][k]/100
    # Default payout-plan cash and total comparisons must match at plan end.
    if p.mode == 'plan' and p.etf_rule == 'same_rule':
        assert result['comparisons']['cash']['diff'][1][k] == result['head']['diff']
        assert result['comparisons']['cash']['rel'][1][k] == pytest.approx(result['head']['rel']*100, abs=1e-12)
    kr = p.retire_age-p.age
    refund = info['shown_refund'] if p.invest_refund else 0
    growth_a = out['av_pot'][kr]+out['side_pot'][kr]-info['shown_own']-info['shown_zulage']-refund
    growth_b = out['etf_pot'][kr]-info['shown_own']
    assert result['comparisons']['growth']['diff'][1] == pytest.approx(np.median(growth_a-growth_b), abs=.000051)
    if shutil.which('node'):
        rendered = subprocess.run(['node', str(Path(__file__).with_name('check_comparisons.cjs'))],
                                  input=json.dumps(dict(params=q.model_dump(), result=result)),
                                  text=True, capture_output=True)
        assert rendered.returncode == 0, rendered.stderr


def test_calculations_only_run_on_request():
    import shutil, subprocess
    from pathlib import Path
    if not shutil.which('node'):
        pytest.skip('Node.js is required for the browser request lifecycle check')
    rendered = subprocess.run(['node', str(Path(__file__).with_name('check_calculation_flow.cjs'))],
                              text=True, capture_output=True)
    assert rendered.returncode == 0, rendered.stderr


def test_one_step_uses_current_pay_scale_with_general_inflation_adjustments():
    p = replace(P, gross=91000, gross_later=96000, step_after=5, inflation=.02)
    assert salary_at(p, 0) == 91000
    assert salary_at(p, 4) == pytest.approx(91000)
    assert salary_at(p, 5) == pytest.approx(96000)
    assert salary_at(p, 20) == pytest.approx(96000)
    assert salary_at(replace(p, step_after=0), 0) == 96000


def test_annuity_conversion_is_not_a_cash_loss_and_payments_continue_after_85():
    p = Params(age=60, retire_age=65, mode='annuity', paths=5, ret=0, cost_av=0, cost_etf=0,
               inflation=0, invest_refund=False, stat_pension=0, company_pension=0,
               rent=0, gig=0, pkv_ret=0, allowance=1e9)
    ages, out, _ = simulate(p, True)
    capital = 5*(1800+540)
    annual_annuity = capital/10000*30*12
    k = 65-p.age
    assert out['av_pot'][k, 0] == capital
    assert np.all(out['av_pot'][k+1:] == 0)
    assert np.allclose(out['av_income'][k:], annual_annuity)
    assert out['av_cash'][85-p.age, 0] == pytest.approx(20*annual_annuity)
    # The annuity's payments do not use the finite ETF end age or draw setting.
    _, longer_etf_plan, _ = simulate(replace(p, plan_end=95, draw=.8), True)
    np.testing.assert_allclose(out['av_income'], longer_etf_plan['av_income'])
    from app.model import comparison_metric
    assert comparison_metric(p) == 'cash'
    assert advantage(p, 85)[0] == pytest.approx(out['av_cash'][85-p.age, 0]-out['etf_cash'][85-p.age, 0])
    assert out['av_income'][90-p.age, 0] > 0


def test_refund_into_av_tops_up_next_years_contribution():
    base = replace(P, own=1200, ret=0, cost_av=0, cost_etf=0, inflation=0, health="kvdr")
    side = simulate(base, True)[2]
    p = replace(base, refund_target="av")
    _, o, i = simulate(p, True)
    k = p.retire_age - p.age
    assert i["shown_refund_av"] > 0
    # every euro ends up in the AV pot or the refund ETF; the AV part earns extra subsidy
    assert o["av_pot"][k, 0] == pytest.approx(i["sum_own"] + i["sum_zulage"])
    assert o["side_pot"][k, 0] == pytest.approx(i["sum_refund"] - i["shown_refund_av"])
    assert i["sum_own"] == pytest.approx(k * 1200 + i["shown_refund_av"])
    assert i["sum_zulage"] > side["sum_zulage"]
    assert i["shown_refund_av"] <= (k - 1) * 600 + 1e-9            # capped at the 1,800 limit
    assert o["etf_pot"][k, 0] == pytest.approx(k * 1200)             # self-managed ETF unchanged
    # at the cap there is no room, so both targets coincide
    assert advantage(replace(p, own=1800))[0] == pytest.approx(advantage(replace(base, own=1800))[0])
