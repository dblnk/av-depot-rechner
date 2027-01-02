# Rules and assumptions

This document describes the rules and assumptions implemented by the calculator. The legal and tax baseline is **18 December 2026**: the AV reform applies to new products from 2027, while income tax and social insurance use the model’s 2026 baseline. The projection assumes inflation-linked tax brackets and constant rules over the investment period.

The simulation method and interpretation of results are described below. Tax formulas are in [app/tax.py](app/tax.py), and portfolio cash flows are in [app/model.py](app/model.py).

## Legal framework and tax baseline

The [federal government’s reform overview][reform-overview] records Bundestag approval of the AV reform on 27 March 2026, Bundesrat approval on 8 May 2026 and entry into force in late May. New products are available from 1 January 2027.

The model uses the annual income-tax tariff in [§ 32a EStG][estg-32a] for 2026. The separate general income-tax reform for 2027 is not incorporated. The [BMF letter of 4 December 2026][payroll-transition] describes that legislative procedure as ongoing and provides transitional payroll-withholding arrangements. Those arrangements do not establish a final annual income-tax tariff for 2027.

The calculator projects retirement outcomes under these assumptions. It does not reconstruct a complete tax return or payroll calculation for each future calendar year.

## AV contributions, subsidies and payouts

| Topic | Rule used by the model | Source |
|---|---|---|
| Basic subsidy | 50% of the first €360 contributed each year, then 25% of the next €1,440. Maximum €540 on an own contribution of €1,800. Minimum annual contribution €120. | [BMF reform FAQ][bmf-reform], [BaFin overview][bafin] |
| Child subsidy | €1 per contributed euro per eligible child, capped at €300 per child and year. The child must be assigned to this contract. | [BMF reform FAQ][bmf-reform] |
| Additional tax refund | Up to €1,800 own contribution plus the actual subsidy entitlement is deductible. Only the income-tax saving above the subsidy entitlement is refunded. Without child subsidies, the maximum deduction is €2,340. When the deduction applies, income tax is increased by the subsidy entitlement, so Soli and church tax are calculated on the reduced tax plus the subsidy. | [BMF reform FAQ][bmf-reform], [§ 10a EStG][estg-10a], [§ 2 EStG][estg-2] |
| Accumulation taxation | Investment gains and income inside the AV contract are not taxed during accumulation. | [BMF reform FAQ][bmf-reform] |
| Payout taxation | Benefits attributable to subsidised contributions, including investment returns and subsidies, are taxed in full at the personal income-tax rate. The calculator limits contributions to the subsidised range. | [BMF reform FAQ][bmf-reform] |
| Payout timing | Standard payout-start range 65–70. A finite plan runs until at least age 85. A lifelong annuity is an alternative. Up to 30% of capital can be paid as an initial lump sum. | [BMF reform FAQ][bmf-reform], [BaFin overview][bafin] |
| Finite-plan withdrawals | Payments are reset at least every three years using at least 80% of remaining capital divided by remaining months. The model recalculates annually in yearly steps and pays the entire remainder in the final year. | [Bundesrat document 206/26][reform-text] |
| Standarddepot costs | Effective annual costs during accumulation are capped at 1.0%. The free-choice AV depot has no equivalent cap. | [BMF reform FAQ][bmf-reform], [BaFin overview][bafin] |
| Standarddepot risk reduction | Default maximum exposure to the riskier fund is 50% five years before payout and 30% from two years before payout. Savers can request different allocations. | [Bundesrat document 206/26][reform-text] |

The subsidy and additional tax refund are separate cash flows. The subsidy enters the AV contract. If refund reinvestment is enabled, the refund enters an ordinary ETF portfolio by default. Alternatively, a refund received at the end of a year is paid into the AV contract as an extra own contribution counted towards the next year’s €1,800 subsidised limit; it earns subsidy and deduction itself and is repayable on cancellation like other support. The remainder, and the refund for the final working year, go to the ETF portfolio. Otherwise, it is excluded from the retirement wealth and payouts shown by the calculator.

The available contribution range is €120–€1,800 per year. Contributions above the subsidised limit, transfers from existing Riester contracts, indirect spouse eligibility and the under-25 starter bonus are outside the model’s scope.

## ETF taxation

| Topic | Treatment | Source |
|---|---|---|
| Equity-fund exemption | 30% of equity-fund gains are tax-free by default. The percentage is adjustable. The bond fund has no equity-fund exemption. | [§ 20 InvStG][invstg-20] |
| Advance fund tax | The Vorabpauschale uses 70% of the Basiszins and the opening fund value, subject to the annual-gain cap and a contribution-timing approximation. It reduces the gain taxable on a later sale. | [§ 18 InvStG][invstg-18], [§ 19 InvStG][invstg-19] |
| Starting Basiszins | 3.20%, the published 2026 rate. Later values follow the model’s stochastic process. | [BMF letter of 13 January 2026][basiszins] |
| Capital-gains tax | 25% plus 5.5% solidarity surcharge on that tax, or 26.375% without church tax. The lower personal-rate comparison is applied where relevant. | [§ 32d EStG][estg-32d] |
| Capital-income allowance | Up to €1,000 per year. The input specifies how much remains available for the modelled portfolio. | [§ 20(9) EStG][estg-20] |

Taxable sales fund tax payments and may themselves realise taxable gains. Equity and bond holdings share the portfolio’s allowance and loss balance. The model uses average acquisition cost rather than FIFO. Same-year losses can offset later gains, but do not generate a retrospective refund of tax already paid earlier in that model year.

## Income tax, pensions and children

| Topic | Treatment | Source |
|---|---|---|
| Income-tax tariff | 2026 coefficients and boundaries, including the €12,348 basic allowance. Taxable income is rounded down to whole euros. Final tax retains fractional euros rather than applying the statutory final whole-euro rounding. | [§ 32a EStG][estg-32a] |
| Solidarity surcharge | €20,350 income-tax threshold for single assessment, 11.9% phase-in and 5.5% maximum rate. | [§ 3 SolzG][solzg-3], [§ 4 SolzG][solzg-4] |
| Statutory pension | Taxable share starts at 84% for a 2026 retirement cohort, increasing by 0.5 percentage points per cohort until 100% in 2058. | [§ 22 EStG][estg-22] |
| Pension exemption | The nominal tax-free euro amount is fixed after retirement. Ordinary pension increases do not increase it. The model assumes a full retirement year and bases the exemption on that year’s annual pension. | [§ 22 EStG][estg-22] |
| Child-tax comparison | Combined 2026 allowance €9,756 per child and Kindergeld €259/month, multiplied by the parent’s entered share. Income tax uses the more favourable treatment. Soli and church-tax bases use child allowances regardless of that choice. | [BMF 2026 tax changes][tax-changes], [§ 31 EStG][estg-31], [§ 51a EStG][estg-51a], [§ 3 SolzG][solzg-3] |
| Retirement employment | The model applies the €2,000/month Aktivrente exemption to regular employee wages from age 67. Self-employment and mini-jobs are excluded. | [BMF Aktivrente FAQ][aktivrente] |

Children have individual starting ages, eligibility end ages, subsidy assignments and allowance shares. Eligibility is approximated in whole years. Subsidies and child-tax allowances stop at the entered eligibility end. Parent status for care insurance remains. Future births, disability-related eligibility extensions, single-parent relief, childcare deductions and joint taxation are not modelled.

## Health and care insurance

The social-insurance baseline is 2026. It includes annual contribution ceilings of €101,400 for pensions and €69,750 for health insurance, and a €77,400 employee compulsory-insurance threshold. Sources: [2026 social-insurance regulation][sv-regulation] and [2026 contribution tables][sv-tables].

The statutory health contribution used in the model is 17.05%, including the additional contribution. This is a model rate, not a forecast for every insurer. Care insurance uses 4.2% for childless people and 3.6% for parents, with 0.25-percentage-point discounts for the second through fifth child under 25. The employer care share is 1.8%. Saxony-specific rules are excluded. Source: [BMG care-insurance financing guidance][care-insurance].

For compulsory KVdR members, the model charges no health or care contributions on private AV benefits or ETF gains. Voluntary statutory membership uses an approximation for contributions on additional income and the contribution ceiling. Company pensions use a 2026 health-insurance allowance of €197.75/month. Sources: [BMF reform FAQ][bmf-reform] and [2026 contribution tables][sv-tables].

Private premiums are explicit inputs. The deductible portion is approximated as basic-cover premiums minus the tax-free employer or pension-insurer subsidy. The employer subsidy is capped at €613.22/month in the 2026 model baseline. The pension-insurer subsidy is modelled as 8.75% of statutory pension, capped at half the premium. The treatment of deductible cover and subsidies follows [§ 10 EStG][estg-10] and the [private-pensioner insurance overview][pkv-pensioners]. Actual deductible cover depends on the insurer’s certificate.

## Cancellation and annuities

Cash cancellation of an AV contract depends on its terms, including during payout. The hypothetical liquidation view assumes it is allowed. It deducts subsidy and extra-refund repayments and the applicable tax. It is neither a promise of access to the money nor an inheritance valuation. Repayment liabilities can exceed the remaining contract value. Source: [§ 93 EStG][estg-93].

The optional half-gain treatment applies from age 62 after at least twelve contract years. Its basis is § 22 No. 5 sentence 3 together with sentence 2(c), § 20(1) No. 6 sentence 2 and § 52(28) EStG. Subsidies and additional refunds remain repayable. The setting is off by default for a conservative scenario. Sources: [§ 22][estg-22], [§ 20][estg-20] and [§ 52 EStG][estg-52]. Cancellation losses do not create income-tax credits in the model.

A lifelong annuity converts the remaining AV capital into payments using the entered annuity factor. It continues beyond the finite ETF payout end. Future annuity payments have no modelled cash surrender value. Survivor benefits, escalation and insurer solvency are outside the model.

## Default example and projection assumptions

| Input | Default |
|---|---|
| Entry and payout ages | Start at 35, payouts from 67, finite plan ending at 85. |
| First contribution year | Current calendar year, with a minimum of 2027. |
| Own contribution | €1,800/year, fixed in nominal euros. |
| Salary | €54,000 gross/year including bonuses, rounded from the [Destatis 2025 full-time median of €54,066](https://www.destatis.de/DE/Presse/Pressemitteilungen/2026/04/PD26_113_621.html), published 1 April 2026. This is a historical benchmark, not a projection to the contribution start year. Recurring nominal raises of 10% every five years; an editable assumption, not a statistical forecast. At 2% annual inflation, this roughly maintains purchasing power, without additional real growth from career progression. |
| Monthly retirement income | Statutory pension €2,000, company pension €500, rental surplus €0 and no side income by default. All are inputs in today’s purchasing power. |
| Health insurance | Statutory (KVdR) by default. PKV inputs only apply when private insurance is selected: €1,000/month during employment and €400/month in retirement, with an illustrative 80% basic-cover share before subsidies, used for both periods. The actual share depends on the insurer’s certificate. Future premium increases above inflation are excluded. |
| Annual portfolio costs | 0.2% for AV, refund ETF and self-managed ETF. This is an illustrative cost assumption, not a provider quote. |
| Available ETF allowance | €500/year. |
| Inflation | Constant 2%/year. |
| Longevity | Illustrative Gompertz curve with a modal death age of 88. This is not an official cohort life table. |

In one-step salary mode, general pay adjustments match inflation before and after the step. Recurring-raise mode instead applies the entered nominal percentage every chosen number of years, without an extra inflation adjustment. Pension estimates are independent inputs and do not change automatically with salary.

Gross pensions and tax brackets follow inflation in the projection. The statutory pension’s exempt nominal amount remains fixed. Own contributions, AV subsidies and the capital-income allowance remain nominal. Child allowances and Kindergeld used in the tax comparison follow the general tax-indexing convention.

The default equity assumptions are a 6.7% median underlying annual return, 1.25 points of variation between simulated futures, and 17% yearly fluctuations within each future. These are two separate sources of variation: futures can have persistently stronger or weaker growth, and each future also has random good and bad years. The simulation section below explains how they fit together and where the defaults come from.

Basiszins starts at 3.2% and moves around a long-run level of 2.5%. The safer fund has an assumed 2.5% median annual return and 4% yearly fluctuations. Its yearly returns and changes in Basiszins are drawn independently of equity returns and of each other. Inflation is a fixed input, 2% by default.

When risk reduction is enabled, all three portfolios follow the same annual equity targets and market paths. The model retains 30% equity during payout. Taxable rebalancing realises gains. Transaction spreads and fees beyond the entered annual cost are omitted.

Contributions earn approximately half a year of growth. Subsidies and refunds arrive at year end. Retirement withdrawals occur at year start. Received payouts earn no further investment return in the comparison. Purchasing-power mode deflates each cash flow in its own year.

The comparison assumes the saver follows the selected contribution, refund-investment and withdrawal rules through market downturns. Future legal changes, unplanned withdrawals, changes in family circumstances and insurer-specific decisions are not simulated.

## Simulation method

The calculator creates 10,000 possible futures, one year at a time. A future is one complete sequence of market returns, also called a simulation path. Within each future, the AV-Depot, refund ETF and self-managed ETF experience the same markets, so the comparison reflects their different costs, taxes and payment rules.

### How equity returns are generated

The three equity settings work in this order:

1. **Set the centre: “Equity return per year, median”.** The default is 6.7% a year, including dividends, before costs and inflation. This sets the middle of the underlying returns used across futures: higher and lower underlying returns are equally likely.
2. **Draw one underlying return for each future: “Long-run return: variation between simulated futures”.** Some futures get persistently stronger growth, others weaker. With the defaults of 6.7% and ±1.25 points, about 68% of the underlying returns drawn lie between 5.4% and 8.0%. Each future keeps its underlying return for the whole simulation. This is the centre around which its yearly returns fluctuate, rather than its realised average over a finite period.
3. **Choose the strength of the yearly swings for each future.** “Yearly return fluctuations within each future” defaults to 17%. The model also allows for uncertainty about this strength: it draws a fluctuation strength once per future, using the 56 historical observations described below. This strength stays fixed within that future.
4. **Draw a fresh market movement each year.** These independent yearly movements produce good and bad years around that future’s underlying return. The model allows more unusually large movements than a bell curve would, with a cutoff for the most extreme movements. These yearly draws create different sequences even for futures with the same underlying return and fluctuation strength.

Setting variation between futures to zero gives all futures the same underlying return, while yearly swings remain. Setting yearly fluctuations to zero gives each future its own constant annual return, while underlying returns can still differ between futures. Setting both to zero gives all futures the selected median return every year.

The 68% example describes the **underlying returns drawn at the start**, not the range of individual yearly returns or the range of final portfolio values.

### Other variables and portfolio calculations

| Variable | How it is modelled |
|---|---|
| Safer fund | Each year gets a new random return, with a median of 2.5% and fluctuation strength of 4%. There is no additional draw of a different underlying return or fluctuation strength for each future. |
| Basiszins | Starts at 3.2%. Each year it moves partway back towards the editable long-run level, 2.5% by default, plus a new random movement. It is drawn independently of equity and safer-fund returns. |
| Inflation | Stays fixed within the calculation, at 2% by default. It is not drawn randomly. |
| Taxes, costs, salary and pensions | Follow the inputs and the projection assumptions described above. They are not drawn randomly. |
| Life expectancy | A mathematical survival curve gives the chance of reaching each age. The model does not draw an age at death for each simulated market future. |

When risk reduction is enabled, all three portfolios use the same annual equity targets within each future. Taxes on rebalancing can make their balances diverge.

### Distribution details

These formulas specify the steps above. A **log return** is `ln(1 + return)`: for example, a 6.7% return becomes `ln(1.067)`. The model adds the underlying growth and yearly movement on this scale, then converts back to an ordinary percentage return.

- **Underlying equity return:** once per future, draw `mu = ln(1 + ret) + mu_sd × Z`, where `Z` follows a standard normal distribution (a bell curve with mean zero and standard deviation one). The defaults are `ret = 0.067` and `mu_sd = 0.0125`. The central 68% range is approximately `exp(ln(1.067) ± 0.0125) − 1`, or 5.4%–8.0%. The displayed ± points setting is applied on the log-return scale, so this range is slightly asymmetric in ordinary percentage returns.
- **Equity fluctuation strength:** once per future, draw `sig = vol × sqrt(55 / Q)`, where `Q` follows a chi-squared distribution with 55 degrees of freedom. The default `vol` is `0.17`; 55 is the number of historical observations minus one.
- **Yearly equity movement:** independently each year, draw `z` from a Student-t distribution with five degrees of freedom, multiply by `sqrt(3/5)` to give unit variance before clipping, and clip to the range −4.5 to +4.5. The annual equity return is `exp(mu + sig × z) − 1`.
- **Safer fund:** each annual return is `exp(ln(1 + safe_ret) + safe_vol × Z) − 1`, with fresh independent normal draws and defaults `safe_ret = 0.025` and `safe_vol = 0.04`.
- **Basiszins:** the next value is `mean + 0.85 × (current − mean) + 0.008 × Z`, with a fresh independent normal draw each year. The initial value is 0.032 and the default mean is 0.025.
- **Survival estimates:** an illustrative Gompertz survival curve uses a default most likely age at death of 88. This is not an official cohort life table.

The random draws for the underlying equity return, equity fluctuation strength, annual equity movements, safer-fund returns and Basiszins movements are independent. Equity returns within a future share its underlying return and fluctuation strength; only the annual movements are drawn afresh.

### Where the equity defaults come from

The calibration combines 56 annual MSCI World gross USD returns from 1970–2025 with a starting assumption of 4% real log return and a standard deviation of 1.5 points. This starting assumption is called a prior. Historical log returns are adjusted by an approximate US inflation rate, then combined with the prior according to their estimated precision. The result corresponds to about 4.65% annual return after inflation. Adding 2% inflation gives a nominal median of about 6.7%. The estimated uncertainty on the log-return scale is about 1.25 points.

The calculator uses rounded defaults; changing the inflation input does not automatically recalibrate the equity-return input. Data and formulas are in [app/calibration.py](app/calibration.py), with historical data from [MSCI World annual returns][msci-world]. This is a modelling assumption, not a validated forecast for a particular EUR-denominated ETF.

### Simplified calculations in the comparison charts

Sensitivity charts, heatmaps and break-even costs use the selected median return every year. They leave out both variation in underlying returns between futures and yearly market swings, so that the effect of changing one assumption is easier to see. Their starting result can therefore differ from the median result of the main simulation.

## Interpreting comparisons

The calculator first compares the strategies **within each future**: it subtracts the self-managed ETF result from the AV combo result. It then sorts these 10,000 differences and reports their middle value, the median, in the headline, tables and lead graph. Percentage leads also compare results from the same future.

Each displayed portfolio balance has its own median. Subtracting two displayed median balances can therefore give a different number from the displayed median lead: the middle result need not come from the same future. For the AV combo, the model adds the AV-Depot and refund ETF balances within each future before finding the median.

For payout plans, total after-tax value is cumulative net payouts plus hypothetical liquidation value of any remaining portfolios. Received payouts earn no further investment return. A plan using the same withdrawal rule for all portfolios pays out all remaining capital by the selected end age.

Annuity comparisons use cumulative net payouts through the selected comparison age. Future annuity payments have no modelled cash surrender value. A comparison through a fixed age does not value the entire lifetime insurance benefit.

A growth-percentage comparison is omitted when the ETF-growth denominator is non-positive on any simulated path.

[bmf-reform]: https://www.bundesfinanzministerium.de/Content/DE/FAQ/reform-der-privaten-altersvorsorge.html
[bafin]: https://bafin.de/DE/verbraucherinnen-verbraucher/themen-finanzprodukte/altersvorsorge/altersvorsorge_depot/altersvorsorge_depot.html
[reform-overview]: https://www.bundesregierung.de/breg-de/aktuelles/reform-private-altersvorsorge-2400072
[reform-text]: https://dserver.bundestag.de/brd/2026/0206-26.pdf
[payroll-transition]: https://www.bundesfinanzministerium.de/Content/DE/Downloads/Steuern/Steuerarten/Lohnsteuer/Programmablaufplan/2026-12-04-berechnung-ermittlung-LSt-ab-Januar-2027.pdf?__blob=publicationFile&v=3
[basiszins]: https://www.bundesfinanzministerium.de/Content/DE/Downloads/BMF_Schreiben/Steuerarten/Investmentsteuer/2026-01-13-basiszins-berechnung-vorabpauschale.pdf?__blob=publicationFile&v=4
[estg-2]: https://www.gesetze-im-internet.de/estg/__2.html
[estg-10]: https://www.gesetze-im-internet.de/estg/__10.html
[estg-10a]: https://www.gesetze-im-internet.de/estg/__10a.html
[estg-20]: https://www.gesetze-im-internet.de/estg/__20.html
[estg-22]: https://www.gesetze-im-internet.de/estg/__22.html
[estg-31]: https://www.gesetze-im-internet.de/estg/__31.html
[estg-32a]: https://www.gesetze-im-internet.de/estg/__32a.html
[estg-32d]: https://www.gesetze-im-internet.de/estg/__32d.html
[estg-51a]: https://www.gesetze-im-internet.de/estg/__51a.html
[estg-52]: https://www.gesetze-im-internet.de/estg/__52.html
[estg-93]: https://www.gesetze-im-internet.de/estg/__93.html
[invstg-18]: https://www.gesetze-im-internet.de/invstg_2018/__18.html
[invstg-19]: https://www.gesetze-im-internet.de/invstg_2018/__19.html
[invstg-20]: https://www.gesetze-im-internet.de/invstg_2018/__20.html
[solzg-3]: https://www.gesetze-im-internet.de/solzg_1995/__3.html
[solzg-4]: https://www.gesetze-im-internet.de/solzg_1995/__4.html
[tax-changes]: https://www.bundesfinanzministerium.de/Monatsberichte/Ausgabe/2026/02/Inhalte/Kapitel-2-Analysen/2-5-wichtigste-steuerliche-aenderungen-2026.html
[aktivrente]: https://www.bundesfinanzministerium.de/Content/DE/FAQ/FAQ-zur-Aktivrente.html
[sv-regulation]: https://www.gesetze-im-internet.de/svbezgrv_2026/
[sv-tables]: https://www.haufe.de/id/beitrag/anhang-6-werte-zur-sozialversicherung-HI7472851.html
[care-insurance]: https://www.bundesgesundheitsministerium.de/themen/pflege/online-ratgeber-pflege/die-pflegeversicherung/finanzierung
[pkv-pensioners]: https://www.finanztip.de/pkv/pkv-rentner/
[msci-world]: https://en.wikipedia.org/wiki/MSCI_World#Annual_returns
