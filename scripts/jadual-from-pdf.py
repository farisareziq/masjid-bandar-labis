#!/usr/bin/env python3
"""
jadual-from-pdf.py
------------------
Tukar PDF "SENARAI KULIAH MINGGUAN" (format Masjid Bandar Labis) kepada
blok JavaScript `const JADUAL_KULIAH = [...]` yang boleh tampal ke src/build.js.

Kegunaan:
    python scripts/jadual-from-pdf.py "SENARAI KULIAH MINGGUAN MBL DISEMBER 2026.pdf"
    python scripts/jadual-from-pdf.py input.pdf --write     # tulis terus ke src/build.js

Keperluan: pypdf  (pip install pypdf)

Format lajur PDF yang disokong:  TARIKH | HARI | NAMA PENCERAMAH & TAJUK
Contoh baris:  03/12/2026 KHAMIS UST NORIZAM BIN SURADI (KULIAH DHUHA PAGI)

Logik:
 - Minggu ditentukan daripada tarikh (1-7 = M1, 8-14 = M2, ...), BUKAN label
   "MINGGU n" dalam PDF (yang kedudukannya tidak konsisten).
 - Hari Ahad..Sabtu dipetakan ke nama BM.
 - Penceramah & tajuk dipecahkan pada kurungan '(' TERAKHIR.
 - Baris tanpa penceramah (tarikh sahaja) => ["<hari>"] (tiada kuliah, tarikh tetap dipaparkan).
 - "KULIAH DHUHA PAGI"  => penanda masa Dhuha (true), selain itu Maghrib (false).
"""
import sys, re, datetime, argparse, os

BM_DAYS = {
    "AHAD": "Ahad", "ISNIN": "Isnin", "SELASA": "Selasa", "RABU": "Rabu",
    "KHAMIS": "Khamis", "JUMAAT": "Jumaat", "SABTU": "Sabtu",
}
BM_MONTHS = ["", "Januari", "Februari", "Mac", "April", "Mei", "Jun",
             "Julai", "Ogos", "September", "Oktober", "November", "Disember"]
# Gelaran: huruf besar PDF -> ejaan laman
TITLE_FIX = [
    (r"\bUST\b\.?", "Ust."),
    (r"\bAS\s+SHEIKH\b", "As-Sheikh"),
    (r"\bSHEIKH\b", "Sheikh"),
    (r"\bIMAM\b", "Imam"),
    (r"\bHAJI\b", "Haji"),
    (r"\bHJ\b", "Hj"),
    (r"\bBINTI\b", "binti"), (r"\bBIN\b", "bin"),
]

def fix_case(s):
    """PDF biasanya HURUF BESAR semua. Tukar ke Title-case tapi kekalkan nama khas."""
    s = s.strip()
    if not s:
        return s
    # betulkan jarak selepas koma: "ZAKAT,FEKAH,WAKAF" -> "ZAKAT, FEKAH, WAKAF"
    s = re.sub(r"\s*,\s*", ", ", s)
    words = []
    for w in s.split():
        # pisah ikut sempang supaya "AL-ATTAS" -> "Al-Attas"
        parts = re.split(r"(-)", w)
        new_parts = []
        for p in parts:
            if p == "-":
                new_parts.append(p)
            elif p.isupper() and len(p) > 1:
                # nama khas al-Quran, al-Attas: kekalkan huruf besar selepas "al-"
                new_parts.append(p[0].upper() + p[1:].lower())
            else:
                new_parts.append(p)
        words.append("".join(new_parts))
    out = " ".join(words)
    for pat, rep in TITLE_FIX:
        out = re.sub(pat, rep, out, flags=re.IGNORECASE)
    # betulkan "Al-quran"->"Al-Quran", "Al-attas"->"Al-Attas" (huruf besar selepas al-)
    out = re.sub(r"\b(Al)-([a-z])", lambda m: m.group(1) + "-" + m.group(2).upper(), out)
    # ejaan istilah lazim (PDF tulis tanpa sempang)
    out = re.sub(r"\bAl\s+Attas\b", "Al-Attas", out)
    out = re.sub(r"\bAl\s+Quran\b", "Al-Quran", out)
    return out

def parse_pdf(path):
    from pypdf import PdfReader
    reader = PdfReader(path)
    text = "\n".join((p.extract_text() or "") for p in reader.pages)
    return text

def parse_rows(text):
    """Kembalikan senarai (date_obj, day_bm, speaker, topic, is_dhuha)."""
    rows = []
    # setiap baris data mengandungi DD/MM/YYYY (boleh ada awalan seperti "MINGGU 5")
    line_re = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})\s+([A-Z]+)\s*(.*)$")
    for line in text.splitlines():
        line = line.strip()
        m = line_re.search(line)
        if not m:
            continue
        dd, mm, yyyy, hari_raw, rest = m.groups()
        hari_raw = hari_raw.upper().strip()
        if hari_raw not in BM_DAYS:
            continue
        dt = datetime.date(int(yyyy), int(mm), int(dd))
        day_bm = BM_DAYS[hari_raw]
        rest = rest.strip()
        if not rest:
            # tiada penceramah -> tiada kuliah
            rows.append((dt, day_bm, None, None, False))
            continue
        # pecah pada kurungan TERAKHIR
        idx = rest.rfind("(")
        if idx == -1:
            speaker_raw, topic_raw = rest, ""
        else:
            speaker_raw = rest[:idx].strip()
            topic_raw = rest[idx+1:].rstrip(")").strip()
        is_dhuha = "DHUHA" in topic_raw.upper()
        rows.append((dt, day_bm, fix_case(speaker_raw), fix_case(topic_raw), is_dhuha))
    rows.sort(key=lambda r: r[0])
    return rows

def build_js(rows):
    if not rows:
        raise SystemExit("Tiada baris data dijumpai dalam PDF.")
    year, month = rows[0][0].year, rows[0][0].month
    bulan_label = BM_MONTHS[month] + " " + str(year)
    # kumpul ikut minggu (berdasarkan nombor hari)
    weeks = {}
    for dt, day_bm, spk, top, dhuha in rows:
        wk = (dt.day - 1) // 7 + 1
        weeks.setdefault(wk, []).append((dt, day_bm, spk, top, dhuha))

    lines = ["const JADUAL_KULIAH = [", "  {", '    bulan: "%s",' % bulan_label, "    minggu: ["]
    for wk in sorted(weeks):
        items = weeks[wk]
        first_day = min(i[0].day for i in items)
        last_day = max(i[0].day for i in items)
        tarikh = "%d - %d %s" % (first_day, last_day, BM_MONTHS[month])
        lines.append("      {")
        lines.append('        label: "Minggu %d", tarikh: "%s",' % (wk, tarikh))
        lines.append("        rows: [")
        for dt, day_bm, spk, top, dhuha in items:
            if spk is None:
                lines.append('          ["%d"],' % dt.day)
            else:
                # pesan ringkas di stderr untuk semakan manual
                print("  %02d/%02d %-7s %s (%s)" % (dt.day, month, day_bm, spk, top), file=sys.stderr)
                lines.append('          ["%d", "%s", %s, "%s", "%s"],' % (
                    dt.day, day_bm, "true" if dhuha else "false",
                    spk.replace('"', '\\"'), top.replace('"', '\\"')))
        lines.append("        ],")
        lines.append("      },")
    lines += ["    ],", "  },", "];"]
    return bulan_label, "\n".join(lines)

def write_into_buildjs(js_block, buildjs_path):
    import re
    raw = open(buildjs_path, "rb").read().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    block = js_block.replace("\n", nl)
    pat = re.compile(r"const JADUAL_KULIAH = \[.*?\r?\n\];", re.S)
    if len(pat.findall(raw)) != 1:
        raise SystemExit("RALAT: blok JADUAL_KULIAH tidak dijumpai tepat sekali dalam " + buildjs_path)
    raw = pat.sub(lambda m: block, raw, count=1)
    open(buildjs_path, "wb").write(raw.encode("utf-8"))
    print("\nDitulis ke: " + buildjs_path, file=sys.stderr)

def main():
    ap = argparse.ArgumentParser(description="Tukar PDF jadual kuliah -> JADUAL_KULIAH (JS)")
    ap.add_argument("pdf", help="Fail PDF jadual kuliah")
    ap.add_argument("--write", action="store_true", help="Tulis terus ke src/build.js")
    ap.add_argument("--buildjs", default=None, help="Laluan src/build.js (default: ../src/build.js)")
    args = ap.parse_args()

    if not os.path.exists(args.pdf):
        raise SystemExit("Fail tidak wujud: " + args.pdf)

    text = parse_pdf(args.pdf)
    rows = parse_rows(text)
    label, js = build_js(rows)

    print("\n=== %s: %d baris, %d minggu ===" % (label,
          len([r for r in rows if r[2]]), js.count("label: \"Minggu")), file=sys.stderr)

    if args.write:
        default = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "build.js")
        buildjs = args.buildjs or default
        write_into_buildjs(js, buildjs)
    else:
        print(js)

if __name__ == "__main__":
    main()
