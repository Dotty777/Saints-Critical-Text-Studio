# Claude Code Handoff: Wire Hebrew, Latin & Greek Witnesses \+ Apparatuses into Critical Text Studio

Copy and paste the prompt below into your active **Claude Code** session on your desktop so Claude wires the synced Google Drive **Hebrew**, **Latin**, and **Greek** witnesses and textual apparatuses into **Critical Text Studio**:

## Prompt for Claude Code

Locate my synced Google Drive `Saints Website` folder on this PC (containing `Hebrew Translation`, `Latin Translation` , `Greek Translation` , `critical_text_studio_witnesses.json`, `register_studio_witnesses.py`, and `build_trilingual_apparatus.py`) and integrate all uploaded Hebrew, Latin, and Greek witnesses and textual apparatuses into **Critical Text Studio** following these rules:

1. **Run Base Witness \+ Apparatus Indexers**:  
     
   - Run `python register_studio_witnesses.py --root "<path-to-Saints-Website>" --build-sqlite studio_witnesses.sqlite` to index all 36 witness metadata entries (`witnesses`) and base verse texts (`witness_verses`).  
   - Run `python build_trilingual_apparatus.py --root "<path-to-Saints-Website>" --sqlite studio_witnesses.sqlite --jsonl studio_apparatus_variants.jsonl` to populate the `apparatus_variants` table across:  
     - **Hebrew / Aramaic / Syriac (`language_group = 'hebrew'`, `direction = 'rtl'`)**: WLC (`MT-L`), Miqra according to the Mesorah (`MT-MAM`), OSHB MorphHB Ketiv/Qere, STEPBible `TAHOT` amalgamated variants (DSS, Samaritan, Masoretic, LXX divergences), Samaritan Pentateuch `witness.tf` (`Smr`), Dead Sea Scrolls (`DSS`), Aramaic Targums, and Syriac Peshitta / Syro-Hexapla.  
     - **Latin (`language_group = 'latin'`, `direction = 'ltr'`)**: Sixto-Clementine Vulgate 1598 (`VgClem`), Multi-Vulgate collation (`VulgHetzenauer` 1906, `VulgSistine` 1590, `VulgConte`), Collatinus-accented Vulgate (`VgAcc`), Codex Amiatinus c. 700 CE (`VgAm` scribal `<add>/<del>/<app>` layers), Codex Bezae Old Latin (`it-d` `Bezae-Latin.xml`), Divinum Officium Gallican/Roman Psalters, CSEL Latin Patristics, and quarantined PROIEL Latin treebank.  
     - **Greek (`language_group = 'greek'`, `direction = 'ltr'`)**: Swete & Brenton Septuagint, Larger Cambridge LXX apparatus, SRGNT, BHP, OpenGNT v3, STEPBible `TAGNT`, Westcott-Hort, Tischendorf 8th, Nestle 1904, Robinson-Pierpont 2018, TCGNT (with `\f` 11-edition apparatus footnotes), Patriarchal 1904, KJTR, Stephanus 1550, Codex Sinaiticus (`א`), CNTR Early Papyri/Uncials, and Münster INTF NTVMR collations.

   

2. **Expose Hebrew & Latin Panels in Critical Text Studio UI**:  
     
   - Wire Critical Text Studio's witness selector, parallel witness viewer, and textual apparatus drawer to read all three `language_group` tabs (`greek`, `hebrew`, `latin`) from `studio_witnesses.sqlite` (or your existing Studio datastore).  
   - Render `direction = 'rtl'` witnesses (`hbo`, `arc`, `smp`, `syc`) with `dir="rtl"` and pointed/cantillated Unicode font support (e.g., SBL Hebrew / Ezra SIL / Noto Serif Hebrew, Estrangelo Edessa / Noto Sans Syriac).

   

3. **Strict Architectural & Licensing Guardrails**:  
     
   - **Never touch production `https://saints.bible` (`143101925`)** or disturb any active staging cross-reference job on `https://staging-8e0d-waywardnightjars.wpcomstaging.com` (`248834710`).  
   - **Never rewrite existing English Scripture wording**.  
   - **Honor Non-Commercial Quarantine Flags**: Any witness or apparatus entry with `open_redistributable = 0` or `apparatus_only = 1` (`NT_UD_Latin_PROIEL_NC`, `OT_ETCBC_BHSA`, `OT_Dead_Sea_Scrolls_ETCBC_TF`, `OT_Peshitta_ETCBC_TF`, `OT_Syriac_And_SyroHexapla_TF`) must display an internal `Study / Apparatus Only (NC)` badge in Critical Text Studio and be excluded from public CC BY-SA 4.0 full-text reader exports.