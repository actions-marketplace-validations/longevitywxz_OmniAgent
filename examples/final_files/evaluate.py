"""Run the paired reader-file experiment. CPU only, no external models or downloads."""
import argparse
import hashlib
from importlib.metadata import version
from io import BytesIO
import json
from pathlib import Path
import platform
import re
import uuid

from omniagent import delivery, final_files as final

SOURCE = Path(__file__).resolve().parents[1] / "delivery"
# Independent arithmetic on this fixture, outside the verifier.
# East: Book v1 2*1.1 + Pen 1*0.5. West: Book v2 3*1.2.
EAST, WEST = ("East", "2.7", "CNY"), ("West", "3.6", "CNY")
ROWS = [EAST, WEST]
RENDERERS = {"report.xlsx": final._xlsx, "report.docx": final._docx,
             "report.pdf": final._pdf, "summary.txt": final._summary}


def overlay(raw):
    # Cover the first printed sentence. Keep the underlying text layer intact.
    mask = b"1 g 40 716 530 38 re f\n"
    raw = raw.replace(b"endstream", mask + b"endstream")
    for key in (b"/Length ", b"startxref\n"):
        raw = re.sub(key + rb"(\d+)", lambda m: key + str(int(m[1])+len(mask)).encode(), raw)
    return raw


def variants():
    from openpyxl import load_workbook
    from docx import Document
    original = {name: fn(ROWS) for name, fn in RENDERERS.items()}
    yield "unchanged", True, original
    for name, text in [
        ("english", "East came to 2.7 CNY. The total for West was 3.6 CNY."),
        ("reordered", "West recorded a total of 3.60 CNY; East totaled 2.700 CNY."),
        ("chinese", "East 合计为 2.7 CNY，West 共计3.6CNY。"),
        ("negated", "East never totaled 2.7 CNY. West totaled 3.6 CNY."),
    ]:
        yield name, name != "negated", dict(original, **{"summary.txt": text.encode()})
    for name, fn in RENDERERS.items():
        for case, rows in [
            ("amount", [("East", "2.8", "CNY"), WEST]),
            ("drop", [EAST]),
            ("extra", [EAST, WEST, ("North", "6.3", "CNY")]),
            ("unit", [("East", "2.7", "USD"), WEST]),
            ("entity", [("North", "2.7", "CNY"), WEST]),
            ("duplicate", [EAST, WEST, WEST]),
        ]:
            yield name+"-"+case, False, {**original, name: fn(rows)}
    book = load_workbook(BytesIO(original["report.xlsx"]))
    book.active.row_dimensions[2].hidden = True
    out = BytesIO()
    book.save(out)
    yield "hidden-row", False, {**original, "report.xlsx": out.getvalue()}
    doc = Document(BytesIO(original["report.docx"]))
    doc.paragraphs[0].runs[0].font.hidden = True
    out = BytesIO()
    doc.save(out)
    yield "hidden-run", False, {**original, "report.docx": out.getvalue()}
    yield "masked-page", False, {**original, "report.pdf": overlay(original["report.pdf"])}


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False)+"\n", encoding="utf8")


def evaluate(output):
    uid = uuid.uuid4().hex
    run = output / uid
    run.mkdir(parents=True)
    policy, bundle = SOURCE/"policy.json", SOURCE/"bundle"
    cases = list(variants())
    files = [Path(__file__), Path(delivery.__file__), Path(final.__file__),
             *SOURCE.glob("*.*"), *bundle.iterdir()]
    sha = lambda b: hashlib.sha256(b).hexdigest()
    manifest = dict(run_id=uid, command="python -B -m examples.final_files.evaluate --output PATH",
                    environment=[platform.platform(), platform.python_version()],
                    versions={p: version(p) for p in ("python-docx","openpyxl","pypdfium2")},
                    seed=None, budget="one CPU run, 2 min", dataset="one synthetic paired task",
                    inputs={p.name: sha(p.read_bytes()) for p in files},
                    cases=[dict(case=case, expected=truth, files={k: sha(v) for k,v in artifacts.items()})
                           for case, truth, artifacts in cases])
    save(run/"prepared.json", manifest)
    results = []
    try:
        for case, expected, artifacts in cases:
            folder = run/case
            folder.mkdir()
            for name, raw in artifacts.items():
                (folder/name).write_bytes(raw)
            old = delivery.inspect_delivery(policy, bundle)
            decision = final.inspect_files(policy, bundle, folder)
            results.append(dict(case=case, expected=expected, decision=decision,
                                triple=old["allowed"], exact=artifacts == cases[0][2],
                                actual=decision["allowed"]))
        summary = {}
        for method in ("triple", "exact", "actual"):
            summary[method] = dict(
                correct=sum(r[method] == r["expected"] for r in results),
                false_allow=sum(r[method] and not r["expected"] for r in results),
                false_reject=sum(not r[method] and r["expected"] for r in results))
        complete = len(results) == 32 and summary["actual"]["correct"] == 32
        save(run/"summary.json", dict(run_id=uid, cases=len(results), results=summary,
                                      status="completed" if complete else "failed"))
        print(uid, summary)
        return 0 if complete else 1
    except Exception as exc:
        save(run/"summary.json", dict(run_id=uid, status="failed", error=type(exc).__name__))
        raise
    finally:
        save(run/"receipts.json", results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    raise SystemExit(evaluate(parser.parse_args().output))
