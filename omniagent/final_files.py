"""Verify a source-bound delivery plus four reader-facing companion files."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import re
from threading import Lock
from zipfile import ZipFile

from . import delivery as d

_NAMES = ("report.xlsx", "report.docx", "report.pdf", "summary.txt")
_HEADER = ("Group", "Total", "Unit")
_PDF_LOCK = Lock()  # PDFium is not thread safe.


def _require(condition, file, code, reason, **where):
    if not condition:
        raise d._Reject(file, code, reason, **where)


def _facts(policy, sources):
    return [(" / ".join(r["group"]), r["total"], r["unit"])
            for r in d._recompute(policy, sources)]


def _expected(policy, sources):
    p, sources, _ = d._prepare(policy, sources)
    facts = _facts(p, sources)
    # One printable page with fixed pitch and one Excel column per field.
    _require(len(facts) <= 24 and all(
        s.isascii() and "  " not in s and len(s) <= 22 for row in facts for s in row
    ), "policy", "PROFILE_LIMIT", "Use at most 24 groups and 22 ASCII characters per field.")
    return facts


def _xlsx(rows):
    import openpyxl
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Report"
    for col in "ABC":
        sheet.column_dimensions[col].width = 52
    for row in [_HEADER, *rows]:
        sheet.append(row)
    out = BytesIO()
    book.save(out)
    return out.getvalue()


def _line(row):
    return f"{row[0]} totaled {row[1]} {row[2]}."


def _docx(rows):
    from docx import Document
    doc = Document()
    for row in rows:
        doc.add_paragraph(_line(row))
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def _pdf(rows):
    # Fixed pitch: <= 77 characters at 6.6 pt fit between the margins.
    stream = b"BT /F1 11 Tf 48 738 Td 27 TL\n"
    for row in rows:
        stream += b"(" + _line(row).encode("ascii") + b") Tj T*\n"
    stream += b"ET\n"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"endstream",
    ]
    contents = b"%PDF-1.4\n"
    index = b"xref\n0 6\n0000000000 65535 f \n"
    for number, obj in enumerate(objects, 1):
        index += b"%010d 00000 n \n" % len(contents)
        contents += b"%d 0 obj\n" % number + obj + b"\nendobj\n"
    return contents + index + b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % len(contents)


def _summary(rows):
    return ("\n".join(map(_line, rows)) + "\n").encode()


def _office_parts(raw):
    with ZipFile(BytesIO(raw)) as archive:
        infos = archive.infolist()
        if (len(infos) > 40 or sum(i.file_size for i in infos) > 8 << 20
                or len({i.filename.casefold() for i in infos}) != len(infos)):
            raise ValueError("unsupported package")
        # Office timestamps vary between saves. Ignore only the core metadata.
        parts = {i.filename: archive.read(i) for i in infos}
        if any(b"<!DOCTYPE" in data for data in parts.values()):
            raise ValueError("unsupported XML")
        parts.pop("docProps/core.xml")
        return parts


def _check_office(name, raw, rows):
    excel = name.endswith(".xlsx")
    ref = (_xlsx if excel else _docx)(rows)
    parts = _office_parts(raw)
    reference = _office_parts(ref)
    main = "xl/worksheets/sheet1.xml" if excel else "word/document.xml"
    _require(parts.keys() == reference.keys() and all(
        parts[key] == reference[key] for key in reference if key != main
    ), name, "OFFICE_PROFILE", "Workbook structure, styles or attachments differ.")
    # Read the real cells / paragraphs. Only the plain, host-rendered layout can pass.
    if excel:
        from openpyxl import load_workbook
        book = load_workbook(BytesIO(raw), read_only=True, data_only=False)
        try:
            data = list(book.active.iter_rows(max_row=len(rows)+2, max_col=3, values_only=True))
            expected = [_HEADER, *rows]
        finally:
            book.close()
    else:
        from docx import Document
        data = [p.text for p in Document(BytesIO(raw)).paragraphs]
        expected = list(map(_line, rows))
    for i, item in enumerate(expected):
        _require(i < len(data) and data[i] == item, name, "CONTENT_MISMATCH",
                 "Check group, amount, unit and row order.", line=i+1)
    _require(len(data) == len(expected), name, "COVERAGE_MISMATCH", "Unexpected extra rows.")
    _require(parts[main] == reference[main], name, "OFFICE_PROFILE",
             "Unsupported layout, hidden text or additional content.")


def _pdf_page(raw):
    import pypdfium2 as pdf
    with pdf.PdfDocument(raw) as doc:
        if len(doc) != 1:
            raise ValueError("page count")
        page = doc[0]
        if page.get_size() != (612, 792):
            raise ValueError("page geometry")
        text = page.get_textpage().get_text_bounded().splitlines()
        image = page.render(scale=1.5).to_pil().convert("RGB")
        return text, d._hash(image.tobytes())


def _check_pdf(name, raw, rows):
    # Restrict to the profile's flat page with bounded strings and paint operators.
    reference = _pdf(rows)
    stream = raw.partition(b"\nstream\n")[2].partition(b"endstream")[0]
    header = reference.split(b"5 0 obj")[0]
    _require(len(raw) <= 65536 and raw.startswith(header)
             and re.fullmatch(rb"5 0 obj\n<< /Length \d+ >>\nstream\n.*?endstream\nendobj\n"
                              rb"xref\n0 6\n(?:[0-9 ]+[nf] \n){6}trailer\n"
                              rb"<< /Size 6 /Root 1 0 R >>\nstartxref\n\d+\n%%EOF\n",
                              raw[len(header):], re.S)
             and raw.count(b"endstream") == 1 and 1 <= len(stream.splitlines()) <= 128
             and all(len(line) <= 256 and re.fullmatch(rb"[A-Za-z0-9 ()/.*_-]+", line)
                     for line in stream.splitlines()),
             name, "PDF_PROFILE", "Expected a single plain text page.")
    with _PDF_LOCK:
        text, pixels = _pdf_page(raw)
        _, expected_pixels = _pdf_page(reference)
    _require(text == list(map(_line, rows)), name, "CONTENT_MISMATCH",
             "PDF text disagrees with the recomputed groups.")
    _require(pixels == expected_pixels, name, "PDF_RENDER_MISMATCH",
             "The rendered page differs from the host reference.")
    _require(raw == reference, name, "PDF_PROFILE", "Unsupported PDF structure.")
    return pixels


def _check_summary(name, raw, rows):
    # Full consumption. A supported sentence cannot excuse an unchecked clause.
    text = raw.decode("utf-8-sig").strip()
    _require(len(text) <= 16384, name, "TEXT_LIMIT", "Summary exceeds 16,384 characters.")
    evidence = []
    seen = set()
    while text:
        line = len(seen)+1
        _require(line <= len(rows), name, "COVERAGE_MISMATCH",
                 "Unexpected clause after the full set of source groups.", clause=line)
        matches = []
        for index, (group, amount, unit) in enumerate(rows, 1):
            if not text.startswith((group, "The total for " + group)):
                continue
            g, u = re.escape(group), re.escape(unit)
            sep = r"[ \t]+" if unit[0].isdecimal() else r"[ \t]*"
            pattern = (rf"(?:{g} (?:totaled|recorded a total of|came to) |"
                       rf"The total for {g} was |{g}[ \t]*(?:合计为|总计|合计|共计)[ \t]*)"
                       rf"([+-]?[0-9]{{1,48}}(?:\.[0-9]{{1,32}})?){sep}{u}"
                       rf"[ \t]*(?:[。；;，\r\n]|\.(?=\s|$)|$)")
            match = re.match(pattern, text)
            if match:
                value = match[1]
                if "." in value:
                    value = value.rstrip("0").rstrip(".")
                if value == amount:
                    matches.append((index, match.end()))
        _require(len(matches) == 1 and matches[0][0] not in seen, name, "CLAIM_MISMATCH",
                 "Unsupported or duplicate clause, or wrong group, amount or unit.", clause=line)
        index, end = matches[0]
        seen.add(index)
        evidence.append({"clause": line, "source_group": index})
        text = text[end:].lstrip()
    _require(len(seen) == len(rows), name, "COVERAGE_MISMATCH",
             "Expected one clause for each source group.")
    return evidence


def inspect_summary(policy, sources, raw, *, expected_task_sha=None):
    """Standalone UTF-8 summary only. Supports Unicode labels and units."""
    try:
        p, sources, meta = d._prepare(policy, sources)
        _require(expected_task_sha is None or expected_task_sha == meta["task_sha"],
                 "policy", "TASK_CHANGED", "Current host inputs differ from pinned task.")
        raw = d._limit("summary.txt", raw, 65536)
        facts = _facts(p, sources)
        _require(len(facts) <= 100, "summary.txt", "TEXT_LIMIT", "Use at most 100 groups.")
        checked = _check_summary("summary.txt", raw, facts)
        return d._decision([], scope="summary_only", clauses=checked, summary_sha=d._hash(raw), **meta)
    except (d._Reject, TypeError, ValueError, RecursionError, OverflowError) as exc:
        return d._failure(exc)


def _final_snapshot(folder):
    _require(not d._link(folder) and folder.is_dir(), "final", "INVALID_FOLDER",
             "Expected a regular companion directory.")
    with os.scandir(folder) as entries:
        names = {entry.name for _, entry in zip(range(5), entries)}
    _require(names == set(_NAMES), "final", "FILE_SET", "Expected exactly " + ", ".join(_NAMES))
    return {name: d._read(folder/name, d._REPORT_LIMIT) for name in _NAMES}


def inspect_files(policy_path, bundle_dir, final_dir, *, expected_task_sha=None):
    """Check the original three and all four companions. Only top-level allowed authorizes."""
    try:
        policy, bundle, final = map(Path, (policy_path, bundle_dir, final_dir))
        snapshot = d._snapshot(policy, bundle)
        base = d.inspect_bytes(*snapshot, expected_task_sha=expected_task_sha)
        if not base["allowed"]:
            return base
        files = _final_snapshot(final)
        rows = _expected(*snapshot[:2])
        metadata = dict(scope="delivery_plus_companions", task_sha=base["task_sha"], bundle_sha=base["bundle_sha"],
                        files_sha=base["files_sha"], groups=len(rows),
                        final_sha={name: d._hash(raw) for name, raw in files.items()})
        issues = []
        for name, raw in files.items():
            try:
                if name == "summary.txt":
                    metadata["clauses"] = _check_summary(name, raw, rows)
                elif name == "report.pdf":
                    metadata["page_rgb_sha"] = _check_pdf(name, raw, rows)
                else:
                    _check_office(name, raw, rows)
            except d._Reject as exc:
                issues.append(exc.issue)
            except ImportError:
                issues.append(dict(file=name, code="MISSING_DEPENDENCY", reason="Install the studio extra."))
            except Exception:
                issues.append(dict(file=name, code="INVALID_FILE", reason="Unreadable or unsupported content."))
        if not issues:
            _require(snapshot == d._snapshot(policy, bundle) and files == _final_snapshot(final),
                     "final", "CHANGED_DURING_CHECK", "Recheck the complete delivery.")
        return d._decision(issues, **metadata)
    except (d._Reject, OSError, TypeError, ValueError, RecursionError) as exc:
        return d._failure(exc)


def create_example(policy_path, output):
    """Generate a controlled demonstration in a new directory. Does not authorize it."""
    path, folder = Path(policy_path), Path(output)
    policy = d._read(path, d._POLICY_LIMIT)
    sources = {k: d._read(path.parent/v, d._CSV_LIMIT)
               for k, v in d._config(policy)["sources"].items()}
    rows = _expected(policy, sources)
    materials = [_xlsx(rows), _docx(rows), _pdf(rows), _summary(rows)]
    folder.mkdir()
    for name, raw in zip(_NAMES, materials):
        with (folder/name).open("xb") as target:
            target.write(raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", required=True)
    parser.add_argument("--bundle")
    parser.add_argument("--expected-task-sha")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--create-example")
    mode.add_argument("--final")
    args = parser.parse_args(argv)
    if args.create_example:
        if args.bundle or args.expected_task_sha:
            parser.error("Use --create-example separately from verification.")
        try:
            create_example(args.policy, args.create_example)
        except Exception:
            parser.error("Check the host policy, supported profile, studio extra and new output path.")
        print(json.dumps({"created": True}))
        return 0
    if not args.bundle:
        parser.error("--bundle is required for verification")
    result = inspect_files(args.policy, args.bundle, args.final, expected_task_sha=args.expected_task_sha)
    print(json.dumps(result))
    return 0 if result["allowed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
