# EnergyCost for Home Assistant

[Ελληνικά](README.el.md) · [Configuration guide](docs/guide.md) · [Example dashboard](examples/dashboards/energycost.yaml)

[Visual setup guide](docs/wizard.md) · [HA Green example](docs/green.md)

[Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

- Document version: 5
- Last modified: 2026-12-29

Estimate the cost of electricity in Greece from a cumulative import meter. Choose a billing period, see each charge, set a monthly budget and compare the estimate with a supplier bill. One configuration entry represents one supply.

**Development preview.** Minimum supported Home Assistant version 2026.3.0. Clean setup tested on 2026.3.0 and 2026.12.3 with synthetic meters. No HACS default listing or public release yet. This independent project has no affiliation with the regulator or any supplier. Rates come from your own settings or a local CSV. No price service or cloud account is required by EnergyCost.

![English EnergyCost cards showing monthly usage, budget, bill, prices and solar balance](docs/images/dashboard-en.png)

*Real cards rendered with synthetic example states. The panels illustrate independent features. All amounts are illustrative.*

## Install from a local copy

1. Copy the entire [energycost directory](custom_components/energycost) to `/config/custom_components/energycost`. Check that `manifest.json` is directly inside it. Keep your local configuration outside that directory.
2. Restart Home Assistant. Open **Settings → Devices & services → Add integration → EnergyCost**.
3. Choose a cumulative grid import sensor in Wh or kWh. Enter a name such as `EnergyCost` and the supply rate in €/kWh.
4. Open **Configure → Plan source → Manual / Current**. Choose the period and scope. Under **Supply**, enter the optional provider and plan name, then complete the charges. No CSV is needed. The initial entry alone exposes only a basic rate.
5. Check **Developer tools → States** for the sensor ending in `_total`. Use the part between `sensor.` and `_total` as the card prefix.

Once a public repository and release are available, HACS users will be able to add its GitHub URL under **HACS → Custom repositories**, choose **Integration**, download EnergyCost and restart before step 2. That installation path has not yet been verified.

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
