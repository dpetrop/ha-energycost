# EnergyCost για Home Assistant · 1.5.0-rc.1

<!-- ha-marketplace:exclude-start -->
Document version: 21<br>
Last modified: 2027-01-01

<img src="custom_components/energycost/brand/icon.png" width="88" alt="EnergyCost">

[![Άνοιγμα του EnergyCost στο Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=dpetrop&repository=ha-energycost&category=integration)

[English](README.md) · [Ελληνικά](README.el.md) · [Marketplace](MARKETPLACE.md) · [Σημειώσεις έκδοσης](https://github.com/dpetrop/ha-energycost/releases/tag/v1.5.0-rc.1)
<!-- ha-marketplace:exclude-end -->

[Υποψήφια έκδοση · Δοκιμή και επαναφορά](MARKETPLACE.md#rc-el)

[Αυτόματοι κύκλοι και πρόβλεψη με φωτοβολταϊκά](docs/wizard.el.md#solar-cycles) · Τοπικός υπολογισμός και διόρθωση πίστωσης.

[Μπαταρία και ενεργειακός συμψηφισμός](docs/wizard.el.md#storage)

[Εικονικοί μετρητές από δύο αισθητήρες ισχύος χωρίς YAML](docs/guide.el.md) για φωτοβολταϊκά χωρίς μπαταρία.

Υπολόγισε το κόστος ηλεκτρικού ρεύματος στην Ελλάδα από έναν αθροιστικό μετρητή εισαγωγής. Δες κάθε χρέωση, όρισε μηνιαίο προϋπολογισμό και σύγκρινε την εκτίμηση με τον λογαριασμό σου. Κάθε καταχώριση αντιστοιχεί σε μία παροχή.

Επίλεξε πρόγραμμα από το **Local catalog**, συμπλήρωσε τις δικές σου τιμές ή φόρτωσε τοπικό CSV. Οι υπολογισμοί γίνονται τοπικά. Ο κατάλογος περιλαμβάνει συγκεκριμένες εκδόσεις τιμολογίων και δεν ενημερώνεται αυτόματα.

[Οδηγός παραμετροποίησης](docs/guide.el.md) · [Παράδειγμα dashboard](examples/dashboards/energycost.yaml) · [Οδηγός με εικόνες](docs/wizard.el.md) · [Παράδειγμα HA Green](docs/green.el.md)

[Κατάσταση οντοτήτων](docs/guide.el.md#κατάσταση-οντοτήτων) · [Μετρητές και αλλαγές μετά την εγκατάσταση](docs/meters.el.md) · [ΔΕΗ βήμα προς βήμα](docs/dei.el.md)

[Αλλαγές](CHANGELOG.md) · [Συνεισφορά](CONTRIBUTING.md) · [Ασφάλεια](SECURITY.md)

Ελάχιστη υποστηριζόμενη έκδοση Home Assistant 2026.3.0. Η καθαρή εγκατάσταση δοκιμάστηκε σε 2026.3.0 και 2026.12.3 με συνθετικούς μετρητές. Το έργο είναι ανεξάρτητο από τη ΡΑΑΕΥ και τους παρόχους.

**Περίοδος χρέωσης** · Άφησε την ημέρα κενή για ημερολογιακό μήνα ή [βάλε 22 για περίοδο που κλείνει στις 22](docs/wizard.el.md#λογαριασμός-που-κλείνει-στις-22).

Για αυτόματη διζωνική παρακολούθηση διάλεξε **live → full**. Δες τις [μηνιαίες τιμές και τους κύκλους χρέωσης](docs/guide.el.md#μηνιαίες-τιμές-και-κύκλοι-χρέωσης).

![Ελληνικές κάρτες κατανάλωσης, προϋπολογισμού, ανάλυσης χρεώσεων και φωτοβολταϊκών](docs/images/dashboard-el.png)

*Πραγματικές κάρτες με συνθετικά δεδομένα για την επίδειξη διαφορετικών λειτουργιών. Τα ποσά είναι ενδεικτικά.*

<!-- ha-marketplace:exclude-start -->
## Εγκατάσταση μέσω Marketplace ή HACS

Αναζήτησε το **EnergyCost** στο **Marketplace → Browse** ή στο **HACS**. Άνοιξε το integration **dpetrop/ha-energycost**.

- Στο Marketplace πάτησε **Install**.
- Στο HACS πάτησε **Download**.

Αν το EnergyCost δεν εμφανίζεται στα αποτελέσματα, άνοιξέ το απευθείας στο [Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=dpetrop&repository=ha-energycost&category=integration) ή στο [HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=dpetrop&repository=ha-energycost&category=integration). Μετά την εγκατάσταση συνέχισε με την [Αρχική ρύθμιση](#αρχική-ρύθμιση).

### Χειροκίνητη εγκατάσταση

Αντέγραψε ολόκληρο τον [φάκελο energycost](custom_components/energycost) στο `/config/custom_components/energycost`. Το `manifest.json` πρέπει να βρίσκεται απευθείας μέσα σε αυτόν. Κράτησε τα προσωπικά αρχεία εκτός του φακέλου.
<!-- ha-marketplace:exclude-end -->

## Αρχική ρύθμιση

[Άνοιγμα εγκατεστημένου EnergyCost](https://my.home-assistant.io/redirect/integration/?domain=energycost) · Στην υπάρχουσα παροχή επίλεξε **Configure → Edit plan and billing settings** για αλλαγές.

1. Μετά από επανεκκίνηση του Home Assistant άνοιξε **Settings → Devices & services → Add integration → EnergyCost**.
2. Επίλεξε αθροιστικό αισθητήρα εισαγωγής από το δίκτυο σε Wh ή kWh. Συμπλήρωσε όνομα, π.χ. `EnergyCost`, και προαιρετικά τιμή προμήθειας σε €/kWh.
3. Άνοιξε **Configure → Plan source → Manual / Current**. Διάλεξε περίοδο και επίπεδο χρεώσεων. Στο **Supply** βάλε προαιρετικά πάροχο και πρόγραμμα και συμπλήρωσε τις χρεώσεις. Δεν χρειάζεσαι CSV. Εναλλακτικά διάλεξε **Local catalog** για έτοιμο πρότυπο.
4. Στο **Developer tools → States** βρες τον αισθητήρα που τελειώνει σε `_total`. Το τμήμα ανάμεσα στο `sensor.` και το `_total` είναι το prefix των καρτών.

## Έλεγχος πρώτου αποτελέσματος

Για ένα συνθετικό παράδειγμα διάλεξε `supply`, κλειστή περίοδο 30 ημερών, αρχική ένδειξη 1000 kWh, τελική 1300 kWh, `flat`, τιμή 0,12 €/kWh και πάγιο 3 €. Με τις υπόλοιπες χρεώσεις μηδενικές θα δεις **300 kWh και 39,00 €**. Για ζωντανή λειτουργία επίλεξε **Billing mode → live**. Συμπλήρωσε την πραγματική ένδειξη κατά την έναρξη της περιόδου.

## Προσθήκη κάρτας

Άνοιξε **Edit dashboard → Add card → Manual**. Αντικατάστησε το prefix με αυτό της παροχής σου.

```yaml
type: custom:energycost-summary
prefix: energycost
language: el
```

[Αναλυτικές οδηγίες και παράδειγμα Shelly](docs/guide.el.md) · [Native κάρτες HA](examples/dashboards/native.yaml) · [Υπόδειγμα CSV](examples/energycost.csv) · [Ειδοποιήσεις](examples/blueprints)

## Απόρρητο και ακρίβεια

Οι [υπενθυμίσεις εκκαθάρισης](docs/wizard.el.md#solar-alerts) είναι προαιρετικές. Αν επιλέξεις κινητό, το Home Assistant στέλνει την ημερομηνία και τις εκτιμώμενες kWh μέσω του Companion App.

Οι υπολογισμοί γίνονται τοπικά. Το HA διατηρεί ρυθμίσεις, μετρήσεις και υπολογισμένα κόστη που μπορεί να περιλαμβάνονται σε αντίγραφα ασφαλείας και στο Recorder. Μη δημοσιεύεις λογαριασμούς, κωδικούς, πλήρεις ρυθμίσεις, logs, τοποθεσία ή εικόνες με αναγνωριστικά. Χρησιμοποίησε συνθετικά δεδομένα για την αναπαραγωγή προβλημάτων. Το αποτέλεσμα είναι εκτίμηση. Διάβασε τους [περιορισμούς](docs/guide.el.md#περιορισμοί) πριν συγκρίνεις ποσά. Η [άδεια MIT](LICENSE) αφορά τον κώδικα του έργου.
