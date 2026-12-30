# Installation example · Home Assistant Green

**EnergyCost 1.3.0** · [Meters and later changes](meters.md) · [DEI walkthroughs](dei.md)

First-time **Configure** opens the wizard directly. For an existing supply select **Edit plan and billing settings** first to reopen the full wizard. In 1.2.1 use **Billing mode → monthly** for rate changes and enter submeters as text.

- Document version: 5
- Last modified: 2026-12-30

[Ελληνικά](green.el.md) · [Visual setup guide](wizard.md) · [Settings](guide.md)

This installation inspired EnergyCost. Screenshots from the original Home Assistant Green dashboard show actual consumption for **1–29 December 2026**. The card estimates charges to date and projects the month-end cost. The card identifies the plan as **ΔΕΗ myHome Online 08.26**. EnergyCost itself was tested separately in Docker with synthetic data.

## Home · Monthly forecast

![Consumption, estimated cost and month-end forecast](images/green-home.png)

The compact view of the local `modern-energy` card shows consumption and cost to date. It projects the month-end bill from the current daily average. Tap the card to open **Energy**.

## Energy · Bill breakdown

![Monthly consumption by load, cost groups and budget](images/green-energy.png)

The full view of the same card splits consumption between the apartment, residual usage, vehicle charging and the heat pump. The bill estimate uses the main meter and groups supply, regulated and other charges. The screenshot also shows charging cost per 100 km, cost per thermal kWh, the monthly budget and a comparison of the first 28 complete days with November.

## Charge details

Under **Energy → Month**, select a category to see its calculation. The three subtotals add up to the estimated cost for the period.

### Supply charges

The subtotal includes the prorated fixed fee, energy charge and discounts.

![Expanded supply charges with the individual discounts](images/green-supply.png)

### Regulated charges

![Transmission, distribution, YKO bands and ETMEAR](images/green-regulated.png)

### Other charges

![Taxes, municipal charges, property levy and public broadcasting fee for the period](images/green-other.png)

## Mobile view

At 412 CSS pixels wide, readings appear in two columns and the expanded supply charges sit below the chart. The screenshot shows the full card in a mobile-width browser viewport.

![Mobile monthly view with expanded supply charges](images/green-mobile.png)

## Equipment and data sources

| Equipment | Role |
|---|---|
| Home Assistant Green | Hosts the original dashboard and meter history |
| Shelly Wall Display XL | Wall-mounted display |
| 2 × Shelly Pro 3EM | Main import meter and apartment submeter |
| Shelly Pro 4PM | Metered circuit that the dashboard attributes to charging |
| Midea heat pump | Electrical energy from Midea Heat Pump Cloud |

The meters use the [Shelly integration](https://www.home-assistant.io/integrations/shelly/). EnergyCost accepts compatible cumulative energy sensors in Wh or kWh. Charging measures the circuit and can include other loads connected to it.

## Test the allocation with synthetic readings

Over one period assume 600 kWh at the main meter, 420 at the apartment, 90 for charging and 100 at the pump. The apartment meter already includes the pump.

| Category | Calculation | kWh |
|---|---|---:|
| Apartment excluding pump | 420 − 100 | 320 |
| Heat pump | Measured | 100 |
| Charging | Measured at circuit | 90 |
| Remaining usage | 600 − 420 − 90 | 90 |
| **Total** | 320 + 100 + 90 + 90 | **600** |

**Storage** represents the residual, including any meter differences or losses. EnergyCost labels this as unallocated consumption.

Use **Configure → Manage submeters** for guided setup. Text input is also available. To reproduce the hierarchy under **live → Submeters, one per line**, replace these fictional sensor names and opening readings with your own. The numbers below are cumulative readings in kWh at the start of the period.

```text
sensor.example_flat;main;1200
sensor.example_charging;main;450
sensor.example_heat;sensor.example_flat;300
```

## HACS cards on the original dashboard

| Card | View | Purpose |
|---|---|---|
| [ApexCharts Card](https://github.com/RomRider/apexcharts-card) | Energy | Daily and monthly kWh columns |
| [Mini Graph Card](https://github.com/kalkih/mini-graph-card) | Energy | Power over the last 24 hours |
| [Mushroom](https://github.com/piitaya/lovelace-mushroom) | Energy, Home | Summary cards and entity controls |
| [Bubble Card](https://github.com/Clooos/Bubble-Card) | Home | Additional dashboard controls |
| [Navbar Card](https://github.com/joseluis9595/lovelace-navbar-card) | Energy, Home | Navigation between views |

These cards surround the locally developed `modern-energy` card in the original dashboard. EnergyCost ships its own cards and does not require these extras. See the [ready-to-use dashboard](../examples/dashboards/energycost.yaml) or the [native card alternative](../examples/dashboards/native.yaml).

## Keeping an existing card

Installing EnergyCost does not automatically connect a custom card. Test a copy with [your contract edition](dei.md). Keep Recorder for historical ranges, mileage and heating efficiency. Use `energy_month`, `month_cost` and `forecast_month_cost` for calendar months. For a 23rd–22nd bill use `consumption`, `total` and `forecast_bill`. Never mix bill-period line items with a calendar total. Monthly results require a month-start reading. EnergyCost does not backfill from Recorder. The private card adaptation is outside the distribution.
