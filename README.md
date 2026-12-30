# EnergyCost for Home Assistant

**EnergyCost 1.3.1** · [Entity status](docs/guide.md#entity-status) · [Meters and later changes](docs/meters.md) · [DEI walkthroughs](docs/dei.md)

First-time **Configure** opens the wizard directly. For an existing supply select **Edit plan and billing settings** first to reopen the full wizard. In 1.2.1 use **Billing mode → monthly** for rate changes and enter submeters as text.

[Ελληνικά](README.el.md) · [Configuration guide](docs/guide.md) · [Example dashboard](examples/dashboards/energycost.yaml)

[Visual setup guide](docs/wizard.md) · [HA Green example](docs/green.md)

[Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

- Document version: 13
- Last modified: 2026-12-30

**Billing day** · Leave it blank for calendar months or [enter 22 for a bill closing on the 22nd](docs/wizard.md#a-bill-ending-on-the-22nd).

**1.2.0** adds [local monthly prices, automatic billing cycles and CSV history](docs/guide.md#monthly-rates-and-billing-cycles).

Estimate the cost of electricity in Greece from a cumulative import meter. Choose a billing period, see each charge, set a monthly budget and compare the estimate with a supplier bill. One configuration entry represents one supply.

Minimum supported Home Assistant version 2026.3.0. Clean setup tested on 2026.3.0 and 2026.12.3 with synthetic meters. Add the repository by URL until it is in the default catalog. This independent project has no affiliation with the regulator or any supplier. Rates come from your own settings or a local CSV. No price service or cloud account is required by EnergyCost.

**Starting with 1.1.0**, choose **live → full** for automatic dual-zone billing. See the [illustrated guide](docs/wizard.md) for the Greek schedule and separate register options.

![English EnergyCost cards showing monthly usage, budget, bill, prices and solar balance](docs/images/dashboard-en.png)

*Real cards rendered with synthetic example states. The panels illustrate independent features. All amounts are illustrative.*

## Install via Marketplace or HACS

Use `https://github.com/dpetrop/ha-energycost`. Choose one installation method.

- **Marketplace → Browse → Add from link** (Home Assistant 2026.12.3). Read the community warning. Paste the URL in **GitHub link** and select **Add**. If prompted, complete **Connect GitHub → Continue** and return to Marketplace. Choose **Integration** if asked and select **Install**. Continue at step 2 below.
- For a separate HACS installation, open **HACS → ⋮ → Custom repositories**. Paste the URL, choose **Integration → Add**, then open EnergyCost and select **Download**. Continue at step 2. [HACS instructions](https://www.hacs.xyz/docs/faq/custom_repositories/)

## Manual installation and first setup

1. Copy the entire [energycost directory](custom_components/energycost) to `/config/custom_components/energycost`. Check that `manifest.json` is directly inside it. Keep your local configuration outside that directory.
2. Restart Home Assistant. Open **Settings → Devices & services → Add integration → EnergyCost**.
3. Choose a cumulative grid import sensor in Wh or kWh. Enter a name such as `EnergyCost` and optionally the supply rate in €/kWh.
4. Open **Configure → Plan source → Manual / Current**. Choose the period and scope. Under **Supply**, enter the optional provider and plan name, then complete the charges. No CSV is needed. Alternatively choose **Local catalog** to load a template.
5. Check **Developer tools → States** for the sensor ending in `_total`. Use the part between `sensor.` and `_total` as the card prefix.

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

EnergyCost calculates locally. HA stores settings, meter readings and derived costs. Backups and Recorder history can contain these. Never post raw bills, credentials, full configurations, logs, location data or screenshots with identifiers. Reproduce problems with synthetic readings. Review the [limitations](docs/guide.md#limitations) before comparing bills. The result is an estimate. [MIT license](LICENSE) covers the project code.
