"""Multi-Format Biblical Witness Parsers & Future-Upload Auto-Detector."""

from __future__ import annotations
import csv
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .catalog import BOOKS_BY_SLUG, BOOKS_BY_USFM, BookSpec

# OSIS book ID map for MAPM_Masorah.xml and general OSIS files
OSIS_TO_USFM = {
    "Gen": "GEN", "Exod": "EXO", "Lev": "LEV", "Num": "NUM", "Deut": "DEU",
    "Josh": "JOS", "Judg": "JDG", "Ruth": "RUT", "1Sam": "1SA", "2Sam": "2SA",
    "1Kgs": "1KI", "2Kgs": "2KI", "1Chr": "1CH", "2Chr": "2CH", "Ezra": "EZR",
    "Neh": "NEH", "Esth": "EST", "Job": "JOB", "Ps": "PSA", "Prov": "PRO",
    "Eccl": "ECC", "Song": "SNG", "Isa": "ISA", "Jer": "JER", "Lam": "LAM",
    "Ezek": "EZK", "Dan": "DAN", "Hos": "HOS", "Joel": "JOL", "Amos": "AMO",
    "Obad": "OBA", "Jonah": "JON", "Mic": "MIC", "Nah": "NAM", "Hab": "HAB",
    "Zeph": "ZEP", "Hag": "HAG", "Zech": "ZEC", "Mal": "MAL",
    "Matt": "MAT", "Mark": "MRK", "Luke": "LUK", "John": "JHN", "Acts": "ACT",
    "Rom": "ROM", "1Cor": "1CO", "2Cor": "2CO", "Gal": "GAL", "Eph": "EPH",
    "Phil": "PHP", "Col": "COL", "1Thess": "1TH", "2Thess": "2TH",
    "1Tim": "1TI", "2Tim": "2TI", "Titus": "TIT", "Phlm": "PHM", "Heb": "HEB",
    "Jas": "JAS", "1Pet": "1PE", "2Pet": "2PE", "1John": "1JN", "2John": "2JN",
    "3John": "3JN", "Jude": "JUD", "Rev": "REV",
}


def norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def load_chapter_from_witness(
    witness_row: Dict[str, object],
    book: BookSpec,
    chapter: int,
) -> Dict[int, str]:
    """Return {verse_num: text} for a single witness, book, and chapter."""
    kind = str(witness_row["parser_kind"])
    base_path = Path(str(witness_row["file_path"]))

    if kind == "quarantined" or not base_path.exists():
        return {}

    if kind == "swete_clean":
        return _parse_swete_clean(base_path, book, chapter)
    if kind == "first1k_tei":
        return _parse_first1k_tei(base_path, book, chapter)
    if kind == "brenton_usfm":
        if not book.brenton_file:
            return {}
        return parse_usfm_chapter(base_path / book.brenton_file, chapter)
    if kind == "cntr_edition":
        if not book.cntr_book:
            return {}
        return _parse_cntr_edition(base_path, book.cntr_book, chapter)
    if kind == "cntr_mss":
        if not book.cntr_book:
            return {}
        return _parse_cntr_mss(base_path, book.cntr_book, chapter)
    if kind == "sblgnt_txt":
        if not book.sbl_code:
            return {}
        return _parse_sblgnt_txt(base_path / f"{book.sbl_code}.txt", chapter)
    if kind == "nestle_csv":
        if not book.sbl_code:
            return {}
        return _parse_nestle_csv(base_path, book.sbl_code, chapter)
    if kind == "rp_csv":
        if not book.rp_code:
            return {}
        return _parse_rp_csv(base_path / f"{book.rp_code}.csv", chapter)
    if kind == "wlc_tsv":
        return _parse_wlc_tsv(base_path, book.usfm_code, chapter)
    if kind == "mam_osis":
        return _parse_mam_osis(base_path, book.usfm_code, chapter)
    if kind == "usfx_xml":
        return _parse_usfx_xml(base_path, book.usfm_code, chapter)
    if kind == "latin_saints_json":
        return _parse_latin_saints_json(base_path / book.slug / "verses.json", chapter)
    if kind == "amiatinus_tei":
        return _parse_amiatinus_tei(base_path, book, chapter)
    if kind == "custom_auto":
        return parse_custom_witness_chapter(base_path, book, chapter)

    return {}


def _parse_swete_clean(data_dir: Path, book: BookSpec, chapter: int) -> Dict[int, str]:
    if not book.swete_file:
        return {}
    fp = data_dir / book.swete_file
    if not fp.exists():
        return {}
    target_ch = chapter + book.swete_chapter_offset
    verses: Dict[int, List[str]] = {}
    with fp.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split(None, 1)
            if len(parts) < 2:
                continue
            ref_parts = parts[0].split(".")
            if len(ref_parts) < 3:
                continue
            try:
                ch_num = int(ref_parts[1])
                v_num = int(ref_parts[2])
            except ValueError:
                continue
            if ch_num == target_ch:
                verses.setdefault(v_num, []).append(parts[1])
    return {v: norm_ws(" ".join(words).replace("•", "·")) for v, words in verses.items()}


def _parse_first1k_tei(tlg_dir: Path, book: BookSpec, chapter: int) -> Dict[int, str]:
    if not book.tlg_work:
        return {}
    work_dir = tlg_dir / book.tlg_work
    if not work_dir.exists():
        return {}
    xml_files = sorted(work_dir.glob("*.1st1K-grc1.xml"))
    if not xml_files:
        return {}
    target_ch = str(chapter + book.swete_chapter_offset)
    ns = {"tei": "http://www.tei-c.org/ns/1.0"}
    try:
        tree = ET.parse(str(xml_files[0]))
    except ET.ParseError:
        return {}
    root = tree.getroot()
    out: Dict[int, str] = {}
    for ch_div in root.findall(".//tei:div[@subtype='chapter']", ns):
        if ch_div.attrib.get("n") != target_ch:
            continue
        for v_div in ch_div.findall(".//tei:div[@subtype='verse']", ns):
            v_str = v_div.attrib.get("n", "")
            if not v_str.isdigit():
                continue
            # Remove marginal notes (<note>...</note>) while preserving their .tail text!
            text_chunks: List[str] = []
            for elem in v_div.iter():
                tag = elem.tag.split("}")[-1]
                if tag == "note":
                    if elem.tail:
                        text_chunks.append(elem.tail)
                    continue
                if elem.text and tag != "div":
                    text_chunks.append(elem.text)
                if elem.tail and tag != "div":
                    text_chunks.append(elem.tail)
            cleaned = norm_ws(" ".join(text_chunks).replace("•", "·"))
            if cleaned:
                out[int(v_str)] = cleaned
    return out


def parse_usfm_chapter(fp: Path, chapter: int) -> Dict[int, str]:
    if not fp.exists():
        return {}
    raw = fp.read_text(encoding="utf-8", errors="replace")
    # Strip footnotes/crossrefs \f ... \f* and \x ... \x* and word attributes |...
    raw = re.sub(r"\\f\b.*?\\f\*", " ", raw, flags=re.DOTALL)
    raw = re.sub(r"\\x\b.*?\\x\*", " ", raw, flags=re.DOTALL)
    raw = re.sub(r"\\w\s+([^|\\]+)\|[^\\]*\\w\*", r"\1", raw)

    cur_ch = 0
    cur_v = 0
    verses: Dict[int, List[str]] = {}
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        m_c = re.match(r"^\\c\s+(\d+)", line)
        if m_c:
            cur_ch = int(m_c.group(1))
            cur_v = 0
            continue
        if cur_ch != chapter:
            continue
        if line.startswith("\\v "):
            m_v = re.match(r"^\\v\s+(\d+)[a-z]?\s*(.*)", line)
            if m_v:
                cur_v = int(m_v.group(1))
                txt = re.sub(r"\\[a-z0-9]+\*?", " ", m_v.group(2))
                verses.setdefault(cur_v, []).append(txt)
        elif cur_v > 0 and not line.startswith("\\id") and not line.startswith("\\h"):
            # Continuation paragraph inside verse
            if re.match(r"^\\[pmqsb]\d?\s*$", line):
                continue
            txt = re.sub(r"\\[a-z0-9]+\*?", " ", line)
            verses.setdefault(cur_v, []).append(txt)
    return {v: norm_ws(" ".join(parts)) for v, parts in verses.items() if norm_ws(" ".join(parts))}


def _parse_cntr_edition(fp: Path, book_num: int, chapter: int) -> Dict[int, str]:
    if not fp.exists():
        return {}
    prefix = f"{book_num:02d}{chapter:03d}"
    out: Dict[int, str] = {}
    with fp.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("#") or not line.startswith(prefix):
                continue
            parts = line.strip().split(" ", 1)
            if len(parts) < 2 or len(parts[0]) < 8:
                continue
            v_num = int(parts[0][5:8])
            txt = parts[1].replace("¶", "").replace("˚", "").replace("¦", "")
            out[v_num] = norm_ws(txt)
    return out


def _clean_cntr_mss_line(raw: str) -> str:
    txt = re.sub(r"\\[0-9A-Za-z]+", " ", raw)  # strip folio markers like \522
    # Resolve scribal corrections x{first_hand} {corrector} -> keep first_hand (primary MS reading)
    txt = re.sub(r"x\{([^}]*)\}\s*\{[^}]*\}", r"\1", txt)
    txt = re.sub(r"[{}%]", "", txt)
    txt = txt.replace("/", "")  # column line breaks
    txt = txt.replace("¯", "ν")  # final-nu overline
    # Keep nomina sacra legible with macron indicator (e.g. =ιυ -> ιυ̅)
    txt = re.sub(r"=([α-ωΑ-Ω]+)", lambda m: m.group(1) + "\u0305", txt)
    return norm_ws(txt)


def _parse_cntr_mss(fp: Path, book_num: int, chapter: int) -> Dict[int, str]:
    if not fp.exists():
        return {}
    prefix = f"{book_num:02d}{chapter:03d}"
    out: Dict[int, str] = {}
    with fp.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.startswith(prefix):
                continue
            parts = line.strip().split(" ", 1)
            if len(parts) < 2 or len(parts[0]) < 8:
                continue
            v_num = int(parts[0][5:8])
            cleaned = _clean_cntr_mss_line(parts[1])
            if cleaned:
                out[v_num] = cleaned
    return out


def _parse_sblgnt_txt(fp: Path, chapter: int) -> Dict[int, str]:
    if not fp.exists():
        return {}
    out: Dict[int, str] = {}
    pat = re.compile(rf"^[1-3]?[A-Za-z]+\s+{chapter}:(\d+)\t(.*)$")
    with fp.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            m = pat.match(line.rstrip("\r\n"))
            if m:
                out[int(m.group(1))] = norm_ws(m.group(2))
    return out


def load_sblgnt_apparatus(sbl_code: Optional[str], chapter: int) -> Dict[int, List[str]]:
    if not sbl_code:
        return {}
    from .catalog import GREEK_RESEARCH_ROOT
    fp = GREEK_RESEARCH_ROOT / "01_Tier1_Modern_Critical_Open" / "NT_SBLGNT_Logos" / "data" / "sblgntapp" / "text" / f"{sbl_code}.txt"
    if not fp.exists():
        return {}
    notes: Dict[int, List[str]] = {}
    cur_v: Optional[int] = None
    with fp.open(encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            line = raw_line.strip().replace("\xa0", " ")
            if not line:
                continue
            m_hdr = re.match(rf"^{chapter}:(\d+)\s+(.*)$", line)
            if m_hdr:
                cur_v = int(m_hdr.group(1))
                notes.setdefault(cur_v, []).append(m_hdr.group(2))
            elif line.startswith("•") and cur_v is not None:
                notes.setdefault(cur_v, []).append(line.lstrip("• ").strip())
            elif re.match(r"^\d+:\d+\s+", line):
                cur_v = None
    return notes


def _parse_nestle_csv(fp: Path, sbl_code: str, chapter: int) -> Dict[int, str]:
    if not fp.exists():
        return {}
    prefix = f"{sbl_code} {chapter}:"
    verses: Dict[int, List[str]] = {}
    with fp.open(encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            if not line.startswith(prefix):
                continue
            cols = line.rstrip("\r\n").split("\t")
            if len(cols) < 2:
                continue
            v_str = cols[0].split(":")[1]
            if v_str.isdigit():
                verses.setdefault(int(v_str), []).append(cols[1])
    return {v: norm_ws(" ".join(toks)) for v, toks in verses.items()}


def _parse_rp_csv(fp: Path, chapter: int) -> Dict[int, str]:
    if not fp.exists():
        return {}
    out: Dict[int, str] = {}
    with fp.open(encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                if int(row.get("chapter", 0)) == chapter:
                    v_num = int(row.get("verse", 0))
                    txt = (row.get("text") or "").replace("¶", "")
                    out[v_num] = norm_ws(txt)
            except ValueError:
                continue
    return out


def _parse_wlc_tsv(fp: Path, usfm_code: str, chapter: int) -> Dict[int, str]:
    if not fp.exists():
        return {}
    prefix = f"{usfm_code}\t{chapter}\t"
    out: Dict[int, str] = {}
    with fp.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.startswith(prefix):
                continue
            cols = line.rstrip("\r\n").split("\t", 3)
            if len(cols) == 4 and cols[2].isdigit():
                out[int(cols[2])] = norm_ws(cols[3])
    return out


def _parse_mam_osis(fp: Path, usfm_code: str, chapter: int) -> Dict[int, str]:
    if not fp.exists():
        return {}
    osis_book = next((k for k, v in OSIS_TO_USFM.items() if v == usfm_code), None)
    if not osis_book:
        return {}
    ch_prefix = f"{osis_book}.{chapter}."
    raw = fp.read_text(encoding="utf-8", errors="replace")
    # Extract chapter slice rapidly without DOM-loading all 7.3 MB every time
    start_marker = f'sID="{osis_book}.{chapter}"'
    s_idx = raw.find(start_marker)
    if s_idx == -1:
        return {}
    end_marker = f'eID="{osis_book}.{chapter}"'
    e_idx = raw.find(end_marker, s_idx)
    chunk = raw[s_idx : (e_idx if e_idx != -1 else s_idx + 120000)]

    out: Dict[int, str] = {}
    # Match <verse osisID="Gen.1.1" .../> ... <verse eID="Gen.1.1"/>
    pat = re.compile(
        rf'<verse[^>]*osisID="{re.escape(ch_prefix)}(\d+)"[^>]*/>(.*?)<verse[^>]*eID="{re.escape(ch_prefix)}\1"\s*/>',
        re.DOTALL,
    )
    for m in pat.finditer(chunk):
        v_num = int(m.group(1))
        v_xml = m.group(2)
        # Drop <note ...>...</note> Masoretic footnotes while keeping Ketiv/Qere text
        v_xml = re.sub(r"<note\b.*?</note>", "", v_xml, flags=re.DOTALL)
        v_txt = re.sub(r"<[^>]+>", "", v_xml)
        v_txt = v_txt.replace("{פ}", "").replace("{ס}", "")
        out[v_num] = norm_ws(v_txt)
    return out


def _parse_usfx_xml(fp: Path, usfm_code: str, chapter: int) -> Dict[int, str]:
    if not fp.exists():
        return {}
    raw = fp.read_text(encoding="utf-8", errors="replace")
    b_start = raw.find(f'<book id="{usfm_code}"')
    if b_start == -1:
        return {}
    b_end = raw.find("</book>", b_start)
    book_chunk = raw[b_start : (b_end if b_end != -1 else len(raw))]

    c_marker = f'<c id="{chapter}"/>'
    c_start = book_chunk.find(c_marker)
    if c_start == -1:
        return {}
    next_c = re.search(r'<c id="\d+"\s*/>', book_chunk[c_start + len(c_marker) :])
    ch_chunk = (
        book_chunk[c_start : c_start + len(c_marker) + next_c.start()]
        if next_c
        else book_chunk[c_start:]
    )

    out: Dict[int, str] = {}
    for m in re.finditer(r'<v id="(\d+)"\s*/>(.*?)<ve\s*/>', ch_chunk, flags=re.DOTALL):
        v_num = int(m.group(1))
        inner = re.sub(r"<f\b.*?</f>", " ", m.group(2), flags=re.DOTALL)
        inner = re.sub(r"<[^>]+>", "", inner)
        # Clean French spacing before colon/question mark if present
        inner = re.sub(r"\s+([:;?!])", r"\1", inner)
        out[v_num] = norm_ws(inner)
    return out


def _parse_latin_saints_json(fp: Path, chapter: int) -> Dict[int, str]:
    if not fp.exists():
        return {}
    data = json.loads(fp.read_text(encoding="utf-8"))
    for ch_obj in data.get("chapters", []):
        if int(ch_obj.get("chapter", 0)) == chapter:
            out: Dict[int, str] = {}
            for v in ch_obj.get("verses", []):
                ref = v.get("reference", "")
                m = re.search(r":(\d+)$", ref)
                lat = (v.get("latin") or "").strip()
                if m and lat:
                    txt = re.sub(r"\s+([:;?!])", r"\1", lat)
                    out[int(m.group(1))] = norm_ws(txt)
            return out
    return {}


def _render_amiatinus_fragment(xml_frag: str, prefer_hand: str = "first") -> str:
    """Render Codex Amiatinus TEI fragment, expanding nomina sacra and choosing #s (first hand) or #c (corrector)."""
    # Remove <fw>...</fw>, <del>...</del>, <note>...</note>
    s = re.sub(r"<fw\b.*?</fw>", " ", xml_frag, flags=re.DOTALL)
    s = re.sub(r"<del\b.*?</del>", "", s, flags=re.DOTALL)
    s = re.sub(r"<note\b.*?</note>", " ", s, flags=re.DOTALL)

    def repl_app(match: re.Match[str]) -> str:
        app_body = match.group(1)
        s_rdg = re.search(r'<(?:lem|rdg)[^>]*source="#s"[^>]*>(.*?)</(?:lem|rdg)>', app_body, flags=re.DOTALL)
        s_empty = re.search(r'<(?:lem|rdg)[^>]*source="#s"[^>]*/\s*>', app_body)
        c_rdg = re.search(r'<(?:lem|rdg)[^>]*source="#c"[^>]*>(.*?)</(?:lem|rdg)>', app_body, flags=re.DOTALL)
        if prefer_hand == "first":
            if s_empty:
                return ""
            if s_rdg:
                return s_rdg.group(1)
        if c_rdg:
            return c_rdg.group(1)
        lem = re.search(r"<lem[^>]*>(.*?)</lem>", app_body, flags=re.DOTALL)
        return lem.group(1) if lem else ""

    s = re.sub(r"<app\b[^>]*>(.*?)</app>", repl_app, s, flags=re.DOTALL)
    # Join word-internal line breaks (<lb break="no"/>) without space, then replace normal <lb/> with space
    s = re.sub(r'\s*<lb\b[^>]*break="no"[^>]*/\s*>\s*', "", s)
    s = re.sub(r"<(?:lb|pb|cb|space)\b[^>]*/\s*>", " ", s)
    # Strip remaining tags (<hi>, <name>, <expan>, <abbr>, <ex>) while concatenating inner characters!
    s = re.sub(r"<[^>]+>", "", s)
    return norm_ws(s)


def _parse_amiatinus_tei(fp: Path, book: BookSpec, chapter: int) -> Dict[int, str]:
    # Currently 0011r-genesis.xml is downloaded locally; also check directory if more books are added
    target_fp: Optional[Path] = None
    if fp.is_file() and book.slug in fp.name.lower():
        target_fp = fp
    elif fp.parent.exists():
        matches = list(fp.parent.glob(f"*{book.slug.replace('-', '')}*.xml"))
        if matches:
            target_fp = matches[0]
    if not target_fp or not target_fp.exists():
        return {}

    raw = target_fp.read_text(encoding="utf-8", errors="replace")
    # Find milestones <milestone unit="v" n="1.1"/>
    pat = re.compile(r'<milestone\s+unit="v"\s+n="(\d+)\.(\d+)"\s*/>')
    matches = list(pat.finditer(raw))
    out: Dict[int, str] = {}
    for idx, m in enumerate(matches):
        ch_num = int(m.group(1))
        v_num = int(m.group(2))
        if ch_num != chapter:
            continue
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else raw.find("</div>", start)
        frag = raw[start : (end if end != -1 else len(raw))]
        first_hand = _render_amiatinus_fragment(frag, prefer_hand="first")
        corr_hand = _render_amiatinus_fragment(frag, prefer_hand="corrector")
        if first_hand and corr_hand and first_hand != corr_hand:
            # Surface both first hand (*#s) and corrector (^c) if they differ, or return first_hand as primary MS text
            out[v_num] = first_hand
        elif first_hand:
            out[v_num] = first_hand
    return out


def extract_text_preview(fp: Path, max_chars: int = 8000) -> Tuple[str, Dict[str, object]]:
    """Extract sample text & structural diagnostics from any uploaded witness file (including PDF)."""
    ext = fp.suffix.lower()
    meta: Dict[str, object] = {
        "extension": ext,
        "size_bytes": fp.stat().st_size if fp.exists() else 0,
        "detected_format": "unknown",
    }
    if not fp.exists():
        return "", meta

    if ext == ".pdf":
        meta["detected_format"] = "pdf"
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(str(fp))
            meta["page_count"] = len(doc)
            pages = [doc[i].get_text("text") for i in range(min(5, len(doc)))]
            doc.close()
            return "\n".join(pages)[:max_chars], meta
        except Exception as exc:
            meta["parse_error"] = str(exc)
            return "", meta

    raw = fp.read_text(encoding="utf-8", errors="replace")
    sample = raw[:max_chars]

    if ext in (".usfm", ".sfm") or "\\id " in sample or "\\v " in sample:
        meta["detected_format"] = "usfm"
    elif ext in (".xml", ".tei", ".osis", ".usfx") or sample.lstrip().startswith("<?xml") or "<TEI" in sample:
        if "<osis" in sample:
            meta["detected_format"] = "osis_xml"
        elif "<usfx" in sample or "<ve/>" in sample:
            meta["detected_format"] = "usfx_xml"
        else:
            meta["detected_format"] = "tei_xml"
    elif ext == ".json":
        meta["detected_format"] = "json"
    elif ext in (".tsv", ".csv"):
        meta["detected_format"] = "tabular"
    else:
        meta["detected_format"] = "plain_verse"

    return sample, meta


def parse_custom_witness_chapter(fp: Path, book: BookSpec, chapter: int) -> Dict[int, str]:
    """Auto-parse user-uploaded witness files (.usfm, .tsv, .csv, .json, .xml, .txt)."""
    if not fp.exists():
        return {}
    sample, meta = extract_text_preview(fp, max_chars=4096)
    fmt = meta.get("detected_format")

    if fmt == "usfm":
        return parse_usfm_chapter(fp, chapter)
    if fmt == "usfx_xml":
        return _parse_usfx_xml(fp, book.usfm_code, chapter)
    if fmt == "osis_xml":
        return _parse_mam_osis(fp, book.usfm_code, chapter)

    raw = fp.read_text(encoding="utf-8", errors="replace")
    if fmt == "json":
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict) and "chapters" in obj:
                return _parse_latin_saints_json(fp, chapter)
            if isinstance(obj, dict):
                # Support {"1": {"1": "text"}} or {"GEN 1:1": "text"}
                ch_obj = obj.get(str(chapter))
                if isinstance(ch_obj, dict):
                    return {int(k): norm_ws(str(v)) for k, v in ch_obj.items() if str(k).isdigit()}
        except Exception:
            pass

    # Tabular or plain-text lines: support "GEN\t1\t1\t...", "Genesis 1:1 ...", "1:1 ...", or "1 ..." (single-chapter upload)
    out: Dict[int, str] = {}
    book_aliases = {
        book.usfm_code.lower(),
        book.slug.lower(),
        book.title.lower().split("(")[0].strip(),
        (book.sbl_code or "").lower(),
    }
    book_aliases.discard("")

    for line in raw.splitlines():
        line_s = line.strip()
        if not line_s or line_s.startswith("#"):
            continue
        # TSV: BOOK \t CH \t V \t TEXT
        cols = line_s.split("\t")
        if len(cols) >= 4 and cols[1].isdigit() and cols[2].isdigit():
            if cols[0].strip().lower() in book_aliases and int(cols[1]) == chapter:
                out[int(cols[2])] = norm_ws(cols[3])
                continue
        # BCV 8-digit CNTR format: 40001001 text
        m_bcv = re.match(r"^(\d{2})(\d{3})(\d{3})\s+(.*)$", line_s)
        if m_bcv and book.cntr_book and int(m_bcv.group(1)) == book.cntr_book and int(m_bcv.group(2)) == chapter:
            out[int(m_bcv.group(3))] = norm_ws(m_bcv.group(4))
            continue
        # Book Ch:V Text
        m_ref = re.match(r"^([1-3]?\s*[A-Za-z\-]+)\s+(\d+):(\d+)\s+(.*)$", line_s)
        if m_ref:
            b_tok = m_ref.group(1).strip().lower()
            if b_tok in book_aliases and int(m_ref.group(2)) == chapter:
                out[int(m_ref.group(3))] = norm_ws(m_ref.group(4))
                continue
        # Ch:V Text
        m_cv = re.match(rf"^{chapter}:(\d+)\s+(.*)$", line_s)
        if m_cv:
            out[int(m_cv.group(1))] = norm_ws(m_cv.group(2))
            continue
    return out
