# Configure EnergyCost

**EnergyCost 1.5.0-rc.1** · [Release candidate · Testing and rollback](../MARKETPLACE.md#rc) · [Meters and later changes](meters.md) · [DEI walkthroughs](dei.md)

First-time **Configure** opens the wizard directly. For an existing supply select **Edit plan and billing settings** first to reopen the full wizard. In 1.2.1 use **Billing mode → monthly** for rate changes and enter submeters as text.

- Document version: 21
- Last modified: 2027-01-01

## Surplus settlement reminders

For **live** supplies with automatic cycles, **net_metering** and **Carry forward energy credit**, open **Configure → Surplus settlement reminders**. Reminders are off by default. [Setup with screenshots](wizard.md#solar-alerts).

EnergyCost checks the current estimated balance on refresh from 09:00 Athens time on each selected day. It posts at most once per supply and selected day for that settlement, even across restarts. A day spent entirely offline is skipped. Reminders appear in Home Assistant **Notifications**. Mobile push is optional. Turning reminders off does not cancel settlement.

### Push to a phone or tablet

Connect the [Home Assistant Companion App](https://companion.home-assistant.io/docs/notifications/notifications-basic/) to the same instance and grant notification permission. In **Developer Tools → Actions**, look for each device’s `notify.mobile_app_*` action. Reopen **Configure → Surplus settlement reminders**, enable **Show local notifications**, select devices under **Push to phones (optional)** and choose **Submit**. The field is hidden when no devices are available.

No devices are selected by default. Clear all selections for local reminders only. Turning off **Show local notifications** also stops push and clears device selections. EnergyCost makes one attempt per selected device per reminder. If delivery fails, check **Notifications**. Newly selected devices start with the next reminder.

Push includes the settlement date and estimated surplus in kWh. It omits the custom supply name. Depending on app settings, delivery may use external services and the message may appear on the lock screen.

## Solar forecasts

[Steps and screenshots](wizard.md#solar-cycles) cover **pv**, **net_metering** and **net_billing** with fixed rates per cycle, without time windows. Existing manual periods stay manual. To switch, select a start within the open period and supply matching readings and credit. In **manual**, set **Expected billing end**. If tracking starts on the first and the end is blank, the forecast runs through month end.

**Forecast bill** preserves measured flows and projects only the remaining time. Import, export and production use the same complete days from the last 14 days. **average** requires at least 3. **rolling** and **weighted** use the latest 7 valid days, with weights 1 to 7 for the latter. The partial first day is excluded. **Forecast quality** shows **insufficient_history**, **preliminary** (3–6 days) or **estimated** (7+). **profile_days** counts valid days for the selected method. These indicate coverage, not guaranteed accuracy.

**Forecast grid import**, **Forecast grid export**, **Forecast production**, **Forecast billable energy** and **Forecast credit kwh** show projected totals. For **net_billing** the bill forecast deducts estimated export value at your configured rate. The monthly budget stays before export credit. Monthly cost forecasts require a cycle aligned with the calendar month. Otherwise use the bill forecast.

If a valid reading is missing around closing midnight (**Europe/Athens**), automatic carry stops. For **missing_boundary** or a meter reset, check the readings and set a new start with all three readings and the opening credit. CSV adds export, production, opening and carried credit, settlement and net cost where applicable.

## Battery storage and net metering checks

[Visual setup](wizard.md#storage) covers **live** direct grid meters without **Use time windows**. Two-sensor virtual meters remain for sites without storage. Forecasts use observed grid flows and production. They do not predict the battery schedule.

On Protergia statements compare **Billable energy** with “Ύψος Κατανάλωσης”. “Χρεωστέα” can show the difference before previous credit. For example, 300 kWh net imports less 180 kWh opening credit leaves 120 kWh for supply. DEI’s carried surplus can include earlier credits. Use that amount once as next period’s opening credit. Do not add it again after automatic carry.

CSV columns **period_surplus_kwh**, **credit_used_kwh**, **billable_kwh** and **credit_out_kwh** show new surplus, previous credit used, supply energy and actual carry after settlement. For non-monthly readings enter the actual periods manually. Check the billed day count as EnergyCost includes both dates.

## Virtual meters for solar without battery storage

1. If you have a grid import register, keep using **Grid import meter**. Existing entries are unchanged. Avoid adding the same supply twice.
2. For a new supply without grid registers, open **Settings → Devices & services → Add integration → EnergyCost**. Enable **Calculate virtual meters from load and solar power**, leave **Grid import meter** blank and select **Submit**.
3. Select total site demand including self-consumption under **Whole-house power** and inverter AC output under **Solar AC power**. Use two distinct sensors in W or kW. A grid-side reading would subtract generation twice.
4. Confirm the meter location and absence of storage. In **Configure → live → Manual / Current → Solar and time windows**, choose your **Solar setup** without time windows. For a new installation use 0 for **Opening meter reading**, **Export kWh** and **Generation kWh**. For later manual periods enter the opening values of **Virtual import**, **Virtual export** and **Virtual pv**, respectively.

Estimation starts when you add the supply. Outages, asynchronous readings and phase differences affect accuracy. Compare changes in both registers separately against your grid meter over the same interval.

## Monthly rates and billing cycles

See [the new forms](wizard.md#ongoing-monitoring). Open **Plan source** for the local catalog or CSV, **Solar and time windows** for solar, **Cycle details, forecast and history** for cycle settings, and **Tiered pricing** for threshold plans. **Discounts, services and contract dates** contains additional terms. Existing populated fields keep their values when collapsed.

1. Open **Settings → Devices & services → EnergyCost → Configure → live**. Select **Billing cycle → automatic**. Leave **Last billing day** blank for calendar months. If the consumption period ends on the 22nd, enter **22**. Check the last day of consumption on the bill. The issue date and payment deadline can differ. The setting is independent of **Prices change monthly**.
2. Enter **Period start** and the cumulative **Opening meter reading** for that day. For 23 November through 22 December 2026, enter 23 November if this is the current bill. The next cycle starts on 23 December and closes on 22 January. For a day beyond the month length, billing closes on the last day. For a partial first bill start today with today's reading. A new setup with monthly rates or calendar tiers needs a baseline within the current calendar month too. Fixed pricing can start in the preceding month within the open cycle. Choose **deddie** or **meter** for dual zones. For hourly windows or fixed reduced quantities use **manual** with no closing day, monthly updates or calendar tiers. Existing **custom** entries retain their original start day until you switch to **automatic**. Only **manual** uses **Expected billing end**.
3. For variable plans enable **Prices change monthly** and enter final prices with **Discount** set to 0. Leave monthly changes off for fixed plans. **Tier threshold basis** supports **period** for one limit across the bill, **calendar** for a fresh limit each month, and **days30** for a limit proportional to billing days. For Γ1/Γ1Ν with 200 kWh per 30 days choose **threshold**, **days30** and 200. Over 45 days, 300 normal kWh exactly meets the limit. The current tier is provisional until closing.
4. Use **Configure → Change monthly rates**. Choose a month, check rates, fixed fee and limit, select **Confirm these rates** and press **Submit**. You can schedule next month early. If paying late changes the price, open **On time payment and late rates** and complete every **Late** field including unchanged fees. The **On time payment** switch selects between both sets for the current month. It appears only for months with both sets of prices.
5. Add **Rate status** to your dashboard. **previous** uses the last entered prices with an `estimated_rates` warning. **average** needs the preceding three confirmed months and keeps the latest threshold. With insufficient data or **unavailable**, `missing_rates` leaves kWh visible and withholds costs. Use **monthly** to enter confirmed prices manually. No online retrieval is performed.
6. At Greek midnight the integration uses the last available sample of the previous day, allowing at most ten minutes between checks. This is a boundary estimate. If `missing_boundary` appears, enter a new start and matching readings. Missing kWh are never guessed. Forecasts preserve measured quantities and project only remaining usage, split by time at month boundaries. Missing future rates can withhold the cost forecast.
7. Automatic cycles keep bills locally for six months by default (**Bill history in months**, 1–60). Use **Configure → Compare a previous bill** to enter an actual amount for the same scope. The latest difference on **Rate status** is estimate minus actual. To correct a closed period in **monthly**, select the month with dates in parentheses. The original estimate is retained. As an administrator open **Developer tools → Actions → EnergyCost: Export history**, select the supply and press **Perform action**. Copy the `csv` response. Each row represents a price interval, with bill totals only on the first row per bill. Retention covers the local bill archive independently of Recorder and backups.

[Installation](../README.md) · [Ελληνικά](guide.el.md)

[Visual setup guide](wizard.md) · [HA Green example](green.md)

## Choose the main meter

For a Shelly Pro 3EM, set up [Shelly](https://www.home-assistant.io/integrations/shelly/) through **Settings → Devices & services → Add integration → Shelly**. Open the device and find the cumulative imported energy for the entire supply. In **Developer tools → States** verify `device_class: energy`, `state_class: total_increasing` or `total`, and units Wh or kWh. Verify the direction against the meter before using solar data. Use the aggregate only once. A phase, instantaneous W value, returned energy or daily resetting counter cannot serve as the main reading.

Example IDs are fictional. Similar sensors from Shelly 3EM, EM, Pro EM-50, Modbus or MQTT may work if they meet these requirements. The automated lab uses simulated readings. It does not certify individual hardware models.

## Configure a supply

Open **Settings → Devices & services → EnergyCost → Configure**. Dates are inclusive and use YYYY-MM-DD. For Greek time windows use Europe/Athens as the HA time zone.

### Choose a workflow

1. Under **Billing mode**, choose **live** for tracking or **closed** to check a bill.
2. Without solar, choose **Solar setup → none**. Enable **Use time windows** for special hours such as free electricity. For a closed dual-zone bill, leave windows off and enter reduced kWh under **Supply**.
3. With a kWh meter and **closed**, enter 1000 for **Opening meter reading** and 1300 for **Closing meter reading** to represent 300 kWh. A Wh meter would read 1000000 and 1300000 instead. In **live**, the sensor supplies the current reading.
4. **Actual period cost €** is optional. Compare only supplier charges under **supply**. For **full**, use period costs before previous balances, advances or deposits. For a final comparison enable **Reconcile statement (closed period)** and enter **Actual payable ±€**.
5. If rates changed and you know each interval’s consumption, enable **Guide me through subperiods**. Use **flat** with zero extra discount. In **Add a subperiod**, enter days, usage and the final rate per zone. For 30 days and 300 normal kWh, try 15 days with 120 kWh at €0.10/kWh and 15 with 180 at €0.14/kWh. Energy costs €37.20. Use **rebuild** at review to start over. Saving replaces previous subperiods.

| Field | What to enter |
|---|---|
| Plan source | Manual / Current keeps your saved rates. Select a CSV row to copy it. Numbered entries restore earlier rates. |
| Cost scope | supply for supplier charges, regulated to add network charges, full to include taxes and local fees. |
| Period start / Opening meter reading | Reading at the start of the first day in the main sensor's unit. Never use zero unless that was the reading. |
| Period end / Closing meter reading | Shown only for closed periods. For a closed bill enter both, using the same meter unit. |
| Actual period cost € | Optional for closed periods. Difference is estimated total minus this amount, before export credit. |
| Last billing day | Optional inclusive end day, 1–31. Blank means a calendar month. |
| Expected billing end | Optional last day for a live bill forecast. In manual mode set a new start and opening at the next cycle. |

**Worked example.** For a synthetic Shelly-style `sensor.grid_import` in Wh, readings of 1000000 and 1300000 yield 300 kWh. A rate of 0.12 with a 0.02 discount means 0.10 per normal kWh. Do not apply a discount twice.

### Automatic dual-zone tracking from 1.1.0

In **Configure** select **live**, **full**, **Solar setup → none** and disable **Use time windows**. The main meter must include both zones. Under **Live tracking → Automatic reduced zone**, select one method.

- **meter** uses a separate cumulative reduced-only register. Select it in **Dual-zone tracking** and enter its opening in kWh even for a Wh sensor. Keep it out of the submeter list. Reduced usage is the change from that opening.
- **deddie** estimates the split from main meter changes. Verify your [DEDDIE schedule](https://apps.deddie.gr/ccrWebapp/dizoniko.html) first. Athens time, November–March 02:00–05:00 and 12:00–15:00, April–October 02:00–04:00 and 11:00–15:00. Enter **Reduced kWh so far**, or 0 at the start. Leave blank on same-period edits to keep tracking. No backfill. Short intervals crossing a boundary are split by time. Re-enter measured reduced kWh if a gap between changes exceeds 15 minutes across a boundary or exceeds 24 hours. Start a new period after a meter reset.
- **off** keeps single-zone tracking or manual reduced usage for **supply**.

Enter **Reduced rate** and the tier rule under **Supply**. Thresholds apply to normal usage. Both **regulated** and **full** require the three reduced YKO rates and a band rounding rule. The `normal_kwh` and `reduced_kwh` sensors sum to consumption. **full** estimates period charges before advances, deposits and balances. Projections use the observed zone mix. Use **monthly** to change monthly rates. **Expected billing end** only sets the forecast horizon.

## Manual plans and CSV

### Without a file

Select **Configure → Plan source → Manual / Current**. Choose the scope, enter readings and complete **Supply**. **Provider** and **Plan name** are optional. For an older contract enter its own terms and optional **Contract end**. Include **Regulated charges** or **Taxes and other charges** as needed. Review any previous settings before saving. To reuse an earlier tariff, select its numbered history entry under **Plan source**.

### Optional offline catalog

Copy [energycost.csv](../examples/energycost.csv) to `/config/energycost.csv`. Keep the header and column order, use UTF-8, semicolons and a decimal point or comma without thousands separators. Keep all columns. Numeric cells may be blank in the catalog. Complete missing fields for your selected scope in the forms. Edits are saved to the supply and never written back to the file. Zero is a real price. Do not enter it for unknown charges. Each row has a unique lowercase `id` with digits, underscores or hyphens allowed. Reserve `manual`. Reopen **Configure**, select the row and save to apply changes. Editing the file alone leaves active contracts unchanged.

- `provider` and `plan` are labels. Optional `valid_from` and `valid_until` bound a single contract. Split periods crossing a contract change at an actual reading.
- `rate`, `discount`, `upper_rate` and `reduced_rate` are €/kWh. With `flat` all normal usage has one rate. Above `threshold` kWh, `progressive` charges the higher band only on excess and `threshold` applies the second rate to all normal units. Choose the limit basis under **Tier threshold basis**. Reduced kWh must be included in total import. Select automatic tracking for live dual-zone regulated or full costs.
- `fixed` and `service` are prorated over 30 days. `free_until` waives service through that date. If `discount_until` falls inside the period, supply the eligible normal kWh separately.
- `kva` is contracted power. `capacity` is €/kVA per 365 days. `transmission`, `network`, `yko1`–`yko3`, `etmear` and `excise` are €/kWh. The reference model scales YKO limits of 1600 and 2000 kWh over 120 days.
- Enter percentages as 6 for 6%. The model excludes ETMEAR from the special fee base and by default truncates VAT to cents on supply, regulated charges and excise. Enter annual amounts for `municipal`, `city`, `tap` and `ert` in €/365 days. A bill amount for N days converts to an annual estimate by multiplying by 365/N. Verify every coefficient against your own contract.

## Submeters and forecasts

Use **Configure → Manage submeters** for guided setup. Text input is also available. In **Submeters, one per line**, use child sensor, parent or main, and the opening reading in **kWh**, even for a Wh submeter.

```text
sensor.branch_energy;main;120
sensor.charger_energy;sensor.branch_energy;25
```

Only immediate children are subtracted. For 600 kWh main, 360 kWh branch and 120 kWh charger usage, the exclusive amounts are 240, 240 and 120. Allocation by kWh uses energy after discounts for supply, adds variable regulated charges for variable, or splits the selected total for full. Check `allocation_issue` on the total when shares are unavailable.

**Forecast method** uses average after one elapsed day or rolling and weighted after seven consecutive complete days. Weighted assigns weights 1 to 7, newest highest. The bill uses period dates. Monthly budget uses the calendar month. Both need a valid baseline. Local boundaries are retained for up to 400 days, without Recorder backfill. Missing midnight readings can leave calendar metrics unavailable. The summary pencil opens the monthly limit. Zero disables it.

## Solar and timed supply

Use **Solar setup** to choose none, pv, net_metering or net_billing. For direct metering, select different cumulative production and grid export meters. Enter opening kWh for live use or period kWh totals for closed bills. Without storage, self-use is production minus exports and site consumption is imports plus self-use.

- Net metering offsets imports by exports and previous credit in kWh. For manual periods, check and enter the next credit yourself. Network charges use imports. The YKO basis defaults to import under [Article 10](https://ypen.gov.gr/wp-content/uploads/2024/09/FEK-5074B_05_09_2024-net-billing.pdf). Use site only for a matching [contract calculation](https://www.deddie.gr/el/support/sychnes-erotiseis-apantiseis-gia-tin-efarmogi-energeiakou-sympsifismou-apo-aftoparagogous/).
- Net billing uses a manually supplied export rate or weighted average. Export value is separate. Net cost subtracts it from total. The budget tracks total before export credit.
- **Time windows** accepts one row per interval. Enter day or wildcard, start, exclusive end, final €/kWh and measured kWh already in that window. For 100 kWh imported so far and 12 in a free window, enter 100 in **Total import since period start when entering windows** and `*;13:00;16:00;0;12` in the window field. An exact date overrides the daily pattern. Split overnight rules at 24:00. Use quarter-hour boundaries. Only the supply rate becomes zero.

## Cards and optional alerts

Use the [custom dashboard](../examples/dashboards/energycost.yaml) or [native dashboard](../examples/dashboards/native.yaml) in a new dashboard through **Edit dashboard → Raw configuration editor**. Change prefixes, entity IDs and the details path. Remove unsupported panels. Cards can also be added individually via **Add card → Manual**. Available suffixes after `custom:energycost-` are summary, bill, usage, solar, price and efficiency. The [efficiency example](../examples/cards/efficiency.yaml) needs period costs in EUR, distance in km and thermal output in kWh for the same period. It reports €/100 km and €/thermal kWh.

Copy [blueprints](../examples/blueprints) to `/config/blueprints/automation/energycost/` and restart. In **Settings → Automations & scenes → Blueprints → Create automation**, select budget_exceeded or budget_at_risk for budget, free_energy_now for happy_hours, data_quality for quality, and total for contract. Alerts are opt-in. The default action is a local notification. Contract reminders run at 09:00 on days 30, 7, 1 and 0 before expiry.

## Limitations

- Check `issue` on total, sensor units and the opening date if data is unavailable. For reset, confirm the new meter reading and start a fresh period. A missing CSV or invalid header leaves manual entry available.
- Timed import requires flat pricing with no extra discount, no reduced-zone input and no net metering. Crossing a boundary splits usage by elapsed time. After a gap over 15 minutes with changed usage, re-enter measured totals. Stale source data may remain undetectable.
- Advanced pricing can show `forecast_needs_profile`. Future euro estimates are withheld when a time or generation profile is missing. Virtual settlement and market-interval export compensation are outside this model.
- No automatic tariff updates. The wizard uses synthetic values. The Green case study includes real readings. Check actual billing days, fees, exemptions, rounding and rates before relying on a comparison.

## Reconcile a closed statement

Open **Settings → Devices & services → Integrations → EnergyCost → Configure**. Enter both dates and readings. Enable **Reconcile statement (closed period)**. Use `full` for a complete bill. Other levels include only selected charges and entered movements.

- `energy_cost` covers both energy zones after discounts. `total` covers selected period charges and is compared with **Actual period cost €**.
- `payable` adds the deposit, previous balance and other movements to `total`, then deducts refunds and advances. Use negative credits in ± fields. **Actual payable ±€** is only used for the estimated minus actual difference. Enter each item once. Export credit is not deducted automatically.
- **Statement type** labels an estimate, settlement or final statement. At a supplier change, close at the handover reading and enter movements manually. **Other period charges ±€ after tax** leaves the taxable base unchanged.
- Enter all three reduced YKO rates for dual-zone regulated charges. Limits apply separately per zone over the entire period. Select `whole` for prorated limits rounded to whole kWh and `nearest` for VAT rounded to cents.
- **Subperiods** takes days, normal kWh, final rate, reduced kWh and final rate in €/kWh. Rows replace both energy rates and must match total days and usage per zone. Use `flat` without additional discounts, PV or timed pricing. Use Dated rate changes for fixed and network rates.

Synthetic 30-day example with 300 kWh including 60 reduced kWh. Variable energy costs €31.80.

```text
15;120;0.10;30;0.05
15;120;0.14;30;0.05
```

## Rate changes within a period

Enable **Reconcile statement (closed period)** and enter the initial rates in the preceding steps. In **Dated rate changes**, enter one row per effective date in ascending order within the period. Each value takes effect at the start of that day and persists until replaced. Synthetic example for November 1–30 with an initial €3 fixed fee per 30 days.

```text
2026-11-11;network=0.004;capacity=10
2026-11-16;fixed=9
```

The fixed fee is €6 with 15 days at each rate. Network charges use 10 days at the original rates and 20 at the new rates. Daily weighting assumes uniform usage. Prefer **Subperiods** when measured usage by energy rate is available. Network charges still use daily weighting. Rates are entered offline.

- All levels accept `fixed`. The keys `rate` and `reduced_rate` require `flat` without **Subperiods**, solar or time windows.
- Regulated charges add `transmission`, `network`, `capacity` and `etmear`. The `full` level adds `excise`, `municipal`, `city`, `tap` and `ert`. Use the original fields’ units.
- **Transmission and network rounding** defaults to `lines`. The `combined` option rounds transmission, network and capacity together. The `grid_rounding` sensor shows the difference already included in regulated charges. Match the method used on your statement.
- In **Review before saving**, a dash indicates missing actual payable. Select `edit` to revise the statement or `save` to apply it. Changes apply only to this closed period.

## Entity status

Search for EnergyCost in **Settings → Devices & services → Entities**. Starting with 1.3.1, changing modes disables entities the supply no longer needs. They return with the same IDs when applicable. EnergyCost never deletes history or overrides user-disabled entities. Recorder retention still applies.

- **Monthly budget** stays available in **live**. Set a positive amount to show the remaining amount, usage percentage and two alerts. Zero disables them. Enabling or disabling the limit reloads this supply.
- **On time payment** requires both on-time and late prices for the current month. See **Configure → Change monthly rates → On time payment and late rates**.
- For an **Unavailable** period open **Developer tools → States** and find the supply's **History days**. The `missing_boundaries` attribute lists missing local dates by sensor. **Today** needs a start-of-day reading, **Yesterday** needs two consecutive midnights and **Previous month** needs two month starts. Missing readings leave that period unavailable. EnergyCost does not assume zero consumption or backfill from Recorder.
- The `waiting_for_boundaries` status applies to calendar history and may coexist with **Data quality → ready** for the current bill. For `check_meter`, review `last_issue` and check the meter before changing the opening reading.
