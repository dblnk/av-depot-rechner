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

The default return calibration uses 56 annual MSCI World gross USD returns from 1970–2025 and an approximate US inflation adjustment. A real-return prior of 4% with 1.5-point uncertainty combines with those observations to give approximately 4.65% real return and 1.25-point uncertainty. With 2% inflation, the nominal median is about 6.7%. The calculation and observations are in [app/calibration.py](app/calibration.py), with historical return data from [MSCI World annual returns][msci-world]. This is a modelling assumption, not a validated forecast for a particular EUR-denominated ETF.

Annual equity volatility defaults to 17%, with fat-tailed shocks. Basiszins starts at 3.2% and drifts around 2.5%. The safer fund has an assumed 2.5% nominal return and 4% volatility. Inflation, market returns and Basiszins are independent. Full distribution details are given below.

When risk reduction is enabled, all three portfolios follow the same annual equity targets and market paths. The model retains 30% equity during payout. Taxable rebalancing realises gains. Transaction spreads and fees beyond the entered annual cost are omitted.

Contributions earn approximately half a year of growth. Subsidies and refunds arrive at year end. Retirement withdrawals occur at year start. Received payouts earn no further investment return in the comparison. Purchasing-power mode deflates each cash flow in its own year.

The comparison assumes the saver follows the selected contribution, refund-investment and withdrawal rules through market downturns. Future legal changes, unplanned withdrawals, changes in family circumstances and insurer-specific decisions are not simulated.

## Simulation method


The calculator simulates 10,000 market paths in yearly steps. AV, refund ETF and self-managed ETF share the same market path in each simulation. When risk reduction is enabled, they also share the same annual equity targets. Taxes on rebalancing can make their balances diverge.

| Quantity | Model |
|---|---|
| Long-run equity return | One log-return draw per path, with a default nominal median of 6.7% and uncertainty of 1.25 percentage points. |
| Annual equity returns | Default volatility 17%, with Student-t shocks using five degrees of freedom and a cutoff at 4.5 standard deviations. Annual shocks are independent. |
| Volatility uncertainty | A path-specific volatility estimate based on 56 observations. |
| Basiszins | Starts at 3.2%, returns towards the editable long-run mean of 2.5%, with persistence 0.85 and annual shocks of 0.8 points. Independent of equities. |
| Safer fund | Assumed nominal median return 2.5% and volatility 4%. |
| Inflation | Constant within each calculation, 2% by default. |
| Taxes, costs, salary and pensions | Determined by the inputs and documented projection assumptions. |
| Longevity | An illustrative Gompertz curve gives survival estimates. Death is not drawn as part of the market simulation. |

The long-run return calibration combines historical MSCI World gross USD returns for 1970–2025 with a real-return prior of 4% and 1.5-point uncertainty. An approximate US inflation adjustment gives the historical real-return estimate. The resulting nominal median is about 6.7% at 2% inflation. Data and formulas are in [app/calibration.py](app/calibration.py).

Sensitivity charts, heatmaps and break-even costs use steady annual returns to isolate changes in assumptions. They omit long-run return uncertainty and annual market volatility. They are deterministic comparisons, not Monte Carlo median forecasts.

## Interpreting comparisons


Each strategy lead is calculated as AV minus ETF within a shared market path, then aggregated. Percentage leads use the ETF outcome from that same path. The headline, tables and lead graph use the median of these paired differences. A displayed lead therefore need not equal the difference between two displayed median balances. Combined AV balances are aggregated from AV plus refund ETF before taking medians.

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
