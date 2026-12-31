from dataclasses import asdict, replace
from pathlib import Path
from typing import Literal
import numpy as np
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator
from . import calibration, tax
from .model import Child, MIN_START_YEAR, Params, current_start_year, simulate, advantage, paired_advantage, comparison_metric, breakeven_cost, death_weights

app = FastAPI(title="AV-Depot vs. ETF")
STATIC = Path(__file__).parent / "static"
D = Params()
# Bump when calculation rules, defaults or the response format change.
CALCULATOR_VERSION = "2026-12-31.1"

class ChildQuery(BaseModel):
    age: int = Field(6, ge=0, le=100)
    eligible_until: int = Field(18, ge=18, le=25)
    subsidy_to_you: bool = True
    tax_share: Literal[0.0, 0.5, 1.0] = 0.5

class Query(BaseModel):
    age: int = Field(D.age, ge=25, le=63)
    start_year: int = Field(default_factory=current_start_year, ge=MIN_START_YEAR, le=2100)
    retire_age: int = Field(D.retire_age, ge=65, le=70)
    gross: float = Field(D.gross, ge=6000, le=500000)
    gross_later: float = Field(D.gross_later, ge=6000, le=500000)
    step_after: int = Field(D.step_after, ge=0, le=45)
    salary_mode: Literal["step", "recurring"] = D.salary_mode
    raise_every: int = Field(D.raise_every, ge=1, le=20)
    raise_percent: float = Field(D.raise_percent, ge=0, le=1)
    has_children: bool = D.has_children
    child_count: int = Field(D.child_count, ge=1, le=10)
    children: list[ChildQuery] = Field(default_factory=lambda: [ChildQuery()])
    other_income: float = Field(D.other_income, ge=0, le=500000)
    stat_pension: float = Field(D.stat_pension, ge=0, le=6000)
    company_pension: float = Field(D.company_pension, ge=0, le=20000)
    rent: float = Field(D.rent, ge=0, le=50000)
    gig: float = Field(D.gig, ge=0, le=50000)
    gig_until: int = Field(D.gig_until, ge=65, le=100)
    gig_type: Literal["self", "employee"] = D.gig_type
    company_taxable: float = Field(D.company_taxable, ge=0, le=1)
    church: Literal[0, 0.08, 0.09] = 0
    health: Literal["pkv", "kvdr", "voluntary"] = D.health
    pkv_now: float = Field(D.pkv_now, ge=0, le=2000)
    pkv_ret: float = Field(D.pkv_ret, ge=0, le=3000)
    pkv_basic: float = Field(D.pkv_basic, ge=0, le=1)
    own: float = Field(D.own, ge=120, le=1800)
    invest_refund: bool = D.invest_refund
    refund_target: Literal["side", "av"] = D.refund_target
    cost_av: float = Field(D.cost_av, ge=0, le=0.04)
    cost_etf: float = Field(D.cost_etf, ge=0, le=0.04)
    glide: bool = D.glide
    allowance: float = Field(D.allowance, ge=0, le=1000)
    harvest: bool = D.harvest
    teilfreistellung: float = Field(D.teilfreistellung, ge=0, le=0.3)
    mode: Literal["plan", "annuity", "break"] = D.mode
    plan_end: int = Field(D.plan_end, ge=85, le=100)
    lump: float = Field(D.lump, ge=0, le=0.3)
    half_rule: bool = D.half_rule
    draw: float = Field(D.draw, ge=0.8, le=1)
    etf_rule: Literal["same_rule", "same_net"] = D.etf_rule
    annuity_per_10k: float = Field(D.annuity_per_10k, ge=15, le=60)
    ret: float = Field(D.ret, ge=-0.02, le=0.15)
    mu_sd: float = Field(D.mu_sd, ge=0, le=0.04)
    vol: float = Field(D.vol, ge=0, le=0.4)
    inflation: float = Field(D.inflation, ge=0, le=0.08)
    nominal: bool = D.nominal
    basiszins_mean: float = Field(D.basiszins_mean, ge=-0.01, le=0.08)
    tax_shift: float = Field(D.tax_shift, ge=-0.1, le=0.2)
    modal_death: float = Field(D.modal_death, ge=70, le=100)

    @model_validator(mode="after")
    def order(self):
        if self.age >= self.retire_age: raise ValueError("age must be below retirement age")
        if len(self.children) != self.child_count: raise ValueError("provide details for each child")
        return self

    def params(self):
        values = self.model_dump()
        values["children"] = tuple(Child(**c) for c in values["children"])
        return Params(**values)

def horizon(p):
    """Age for the headline: end of the payout plan; for annuities the typical age at death."""
    return int(round(max(p.modal_death, p.retire_age + 1))) if p.mode == "annuity" else p.plan_end

def r(a): return np.round(np.asarray(a, float), 4).tolist()

def comparison_stats(av, etf, positive_baseline=False):
    """Medians and bands of paired euro and percentage differences."""
    difference, relative = paired_advantage(av, etf)
    return dict(diff=r(np.percentile(difference, [10, 50, 90], axis=-1)),
                rel=None if positive_baseline and np.any(np.asarray(etf) <= 0)
                else r(np.percentile(relative * 100, [10, 50, 90], axis=-1)))

@app.get("/")
def index(): return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})

@app.get("/de.json")
def german(): return FileResponse(STATIC / "de.json", headers={"Cache-Control": "no-store"})

@app.get("/info.json")
def explanations(): return FileResponse(STATIC / "info.json", headers={"Cache-Control": "no-store"})

@app.get("/reports.js")
def report_files(): return FileResponse(STATIC / "reports.js", media_type="text/javascript", headers={"Cache-Control": "no-store"})

@app.get("/api/defaults")
def defaults(): return dict(params=asdict(replace(D, start_year=current_start_year())), calibration=calibration.posterior(D.inflation), calculator_version=CALCULATOR_VERSION)

@app.post("/api/simulate")
def api_simulate(q: Query):
    p = q.params(); ages, o, info = simulate(p); _, c, _ = simulate(p, deterministic=True)
    series = {}
    for k in ("av_total", "etf_total", "av_income", "etf_income", "av_cash", "etf_cash", "etf_exit", "etf_pot"):
        series[k] = r(np.percentile(o[k], [10, 50, 90], axis=1))
    series["pkg_pot"] = r(np.percentile(o["av_pot"] + o["side_pot"], [10, 50, 90], axis=1))
    series["pkg_exit"] = r(np.percentile(o["av_exit"] + o["side_exit"], [10, 50, 90], axis=1))
    series["av_pot"] = r(np.percentile(o["av_pot"], [10, 50, 90], axis=1))
    series["side_pot"] = r(np.percentile(o["side_pot"], [10, 50, 90], axis=1))
    comparisons = {
        "total": comparison_stats(o["av_total"], o["etf_total"]),
        "balance": comparison_stats(o["av_pot"] + o["side_pot"], o["etf_pot"]),
        "liquidation": comparison_stats(o["av_exit"] + o["side_exit"], o["etf_exit"]),
        "cash": comparison_stats(o["av_cash"], o["etf_cash"]),
    }
    metric = comparison_metric(p)
    d, _ = paired_advantage(o[f"av_{metric}"], o[f"etf_{metric}"])
    series["rel"] = comparisons[metric]["rel"]
    series["diff"] = comparisons[metric]["diff"]; pa = (d > 0).mean(axis=1)
    S, w = death_weights(p, ages); h = horizon(p); k = h - p.age; kr = p.retire_age - p.age
    invested_refunds = info["shown_refund"] if p.invest_refund else 0.0
    comparisons["growth"] = comparison_stats(
        o["av_pot"][kr] + o["side_pot"][kr] - info["shown_own"] - info["shown_zulage"] - invested_refunds,
        o["etf_pot"][kr] - info["shown_own"], positive_baseline=True)
    cd, cr = paired_advantage(c[f"av_{metric}"][k, 0], c[f"etf_{metric}"][k, 0])
    dry = None
    if p.etf_rule == "same_net" and p.mode != "break":
        short = (o["etf_income"] < o["av_income"] - 1)[kr:]
        dry = r(short.any(axis=0).mean())
    info = {a: float(b) for a, b in info.items()}
    total = comparisons[metric]
    return dict(paths=p.paths, ages=ages.tolist(), series=series, comparisons=comparisons, comparison_metric=metric,
                p_ahead=r(pa), survival=r(S), info=info, horizon=h,
                head=dict(diff=total["diff"][1][k], lo=total["diff"][0][k], hi=total["diff"][2][k],
                          rel=total["rel"][1][k] / 100, p=float(pa[k]),
                          central=float(cd), central_rel=float(cr),
                          p_death=float((pa * w).sum()), shortfall=dry))

@app.post("/api/explore")
def api_explore(q: Query):
    p = q.params(); h = horizon(p); f = lambda **k: advantage(replace(p, **k), h)[1]
    base = advantage(p, h); total = p.stat_pension + p.company_pension + p.rent + p.gig
    def scaled(m):
        if total <= 0: return dict(stat_pension=m)
        s = m / total
        return dict(stat_pension=p.stat_pension * s, company_pension=p.company_pension * s, rent=p.rent * s, gig=p.gig * s)
    tests = [
        ("AV-Depot costs per year", ("1.0 %", dict(cost_av=0.010)), ("same as ETF", dict(cost_av=p.cost_etf))),
        ("Tax refund", ("spent", dict(invest_refund=False)), ("invested", dict(invest_refund=True))),
        ("Retirement income", ("+25 %", scaled(total * 1.25)), ("−50 %", scaled(total * 0.5))),
        ("Equity share in all portfolios", ("same shift in all portfolios", dict(glide=True)), ("100 % equity", dict(glide=False))),
        ("Health insurance", ("private", dict(health="pkv")), ("statutory", dict(health="kvdr"))),
        ("Equity return", ("3 %", dict(ret=0.03)), ("9 %", dict(ret=0.09))),
        ("Allowance left for the ETF depot", ("€1,000", dict(allowance=1000)), ("€0", dict(allowance=0))),
        ("Tax on AV payouts (future law)", ("+5 points", dict(tax_shift=p.tax_shift + 0.05)), ("−5 points", dict(tax_shift=p.tax_shift - 0.05))),
        ("30 % fund exemption (future law)", ("kept", dict(teilfreistellung=0.3)), ("abolished", dict(teilfreistellung=0.0))),
        ("Inflation at same real return", ("0 %", dict(inflation=0.0, ret=(1 + p.ret) / (1 + p.inflation) - 1)),
         ("4 %", dict(inflation=0.04, ret=(1 + p.ret) / (1 + p.inflation) * 1.04 - 1))),
    ]
    if p.gig > 0:
        tests.append(("Side job in retirement", ("self-employed", dict(gig_type="self")), ("employee", dict(gig_type="employee"))))
    if p.health == "pkv":
        tests.append(("Private premium in retirement", ("€400", dict(pkv_ret=400)), ("€1,100", dict(pkv_ret=1100))))
    sens = [dict(name=n, a=dict(label=a[0], v=float(f(**a[1]))), b=dict(label=b[0], v=float(f(**b[1])))) for n, a, b in tests]
    sens.sort(key=lambda s: -max(abs(s["a"]["v"] - base[1]), abs(s["b"]["v"] - base[1])))
    gross = [25000, 40000, 55000, 70000, 91000, 120000, 160000]
    inc = [1500, 2500, 3500, 4500, 5700, 8000]
    # employees below the compulsory-insurance threshold are in the statutory scheme
    hi = lambda g: "kvdr" if p.health == "pkv" and g < tax.JAEG else p.health
    g1 = [[float(f(gross=g, gross_later=g * p.gross_later / p.gross, health=hi(g), **scaled(m))) for g in gross] for m in inc]
    ages = [a for a in (25, 30, 35, 38, 45, 50, 55, 60) if a < p.retire_age]
    costs = [0.002, 0.0035, 0.005, 0.0075, 0.010, 0.015]
    g2 = [[float(f(age=a, cost_av=c)) for a in ages] for c in costs]
    modes = {m: float(advantage(replace(p, mode=m), h)[0]) for m in ("plan", "break", "annuity")}
    be = breakeven_cost(p, h)
    return dict(base=float(base[1]), breakeven=be, sens=sens, modes=modes, horizon=h,
                grid_income=dict(x=gross, y=inc, v=g1), grid_age=dict(x=ages, y=costs, v=g2))
