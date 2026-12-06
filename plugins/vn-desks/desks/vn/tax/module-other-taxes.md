---
status: active
tags: [tax, vietnam, vn-tax-desk]
shared-version: 0.1.0
imported: 2026-12-01
---
# VN Tax Desk: cards for the other tax groups

Part of the VN Tax Desk ([law-register](law-register.md), [verification log](verification-log.md)). Deep modules: [TNCN](module-pit.md), [GTGT](module-vat.md). Each card is a **checklist**: what to ask, which text to open, the traps. Numbers here are copied from the register with their status. Before answering, re-check them there, because the register wins if the two differ. **V** = official text read; **V-** = government site, article not read in the gazette; **U** = secondary only, so do not state it as fact.

How to use a card: (1) ask the intake questions; (2) open the register rows named; (3) send any U or old V row (> 90 days) to `tax-researcher`; (4) run the traps list; (5) if a "special case" box is ticked, write the công văn box (SKILL.md step 6).

---

## Card 1. Lệ phí môn bài
- **Intake:** which year? (2025 and earlier vs 2026 onwards)
- **Rule:** abolished from 1/1/2026: NQ 198/2025/QH15 Điều 10 k7 (**V**) [📜](https://xaydungchinhsach.chinhphu.vn/nghi-quyet-198-2025-qh15-ve-mot-so-co-che-chinh-sach-dac-biet-phat-trien-kinh-te-tu-nhan-119250517191622422.htm). NĐ 139/2016 repealed by NĐ 362/2025 Điều 6 k4 (V-) [📜](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-362-2025-nd-cp-468521.htm). Arrears for 2025 and earlier are still due (CV 645/CT-CS, guidance) [📜](https://xaydungchinhsach.chinhphu.vn/tu-thang-1-2026-nguoi-nop-thue-khong-phai-nop-le-phi-mon-bai-119260126110926562.htm).
- **Traps:** old websites still show the 2m/3m rates; these apply only to arrears.

## Card 2. Thuế xuất khẩu, nhập khẩu
- **Intake:** HS code (8 digits), origin and C/O form, FTA claimed, export or import, processing / export-production (SXXK), date of the customs declaration.
- **Texts:** Luật 107/2016/QH13 as amended by Luật 90/2025/QH15 (V-) [📜](https://vanban.chinhphu.vn/?pageid=27160&docid=214558); tariff NĐ 26/2023 as amended by NĐ 199/2025, 72/2026, 201/2026 (V-); exemptions NĐ 134/2016 as amended by NĐ 18/2021 (U); FTA decrees (U).
- **Known numbers:** wood export tariff ch. 44 (logs, sawn 25%; chips 2%; veneer 10%; boards, furniture 0%) (V-, OCR; see register pass 6).
- **Traps:** rate depends on the 8-digit HS code, so never answer from the chapter alone; an FTA rate needs a valid C/O; import VAT and TTĐB are added on top (see module GTGT); for EU/US/AU buyer rules route to `eu-legal-desk`.
- **Special case if:** exemption or refund, processing or SXXK, HS code disputed, FTA origin unclear.

## Card 3. Thuế tiêu thụ đặc biệt (TTĐB)
- **Intake:** product and TCVN spec (e.g. sugar g/100 mL), producer or importer, period.
- **Texts:** Luật 66/2025/QH15 from 1/1/2026 (**V**) [📜](https://congbao.chinhphu.vn/van-ban/luat-so-66-2025-qh15-45587.htm); NĐ 360/2025 (**V**) [📜](https://vanban.chinhphu.vn/?docid=216390&pageid=27160); Luật 09/2026/QH16 amends TTĐB (EV rate 3% to end-2030 per secondary, U).
- **Known numbers:** sugary drinks > 5 g/100 mL: 8% from 1/1/2027, 10% from 1/1/2028 (V-).
- **Traps:** scope follows the TCVN definition (TCVN 12828:2019 for drinks, U); juice drinks may fall inside.

## Card 4. Thuế TNDN (CIT)
- **Intake:** tax period; revenue of the **prior** period (sets the rate); revenue this year (for the ≤ 1bn exemption and the 30% cut ≤ 10bn); enterprise type and owner (single-member LLC owned by one person?); new SME? startup? incentive field or area?
- **Texts:** Luật 67/2025/QH15 from tax period 2025 (V-) [📜](https://congbao.chinhphu.vn/van-ban/luat-so-67-2025-qh15-45557.htm); NĐ 320/2025 as amended by NĐ 141/2026 (V metadata) [📜](https://vanban.chinhphu.vn/?pageid=27160&docid=216219); TT 20/2026 (V-) [📜](https://vanban.chinhphu.vn/?pageid=27160&docid=217191); consolidated VBHN 113 [🔎](https://luatvietnam.vn/thue/van-ban-hop-nhat-113-vbhn-vpqh-2026-luat-thue-thu-nhap-doanh-nghiep-435747-d5.html).
- **Known numbers:** 20% / 15% (≤ 3bn) / 17% (3–50bn), Điều 10 (V-); exempt if revenue ≤ 1bn, Điều 4 k14a (V-); 30% cut 2026–2027 for revenue ≤ 10bn, after incentives, NQ 43/2026 Điều 1 k2 (**V**) [📜](https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-quyet-so-43-2026-qh16-ve-giam-thue-thu-nhap-ca-nhan-thue-thu-nhap-doanh-nghiep-119260830184758301.htm); new SME 3-year exemption, NQ 198 Điều 10 k4 + NĐ 20/2026 Điều 7 k3 (V / V-); startup 2 + 4 years (V / V-); R&D 200% (V / V- / U).
- **Calculation:** taxable income = revenue − deductible costs + other income − exempt income − losses carried forward; tax = taxable income × rate − incentives; then × (1 − 30%) if NQ 43 applies.
- **2027 check (2026-12-06):** purchase-file rules (≥ 5m on credit: contract + handover record; bảng kê 02/TNDN only 5 cases; staff paying by personal card needs written authorisation), 15%/17% related-firm exclusion (Luật 67 Điều 18 k4) and the 2027 checklist are in [law-register Pass 10/10b](law-register.md) (V-).
- **Traps:** owner salary in a one-person LLC is **not** deductible (Điều 9 k2 h, V-); a fully exempt year gets nothing from the 30% cut; provisional payments must reach 80% (NĐ 252 Điều 24 k3, V-); costs need invoice + non-cash payment from the threshold (check module GTGT §5).
- **2027:** the joint CIT / non-agri land / PIT amending law passed 20/11/2026 takes effect 1/1/2027 (V-, link in card 7); its CIT content was not read (U). Do not project 2027 CIT without it.
- **Linked:** accounting treatment → `vn-accounting-desk`; incentives by field → `vn-invest-desk`.
- **Special case if:** any exemption or incentive, household → enterprise conversion, mixed revenue for the 30% cut.

## Card 5. Thuế tài nguyên
- **Intake:** resource, extraction licence, output volume, taxable price set by the province.
- **Texts:** Luật 45/2009/QH12, VBHN 23/VBHN-VPQH (V-); rate table NQ 1084/2015/UBTVQH13 (V-) [📜](https://congbao.chinhphu.vn/van-ban/nghi-quyet-so-1084-2015-ubtvqh13-18497.htm); MOF VBHN 20/VBHN-BTC (29/6/2026) (V-); NĐ 12/2015, TT 152/2015 (U).
- **Traps:** the provincial taxable price table changes yearly; check the province's current decision.

## Card 6. Thuế sử dụng đất nông nghiệp
- **Rule:** exemption extended to **31/12/2030** by NQ 216/2025/QH15 (**V**) [📜](https://vanban.chinhphu.vn/?pageid=27160&docid=214402); NĐ 292/2025.
- **Traps:** the exemption covers set land categories and users; land used beyond the quota or by some organisations may still pay (U, check NQ 55/2010 as amended).

## Card 7. Thuế sử dụng đất phi nông nghiệp
- **Intake:** land type, area, land price table, within or over the quota.
- **Texts:** Luật 48/2010/QH12 (V-); NĐ 53/2011, TT 153/2011 (U). Amending bill heard 23/10/2026 (0.2% on abandoned land, new exemptions) [📜](https://baochinhphu.vn/bo-sung-chinh-sach-mien-thue-dieu-chinh-thue-su-dung-dat-phi-nong-nghiep-102261023113729998.htm) was **passed 20/11/2026** in the joint CIT / non-agri land / PIT amending law, **in force 1/1/2027** (V-) [📜](https://xaydungchinhsach.chinhphu.vn/thong-qua-luat-sua-doi-bo-sung-mot-so-dieu-cua-luat-thue-thu-nhap-doanh-nghiep-luat-thue-su-dung-dat-phi-nong-nghiep-luat-thue-thu-nhap-ca-nhan-119261120172604828.htm). Law number and final land-tax content not yet read (U). **2026 = old rules; 2027 = check the new law.**

## Card 8. Thuế bảo vệ môi trường
- **Intake:** product (fuel, plastic bags, coal, HCFC …), unit, period.
- **Texts:** Luật 57/2010/QH12 (U); NQ 579/2018 (U); fuel rates 2026 NQ 109/2025/UBTVQH15 (**V** text) [📜](https://congbao.chinhphu.vn/van-ban/nghi-quyet-so-109-2025-ubtvqh15-46552.htm); **0 đ/lít** for petrol (excl. ethanol), diesel, kerosene, mazut, jet fuel to 31/12/2026 (NQ 19/2026/QH16; NQ 43/2026/NQ-CP) (**V**) [📜](https://vanban.chinhphu.vn/?docid=219739&pageid=27160).
- **Traps:** the rate from 1/1/2027 is not yet known; do not project 2027 costs on 0 đ. Not a carbon tax: for CBAM or carbon price questions, use an EU desk (not in the shared repo yet).

## Card 9. Tiền thuê đất, tiền sử dụng đất
- **Intake:** land allocation or lease, annual or one-off rent, province, date of decision, industrial park?
- **Texts:** Luật Đất đai 31/2024/QH15 (**V**) [📜](https://vbpl.vn/TW/Pages/vbpq-van-ban-goc.aspx?dvid=13&ItemID=168114); NĐ 103/2024 as amended by NĐ 291/2025 (**V**) [📜](https://vanban.chinhphu.vn/?pageid=27160&docid=215808); NĐ 50/2026 under NQ 254/2025 (**V**) [📜](https://vanban.chinhphu.vn/?docid=216861&pageid=27160); land prices NĐ 71/2024 + provincial table (U).
- **Known numbers:** 30% land-rent cut procedure NĐ 20/2026 Điều 5 (**V**).
- **Traps:** many amendments in 2024–2026; read the date of the land decision first. Land questions beyond money → `vn-legal-desk` / `vn-invest-desk`.

## Card 10. Phí và lệ phí (incl. lệ phí trước bạ)
- **Texts:** Luật 97/2015/QH13, VBHN 130/VBHN-VPQH (V-); NĐ 362/2025 (V-); TT 149/2026 amends fee circulars (V-) [📜](https://xaydungchinhsach.chinhphu.vn/toan-van-thong-tu-149-2026-tt-btc-sua-doi-bo-sung-mot-so-dieu-cua-cac-thong-tu-quy-dinh-ve-phi-le-phi-119261012162155495.htm); trước bạ NĐ 10/2022 as amended by 51/2025, 175/2025, 202/2026 (battery EVs 0% to end-2030) (V-).
- **Traps:** each fee has its own sector circular (e.g. IP fees TT 263/2016, U); temporary fee cuts often end on 31/12, so check the end date.

---

## Cross-cutting cards

### C1. Quản lý thuế (registration, filing, deadlines, penalties)
- **Texts:** Luật 108/2025/QH15 from 1/7/2026 (**V**) [📜](https://congbao.chinhphu.vn/van-ban/luat-so-108-2025-qh15-468670/61635.htm); NĐ 252/2026 + TT 89/2026 (V-) [📜](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-252-2026-nd-cp-469958.htm); registration TT 90/2026 (V-) [📜](https://vanban.chinhphu.vn/?pageid=27160&docid=218839&classid=1); risk TT 94/2026 (V-); penalties NĐ 125/2020 as amended by NĐ 102/2021, 310/2025, 291/2026 (V- / U) [📜](https://vanban.chinhphu.vn/?docid=218956&pageid=27160); late interest 0.03%/day (Luật 108 Điều 16 k2 a, V-).
- **Traps:** periods before 1/7/2026 follow Luật 38/2019; audits opened before 1/7/2026 stay under the old law (E, verify).

### C2. Hóa đơn điện tử
- **Texts:** NĐ 254/2026 + TT 91/2026 from 1/7/2026 (**V**) [📜](https://vanban.chinhphu.vn/?pageid=27160&docid=218689); earlier: NĐ 123/2020 as amended by NĐ 70/2025.
- **Timing (services):** at completion regardless of payment; advance → invoice at receipt (except deposits); each handover stage gets its own invoice (NĐ 254 Điều 9 k2, U).

### C3. Thuế nhà thầu (FCT)
- **Intake:** foreign party, country, what is supplied (goods at border, services in VN, royalty, interest), who pays tax (gross or net contract), supplier VAT-registered in VN?
- **Texts:** VAT part TT 69/2025 Điều 9; CIT part TT 20/2026 Điều 7; filing TT 89/2026 (V-) [📜](https://portal.mof.gov.vn/hoidapcstc/home/cthoidap/162533); CIT rate on royalties 10% (NĐ 320 Điều 12, U).
- **Traps:** net contract → gross up (TT 20 Điều 7 k4 a, V-); foreign SaaS: a credit-method buyer withholds the supplier's VAT (Luật 48 Điều 4 k4, **V**); the supplier then needs no VN registration (NĐ 252 Điều 40 k1, V-); the buyer may credit that VAT with the MOF payment document (Điều 14 k2 a, **V**; see module GTGT §8); treaty relief needs the procedure in TT 89/2026 (U).
- **Always a special case** (cross-border): công văn box.

### C4. Giao dịch liên kết (transfer pricing)
- **Texts:** NĐ 255/2026 from 1/7/2026 (V-) [📜](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-255-2026-nd-cp-469992/66899.htm).
- **Traps:** royalty payers are not eligible for the documentation exemption (Điều 20, 23, U).

### C5. Hiệp định thuế (VN–SG and others)
- VN–SG DTA 1994, Second Protocol 2012, MLI (V-). Royalties 5% limb consistent; "other royalties" 10% vs 15% conflict: **do not cite** until the IRAS PDF is read [📜](https://www.iras.gov.sg/media/docs/default-source/dtas/singapore-vietnam-dta-(ratified)(mli)(01092023).pdf). Singapore side → `sg-tax-desk`.

## Verification queue for these cards
U rows to send to `tax-researcher` when a question needs them: NĐ 134/2016 amendments; FTA decrees; Luật Hải quan amendment; Luật 57/2010 replacement; NQ 579/2018; NĐ 53/2011; TT 153/2011; NĐ 71/2024; FCT royalty rate; TP articles; treaty procedure.
