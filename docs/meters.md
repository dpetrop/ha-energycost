# One supply, several meters and later changes

- Document version: 2
- Last modified: 2026-12-30

[Ελληνικά](meters.el.md) · [DEI](dei.md) · [All settings](guide.md)

## 1. Which meter goes where?

1. In **Developer tools → States** find cumulative imported energy for the entire supply. Look for **energy**, **total** or **total_increasing**, Wh or kWh. With a three-phase Shelly Pro 3EM use combined import once. Avoid power in W, export, daily counters and individual phases.
2. Open **Settings → Devices & services → Add integration → EnergyCost**. Enter a recognizable **Supply name** and select that sensor under **Grid import meter**. Leave **Supply rate** blank for the catalog. Press **Submit**. Finish **Configure** before expecting a bill.

![Grid import meter](images/wizard/en/user.png)

3. Open **Configure → live**. Enter the opening reading in the main sensor's unit on **Period start**. Without past readings start today. Select **off** for one zone, **deddie** for schedule-based allocation or **meter** for a separate reduced register selected later in **Dual-zone tracking**. Both zones must already be in the main total. Never add the reduced register as a submeter. Finish the [price steps](dei.md).
4. For another independent bill use **Settings → Devices & services → EnergyCost → Add service** with a separate main meter. For loads already included in this bill follow section 3 below.

## 2. Three months later

Open **Settings → Devices & services → EnergyCost**. Find your existing supply by name and select its gear (**Configure**). The menu depends on your configuration.

![Manage supply](images/catalog/en/manage.png)

- **Change monthly rates** appears with automatic cycles and monthly pricing. Select the affected month → **Submit** → verify all prices and the fixed fee → **Confirm these rates → Submit**. Avoid dated closed bills unless correcting them.
- **Update regulated charges and fees** for live **regulated** or **full**. Review **Regulated charges → Submit**. With **full**, change e.g. **Municipal fees** from 100 to 110 €/year in **Taxes and other charges → Submit**. Verify that kWh are unchanged. The new fees apply to the open estimate, including elapsed days.
- **Edit plan and billing settings → Manual / Current** keeps existing terms. Change the desired field, e.g. forecast or reduced YKO, and submit every screen to the end. Keep the original start and opening for the same meter and cycle. Leave **Reduced kWh so far** blank for continuing **deddie** tracking. A new template replaces supply prices and the monthly schedule. Record pending rates first. For a different billing boundary use the new period's actual opening. The main sensor is fixed per entry. For a replacement with a different entity ID export history first and set up a separate entry with its own baseline.
- **Compare a previous bill** appears after a bill closes. Compare amounts of the same scope. Export via **Developer tools → Actions → EnergyCost: Export history → Perform action**.

## 3. Apartment, heat pump and EV

For each load open **Configure → Manage submeters → + → Submit**. Add the parent first. The list below shows the completed example.

![Manage submeters](images/catalog/en/meters.png)

1. **Submeter → Demo flat**, **Parent meter → sensor.example_grid**, **Opening reading → 1200**, **Cost allocation → full → Submit**. Use cumulative kWh at the date shown. Divide Wh by 1000. If missing, wait for the next boundary.

![Demo flat](images/catalog/en/flat.png)

2. Repeat for **Demo heat → sensor.example_flat → 300 → full → Submit** because the apartment includes the heat pump.

![Demo heat](images/catalog/en/child.png)

3. **Demo charging → sensor.example_grid → 450 → full → Submit** assumes a separate circuit outside the apartment. Match your own wiring. Omit unused loads.

| Docker | Start → now (kWh) | Exclusive kWh / καθαρές kWh |
|---|---|---|
| Grid | 1000 → 1150 | 150 − 100 − 20 = 30 |
| Flat | 1200 → 1300 | 100 − 40 = 60 |
| Heat | 300 → 340 | 40 |
| EV | 450 → 470 | 20 |

**30 + 60 + 40 + 20 = 150 kWh**. Allocation applies to every branch. **supply** distributes energy after discounts, **variable** adds variable regulated charges and **full** shares the entire calculated cost proportionally. To edit select an existing sensor instead of +. Remove descendants first. If readings are missing across a boundary or a counter resets, check the opening before resuming allocation.

[Existing dashboard example](green.md)
