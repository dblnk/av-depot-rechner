"""Simulation of AV-Depot (+ reinvested tax refund) versus a self-managed ETF depot.

Timing: one step per year. Savings flow in monthly (=> half a year of growth on
average); Zulage and tax refund arrive at the end of the year; withdrawals are
taken at the start of each year. All state is nominal, all output is deflated.
Both strategies always run on the *same* market path.
"""
from dataclasses import dataclass, field, replace
from datetime import date
import numpy as np
from . import tax

MIN_START_YEAR = 2027
MAX_AGE = 100
N_OBS = 56            # years of MSCI World data behind the volatility estimate

def current_start_year():
    return max(MIN_START_YEAR, date.today().year)

@dataclass(frozen=True)
class Child:
    age: int = 6
    eligible_until: int = 18
    subsidy_to_you: bool = True
    tax_share: float = 0.5

@dataclass(frozen=True)
class Params:
    # person
    age: int = 35
    start_year: int = field(default_factory=current_start_year)
    retire_age: int = 67
    gross: float = 54000.0        # rounded Destatis 2025 full-time median, incl. bonuses (54,066 EUR)
    gross_later: float = 56700.0  # optional one-step mode: 5% above starting salary
    step_after: int = 5            # years until that salary applies
    salary_mode: str = "recurring"  # step: current pay scale, indexed; recurring: explicit nominal raises
    raise_every: int = 5
    raise_percent: float = 0.10
    has_children: bool = False
    child_count: int = 1
    children: tuple[Child, ...] = (Child(),)
    other_income: float = 0.0      # further taxable income while working, per year
    stat_pension: float = 2000.0   # monthly, today's euros
    company_pension: float = 500.0
    rent: float = 0.0
    gig: float = 0.0
    gig_until: int = 80
    gig_type: str = "self"         # self | employee (Aktivrente)
    company_taxable: float = 1.0
    church: float = 0.0
    health: str = "kvdr"            # pkv | kvdr | voluntary
    pkv_now: float = 1000.0        # total private premium per month incl. care, sick pay etc., before employer's share
    pkv_ret: float = 400.0         # total premium in retirement, before the pension subsidy, today's euros
    pkv_basic: float = 0.80        # share of the premium that is tax-deductible basic cover
    # contract
    own: float = 1800.0
    invest_refund: bool = True
    refund_target: str = "av"    # side: refund ETF | av: next year's AV contribution up to 1,800 EUR, rest to the refund ETF
    cost_av: float = 0.002         # same fund, same cost; raise it if the provider charges a fee on top
    cost_etf: float = 0.002
    glide: bool = False
    # ETF taxation
    allowance: float = 500.0       # part of the 1,000 EUR Sparer-Pauschbetrag left for this depot
    harvest: bool = False
    teilfreistellung: float = 0.30
    # payout
    mode: str = "plan"             # plan | annuity | break
    plan_end: int = 85
    lump: float = 0.0
    half_rule: bool = False        # conservative scenario; statutory half-gain rule is optional
    draw: float = 1.0              # 0.8 .. 1.0 of capital / remaining term
    etf_rule: str = "same_rule"    # same_rule | same_net
    annuity_per_10k: float = 30.0
    # markets
    ret: float = 0.067             # median nominal return p.a. before costs
    mu_sd: float = 0.0125          # uncertainty about that long-run return
    vol: float = 0.17
    inflation: float = 0.02
    nominal: bool = False          # output in euros of the respective year instead of today's purchasing power
    basiszins0: float = 0.032
    basiszins_mean: float = 0.025
    safe_ret: float = 0.025
    safe_vol: float = 0.04
    # stress
    tax_shift: float = 0.0         # extra percentage points on AV payouts
    # longevity
    modal_death: float = 88.0
    paths: int = 10000
    seed: int = 7


class Etf:
    """Accumulating equity fund in a taxable German depot (average-cost basis)."""
    def __init__(self, n, p: Params):
        self.v = np.zeros(n); self.b = np.zeros(n); self.loss = np.zeros(n)
        self.vorab = np.zeros(n); self.p = p; self.flat = tax.flat_rate(p.church)
        self.allow = np.full(n, p.allowance); self.vorab_tax_total = np.zeros(n)
        self.children = 0.0; self.pv_rate = tax.PV_FULL
        self.used = np.zeros(n); self.health_used = np.zeros(n)

    def copy(self):
        o = object.__new__(Etf); o.__dict__ = dict(self.__dict__); return o

    def _tax(self, gain, base, idx, health_base):
        """Tax (and new allowance/loss state) on a capital gain. `gain` before Teilfreistellung."""
        inc = (1 - self.p.teilfreistellung) * gain
        loss = self.loss + np.maximum(-inc, 0)
        pos = np.maximum(inc, 0)
        use = np.minimum(pos, loss); pos = pos - use; loss = loss - use
        a = np.minimum(pos, self.allow); t = pos - a
        flat = self.flat * t
        due = flat
        if np.min(np.asarray(base) - self.children * tax.CHILD_ALLOWANCE) < 30000:
            baseline = tax.total_tax(base, self.p.church, self.children)
            pers_before = (tax.total_tax(base + self.used / idx, self.p.church, self.children) - baseline) * idx
            pers_after = (tax.total_tax(base + (self.used + t) / idx, self.p.church, self.children) - baseline) * idx
            due = (np.minimum(self.flat * (self.used + t), pers_after)
                   - np.minimum(self.flat * self.used, pers_before))  # annual Günstigerprüfung, not per sale
        if health_base is not None:                       # voluntarily insured pensioners
            due = due + health_levy(health_base + self.health_used / idx, np.maximum(gain, 0) / idx, self.pv_rate) * idx
        return due, self.allow - a, loss

    def _book(self, gain, base, idx, hb):
        positive = np.maximum((1 - self.p.teilfreistellung) * gain, 0)
        taxable = np.maximum(positive - self.loss - self.allow, 0)
        due, self.allow, self.loss = self._tax(gain, base, idx, hb)
        self.used = self.used + taxable
        self.health_used = self.health_used + np.maximum(gain, 0)
        return due

    def new_year(self, base, idx, hb, reset=True):
        """January: fresh allowance, then tax on last year's Vorabpauschale, paid by selling shares."""
        if reset:
            self.allow = np.full_like(self.v, self.p.allowance)
            self.used = np.zeros_like(self.v); self.health_used = np.zeros_like(self.v)
        due = self._book(self.vorab, base, idx, hb)
        due = np.minimum(due, self.v)
        self.b = self.b + self.vorab                      # § 19 (1) InvStG: full amount lowers later gain
        self.vorab = np.zeros_like(self.v)
        self.sell_net(due, base, idx, hb)                 # selling to fund the tax can itself realise gains
        self.vorab_tax_total = self.vorab_tax_total + due / idx

    def add(self, x):
        self.v = self.v + x; self.b = self.b + x

    def sell(self, x, base, idx, hb):
        """Sell x (gross). Returns net proceeds."""
        x = np.minimum(x, self.v)
        if not np.any(x): return np.zeros_like(self.v)
        f = np.divide(x, self.v, out=np.zeros_like(self.v), where=self.v > 0)
        due = self._book(f * (self.v - self.b), base, idx, hb)
        self.v = self.v - x; self.b = self.b * (1 - f)
        return x - due

    def sell_net(self, net, base, idx, hb):
        """Sell as much as needed to end up with `net` after tax (or everything)."""
        if not np.any(net): return np.zeros_like(self.v)
        ratio = np.divide(self.v - self.b, self.v, out=np.zeros_like(self.v), where=self.v > 0)
        x = net
        for _ in range(12):
            updated = np.minimum(net + self._tax(np.minimum(x, self.v) * ratio, base, idx, hb)[0], self.v)
            converged = np.all(np.abs(updated - x) < 0.0001)
            x = updated
            if converged: break
        return self.sell(x, base, idx, hb)

    def liquidation(self, base, idx, hb):
        c = self.copy()
        c.new_year(base, idx, hb)
        return c.sell(c.v, base, idx, hb)

    def do_harvest(self, base, idx, hb):
        """Sell and rebuy so that the unused allowance lifts the cost basis tax-free."""
        room = (self.allow + self.loss) / (1 - self.p.teilfreistellung)
        g = np.clip(self.v - self.b, 0, room)
        ratio = np.divide(self.v - self.b, self.v, out=np.zeros_like(self.v), where=self.v > 0)
        gross = np.divide(g, ratio, out=np.zeros_like(g), where=ratio > 0)
        self.add(self.sell(gross, base, idx, hb))

    def grow(self, r, basiszins, contrib):
        """One year of growth; `contrib` is paid in twelve monthly instalments."""
        net = (1 + r) * (1 - self.p.cost_etf) - 1
        # § 18 InvStG: base yield, pro-rated for purchases during the year, capped at the actual gain
        self.vorab = np.minimum(0.7 * np.maximum(basiszins, 0), np.maximum(net, 0)) * (self.v + contrib * 6.5 / 12)
        self.v = self.v * (1 + net) + contrib * np.sqrt(1 + net)
        self.b = self.b + contrib


class Portfolio:
    """Taxable equity and safer bond funds, with one shared allowance/loss pot.

    The same annual target allocation as the AV contract; realised rebalancing
    gains are taxable. Only the equity fund receives Teilfreistellung.
    """
    def __init__(self, n, p):
        self.equity = Etf(n, p)
        self.safe = Etf(n, replace(p, teilfreistellung=0.0))
        self.weight = 1.0

    @property
    def v(self): return self.equity.v + self.safe.v

    @property
    def vorab_tax_total(self): return self.equity.vorab_tax_total + self.safe.vorab_tax_total

    def context(self, children, pv):
        for f in (self.equity, self.safe): f.children, f.pv_rate = children, pv

    def _sync(self, source, target):
        target.allow, target.loss = source.allow, source.loss
        target.used, target.health_used = source.used, source.health_used

    def new_year(self, base, idx, hb):
        self.equity.new_year(base, idx, hb)
        self._sync(self.equity, self.safe)
        if np.any(self.safe.v) or np.any(self.safe.vorab): self.safe.new_year(base, idx, hb, reset=False)
        self._sync(self.safe, self.equity)

    def add(self, amount):
        self.equity.add(amount * self.weight); self.safe.add(amount * (1 - self.weight))

    def sell(self, amount, base, idx, hb):
        fraction = np.minimum(np.divide(amount, self.v, out=np.zeros_like(self.v), where=self.v > 0), 1)
        net = self.equity.sell(self.equity.v * fraction, base, idx, hb)
        self._sync(self.equity, self.safe)
        if np.any(self.safe.v): net = net + self.safe.sell(self.safe.v * fraction, base, idx, hb)
        self._sync(self.safe, self.equity)
        return net

    def sell_net(self, net, base, idx, hb):
        # Evaluate on isolated copies so allowance and loss state are consumed only once.
        gross = np.minimum(net, self.v)
        for _ in range(12):
            c = self.copy()
            received = c.sell(gross, base, idx, hb)
            gross = np.minimum(net + gross - received, self.v)
        return self.sell(gross, base, idx, hb)

    def copy(self):
        c = object.__new__(Portfolio)
        c.equity, c.safe, c.weight = self.equity.copy(), self.safe.copy(), self.weight
        return c

    def liquidation(self, base, idx, hb):
        c = self.copy(); c.new_year(base, idx, hb)
        return c.sell(c.v, base, idx, hb)

    def do_harvest(self, base, idx, hb):
        self.equity.do_harvest(base, idx, hb); self._sync(self.equity, self.safe)
        if np.any(self.safe.v): self.safe.do_harvest(base, idx, hb)
        self._sync(self.safe, self.equity)

    def grow(self, r, safe_r, basiszins, contrib, weight, base, idx, hb):
        self.weight = weight
        if weight == 1 and not np.any(self.safe.v):
            self.equity.grow(r, basiszins, contrib)
            return
        excess = self.equity.v - weight * self.v
        # Solve transfer size after tax; both directions can occur on different paths.
        for source, target, need, tax_fraction in (
            (self.equity, self.safe, np.maximum(excess, 0), weight),
            (self.safe, self.equity, np.maximum(-excess, 0), 1 - weight),
        ):
            if not np.any(need): continue
            ratio = np.divide(source.v - source.b, source.v, out=np.zeros_like(source.v), where=source.v > 0)
            gross = need
            for _ in range(12):
                gross = np.minimum(need + tax_fraction * source._tax(gross * ratio, base, idx, hb)[0], source.v)
            target.add(source.sell(gross, base, idx, hb))
            self._sync(source, target)
        self.equity.grow(r, basiszins, contrib * weight)
        self.safe.grow(safe_r, basiszins, contrib * (1 - weight))


def health_levy(base_income, extra, pv_rate=tax.PV_FULL):
    """Contributions of a voluntarily insured pensioner on additional income, up to the BBG."""
    room = np.maximum(tax.BBG_KV - base_income, 0)
    return (tax.KV_FULL + pv_rate) * np.minimum(extra, room)


def salary_at(p: Params, year):
    steps = year // p.raise_every
    if p.salary_mode == "recurring":
        return p.gross * (1 + p.raise_percent) ** steps / (1 + p.inflation) ** year
    # Step amounts use today's pay scale; general pay adjustments match inflation.
    # Values returned here are already in today's euros for the indexed tax tariff.
    return p.gross if year < p.step_after else p.gross_later


def family_at(p: Params, year):
    kids = p.children if p.has_children else ()
    eligible = [c for c in kids if c.age + year < c.eligible_until]
    return (sum(c.subsidy_to_you for c in eligible), sum(c.tax_share for c in eligible),
            tax.care_rate(p.has_children, sum(c.age + year < 25 for c in kids)))


def draw_markets(p: Params, years, deterministic):
    if deterministic:
        r = np.full((years, 1), p.ret); s = np.full((years, 1), p.safe_ret)
        bz = np.empty((years, 1)); x = p.basiszins0
        for k in range(years):
            bz[k] = x; x = p.basiszins_mean + 0.85 * (x - p.basiszins_mean)
        return r, s, bz
    g = np.random.default_rng(p.seed); n = p.paths
    mu = np.log1p(p.ret) + p.mu_sd * g.standard_normal(n)
    sig = p.vol * np.sqrt((N_OBS - 1) / g.chisquare(N_OBS - 1, n))
    z = np.clip(g.standard_t(5, (years, n)) * np.sqrt(3 / 5), -4.5, 4.5)
    r = np.expm1(mu + sig * z)
    s = np.expm1(np.log1p(p.safe_ret) + p.safe_vol * g.standard_normal((years, n)))
    e = g.standard_normal((years, n)); bz = np.empty((years, n)); x = np.full(n, p.basiszins0)
    for k in range(years):
        bz[k] = x; x = p.basiszins_mean + 0.85 * (x - p.basiszins_mean) + 0.008 * e[k]
    return r, s, bz


def equity_share(p: Params, to_ret):
    """Default de-risking of the Standarddepot: max 50 % five years and 30 % two years before payout."""
    if not p.glide or to_ret > 5: return 1.0
    return float(np.interp(to_ret, [2, 5], [0.30, 0.50]))


def av_cancel(pot, C, Z, R, base, idx, age, years, p: Params, hb, children=0.0, pv_rate=tax.PV_FULL):
    """Net proceeds if the AV contract is cashed out against the rules ("schädliche Verwendung").

    § 93 (1): repay Zulagen Z and refunds R (no interest). § 22 Nr. 5 S. 3 with S. 2 c and
    § 20 (1) Nr. 6 S. 2: tax the gain over own contributions C at the personal rate, only
    half of it from age 62 and after twelve years.
    """
    gain, taxable = cancellation_gain(pot, C, Z, age, years, p)
    due = (tax.total_tax(base + taxable / idx, p.church, children) - tax.total_tax(base, p.church, children)) * idx
    if hb is not None: due = due + health_levy(hb, gain / idx, pv_rate) * idx
    return pot - Z - R - due             # repayment liabilities can exceed the contract value


def cancellation_gain(pot, own, subsidies, age, years, p):
    gain = np.maximum(pot - subsidies - own, 0)
    return gain, gain * (0.5 if p.half_rule and age >= 62 and years >= 12 else 1.0)


def simulate(p: Params, deterministic=False):
    years = MAX_AGE - p.age + 1
    R_, S_, BZ = draw_markets(p, years, deterministic)
    n = R_.shape[1]
    ages = np.arange(p.age, MAX_AGE + 1)
    ret_year = p.start_year + p.retire_age - p.age
    pkv_ret = tax.pkv_deductible(p.pkv_ret, p.pkv_basic, False, p.stat_pension) if p.health == "pkv" else None
    pkv_work = tax.pkv_deductible(p.pkv_now, p.pkv_basic) if p.health == "pkv" else None
    def working_income(k):
        return tax.zve_working(salary_at(p, k), p.other_income, pkv_work, family_at(p, k)[2])
    z_first = working_income(0)
    later = p.step_after if p.salary_mode == "step" else p.raise_every
    z_later = working_income(later)
    base_zulage = tax.grundzulage(p.own) if p.own >= 120 else 0.0
    to_av = 0.0                            # refund paid into the AV contract at the end of last year;
                                           # it counts towards this year's subsidised contribution

    pot = np.zeros(n); side, solo = Portfolio(n, p), Portfolio(n, p)
    C = Z = R = 0.0                        # own contributions, Zulagen, refunds so far
    shown = dict(own=0.0, zulage=0.0, refund=0.0, refund_av=0.0)   # the same in the output unit
    cash = {k: np.zeros(n) for k in ("av", "etf")}
    keys = ("av_pot", "side_pot", "etf_pot", "av_exit", "side_exit", "etf_exit", "av_cash", "etf_cash", "av_income", "etf_income")
    out = {k: np.zeros((len(ages), n)) for k in keys}
    annuity = np.zeros(n); share_left = np.ones(n)
    refund0 = None
    refund_later = None

    for k, a in enumerate(ages):
        idx = (1 + p.inflation) ** k
        unit = 1.0 if p.nominal else idx                   # divisor for everything that is reported
        working = a < p.retire_age
        subsidy_kids, tax_kids, pv = family_at(p, k)
        own_k = p.own + (to_av if working else 0.0)        # reinvested refunds are own contributions
        zulage = tax.grundzulage(own_k) + tax.kinderzulage(own_k, subsidy_kids)
        z_work = working_income(k)
        side.context(tax_kids, pv); solo.context(tax_kids, pv)
        gig = p.gig if a < p.gig_until else 0.0
        base = z_work if working else tax.zve_retired(p.stat_pension, p.company_pension, p.rent, gig,
                                                      ret_year, p.company_taxable,
                                                      tax.gig_taxable_share(gig, p.gig_type, a), pkv_ret, pv,
                                                      max(a - p.retire_age, 0), p.inflation)
        hb = None
        if not working and p.health == "voluntary":
            hb = 12 * (p.stat_pension + p.company_pension + p.rent + gig)

        # --- state at exact age a, before this year's flows
        phi = share_left                                   # part of contributions/subsidies still in the contract
        cancel_gain, cancel_taxable = cancellation_gain(pot, C * phi, Z * phi, a, k, p)
        if p.mode == "annuity" and a > p.retire_age:
            av_exit = np.zeros(n)                          # capital was handed to the insurer
        else:
            av_exit = av_cancel(pot, C * phi, Z * phi, R * phi, base, idx, a, k, p, hb, tax_kids, pv)
        out["av_pot"][k] = pot / unit; out["side_pot"][k] = side.v / unit; out["etf_pot"][k] = solo.v / unit
        out["av_exit"][k] = av_exit / unit
        out["side_exit"][k] = side.liquidation(base + cancel_taxable / idx, idx,
                                               None if hb is None else hb + cancel_gain / idx) / unit
        out["etf_exit"][k] = solo.liquidation(base, idx, hb) / unit
        out["av_cash"][k] = cash["av"]; out["etf_cash"][k] = cash["etf"]

        if working:
            side.new_year(base, idx, hb); solo.new_year(base, idx, hb)
            if p.harvest: side.do_harvest(base, idx, hb); solo.do_harvest(base, idx, hb)
            contrib = p.own
        else:
            contrib = 0.0
            n_left = p.plan_end - a
            first = a == p.retire_age
            # --- AV payout
            if p.mode == "break":
                pay = np.zeros(n)
                av_net = av_exit if first else np.zeros(n)
                if first:
                    pot = np.zeros(n); share_left = np.zeros(n)
            else:
                pay = np.zeros(n)
                if first:
                    pay = p.lump * pot; pot = pot - pay; share_left = share_left * (1 - p.lump)
                    if p.mode == "annuity":
                        annuity = pot / 1e4 * p.annuity_per_10k * 12; pot = np.zeros(n)
                if p.mode == "annuity":
                    pay = pay + annuity
                elif n_left > 0:
                    f = (p.draw if n_left > 1 else 1.0) / n_left
                    pay = pay + pot * f; pot = pot * (1 - f); share_left = share_left * (1 - f)
                t = (tax.total_tax(base + pay / idx, p.church, tax_kids) - tax.total_tax(base, p.church, tax_kids)) * idx
                t = t + p.tax_shift * pay
                if hb is not None: t = t + health_levy(hb, pay / idx, pv) * idx
                av_net = pay - t
            cancelled_now = p.mode == "break" and first
            base_av = base + (cancel_taxable if cancelled_now else pay) / idx
            # --- ETF withdrawals follow the same rule ...
            def rule(e):
                if p.mode == "break": return e.v
                if n_left <= 0: return np.zeros(n)
                l = p.lump if first else 0.0
                return e.v * (l + (1 - l) * (p.draw if n_left > 1 else 1.0) / n_left)
            hb_av = None if hb is None else hb + (cancel_gain if cancelled_now else pay) / idx
            side.new_year(base_av, idx, hb_av); solo.new_year(base, idx, hb)
            av_net = av_net + side.sell(rule(side), base_av, idx, hb_av)
            # --- ... or pay exactly the same net income as the AV package
            if p.etf_rule == "same_net" and p.mode != "break":
                etf_net = solo.sell_net(av_net, base, idx, hb)
            else:
                etf_net = solo.sell(rule(solo), base, idx, hb)
            if p.harvest: side.do_harvest(base_av, idx, hb_av); solo.do_harvest(base, idx, hb)
            cash["av"] = cash["av"] + av_net / unit; cash["etf"] = cash["etf"] + etf_net / unit
            out["av_income"][k] = av_net / unit; out["etf_income"][k] = etf_net / unit

        # --- one year of growth
        w = equity_share(p, p.retire_age - a)
        g_av = (1 + w * R_[k] + (1 - w) * S_[k]) * (1 - p.cost_av)
        pot = pot * g_av + contrib * np.sqrt(g_av)
        side.grow(R_[k], S_[k], BZ[k], 0.0, w, base if working else base_av, idx, hb if working else hb_av)
        solo.grow(R_[k], S_[k], BZ[k], contrib, w, base, idx, hb)
        if working:
            refund = tax.extra_refund(z_work, own_k, zulage, idx, p.church, tax_kids)
            if refund0 is None: refund0 = refund
            if k == later: refund_later = refund
            pot = pot + zulage
            mid, end = (1.0, 1.0) if p.nominal else (idx * (1 + p.inflation) ** 0.5, idx * (1 + p.inflation))
            to_av = 0.0
            if p.invest_refund:
                if p.refund_target == "av" and a + 1 < p.retire_age:
                    to_av = min(refund, max(1800 - p.own, 0))
                side.add(refund - to_av); pot = pot + to_av
            C += p.own + to_av; Z += zulage; R += refund
            shown["refund_av"] += to_av / end
            shown["own"] += p.own / mid; shown["zulage"] += zulage / end; shown["refund"] += refund / end

    out["av_total"] = out["av_cash"] + out["av_exit"] + out["side_exit"]
    out["etf_total"] = out["etf_cash"] + out["etf_exit"]
    k_ret = p.retire_age - p.age
    gig_ret = p.gig if p.retire_age < p.gig_until else 0.0
    zr = tax.zve_retired(p.stat_pension, p.company_pension, p.rent, gig_ret, ret_year, p.company_taxable,
                         tax.gig_taxable_share(gig_ret, p.gig_type, p.retire_age), pkv_ret, family_at(p, k_ret)[2])
    marg = lambda z, kids: float(tax.total_tax(z + 1000, p.church, kids) - tax.total_tax(z, p.church, kids)) / 1000
    kids0, kids_ret = family_at(p, 0)[1], family_at(p, k_ret)[1]
    # If the salary change falls after retirement, retain the hypothetical refund.
    if refund_later is None:
        refund_later = tax.extra_refund(z_later, p.own, base_zulage + tax.kinderzulage(p.own, family_at(p, later)[0]),
                                       (1 + p.inflation) ** later, p.church, family_at(p, later)[1])
    zulage0 = base_zulage + tax.kinderzulage(p.own, family_at(p, 0)[0])
    ip = p.inflation
    info = dict(zve_work=z_first, refund_later=refund_later, zve_ret=zr, marginal_work=marg(z_first, kids0), marginal_ret=marg(zr, kids_ret), marginal_work_soli=marg(z_first, kids0) - (1 + p.church) * float(tax.income_tax(z_first + 1000) - tax.income_tax(z_first)) / 1000,
                marginal_ret_soli=marg(zr, kids_ret) - (1 + p.church) * float(tax.income_tax(zr + 1000) - tax.income_tax(zr)) / 1000, zulage=zulage0,
                refund=refund0, sum_own=C, sum_zulage=Z, sum_refund=R,
                shown_own=shown["own"], shown_zulage=shown["zulage"], shown_refund=shown["refund"],
                shown_refund_av=shown["refund_av"], ret_year=ret_year,
                price_level_ret=(1 + ip) ** k_ret, vorab_tax=float(np.median(solo.vorab_tax_total)))
    return ages, out, info


def paired_advantage(av, etf):
    """Compare outcomes on each shared path before aggregating any statistics."""
    difference = np.asarray(av) - np.asarray(etf)
    return difference, difference / np.maximum(etf, 1.0)


def comparison_metric(p: Params):
    # A life annuity has no modelled surrender value. Compare paid income, not
    # a liquidation total that would discard its future payment entitlement.
    return "cash" if p.mode == "annuity" else "total"


def advantage(p: Params, at=None):
    """Central-case lead of the AV package at age `at`: (euros, relative)."""
    ages, o, _ = simulate(p, deterministic=True)
    k = min((at or p.plan_end), MAX_AGE) - p.age
    metric = comparison_metric(p)
    a, e = o[f"av_{metric}"][k, 0], o[f"etf_{metric}"][k, 0]
    difference, relative = paired_advantage(a, e)
    return float(difference), float(relative)


def breakeven_cost(p: Params, at=None):
    """AV cost p.a. at which both strategies end level (None = outside 0-4 %)."""
    lo, hi = 0.0, 0.04
    f = lambda c: advantage(replace(p, cost_av=c), at)[0]
    if f(lo) < 0 or f(hi) > 0: return None
    for _ in range(18):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if f(m) > 0 else (lo, m)
    return (lo + hi) / 2


def death_weights(p: Params, ages, b=9.5):
    """Gompertz mortality, conditional on being alive today; last age collects the rest."""
    H = np.exp((ages - p.modal_death) / b); S = np.exp(-(H - H[0]))
    w = np.append(S[:-1] - S[1:], S[-1])
    return S, w
