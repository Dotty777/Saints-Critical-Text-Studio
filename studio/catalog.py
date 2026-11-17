"""Canonical 7-Division, 70-Book Saints.Bible Catalog & Witness Path Mappings."""

from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

REPO_ROOT = Path(r"C:\Users\penna\Documents\Saints Website Repository")
STUDIO_ROOT = REPO_ROOT / "Gemini-Critical-Text-Studio"

GREEK_RESEARCH_ROOT = REPO_ROOT / "Saints-Greek-Research-Texts"
HEBREW_RESEARCH_ROOT = REPO_ROOT / "Saints-Hebrew-Research-Texts"
LATIN_RESEARCH_ROOT = REPO_ROOT / "Saints-Latin-Research-Texts"
LATIN_TRANSLATION_ROOT = REPO_ROOT / "Latin-Translation"

CRITICAL_OUTPUT_ROOTS = {
    "greek": REPO_ROOT / "Gemini-Greek-Critical-Text",
    "hebrew": REPO_ROOT / "Gemini-Hebrew-Critical-Text",
    "latin": REPO_ROOT / "Gemini-Latin-Critical-Text",
}

# Google Drive parent folders inside "Saints Website" (1V_ObdWyPF8Z8JmfdC6XYSsZN8AGCyYnc)
GDRIVE_LANGUAGE_PARENTS = {
    "greek": "1C_lJ7UyCMtwDfaNk701cX0VFgZSEUTmb",   # Greek Translation
    "hebrew": "1wxecIfxAdMQ4AYLrJZtmsXeF9ToFP1ZC",  # Hebrew Translation
    "latin": "1pAxlmY7kMI9e-PJjVVs_XBOuTMhPg2a2",   # Latin Translation
}

DIVISIONS = [
    {"id": "01_Law", "label": "01 · Law (Books 1–5)"},
    {"id": "02_Judgement", "label": "02 · Judgement (Books 6–20)"},
    {"id": "03_Wisdom", "label": "03 · Wisdom (Books 21–27)"},
    {"id": "04_Providence", "label": "04 · Providence (Books 28–43)"},
    {"id": "05_Salvation", "label": "05 · Salvation (Books 44–47)"},
    {"id": "06_Discipleship", "label": "06 · Discipleship (Books 48–69)"},
    {"id": "07_Glory", "label": "07 · Glory (Book 70)"},
]


@dataclass(frozen=True)
class BookSpec:
    order: int
    slug: str
    folder_name: str
    title: str
    division: str
    testament: str  # "OT" or "NT"
    chapters: int
    usfm_code: str
    # Language availability in canonical sources
    has_greek: bool = True
    has_hebrew: bool = True
    has_latin: bool = True
    # Greek OT mappings
    swete_file: Optional[str] = None
    swete_chapter_offset: int = 0  # e.g. Nehemiah = Esdras_B ch 11..23 (offset +10)
    tlg_work: Optional[str] = None
    brenton_file: Optional[str] = None
    # Greek NT mappings
    cntr_book: Optional[int] = None
    sbl_code: Optional[str] = None
    rp_code: Optional[str] = None
    ugnt_file: Optional[str] = None


BOOKS: List[BookSpec] = [
    # 01_Law (1-5)
    BookSpec(1, "genesis", "01_Genesis", "Genesis", "01_Law", "OT", 50, "GEN",
             swete_file="01.Genesis.txt", tlg_work="tlg001", brenton_file="02-GENgrcbrent.usfm"),
    BookSpec(2, "exodus", "02_Exodus", "Exodus", "01_Law", "OT", 40, "EXO",
             swete_file="02.Exodus.txt", tlg_work="tlg002", brenton_file="03-EXOgrcbrent.usfm"),
    BookSpec(3, "leviticus", "03_Leviticus", "Leviticus", "01_Law", "OT", 27, "LEV",
             swete_file="03.Leviticus.txt", tlg_work="tlg003", brenton_file="04-LEVgrcbrent.usfm"),
    BookSpec(4, "numbers", "04_Numbers", "Numbers", "01_Law", "OT", 36, "NUM",
             swete_file="04.Numeri.txt", tlg_work="tlg004", brenton_file="05-NUMgrcbrent.usfm"),
    BookSpec(5, "deuteronomy", "05_Deuteronomy", "Deuteronomy", "01_Law", "OT", 34, "DEU",
             swete_file="05.Deuteronomium.txt", tlg_work="tlg005", brenton_file="06-DEUgrcbrent.usfm"),

    # 02_Judgement (6-20)
    BookSpec(6, "joshua", "06_Joshua", "Joshua", "02_Judgement", "OT", 24, "JOS",
             swete_file="06.Josue.txt", tlg_work="tlg006", brenton_file="07-JOSgrcbrent.usfm"),
    BookSpec(7, "judges", "07_Judges", "Judges", "02_Judgement", "OT", 21, "JDG",
             swete_file="08.Judices.txt", tlg_work="tlg008", brenton_file="08-JDGgrcbrent.usfm"),
    BookSpec(8, "ruth", "08_Ruth", "Ruth", "02_Judgement", "OT", 4, "RUT",
             swete_file="10.Ruth.txt", tlg_work="tlg010", brenton_file="09-RUTgrcbrent.usfm"),
    BookSpec(9, "1-samuel", "09_1_Samuel", "1 Samuel (1 Kingdoms)", "02_Judgement", "OT", 31, "1SA",
             swete_file="11.Regnorum_I.txt", tlg_work="tlg011", brenton_file="10-1SAgrcbrent.usfm"),
    BookSpec(10, "2-samuel", "10_2_Samuel", "2 Samuel (2 Kingdoms)", "02_Judgement", "OT", 24, "2SA",
             swete_file="12.Regnorum_II.txt", tlg_work="tlg012", brenton_file="11-2SAgrcbrent.usfm"),
    BookSpec(11, "1-kings", "11_1_Kings", "1 Kings (3 Kingdoms)", "02_Judgement", "OT", 22, "1KI",
             swete_file="13.Regnorum_III.txt", tlg_work="tlg013", brenton_file="12-1KIgrcbrent.usfm"),
    BookSpec(12, "2-kings", "12_2_Kings", "2 Kings (4 Kingdoms)", "02_Judgement", "OT", 25, "2KI",
             swete_file="14.Regnorum_IV.txt", tlg_work="tlg014", brenton_file="13-2KIgrcbrent.usfm"),
    BookSpec(13, "1-chronicles", "13_1_Chronicles", "1 Chronicles", "02_Judgement", "OT", 29, "1CH",
             swete_file="15.Paralipomenon_I.txt", tlg_work="tlg015", brenton_file="14-1CHgrcbrent.usfm"),
    BookSpec(14, "2-chronicles", "14_2_Chronicles", "2 Chronicles", "02_Judgement", "OT", 36, "2CH",
             swete_file="16.Paralipomenon_II.txt", tlg_work="tlg016", brenton_file="15-2CHgrcbrent.usfm"),
    BookSpec(15, "ezra", "15_Ezra", "Ezra", "02_Judgement", "OT", 10, "EZR",
             swete_file="18.Esdras_B.txt", tlg_work="tlg018", brenton_file="16-EZRgrcbrent.usfm"),
    BookSpec(16, "nehemiah", "16_Nehemiah", "Nehemiah", "02_Judgement", "OT", 13, "NEH",
             swete_file="18.Esdras_B.txt", swete_chapter_offset=10, tlg_work="tlg018", brenton_file="16-EZRgrcbrent.usfm"),
    BookSpec(17, "esther", "17_Esther", "Esther", "02_Judgement", "OT", 10, "EST",
             swete_file="19.Esther.txt", tlg_work="tlg019", brenton_file="43-ESGgrcbrent.usfm"),
    BookSpec(18, "1-maccabees", "18_1_Maccabees", "1 Maccabees", "02_Judgement", "OT", 16, "1MA",
             has_hebrew=False, swete_file="23.Machabaeorum_i.txt", tlg_work="tlg023", brenton_file="52-1MAgrcbrent.usfm"),
    BookSpec(19, "2-maccabees", "19_2_Maccabees", "2 Maccabees", "02_Judgement", "OT", 15, "2MA",
             has_hebrew=False, swete_file="24.Machabaeorum_ii.txt", tlg_work="tlg024", brenton_file="53-2MAgrcbrent.usfm"),
    BookSpec(20, "job", "20_Job", "Job", "02_Judgement", "OT", 42, "JOB",
             swete_file="32.Job.txt", tlg_work="tlg032", brenton_file="19-JOBgrcbrent.usfm"),

    # 03_Wisdom (21-27)
    BookSpec(21, "psalms", "21_Psalms", "Psalms", "03_Wisdom", "OT", 151, "PSA",
             swete_file="27.Psalmi.txt", tlg_work="tlg027", brenton_file="20-PSAgrcbrent.usfm"),
    BookSpec(22, "proverbs", "22_Proverbs", "Proverbs", "03_Wisdom", "OT", 31, "PRO",
             swete_file="29.Proverbia.txt", tlg_work="tlg029", brenton_file="21-PROgrcbrent.usfm"),
    BookSpec(23, "ecclesiastes", "23_Ecclesiastes", "Ecclesiastes", "03_Wisdom", "OT", 12, "ECC",
             swete_file=None, tlg_work="tlg030", brenton_file="22-ECCgrcbrent.usfm"),
    BookSpec(24, "song-of-songs", "24_Song_of_Songs", "Song of Songs", "03_Wisdom", "OT", 8, "SNG",
             swete_file="31.Canticum.txt", tlg_work="tlg031", brenton_file="23-SNGgrcbrent.usfm"),
    BookSpec(25, "lamentations", "25_Lamentations", "Lamentations", "03_Wisdom", "OT", 5, "LAM",
             swete_file="51.Threni_seu_Lamentationes.txt", tlg_work="tlg051", brenton_file="26-LAMgrcbrent.usfm"),
    BookSpec(26, "wisdom-of-solomon", "26_Wisdom_of_Solomon", "Wisdom of Solomon", "03_Wisdom", "OT", 19, "WIS",
             has_hebrew=False, swete_file="33.Sapientia_Salomonis.txt", tlg_work="tlg033", brenton_file="45-WISgrcbrent.usfm"),
    BookSpec(27, "sirach", "27_Sirach", "Sirach", "03_Wisdom", "OT", 51, "SIR",
             has_hebrew=False, swete_file="34.Ecclesiasticus.txt", tlg_work="tlg034", brenton_file="46-SIRgrcbrent.usfm"),

    # 04_Providence (28-43)
    BookSpec(28, "isaiah", "28_Isaiah", "Isaiah", "04_Providence", "OT", 66, "ISA",
             swete_file="48.Isaias.txt", tlg_work="tlg048", brenton_file="24-ISAgrcbrent.usfm"),
    BookSpec(29, "jeremiah", "29_Jeremiah", "Jeremiah", "04_Providence", "OT", 52, "JER",
             swete_file="49.Jeremias.txt", tlg_work="tlg049", brenton_file="25-JERgrcbrent.usfm"),
    BookSpec(30, "ezekiel", "30_Ezekiel", "Ezekiel", "04_Providence", "OT", 48, "EZK",
             swete_file="53.Ezechiel.txt", tlg_work="tlg053", brenton_file="27-EZKgrcbrent.usfm"),
    BookSpec(31, "daniel", "31_Daniel", "Daniel", "04_Providence", "OT", 12, "DAN",
             swete_file="56.Daniel_translatio_Graeca.txt", tlg_work="tlg056", brenton_file="66-DAGgrcbrent.usfm"),
    BookSpec(32, "hosea", "32_Hosea", "Hosea", "04_Providence", "OT", 14, "HOS",
             swete_file="36.Osee.txt", tlg_work="tlg036", brenton_file="29-HOSgrcbrent.usfm"),
    BookSpec(33, "joel", "33_Joel", "Joel", "04_Providence", "OT", 4, "JOL",
             swete_file="39.Joel.txt", tlg_work="tlg039", brenton_file="30-JOLgrcbrent.usfm"),
    BookSpec(34, "amos", "34_Amos", "Amos", "04_Providence", "OT", 9, "AMO",
             swete_file="37.Amos.txt", tlg_work="tlg037", brenton_file="31-AMOgrcbrent.usfm"),
    BookSpec(35, "obadiah", "35_Obadiah", "Obadiah", "04_Providence", "OT", 1, "OBA",
             swete_file="40.Abdias.txt", tlg_work="tlg040", brenton_file="32-OBAgrcbrent.usfm"),
    BookSpec(36, "jonah", "36_Jonah", "Jonah", "04_Providence", "OT", 4, "JON",
             swete_file="41.Jonas.txt", tlg_work="tlg041", brenton_file="33-JONgrcbrent.usfm"),
    BookSpec(37, "micah", "37_Micah", "Micah", "04_Providence", "OT", 7, "MIC",
             swete_file="38.Michaeas.txt", tlg_work="tlg038", brenton_file="34-MICgrcbrent.usfm"),
    BookSpec(38, "nahum", "38_Nahum", "Nahum", "04_Providence", "OT", 3, "NAM",
             swete_file="42.Nahum.txt", tlg_work="tlg042", brenton_file="35-NAMgrcbrent.usfm"),
    BookSpec(39, "habakkuk", "39_Habakkuk", "Habakkuk", "04_Providence", "OT", 3, "HAB",
             swete_file="43.Habacuc.txt", tlg_work="tlg043", brenton_file="36-HABgrcbrent.usfm"),
    BookSpec(40, "zephaniah", "40_Zephaniah", "Zephaniah", "04_Providence", "OT", 3, "ZEP",
             swete_file="44.Sophonias.txt", tlg_work="tlg044", brenton_file="37-ZEPgrcbrent.usfm"),
    BookSpec(41, "haggai", "41_Haggai", "Haggai", "04_Providence", "OT", 2, "HAG",
             swete_file="45.Aggaeus.txt", tlg_work="tlg045", brenton_file="38-HAGgrcbrent.usfm"),
    BookSpec(42, "zechariah", "42_Zechariah", "Zechariah", "04_Providence", "OT", 14, "ZEC",
             swete_file="46.Zacharias.txt", tlg_work="tlg046", brenton_file="39-ZECgrcbrent.usfm"),
    BookSpec(43, "malachi", "43_Malachi", "Malachi", "04_Providence", "OT", 3, "MAL",
             swete_file="47.Malachias.txt", tlg_work="tlg047", brenton_file="40-MALgrcbrent.usfm"),

    # 05_Salvation (44-47) - NT Gospels
    BookSpec(44, "matthew", "44_Matthew", "Matthew", "05_Salvation", "NT", 28, "MAT",
             has_hebrew=False, cntr_book=40, sbl_code="Matt", rp_code="MT", ugnt_file="41-MAT.usfm"),
    BookSpec(45, "mark", "45_Mark", "Mark", "05_Salvation", "NT", 16, "MRK",
             has_hebrew=False, cntr_book=41, sbl_code="Mark", rp_code="MR", ugnt_file="42-MRK.usfm"),
    BookSpec(46, "luke", "46_Luke", "Luke", "05_Salvation", "NT", 24, "LUK",
             has_hebrew=False, cntr_book=42, sbl_code="Luke", rp_code="LU", ugnt_file="43-LUK.usfm"),
    BookSpec(47, "john", "47_John", "John", "05_Salvation", "NT", 21, "JHN",
             has_hebrew=False, cntr_book=43, sbl_code="John", rp_code="JOH", ugnt_file="44-JHN.usfm"),

    # 06_Discipleship (48-69)
    BookSpec(48, "acts", "48_Acts", "Acts", "06_Discipleship", "NT", 28, "ACT",
             has_hebrew=False, cntr_book=44, sbl_code="Acts", rp_code="AC", ugnt_file="45-ACT.usfm"),
    BookSpec(49, "romans", "49_Romans", "Romans", "06_Discipleship", "NT", 16, "ROM",
             has_hebrew=False, cntr_book=45, sbl_code="Rom", rp_code="RO", ugnt_file="46-ROM.usfm"),
    BookSpec(50, "1-corinthians", "50_1_Corinthians", "1 Corinthians", "06_Discipleship", "NT", 16, "1CO",
             has_hebrew=False, cntr_book=46, sbl_code="1Cor", rp_code="1CO", ugnt_file="47-1CO.usfm"),
    BookSpec(51, "2-corinthians", "51_2_Corinthians", "2 Corinthians", "06_Discipleship", "NT", 13, "2CO",
             has_hebrew=False, cntr_book=47, sbl_code="2Cor", rp_code="2CO", ugnt_file="48-2CO.usfm"),
    BookSpec(52, "galatians", "52_Galatians", "Galatians", "06_Discipleship", "NT", 6, "GAL",
             has_hebrew=False, cntr_book=48, sbl_code="Gal", rp_code="GA", ugnt_file="49-GAL.usfm"),
    BookSpec(53, "ephesians", "53_Ephesians", "Ephesians", "06_Discipleship", "NT", 6, "EPH",
             has_hebrew=False, cntr_book=49, sbl_code="Eph", rp_code="EPH", ugnt_file="50-EPH.usfm"),
    BookSpec(54, "philippians", "54_Philippians", "Philippians", "06_Discipleship", "NT", 4, "PHP",
             has_hebrew=False, cntr_book=50, sbl_code="Phil", rp_code="PHP", ugnt_file="51-PHP.usfm"),
    BookSpec(55, "colossians", "55_Colossians", "Colossians", "06_Discipleship", "NT", 4, "COL",
             has_hebrew=False, cntr_book=51, sbl_code="Col", rp_code="COL", ugnt_file="52-COL.usfm"),
    BookSpec(56, "1-thessalonians", "56_1_Thessalonians", "1 Thessalonians", "06_Discipleship", "NT", 5, "1TH",
             has_hebrew=False, cntr_book=52, sbl_code="1Thess", rp_code="1TH", ugnt_file="53-1TH.usfm"),
    BookSpec(57, "2-thessalonians", "57_2_Thessalonians", "2 Thessalonians", "06_Discipleship", "NT", 3, "2TH",
             has_hebrew=False, cntr_book=53, sbl_code="2Thess", rp_code="2TH", ugnt_file="54-2TH.usfm"),
    BookSpec(58, "1-timothy", "58_1_Timothy", "1 Timothy", "06_Discipleship", "NT", 6, "1TI",
             has_hebrew=False, cntr_book=54, sbl_code="1Tim", rp_code="1TI", ugnt_file="55-1TI.usfm"),
    BookSpec(59, "2-timothy", "59_2_Timothy", "2 Timothy", "06_Discipleship", "NT", 4, "2TI",
             has_hebrew=False, cntr_book=55, sbl_code="2Tim", rp_code="2TI", ugnt_file="56-2TI.usfm"),
    BookSpec(60, "titus", "60_Titus", "Titus", "06_Discipleship", "NT", 3, "TIT",
             has_hebrew=False, cntr_book=56, sbl_code="Titus", rp_code="TIT", ugnt_file="57-TIT.usfm"),
    BookSpec(61, "philemon", "61_Philemon", "Philemon", "06_Discipleship", "NT", 1, "PHM",
             has_hebrew=False, cntr_book=57, sbl_code="Phlm", rp_code="PHM", ugnt_file="58-PHM.usfm"),
    BookSpec(62, "hebrews", "62_Hebrews", "Hebrews", "06_Discipleship", "NT", 13, "HEB",
             has_hebrew=False, cntr_book=58, sbl_code="Heb", rp_code="HEB", ugnt_file="59-HEB.usfm"),
    BookSpec(63, "james", "63_James", "James", "06_Discipleship", "NT", 5, "JAS",
             has_hebrew=False, cntr_book=59, sbl_code="Jas", rp_code="JAS", ugnt_file="60-JAS.usfm"),
    BookSpec(64, "1-peter", "64_1_Peter", "1 Peter", "06_Discipleship", "NT", 5, "1PE",
             has_hebrew=False, cntr_book=60, sbl_code="1Pet", rp_code="1PE", ugnt_file="61-1PE.usfm"),
    BookSpec(65, "2-peter", "65_2_Peter", "2 Peter", "06_Discipleship", "NT", 3, "2PE",
             has_hebrew=False, cntr_book=61, sbl_code="2Pet", rp_code="2PE", ugnt_file="62-2PE.usfm"),
    BookSpec(66, "1-john", "66_1_John", "1 John", "06_Discipleship", "NT", 5, "1JN",
             has_hebrew=False, cntr_book=62, sbl_code="1John", rp_code="1JO", ugnt_file="63-1JN.usfm"),
    BookSpec(67, "2-john", "67_2_John", "2 John", "06_Discipleship", "NT", 1, "2JN",
             has_hebrew=False, cntr_book=63, sbl_code="2John", rp_code="2JO", ugnt_file="64-2JN.usfm"),
    BookSpec(68, "3-john", "68_3_John", "3 John", "06_Discipleship", "NT", 1, "3JN",
             has_hebrew=False, cntr_book=64, sbl_code="3John", rp_code="3JO", ugnt_file="65-3JN.usfm"),
    BookSpec(69, "jude", "69_Jude", "Jude", "06_Discipleship", "NT", 1, "JUD",
             has_hebrew=False, cntr_book=65, sbl_code="Jude", rp_code="JUD", ugnt_file="66-JUD.usfm"),

    # 07_Glory (70)
    BookSpec(70, "revelation", "70_Revelation", "Revelation", "07_Glory", "NT", 22, "REV",
             has_hebrew=False, cntr_book=66, sbl_code="Rev", rp_code="RE", ugnt_file="67-REV.usfm"),
]

BOOKS_BY_SLUG: Dict[str, BookSpec] = {b.slug: b for b in BOOKS}
BOOKS_BY_USFM: Dict[str, BookSpec] = {b.usfm_code: b for b in BOOKS}


def get_books_for_language(language: str) -> List[BookSpec]:
    lang = language.lower()
    if lang == "hebrew":
        # Note: User can also upload Hebrew Ben Sira (Sirach) or Dead Sea Scrolls for other books!
        return [b for b in BOOKS if b.has_hebrew or b.slug == "sirach"]
    if lang == "latin":
        return [b for b in BOOKS if b.has_latin]
    return [b for b in BOOKS if b.has_greek]
