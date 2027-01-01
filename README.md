# EnergyCost for Home Assistant · 1.5.0-rc.1

<!-- ha-marketplace:exclude-start -->
Document version: 22<br>
Last modified: 2027-01-01

<img src="custom_components/energycost/brand/icon.png" width="88" alt="EnergyCost">

[![Open EnergyCost in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=dpetrop&repository=ha-energycost&category=integration)

[English](README.md) · [Ελληνικά](README.el.md) · [Marketplace](MARKETPLACE.md) · [Release notes](https://github.com/dpetrop/ha-energycost/releases/tag/v1.5.0-rc.1)
<!-- ha-marketplace:exclude-end -->

[Release candidate · Testing and rollback](MARKETPLACE.md#rc)

[Solar cycles and bill forecasts](docs/wizard.md#solar-cycles) · Local estimates and opening credit corrections.

[Battery storage and net metering](docs/wizard.md#storage)

[Virtual grid meters from two power sensors without YAML](docs/guide.md) for solar installations without storage.

Estimate the cost of electricity in Greece from a cumulative import meter. Choose a billing period, see each charge, set a monthly budget and compare the estimate with a supplier bill. One configuration entry represents one supply.

Choose a plan from **Local catalog**, enter your own rates or load a local CSV. Calculations run locally. The catalog contains dated tariff examples and does not fetch price updates.

[Configuration guide](docs/guide.md) · [Example dashboard](examples/dashboards/energycost.yaml) · [Visual setup guide](docs/wizard.md) · [HA Green example](docs/green.md)

[Entity status](docs/guide.md#entity-status) · [Meters and later changes](docs/meters.md) · [DEI walkthroughs](docs/dei.md)

[Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

Minimum supported Home Assistant version 2026.3.0. Clean setup tested on 2026.3.0 and 2026.12.3 with synthetic meters. This project is independent of the regulator and electricity suppliers.

**Billing day** · Leave it blank for calendar months or [enter 22 for a bill closing on the 22nd](docs/wizard.md#a-bill-ending-on-the-22nd).

For automatic dual-zone tracking choose **live → full**. See [monthly rates and billing cycles](docs/guide.md#monthly-rates-and-billing-cycles).

![English EnergyCost cards showing monthly usage, budget, bill, prices and solar balance](docs/images/dashboard-en.png)

*Real cards rendered with synthetic example states. The panels illustrate independent features. All amounts are illustrative.*

<!-- ha-marketplace:exclude-start -->
## Install via Marketplace or HACS

Search for **EnergyCost** in **Marketplace → Browse** or **HACS**. Open the **dpetrop/ha-energycost** integration.

- In Marketplace, select **Install**.
- In HACS, select **Download**.

If EnergyCost is missing from the search results, try the [Marketplace button](https://my.home-assistant.io/redirect/marketplace_repository/?owner=dpetrop&repository=ha-energycost&category=integration) or [open EnergyCost in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=dpetrop&repository=ha-energycost&category=integration). After installation, continue with [First setup](#first-setup).

### Manual installation

Copy the entire [energycost directory](custom_components/energycost) to `/config/custom_components/energycost`. Check that `manifest.json` is directly inside it. Keep your local configuration outside that directory.
<!-- ha-marketplace:exclude-end -->

## First setup

[Open the installed integration](https://my.home-assistant.io/redirect/integration/?domain=energycost) · For changes to an existing supply select **Configure → Edit plan and billing settings**.

1. Restart Home Assistant. Open **Settings → Devices & services → Add integration → EnergyCost**.
2. Choose a cumulative grid import sensor in Wh or kWh. Enter a name such as `EnergyCost` and optionally the supply rate in €/kWh.
3. Open **Configure → Plan source → Manual / Current**. Choose the period and scope. Under **Supply**, enter the optional provider and plan name, then complete the charges. No CSV is needed. Alternatively choose **Local catalog** to load a template.
4. Check **Developer tools → States** for the sensor ending in `_total`. Use the part between `sensor.` and `_total` as the card prefix.

## Check the first result

For a synthetic test, choose `supply`, a closed 30-day period, opening 1,000 kWh, closing 1,300 kWh, `flat`, rate 0.12 €/kWh and fixed fee €3. Set all other charges to zero. Expect **300 kWh and €39.00**. For live readings, select **Billing mode → live**. Enter the real opening reading for your chosen start day.

## Add a card

Open **Edit dashboard → Add card → Manual**. Substitute your own prefix.

```yaml
type: custom:energycost-summary
prefix: energycost
language: en
```

[Full setup and Shelly example](docs/guide.md) · [Native HA cards](examples/dashboards/native.yaml) · [Local tariff template](examples/energycost.csv) · [Notification blueprints](examples/blueprints)

## Privacy and accuracy

Optional [settlement reminders](docs/wizard.md#solar-alerts) stay in Home Assistant unless you select a mobile device. Push sends the date and estimated kWh through the Companion App.

EnergyCost calculates locally. HA stores settings, meter readings and derived costs. Backups and Recorder history can contain these. Never post raw bills, credentials, full configurations, logs, location data or screenshots with identifiers. Reproduce problems with synthetic readings. Review the [limitations](docs/guide.md#limitations) before comparing bills. The result is an estimate. [MIT license](LICENSE) covers the project code.
