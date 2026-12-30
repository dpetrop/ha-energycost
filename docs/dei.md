# Two DEI bills, step by step

- Document version: 2
- Last modified: 2026-12-30

[Ελληνικά](dei.el.md) · [Meters and later changes](meters.md)

**EnergyCost 1.3.0 · Docker**. Choose A or B and then complete C. These dated examples use simulated meters and property charges. Check your contract edition and month. The catalog is offline and cannot confirm eligibility or fetch new prices.

## Before opening HA

Use a settlement bill and the [DEI sample bill](https://www.dei.gr/el/gia-to-spiti/ypostiriksi-epikoinonia/ypodeigma-logariasmou-revmatos/). Section headings vary.

| Bill / Λογαριασμός | EnergyCost | Check / Τι αντιγράφω |
|---|---|---|
| Στοιχεία παροχής, πρόγραμμα | Provider, Plan name, Contract end | Product and edition, expiry from contract if missing |
| Περίοδος κατανάλωσης, ενδείξεις | Period start, Last billing day | Consumption dates. Use your HA sensor's own opening at that instant. |
| Χρεώσεις προμήθειας, πάγιο, εκπτώσεις | Rate, Reduced rate, Fixed, Tiered pricing | Unit rates and monthly fee before VAT. Check unused tiers in the price sheet. |
| Συμφωνημένη ισχύς, ρυθμιζόμενες χρεώσεις | Regulated charges | kVA and coefficients beside kWh or kVA, including ΥΚΩ and ΕΤΜΕΑΡ. |
| ΕΦΚ, ειδικό τέλος, ΦΠΑ, ΔΤ, ΔΦ, ΤΑΠ, ΕΡΤ | Taxes and other charges | Separate energy tax, percentages and annual amounts. Exclude old balances, deposits and advances. |

1. **Settings → Devices & services → Add integration → EnergyCost → Grid import meter**. Select cumulative grid import, leave the price blank and press **Submit**. A Shelly and the utility meter can start at different readings.

![Grid import meter](images/wizard/en/user.png)

2. **Configure → live → Local catalog → full → Submit**. Existing entry? First select **Edit plan and billing settings**. Keep **Solar and time windows** closed for these examples. Use **Manual / Current** if your contract differs, or for solar or special hours. Press **Submit** after each screen.

![Local catalog](images/catalog/en/edit.png)

## A · myHome Online · blue

3. **residential → ΔΕΗ → blue → myHome Online → 12.26 · promo**. Open **Supplier document**. Compare the [12.26 offer](https://www.dei.gr/media/sesnj5m0/myhome-online_timokatalogos_1226.pdf) with your signed terms before ticking **Use this template**.

![myHome Online](images/catalog/en/blue-product.png)

![Use this template](images/catalog/en/blue-confirm_plan.png)

4. **Live tracking**. For 23 December 2026 through 22 January 2027, use **2026-12-23**, **1000** kWh, **deddie**, **automatic**, **Last billing day → 22**. Keep **Prices change monthly** off. Use the actual opening of your current cycle or start today with today's reading.

![Live tracking](images/catalog/en/blue-live.png)

5. **Supply → flat**. Both rates **0.13900**, fixed **5**, additional discount **0**. At 150 kWh the energy component is €20.85 before the prorated fee. An older edition can differ. For example, with 0.142 gross and 0.027 normal discount enter either both values or 0.115 net with zero discount. Copy the separate reduced price, fee and optional service from that contract. Check any free period under **Discounts, services and contract dates**. Continue to C.

![Supply](images/catalog/en/blue-prices.png)

### Older single-zone myHome Online 08.26

If the product name matches but your contract edition differs, open **Configure → Manual / Current → live → full**. For an existing supply first choose **Edit plan and billing settings**. Dates and readings shown here are fictional.

1. In **Live tracking** enter the start and the corresponding Shelly reading. Select **off → automatic** and leave **Prices change monthly** disabled. Enter **22** only if consumption on the settlement bill ends on the 22nd.

![Live tracking](images/catalog/en/fixed-live.png)

2. In **Supply** copy the unit coefficients from the standard energy, fixed fee and promotional discount lines. Example **Rate 0.142**, **Fixed 3.50**, **Reduced rate 0**, **Tiered pricing → flat**. Under **Discounts, services and contract dates** enter a positive **Discount 0.027** for a net price of 0.115 €/kWh. If using 0.115 directly set the discount to zero.
3. If GreenPass appears at 0.95 €/month enter **Service 0.95**. Check your agreement and enter the last free day under **Free service through**. **Discount through** refers to the energy discount. Enter 0 for no service and leave unknown optional dates blank.

![Supply](images/catalog/en/fixed-prices.png)

4. Complete steps 6 and 7 using your own supply details. Skip step 8 with **off**. For 150 kWh verify €21.30 base energy and −€4.05 discount before fees and services.

## B · Γ1/Γ1Ν Οικιακό · green

3. **residential → ΔΕΗ → green**. Choose **2026-12 · myΔΕΗ ✓ · on time ✓** only for active myΔΕΗ and timely payment in this example. Check the matching column in [December 2026, page 2](https://www.dei.gr/media/d34judjr/g1_g1n_dec26.pdf) and select **Use this template**.

![Local catalog](images/catalog/en/catalog.png)

![Γ1/Γ1Ν](images/catalog/en/product.png)

![Use this template](images/catalog/en/green-confirm_plan.png)

4. **Live tracking → 2026-12-01 → 1000 → deddie → automatic**. Leave **Last billing day** blank for calendar months. Enable **Prices change monthly**. Use a start in the current month and open cycle. Leave the submeter section empty for now.

![Live tracking](images/catalog/en/green-live.png)

5. **Supply → Tiered pricing → threshold → days30**. The [threshold](https://www.dei.gr/media/i0qkxxs5/paradeigma-g1_meta-tis-0108.pdf) is **200** normal kWh per 30 days. Above it the upper rate applies to all normal kWh. December example only. **Rate 0.16901**, upper **0.28445**, reduced **0.16714**, fixed **5**, extra discount **0**. At 120 normal and 30 reduced kWh over 30 days, supply is about €30.29. For another month fill cleared prices from that month's sheet.

![Tiered pricing](images/catalog/en/green-prices.png)

## C · Finish either example

6. **Regulated charges**. Sample inputs in screen order. Use the bill's unit coefficients and look up unused bands in the applicable tariff.

**kVA 8 · Transmission 0.01151 · Network 0.00349 · Capacity 6.766 · YKO 0.0069 / 0.05 / 0.085 · ETMEAR 0.017**

![Regulated charges](images/catalog/en/grid.png)

7. **Taxes and other charges**. Enter **0.0022**, **0.5**, **6**. Sample annual amounts for ΔΤ, ΔΦ, ΤΑΠ and ΕΡΤ are **100, 10, 12, 36**. For example 80 m² × €1.25/m²/year gives 100. For ΤΑΠ use the annual charge after applying the valuation and per-mille factor. If only a uniform prorated amount is shown, amount × 365 / billed days gives an approximation.

![Taxes and other charges](images/catalog/en/other.png)

8. **Dual-zone tracking → Reduced kWh so far → 30** out of 150 kWh in this simulation. Use **0** when starting now. With **meter**, enter the reduced register's opening instead. Check reduced YKO **0.0069 / 0.015 / 0.03**, **whole → Submit**. Verify that 1150 − 1000 gives 150 kWh including 30 reduced.

![Dual-zone tracking](images/catalog/en/dual.png)

9. **Γ1/Γ1Ν**. Each month open [DEI](https://www.dei.gr/el/gia-to-spiti/revma/g1-g1n/), verify the month and conditions, then **Configure → Change monthly rates → Submit** after picking the month. Check all rates, fee and threshold → **Confirm these rates → Submit**. The [monthly screenshots](wizard.md#monthly-prices) show illustrative values. For fixed pricing check again at renewal.

## Check the two dual-zone examples in Docker

On 30 December 2026 with the simulated readings and charges above, Γ1/Γ1Ν for 1–30 December showed **€30.29** supply and **€56.54** total. MyHome Online for 23–30 December showed **€22.18** supply and **€35.50** total. Both recorded 150 kWh. The periods differ in length, so these results cannot be used to compare offers. Totals cover elapsed days before account movements.
