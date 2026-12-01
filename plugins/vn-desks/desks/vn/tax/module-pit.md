---
status: active
tags: [tax, vietnam, vn-tax-desk]
shared-version: 0.1.0
imported: 2026-12-01
---
# VN Tax Desk: module TNCN (thuế thu nhập cá nhân)

Part of the VN Tax Desk ([law-register](law-register.md) §6, [verification log](verification-log.md)). Other modules: [GTGT](module-vat.md), [other taxes](module-other-taxes.md). Research by `tax-researcher`, 2026-11-27 (pass 7). **V** = official text read (pass 8, 2026-11-27: Công báo PDFs of VBHN 112 [📜](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-112-vbhn-vpqh-469595.htm) and NĐ 253/2026 [📜](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-253-2026-nd-cp-469959.htm) read in full, then deleted); **V-** = government site; **U** = secondary only, so do not state it as fact. Approved as desk standard 2026-11-27. All amounts in examples are synthetic.

## 0. Which law applies (check first)
| Period | Law | Status |
|---|---|---|
| Tax period 2025 and earlier | Luật Thuế TNCN 04/2007/QH12 as amended (26/2012, 71/2014); NĐ 65/2013; TT 111/2013 | U |
| From 1/7/2026; **salary and business income of residents from tax period 2026** | **Luật 109/2025/QH15** (Điều 29), amended by Luật 09/2026/QH16 (Điều 7 k1 from 1/1/2026); consolidated **VBHN 112/VBHN-VPQH** (Công báo số 302, 2/6/2026) | **V** [📜 xdcs](https://xaydungchinhsach.chinhphu.vn/luat-thue-thu-nhap-ca-nhan-119260623093630882.htm) · [🔎 luatvietnam](https://luatvietnam.vn/thue/van-ban-hop-nhat-112-vbhn-vpqh-2026-luat-thue-thu-nhap-ca-nhan-435386-d5.html) |
| Decree | **NĐ 253/2026/NĐ-CP** (Công báo số 402, 16/7/2026), replaces NĐ 65/2013 (Điều 69 k2); salary and business rules from tax period 2026, meal allowance rule (Điều 8 k2 g) from 1/7/2026 (Điều 69 k1) | **V** [📜 Công báo](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-253-2026-nd-cp-469959.htm) |
| Circular | **TT 87/2026/TT-BTC**, replaces TT 111/2013 | V- [📜 vanban](https://vanban.chinhphu.vn/?pageid=27160&docid=218772) |
| Households / individual business | **NĐ 68/2026** as amended by **NĐ 141/2026** (threshold 1bn); forms TT 18/2026 (VBHN 24/2026) | V- [📜 NĐ 141](https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-dinh-so-141-2026-nd-cp-nang-nguong-doanh-thu-khong-phai-chiu-thue-len-1-ty-dong-119260504154326455.htm) |
| Filing, deadlines | Luật 108/2025 + **NĐ 252/2026** + TT 89/2026 | V- |
| ⚠️ **From 1/1/2027** | Amending law passed **20/11/2026** (CIT, non-agri land tax, PIT; number not yet found; not yet in Công báo): % method cap 3bn → **10bn** from tax period 2027; PIT exemption for businesses supplying meals to schools and clinics | V- [📜 xdcs](https://xaydungchinhsach.chinhphu.vn/thong-qua-luat-sua-doi-bo-sung-mot-so-dieu-cua-luat-thue-thu-nhap-doanh-nghiep-luat-thue-su-dung-dat-phi-nong-nghiep-luat-thue-thu-nhap-ca-nhan-119261120172604828.htm) · **not in force on 27/11/2026** |

## 1. Intake questions
1. Who is the individual: Vietnamese or foreign; days in Vietnam this calendar year; registered home or lease in VN? → resident or not (§2).
2. What kind of income (§3), who pays it, and when (payment date sets the period)?
3. Salary: labour contract length (≥ 3 months or not), gross or net, insurance paid, number of dependants, overtime hours.
4. Business: annual revenue, sector, method used (% of revenue or income), e-invoice in use?
5. Capital, property, royalties, gifts: price, cost basis, contract value, relationship of the parties.
6. Any exemption or cut claimed (startup expert, family transfer, only home, 30% cut 2026–2027)?
7. Is this for internal use or for a client? (Client output needs the disclaimer.)

## 2. Resident or non-resident
- **Resident:** present **183 days or more** in a calendar year **or in 12 consecutive months from the first day in VN**, or has a **regular residence** in VN (registered permanent residence or a fixed-term lease). Luật 109/2025 Điều 2 k2 a, b (**V**). Everyone else is non-resident (k3).
- **Non-resident salary:** flat **20%** on pay for work in VN, wherever paid. Luật Điều 21; NĐ 253 Điều 64 k1 (**V**).
- Corridor: a treaty may change the answer (tie-breaker, 183-day employment rule). Singapore side → `sg-tax-desk`.

## 3. Rates by income type (residents unless marked)
| Income | Base and rate | Citation | Status |
|---|---|---|---|
| Salary, wages | Progressive, monthly: ≤ 10m **5%**; 10–30m **10%**; 30–60m **20%**; 60–100m **30%**; > 100m **35%** | Luật 109/2025 Điều 9 | **V** |
| Business (household, individual) | No PIT up to **1bn** revenue/year. Above: **% of the revenue above 1bn** if ≤ 3bn (choice, Điều 7 k3 a): goods 0.5%; production, transport, goods-linked services, construction with materials 1.5%; services, construction without materials 2%; leasing, insurance/lottery/MLM agents 5%; digital content 5%; other 1%; property lease (not accommodation) 5%. Or **income method**: 15% (≤ 3bn) / 17% (3–50bn) / 20% (> 50bn); compulsory above 3bn | Luật Điều 7 k1–k4; NĐ 68/2026 as amended by NĐ 141/2026 | **V** (law) / V- (decree) |
| Capital investment (dividends, interest) | **5%** of income | Luật Điều 12; NĐ 253 Điều 52 | **V** |
| Capital transfer | **20% of gain** per transfer; **2% of price** if cost cannot be determined; securities **0.1% of price** | Luật Điều 13 k1, k2 (non-residents Điều 23) | **V** |
| Real estate transfer | **2% of price** | Luật Điều 14 k1 (non-residents Điều 24) | **V** |
| Prizes | **10%** on the part above **20m** per prize | Luật Điều 15 (non-residents Điều 26) | **V** |
| Royalties | **5%** on the part above **20m** per contract | Luật Điều 16 (non-residents Điều 25) | **V** |
| Franchise | **5%** on the part above **20m** per contract (the 10% on one secondary site is wrong) | Luật Điều 17 | **V** |
| Inheritance, gifts | **10%** on the part above **20m** | Luật Điều 18 (non-residents Điều 26) | **V** |
| Other income: **.vn domain names, GHG emission reductions and carbon credits, auctioned licence plates** | **5%** on the part above **20m** per transaction | Luật Điều 3 k10 a–c; Điều 19 k1 | **V** |
| Other income: **digital assets** (tài sản số), **gold bars** | **0.1% of the sale price** per transfer; gold bars: Government sets threshold and start date (decision **not found**, so collection may not have started) | Luật Điều 3 k10 d, đ; Điều 19 k2 | **V** (rate) / U (gold start) |

Income groups: Luật Điều 3 k1–k10 (**V**) [📜](https://xaydungchinhsach.chinhphu.vn/quy-dinh-thu-nhap-chiu-thue-thu-nhap-ca-nhan-119260327062624382.htm).

## 4. Salary: step-by-step calculation (resident)
```
Taxable salary  = gross salary and taxable allowances − exempt items (overtime/night premium within labour-law limits)
Assessable      = taxable salary − compulsory insurance (BHXH, BHYT, BHTN employee share)
                  − family deduction (15.5m self + 6.2m × dependants per month)
                  − voluntary pension / life insurance (max 3m/month in total)
                  − donations to licensed charity / study-promotion funds
PIT (month)     = progressive table (§3) on assessable income
```
| Input | Rule | Citation | Status |
|---|---|---|---|
| Overtime, night-shift premium | Exempt only within labour-law limits; excess is taxable | Luật Điều 4 k8; NĐ 253 Điều 26 k1, k3 (employer keeps a list of night/overtime hours and pay) | **V** |
| Insurance | Deducted before tax | Luật Điều 8 k2 | V- |
| Family deduction | 15.5m/month (186m/year) self, 6.2m/month per dependant; each dependant counted once, for one taxpayer | Luật Điều 10 k1, k3 | **V** |
| Voluntary pension, life insurance | Deductible up to **3m/month in total** (employer + employee contributions) | NĐ 253 Điều 46 k2 a | **V** |
| Dependants | Children < 18; adult children disabled or unable to work (≥ 81% loss), students; spouse, parents, in-laws directly supported; income cap **3m/month average** | NĐ 253 Điều 47 k2 a, k4; TT 87/2026 Điều 3 | **V** (decree) / V- (3m cap) |
| Donations | Licensed, not-for-profit charity, humanitarian, study-promotion funds | Luật Điều 11 k1 | V- |
| 30% PIT cut 2026–2027 | **Business income only** (revenue ≤ 10bn), **not salary** | NQ 43/2026 Điều 1 k1; NĐ 398/2026 Điều 2 | V / V- |

**Synthetic example (resident, 2026, 1 dependant, gross 40m, insurance 4.2m):** assessable = 40 − 4.2 − 15.5 − 6.2 = 14.1m → 10 × 5% + 4.1 × 10% = 0.5 + 0.41 = **0.91m/month**. Inputs are placeholders; recompute with the real numbers and the V-checked table.

## 5. Withholding and non-employees
- **10%** withheld before payment to a person with **no labour contract or one under 3 months**, for payments of **5m or more**; below 5m only if the person asks. Year-end list to the tax office. NĐ 253/2026 Điều 50 k2 (**V**) [📜](https://xaydungchinhsach.chinhphu.vn/quy-dinh-moi-ve-khau-tru-thue-thu-nhap-ca-nhan-119260703150410707.htm).
- **Commitment (cam kết)** to skip withholding: only when the person has only this kind of income and the estimated taxable income after family deductions is below the taxable level; "theo mẫu ban hành kèm theo văn bản hướng dẫn về quản lý thuế" (NĐ 253 Điều 50 k2, **V**). The decree gives **no form number**; 08/CK-TNCN vs 02/CK-TNCN is **U**: name the form only after TT 89/2026 is checked.
- Speakers, experts, freelancers at events: see calc-events-charity (worked case, not in the shared repo). A foreign payee is non-resident (20% salary-type or the rate of its income type) or FCT if paid through a foreign company: see card C3 in [other taxes](module-other-taxes.md).

## 6. Finalisation (quyết toán)
| Point | Rule | Citation | Status |
|---|---|---|---|
| Who | Employers and resident employees, yearly | NĐ 253 Điều 51 k1 | **V** |
| No finalisation needed | Tax payable < tax paid and no refund asked; or other income withheld at 10% averaging **≤ 15m/month** | NĐ 253 Điều 51 k1 a, b | **V** |
| Authorise the employer | Contract ≥ 3 months at one organisation and still working there (merger transfers count); other income ≤ 15m/month average; not if claiming relief under Điều 40 or 49 | NĐ 253 Điều 51 k2, k3; procedure "theo quy định của pháp luật về quản lý thuế" (k4) | **V** (k1, k3, k4) / V- (k2 detail) |
| Deadlines | Employers: last day of the **3rd month** after year-end; individuals filing themselves: last day of the **4th month** (tax year 2026 → 31/3/2027 and 30/4/2027) | NĐ 252/2026 Điều 10 k5 a, c | V- [📜](https://xaydungchinhsach.chinhphu.vn/quy-dinh-thoi-han-nop-ho-so-khai-thue-119260703120801722.htm) |
| Old 10m cap for authorisation | Out of date; 15m now applies | – | – |

## 7. Business income (household, individual): extra steps
- Threshold 1bn: below it, no VAT and no PIT (NĐ 141/2026 Điều 1) (V-). E-invoice with tax-authority code required above 1bn (NĐ 68 Điều 8 k5 as replaced) (V-).
- Interim: PIT = revenue of the month/quarter × sector rate, declared with the VAT return; any year-end shortfall paid without late interest (CV 6360/CT-PC, 26/8/2026, **guidance, not law**) [📜](https://xaydungchinhsach.chinhphu.vn/cong-van-6360-ct-pc-huong-dan-tam-nop-thue-thu-nhap-ca-nhan-trong-thoi-gian-cho-sua-doi-quy-dinh-ve-phuong-phap-tinh-thue-119260830113642421.htm).
- Method lock: income method kept **2 years**; a % method business that ends the year above 3bn switches the next year (NĐ 68 Điều 4 k5 d) (V-) [📜](https://baochinhphu.vn/doanh-thu-vuot-3-ty-khi-nao-ho-kinh-doanh-phai-doi-cach-tinh-thue-102261126111625622.htm).
- **2027:** % method cap becomes 10bn (amending law of 20/11/2026, not yet in force). Do not apply it to 2026.
- 30% PIT cut 2026–2027 for revenue ≤ 10bn (V).
- Household → enterprise conversion: see card 4 in [other taxes](module-other-taxes.md).

## 8. Exemptions and incentives (always a special case)
| Item | Citation | Status |
|---|---|---|
| Real estate, inheritance, gifts between spouses, parents–children, siblings, grandparents (family list in the article) | Luật Điều 4 k1 | V |
| Sale of the **only** home or residential land in VN | Luật Điều 4 k2 | V |
| Deposit interest at credit institutions, remittances, scholarships (22 cases in NĐ 253) | NĐ 253 (article not shown) | V- |
| Startup experts: 24 months exempt + 48 months 50% | NĐ 20/2026 Điều 8 k2 | V / V- |
| Startup share transfers (not listed or UPCoM) | NĐ 20/2026 Điều 7 k2, Điều 8 k1 | V- |
| High-tech / digital workers 5-year exemption | secondary only | U |

## 9. Traps (run every time)
- [ ] Wrong period: 2025 income under the old 7-bracket table, 2026 salary under Luật 109.
- [ ] Wrong numbers from before 2026: 11m/4.4m deduction, 2m withholding threshold, 10m prize or royalty threshold, 1m dependant cap, 10m authorisation cap, 500m business threshold.
- [ ] 30% cut applied to salary (it covers business income only).
- [ ] Applying the 2027 10bn method cap to 2026.
- [ ] Overtime fully exempted without checking labour-law limits.
- [ ] Gold bar tax stated as in force (start date not found).
- [ ] Carbon credit or digital asset sales by individuals left out (Điều 3 k10, Điều 19).
- [ ] Voluntary pension / life insurance deducted above 3m/month.
- [ ] Non-resident treated with the progressive table.
- [ ] Gross-up for net salary not shown.

## 10. Special-case triggers (→ công văn box, SKILL.md step 6)
Any exemption or incentive (§8); non-resident or treaty claim; income type not named (e.g. tokens, stock options, crypto rewards); household → enterprise; method change; any **U** row above used in the answer.

## 11. Open verification
- Done in pass 8 (2026-11-27): VBHN 112 and NĐ 253 read on Công báo; franchise conflict settled (5%); residence 12-month limb confirmed.
1. Commitment form number (TT 89/2026).
2. Number and text of the 20/11/2026 amending law (does it change the % rates or the 15% rate?). Watch Công báo in December.
3. Gold bar threshold decision; NĐ 253 article numbers for the 22 exempt cases.
4. TT 87/2026 PDF (dependant cap 3m) and NĐ 68/2026 Điều 4 k5 (method rules).
