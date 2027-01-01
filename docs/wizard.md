# EnergyCost · Visual setup guide

**EnergyCost 1.5.0-rc.1** · [Release candidate · Testing and rollback](../MARKETPLACE.md#rc) · [Meters and later changes](meters.md) · [DEI walkthroughs](dei.md)

First-time **Configure** opens the wizard directly. For an existing supply select **Edit plan and billing settings** first to reopen the full wizard. In 1.2.1 use **Billing mode → monthly** for rate changes and enter submeters as text.

- Document version: 14
- Last modified: 2027-01-01

**Tracking a meter?** Start with [live settings](#ongoing-monitoring). The numbered example checks a finished bill. To update a price, jump to [monthly prices](#monthly-prices).

[Ελληνικά](wizard.el.md) · [Detailed settings](guide.md) · [HA Green example](green.md)

The screenshots show Home Assistant in Docker with synthetic data. Prices are illustrative.

Follow the ten steps to check a dual-zone bill. For ongoing monitoring, time windows or solar, see the alternative paths below. Click any screenshot for the full-size view.

### 1. Add the supply

Open **Settings → Devices & services → Add integration → EnergyCost**. Choose a cumulative grid import sensor in Wh or kWh. Enter a name and optionally a supply rate, then select **Submit**. Open **Configure** on the entry to continue.

[![Add the supply](images/wizard/en/user.png)](images/wizard/en/user.png)

### 2. Choose a workflow

**Plan source** is always visible. Open **Solar and time windows** for solar or special hours. For this example choose **closed**, **Manual / Current**, **full** and **none**. Leave **Use time windows** off. For ongoing monitoring select **live** instead. **supply** stops at supplier charges and **regulated** includes network charges.

[![Choose a workflow](images/wizard/en/init.png)](images/wizard/en/init.png)

### 3. Enter the readings

Use **1–30 November 2026**. Opening 1,000 and closing 1,300 on the same kWh meter give 300 kWh. **Actual period cost** is the optional comparison amount (€35.40), before account movements. Enable both checkboxes for reconciliation with guided subperiods.

[![Enter the readings](images/wizard/en/closed.png)](images/wizard/en/closed.png)

### 4. Enter supply prices

The provider and plan name are optional. Choose **flat**, €0.12/kWh, a €3 fixed fee, €0.05/kWh reduced rate and 60 reduced kWh already included in the 300. Set the discount and service fee to zero. The guided intervals will replace the energy rates.

[![Enter supply prices](images/wizard/en/prices.png)](images/wizard/en/prices.png)

### 5. Regulated charges

Shown for **regulated** and **full**. Use your bill for contracted power, transmission, distribution, capacity, YKO and ETMEAR. Only the exercise uses zeros here.

[![Regulated charges](images/wizard/en/grid.png)](images/wizard/en/grid.png)

### 6. Taxes and local fees

Only **full** includes this screen. Enter percentages as whole percentages and local charges as annual amounts. Leave these fields at zero to reproduce the example.

[![Taxes and local fees](images/wizard/en/other.png)](images/wizard/en/other.png)

### 7. First interval

Enter 15 days, 120 normal kWh at €0.10 and 30 reduced kWh at €0.05. Use final rates after discounts.

[![First interval](images/wizard/en/segment.png)](images/wizard/en/segment.png)

### 8. Finish the period

Check the remaining quantities before submitting. Use 15 days, 120 normal kWh at €0.14 and 30 reduced kWh at €0.05. The two intervals give €31.80 of energy charges.

[![Finish the period](images/wizard/en/segment-end.png)](images/wizard/en/segment-end.png)

### 9. Reconcile the statement

Use reduced YKO rates of 0.01, 0.02 and 0.03. Only the first band applies here. Add a €10 deposit, €5 advance and −€1 previous balance. Enter €39.40 as **Actual payable**. Enter each item once.

[![Reconcile the statement](images/wizard/en/statement.png)](images/wizard/en/statement.png)

### 10. Check the result

Energy €31.80 + fixed €3 + YKO €0.60 = **€35.40**. After movements the payable is **€39.40** and the difference is zero. Choose **edit** to correct movements, **rebuild** to redo intervals or **save → Submit** to finish.

[![Check the result](images/wizard/en/review.png)](images/wizard/en/review.png)

## Alternative paths

### Ongoing monitoring

Choose **Configure → live → full**. For a standard dual-zone plan leave the solar section closed. Enter the cumulative reading on the first day of tracking. In this example the meter was at 1,000 kWh and is now at 1,300 kWh. Choose **deddie**, **automatic** and **Prices change monthly**. The first cycle can be partial.

[![Ongoing monitoring](images/wizard/en/live.png)](images/wizard/en/live.png)

Open **Cycle details, forecast and history** for the manual forecast end or history retention. Keep **previous** to flag estimated prices when a new price is missing. Use **Configure → Manage submeters** even with automatic cycles.

![Cycle details](images/wizard/en/timing.png)

### A bill ending on the 22nd

Use **Billing cycle → automatic**. Leave **Last billing day** blank for a calendar month. For a consumption period of 23 November through 22 December, enter **22**. Check the consumption dates, as the bill may be issued later. The screenshot shows the next period, starting 23 December. Supply your own opening reading. For a fixed tariff leave **Prices change monthly** off.

![Last billing day](images/wizard/en/closing.png)

The summary projects costs and kWh through 22 January. The breakdown shows charges through today. The following example is a separate synthetic supply with 70 kWh to date. In native dashboards use `sensor.energycost_forecast_bill` and `sensor.energycost_forecast_bill_energy` for the cycle. Monthly sensors and the budget still follow the calendar. The average forecast needs one elapsed day, rolling and weighted forecasts need seven complete days.

![Bill and forecast across the year boundary](images/wizard/en/cycle-card.png)

### Γ1/Γ1Ν tiers

In **Supply → Tiered pricing**, choose **threshold**, **days30** and the threshold stated in the contract. Enter both normal prices and the reduced price. Use the supplier’s final rates for the chosen month. Leave **Discounts, services and contract dates** closed if there are no additional terms. The rates below are illustrative.

![Threshold and 30-day basis](images/wizard/en/tiers.png)

### Live dual-zone billing from 1.1.0

Choose **live → full**, **none** and leave **Use time windows** off. Under **Automatic reduced zone**, select **deddie** for the seasonal schedule or **meter** for a separate register. Complete **Supply**, **Regulated charges** and **Taxes and other charges**, then finish with one of these forms. All examples are synthetic.

**deddie** with 60 reduced kWh so far. Enter 0 at the start. Leave blank when editing prices within the same period.

![Schedule estimate](images/wizard/en/dual.png)

**meter** with a 100 kWh opening on the reduced register. A current reading of 160 kWh gives 60 reduced kWh.

![Reduced register](images/wizard/en/register.png)

### Monthly prices

After completing setup, open **Configure → Change monthly rates**. Select the current or next month. Only select a dated closed period if correcting it.

![Choose a month](images/wizard/en/monthly.png)

Check the fixed fee, normal rates, reduced rate and limit. These are sample values, not a January price announcement. Choose **Confirm these rates → Submit**. Keep the existing meter readings.

![Final monthly prices](images/wizard/en/rates.png)

If payment timing affects the rate, expand **On time payment and late rates** before submitting. Fill in all **Late** fields, including unchanged amounts. Use **On time payment** to choose the applicable set. Leave the section untouched if you have only one set.

![Optional late prices](images/wizard/en/payment.png)

### Enter intervals as text

Enable **Reconcile statement** and leave **Guide me through subperiods** off. Each row gives days, normal kWh, normal rate, reduced kWh and reduced rate. Use either this method or the guided steps.

[![Enter intervals as text](images/wizard/en/manual.png)](images/wizard/en/manual.png)

### Free hours without solar

Choose **Solar setup → none** and enable **Use time windows**. Here 12 of 100 imported kWh fall in a free daily window from 13:00 to 16:00. Use the actual measured totals. This affects the energy rate only.

[![Free hours without solar](images/wizard/en/windows.png)](images/wizard/en/windows.png)

### Solar generation

The live examples use opening readings of 420 kWh exported and 900 kWh generated. Net metering shows a 35 kWh prior credit and net billing uses €0.06/kWh.

For **live → pv** select distinct generation and export sensors. Enter their opening readings in kWh. This mode tracks production and self-use.

[![Solar generation](images/wizard/en/solar.png)](images/wizard/en/solar.png)

### Solar on a closed bill

For **closed → pv** enter totals for the period. Generation of 180 kWh and exports of 60 kWh give 120 kWh of self-use without battery flows.

[![Solar on a closed bill](images/wizard/en/solar-closed.png)](images/wizard/en/solar-closed.png)

<a id="solar-cycles"></a>

### Automatic solar billing

Open **Settings → Devices & services → EnergyCost → Configure → Edit plan and billing settings**. First setup opens the wizard directly. Choose **live → Manual / Current → Solar and time windows → net_metering**. Leave **Use time windows** off.

In **Live tracking** choose **automatic**. Leave **Last billing day** blank for calendar months. Enter 26 only if bills consistently close on the 26th. The next cycle runs from the 27th through the 26th. **Cycle details, forecast and history** sets the forecast method and retention (1–60 months).

[![Automatic solar billing · live](images/solar-live-en.png)](images/solar-live-en.png)

For **net_metering**, enable **Carry forward energy credit** if your contract allows it. With 500 kWh imported, 800 exported and zero opening credit, 300 kWh carry forward. When disabled, the next period starts at zero. **Final settlement date** closes the period once at the end of that day and clears carry-over. Only enter a date confirmed by your contract.

[![Automatic solar billing · virtual-special](images/solar-virtual-special-en.png)](images/solar-virtual-special-en.png)

Use **Configure → Correct opening energy credit** to replace the entire opening credit of the current period. Closed bills stay unchanged. These screenshots use virtual meters. Direct setups also select export and production sensors.

[![Automatic solar billing · credit](images/solar-credit-en.png)](images/solar-credit-en.png)

<a id="storage"></a>

### Battery with direct meters

1. Configure **live** solar without time windows. For Huawei Solar with SUN2000 and LUNA2000, check units and direction first. Select **Grid import meter** (for example **power_meter_consumption**), **Grid export meter** (**power_meter_exported**) and **Generation meter** for AC output (**inverter_total_yield**). Names vary. Compare changes with the utility meter.
2. After saving, open **Configure → Battery storage**. Choose **ac** when inverter output already accounts for the battery. Use **dc** only for production upstream of storage, such as **inverter_total_dc_input_energy**. DC estimates exclude conversion losses and cannot support site-based YKO.

![AC and cumulative meters](images/solar-battery-en.png)

3. Prefer **energy → Submit**. Choose separate cumulative **Total charge** and **Total discharge** sensors such as **batteries_total_charge** and **batteries_total_discharge**. Enter their readings at period start in **Charge baseline (kWh)** and **Discharge baseline (kWh)**. Both readings of 100 are examples. Select **Submit**.

![Opening readings](images/solar-battery-meters-en.png)

4. Alternatively select **power** with **batteries_charge_discharge_power** in W or kW. Set **Positive power means** to **charge** if charging is positive, otherwise **discharge**. Both baselines now mean kWh already charged and discharged since period start each time you save. After a gap or restart, re-enter updated totals if **check_battery** appears. Select **off** to disable tracking. Recheck settings after changing the start or meters.
5. With 5 kWh imported, 20 generated and 2 exported, AC site use is 23 kWh. DC production with 8 charged and 7 discharged gives approximately 22 kWh. Grid billing uses the same imports and exports. Estimated self-use cannot distinguish the source of stored energy.

![Bill and solar cards after offset](images/solar-storage-cards-en.png)

### Advances before VAT

For **closed → full** with **net_metering** and **Reconcile statement**, enter a positive amount in **Previous advances to deduct €**. Enable **Deduct advance before VAT** only if the advance reduces the taxable base at the same rate. At 6% VAT a €20 advance reduces payable by €21.20. Period cost stays unchanged. Leave unchecked for VAT-inclusive advances.

[Statement reconciliation screenshot](images/solar-statement-en.png)

<a id="solar-alerts"></a>

### Reminder before final settlement

1. Open **Settings → Devices & services → EnergyCost → Configure → Edit plan and billing settings**. Go to **Virtual solar readings** or **Solar and time-of-use rates**, depending on your meters. For automatic **net_metering** with **Carry forward energy credit**, enter the confirmed last day of credit in **Final settlement date** and finish the wizard. Leave it blank if unknown. This date closes the period and resets credit the following day. Do not enter a payment deadline or routine meter reading date.
2. Reopen **Configure → Surplus settlement reminders**. Check the date and enable **Show local notifications**.
3. In **Days before settlement**, enter up to 12 comma-separated integers from 0 to 365. The default **30, 7, 1, 0** includes settlement day.
4. Set **Minimum surplus (kWh)** to **10** for balances of at least 10 kWh or leave **0** for any positive balance. Choose **en** under **Notification language**.
5. For push, select your own devices under **Push to phones (optional)**. The example uses a simulated phone and tablet. Leave the list empty for local reminders only. Select **Submit**. If the list is missing, check [Companion App setup](guide.md#push-to-a-phone-or-tablet).

![Reminder days and minimum surplus](images/solar-settlement-alert-en.png)

In this example, **Notifications** shows 54.64 kWh seven days before final settlement. This is the estimated balance when the reminder was sent. It may change before settlement.

![Seven-day surplus reminder in English](images/solar-notice-en.png)

### Net metering

Choose **net_metering**. Enter any previous energy credit in kWh and check the YKO basis against your contract. Leave time windows off.

[![Net metering](images/wizard/en/metering.png)](images/wizard/en/metering.png)

### Net billing

Choose **net_billing** and specify the compensation per exported kWh. The export value is reported separately. Avoid entering the same credit twice.

[![Net billing](images/wizard/en/billing.png)](images/wizard/en/billing.png)
