# Saints Concordance — build report

Every number below is measured from the database and the files just written.

## Coverage of the critical texts

| Language | Tokens | Indexed (content words) | Function words | Untagged | In verses without a Saints counterpart |
|---|---:|---:|---:|---:|---:|
| hebrew | 305,476 | 230,597 | 71,167 | 44 | 3,668 |
| greek | 669,756 | 387,109 | 275,776 | 5,884 | 987 |
| latin | 589,568 | 320,731 | 246,416 | 17,405 | 5,016 |

## Pack files

| File | Lemmas | Roots | Surface forms | Lemma-verse pairs | Raw JSON | Gzip | Same postings keyed by surface form (gzip) |
|---|---:|---:|---:|---:|---:|---:|---:|
| saints-concordance-heb.json.gz | 9,028 | 5,562 | 105,382 | 207,873 | 1,724,331 | 728,264 | 1,160,827 |
| saints-concordance-grc.json.gz | 13,177 | 9,496 | 53,093 | 348,572 | 2,954,207 | 1,211,210 | 1,216,481 |
| saints-concordance-lat.json.gz | 10,465 | 5,983 | 45,934 | 301,163 | 2,673,920 | 1,178,152 | 1,122,794 |
| saints-concordance-hubs.json.gz | 7 hubs | | | | 22,563 | 14,542 | |

Colour-hub occurrences for review (saints-concordance-hub-occurrences.csv, not the word-studies import format): 6,058 rows

Licences: heb CC BY 4.0; grc CC BY-SA 4.0; lat CC BY-SA 4.0; hubs CC BY 4.0; decoder MIT (Saints.Bible code). Sources, links and the note of changes are listed in manifest.json.

Colour-hub senses: a unit gets a specific sense only when one of its words decides it (e.g. ἄνεμος/ventus 'wind', κεφαλή 'head'); otherwise it carries the hub's 'sense not yet chosen' row (offset 64) until a person sets it in Tab 5.
