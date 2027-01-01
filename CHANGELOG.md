# EnergyCost changelog

- Document version: 20
- Last modified: 2027-01-01

## 1.5.0-rc.1 · 2027-01-01 · Prerelease

[Testing and rollback](MARKETPLACE.md#rc) · [Δοκιμή και επαναφορά](MARKETPLACE.md#rc-el)

- Add optional live AC/DC storage tracking using two energy registers or signed power with direct grid meters. Keep battery corrections separate from grid settlement.
- Distinguish new surplus, opening credit used and remaining credit on the solar card and in CSV. Correct the net metering bill caption and show forecast sample count.
- Support advances deducted before VAT when reconciling full net metering bills.

- Support optional Companion App push to selected phones alongside local reminders. A failed phone does not interrupt billing or other recipients.
- Add optional local surplus reminders for live net metering with a confirmed final settlement date, configurable days, language and minimum credit.

- Support automatic solar cycles, optional net metering credit carry, one-time final settlement, opening credit corrections and solar columns in history exports.
- Project measured import, export and generation separately and estimate the bill after settlement. Expose history coverage and forecast quality.
- Keep existing manual entries and direct or virtual meters. Time windows and batteries remain outside the solar projection model.

## 1.4.0 · 2026-12-31

- Add virtual grid meters for solar installations without batteries. Select whole-house demand and AC generation in W or kW during setup, without YAML.
- Track import and export power and cumulative import, export and production. Keep energy totals across restarts and skip gaps in source data.
- Keep existing direct meter entries unchanged. Virtual readings are estimates and require a whole-house load sensor that includes solar self-consumption.

## 1.3.2 · 2026-12-30

- Load the Athens time zone once at module import. Payment switch setup, live billing and dual-zone calculations reuse it without loading time zone data on the Home Assistant event loop.

## 1.3.1 · 2026-12-30

- Disable obsolete entities without deleting registry IDs or overriding user preferences.
- Enable budget metrics and payment controls only when configured.
- Explain missing calendar readings in History days and the usage card.

## 1.3.0 · 2026-12-30

- Phase 4B adds offline supply templates with source and month checks, guided meter allocation across cycles and shortcuts for editing existing supplies.
- Added bilingual Docker walkthroughs for DEI and nested meters. Includes separate fixed-contract and monthly variable-price examples.

## 1.2.1 · 2026-12-30

- Optionally enter the last billing day. Forecast costs and energy across months while preserving measured tariff intervals and legacy custom start dates.

## 1.2.0 · 2026-12-29

- Group optional wizard fields in expandable sections. Refresh both visual guides with dual-zone and monthly price examples.

- Schedule local monthly prices, choose tier and billing periods, and track provisional costs. Compare retained bills, correct a selected period and export CSV. Existing entries keep manual periods.

## 1.1.0 · 2026-12-29

- Track reduced import using a separate register or the Greek seasonal schedule. Live estimates now support separate YKO bands, full costs and forecasts using the measured zone split.

## 1.0.0 · First public release

- Estimate Greek electricity bills offline, reconcile closed statements and compare actual amounts with forecasts.
- Configure dual-zone subperiods, solar, time windows and submeter allocation. Use the included dashboard cards and optional notification blueprints.
- Added installation instructions for Marketplace and HACS. Automatic price updates are outside this release.

## 0.8.0 · Development milestone

- Enter a provider and plan directly under **Configure → Supply**. Both labels are optional. Older free-form names remain available.
- Start from an optional local CSV row and complete missing numeric fields in the relevant forms. A missing rate cannot silently become a free rate.
- Added English and Greek setup instructions, a contribution guide, a security policy and issue templates.

## 0.7.3 · Private development milestone

- Added guided setup for live and closed periods, dual-zone intervals and statement reconciliation.
- Added selectable solar schemes, time windows, submeter allocation, local forecasts and budget alerts.
- Included built-in dashboard cards, example dashboards, blueprints and bilingual visual guides.

These milestones have not been published as GitHub releases. Pricing remains offline.
