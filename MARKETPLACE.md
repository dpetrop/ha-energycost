# EnergyCost · Marketplace

Document version: 3<br>
Last modified: 2027-01-01

[English](README.md) · [Ελληνικά](README.el.md) · [Release notes](https://github.com/dpetrop/ha-energycost/releases/latest) · [Catalog PR #17642](https://github.com/hacs/default/pull/17642)

## Install or update

1. Search for **EnergyCost** in **Marketplace → Browse** or **HACS**. You can also use [Open EnergyCost in Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=dpetrop&repository=ha-energycost&category=integration) on Home Assistant 2026.11 or later. For a separate HACS installation use [Open in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=dpetrop&repository=ha-energycost&category=integration). If the link does not open your instance, follow the [manual steps](README.md#install-via-marketplace-or-hacs).
2. Confirm **dpetrop/ha-energycost** and **Integration**. For a new installation, select **Install** in Marketplace or **Download** in HACS. For an existing installation, select **Update** when available. Restart Home Assistant afterwards.
3. For a new supply use **Settings → Devices & services → Add integration → EnergyCost**. For an existing supply [open EnergyCost](https://my.home-assistant.io/redirect/integration/?domain=energycost) and choose **Configure**. See the [illustrated guide](docs/wizard.md).
4. Keep using the same update method. Copying files over a Marketplace installation can leave the installed version out of sync. Compare it with the [latest release](https://github.com/dpetrop/ha-energycost/releases/latest) before updating.

## Εγκατάσταση ή ενημέρωση

1. Αναζήτησε το **EnergyCost** στο **Marketplace → Browse** ή στο **HACS**. Εναλλακτικά, [άνοιξε το EnergyCost στο Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=dpetrop&repository=ha-energycost&category=integration) από Home Assistant 2026.11 και μετά. Για ξεχωριστή εγκατάσταση HACS χρησιμοποίησε το [Open in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=dpetrop&repository=ha-energycost&category=integration). Αν δεν ανοίγει η εγκατάστασή σου, δες τις [εναλλακτικές οδηγίες](README.el.md#εγκατάσταση-μέσω-marketplace-ή-hacs).
2. Έλεγξε ότι βλέπεις **dpetrop/ha-energycost** και **Integration**. Για νέα εγκατάσταση πάτησε **Install** στο Marketplace ή **Download** στο HACS. Για υπάρχουσα εγκατάσταση πάτησε **Update** όταν είναι διαθέσιμο. Στη συνέχεια κάνε επανεκκίνηση του Home Assistant.
3. Για νέα παροχή άνοιξε **Settings → Devices & services → Add integration → EnergyCost**. Για υπάρχουσα παροχή [άνοιξε το EnergyCost](https://my.home-assistant.io/redirect/integration/?domain=energycost) και πάτησε **Configure**. Δες τον [οδηγό με εικόνες](docs/wizard.el.md).
4. Χρησιμοποίησε την ίδια μέθοδο ενημέρωσης. Η αντιγραφή αρχείων πάνω από εγκατάσταση Marketplace μπορεί να αφήσει παλιά ένδειξη έκδοσης. Πριν την ενημέρωση σύγκρινε με την [τελευταία έκδοση](https://github.com/dpetrop/ha-energycost/releases/latest).


<a id="rc"></a>

## Test v1.5.0-rc.1

1. Keep a full backup before testing. The stable channel remains on v1.4.0. Open the [prerelease](https://github.com/dpetrop/ha-energycost/releases/tag/v1.5.0-rc.1). If your installer offers version selection, explicitly choose **v1.5.0-rc.1**. If it is unavailable, use a separate test instance for the manual install below.
2. On a clean test instance, extract the tagged **Source code (zip)**. Copy only the inner `custom_components/energycost` directory to `/config/custom_components/energycost`. Check that `manifest.json` is directly inside it. Restart Home Assistant and refresh the browser.
3. Check **Settings → Devices & services → EnergyCost**. For upgrades keep the existing entry and verify the opening readings, credit, tariff and billing cycle before enabling new options. For a first installation use **Add integration**.
4. Compare [solar readings and battery flow](docs/wizard.md#storage) against a meter over the same period. Test reminders with a confirmed date only. Setting a final settlement date changes the billing cycle.
5. To roll back, restore the pre-test backup including configuration and EnergyCost storage. A code downgrade alone cannot undo a closed billing cycle.

<a id="rc-el"></a>

## Δοκιμή v1.5.0-rc.1

1. Κράτησε πλήρες αντίγραφο ασφαλείας. Η σταθερή έκδοση παραμένει η v1.4.0. Άνοιξε την [υποψήφια έκδοση](https://github.com/dpetrop/ha-energycost/releases/tag/v1.5.0-rc.1). Αν υπάρχει επιλογή έκδοσης, διάλεξε ρητά **v1.5.0-rc.1**. Αν δεν εμφανίζεται, χρησιμοποίησε ξεχωριστή δοκιμαστική εγκατάσταση για το επόμενο βήμα.
2. Για καθαρή εγκατάσταση αποσυμπίεσε το **Source code (zip)** του συγκεκριμένου tag. Αντέγραψε μόνο το εσωτερικό `custom_components/energycost` στο `/config/custom_components/energycost`. Το `manifest.json` πρέπει να βρίσκεται απευθείας εκεί. Κάνε επανεκκίνηση του Home Assistant και ανανέωσε τον browser.
3. Στο **Settings → Devices & services → EnergyCost** κράτησε την υπάρχουσα παροχή αν κάνεις αναβάθμιση. Έλεγξε αρχικές ενδείξεις, πίστωση, τιμολόγιο και κύκλο πριν ενεργοποιήσεις νέες επιλογές. Για πρώτη εγκατάσταση επίλεξε **Add integration**.
4. Σύγκρινε τις [ροές ενέργειας και μπαταρίας](docs/wizard.el.md#storage) με τον μετρητή για την ίδια περίοδο. Για υπενθυμίσεις χρησιμοποίησε μόνο επιβεβαιωμένη ημερομηνία τελικής εκκαθάρισης, αφού επηρεάζει τον κύκλο.
5. Για επιστροφή επανάφερε το πλήρες αντίγραφο με τις ρυθμίσεις και τα αποθηκευμένα δεδομένα. Η υποβάθμιση κώδικα από μόνη της δεν αναιρεί το κλείσιμο περιόδου.
