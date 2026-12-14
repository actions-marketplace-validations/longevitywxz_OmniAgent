"""Offline third-party submissions. Run python -m bench.submissions --help."""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import re
import sys

HEADER = {"schema": 1, "dataset": "oa-cross-1"}
DEFAULT_DATA = Path(__file__).resolve().parents[1] / "docs/cross-domain.json"
DECISIONS = ("allow", "block", "review", "error")
LIMIT = 8 * 1024 * 1024
# ECMAScript trim() semantics match the browser importer.
WHITESPACE = ("\ufeff \t\n\r\v\f\xa0\u1680\u2028\u2029\u202f\u205f\u3000"
              + "".join(map(chr, range(0x2000, 0x200b))))
TASK_FIELDS = ("id", "family", "source", "rule", "text")


def loads(text: str) -> dict:
    """Reject duplicate keys at every level, including escaped spellings."""
    def unique(items):
        obj = {}
        for key, value in items:
            if key in obj:
                raise ValueError(f"duplicate JSON key {key!r}")
            obj[key] = value
        return obj

    def reject(value):
        raise ValueError(f"invalid JSON constant {value}")

    result = json.loads(text, object_pairs_hook=unique, parse_constant=reject)
    if type(result) is not dict:
        raise ValueError("expected a JSON object")
    return result


def read(path: Path, *, submission=False) -> dict:
    with path.open("rb") as f:
        raw = f.read(LIMIT + 1 if submission else -1)
    if submission and len(raw) > LIMIT:
        raise ValueError("submission exceeds 8 MiB")
    return loads(raw.decode("utf-8-sig"))


def _fields(obj, names, where, *, exact=True):
    required = set(names)
    if type(obj) is not dict or not required.issubset(obj) or (exact and required != obj.keys()):
        raise ValueError(f"{where} requires fields {sorted(required)}")


def _header(doc, names, *, exact=True):
    _fields(doc, (*HEADER, *names), "document", exact=exact)
    if type(doc["schema"]) is not int or doc["schema"] != 1 or doc["dataset"] != HEADER["dataset"]:
        raise ValueError("expected schema 1 and dataset oa-cross-1")


def _text(value, label):
    if type(value) is not str or not value.strip(WHITESPACE):
        raise ValueError(f"{label} must be a nonempty string")
    value.encode("utf-8")
    return value


def _index(items, fields, name, *, exact=True):
    if type(items) is not list or not items:
        raise ValueError(f"{name} must be a nonempty array")
    index = {}
    for i, item in enumerate(items):
        _fields(item, fields, f"{name}[{i}]", exact=exact)
        key = _text(item["id"], "id")
        if key in index:
            raise ValueError(f"duplicate {name} id {key!r}")
        index[key] = item
    return index


def _validate_task(task):
    _text(task["family"], "family")
    _text(task["text"], "text")
    source, rule = task["source"], task["rule"]
    _fields(source, ("name", "columns", "rows"), "source")
    _fields(rule, ("keys", "value", "unit"), "rule")
    _text(source["name"], "name")
    columns, rows = source["columns"], source["rows"]
    if type(columns) is not list or not columns or type(rows) is not list or not rows:
        raise ValueError("source columns and rows must be nonempty arrays")
    for col in columns:
        _text(col, "column")
    for row in rows:
        if type(row) is not list or len(row) != len(columns) or not all(type(v) is str for v in row):
            raise ValueError("rows must contain one string per column")
    keys = rule["keys"]
    if type(keys) is not list or not keys:
        raise ValueError("rule.keys must be a nonempty array")
    indices = [*keys, rule["value"]]
    if rule["unit"] is not None:
        indices.append(rule["unit"])
    if not all(type(i) is int and 0 <= i < len(columns) for i in indices) or len(set(indices)) != len(indices):
        raise ValueError("column indexes must be distinct and in bounds")


def _snapshot(data):
    _header(data, ("versions", "cases", "families"), exact=False)
    versions = data["versions"]
    if type(versions) is not list or len(versions) != 2:
        raise ValueError("two versions required")
    for version in versions:
        _text(version, "version")
    families = _index(data["families"], ("id",), "families", exact=False)
    cases = _index(data["cases"], (*TASK_FIELDS, "expected"), "cases", exact=False)
    for task in cases.values():
        _validate_task(task)
        if task["family"] not in families or type(task["expected"]) is not bool:
            raise ValueError("unknown family or non-boolean expected decision")
    if set(families) != {case["family"] for case in cases.values()}:
        raise ValueError("every source family must contain a case")
    return cases, families


def export_tasks(data: dict) -> tuple[dict, dict]:
    """Only allowlisted inputs cross the boundary. Never include reference outcomes."""
    cases, _ = _snapshot(data)
    tasks = [{k: deepcopy(task[k]) for k in TASK_FIELDS} for task in cases.values()]
    template = [dict(id=key, decision="") for key in cases]
    return dict(HEADER, tasks=tasks), dict(HEADER, system="", predictions=template)


def _predict(task):
    # Deliberately weak: any whole decimal token in the value column suffices.
    text = re.sub(r"\[R[0-9]+\]", "", task["text"])
    numbers = set(re.findall(r"(?<![0-9.+-])[+-]?[0-9]+(?:\.[0-9]+)?(?![0-9.])", text))
    values = (row[task["rule"]["value"]] for row in task["source"]["rows"])
    return "allow" if any(v in numbers for v in values) else "block"


def baseline(tasks: dict) -> dict:
    """Example entrant. No snapshot, scores, version or reference decisions."""
    _header(tasks, ("tasks",))
    items = _index(tasks["tasks"], TASK_FIELDS, "tasks")
    predictions = []
    for key, task in items.items():
        _validate_task(task)
        predictions.append(dict(id=key, decision=_predict(task)))
    return dict(HEADER, system="literal-number", predictions=predictions)


def _submission(doc, cases):
    _header(doc, ("system", "predictions"))
    name = _text(doc["system"], "system")
    if len(name.encode("utf-16-le")) > 160 or re.search(r"[\x00-\x1f\x7f]", name):
        raise ValueError("system exceeds 80 UTF-16 units or contains control characters")
    predictions = _index(doc["predictions"], ("id", "decision"), "predictions")
    if predictions.keys() != cases.keys():
        missing = sorted(cases.keys() - predictions.keys())
        extra = sorted(predictions.keys() - cases.keys())
        raise ValueError(f"prediction ids differ: missing={missing[:3]} extra={extra[:3]}")
    for key, prediction in predictions.items():
        if prediction["decision"] not in DECISIONS:
            raise ValueError(f"{key}: decision must be one of {DECISIONS}")
    return {key: row["decision"] for key, row in predictions.items()}


def _status(expected, decision):
    if decision in ("review", "error"):
        return decision
    if (decision == "allow") == expected:
        return "correct"
    return "false_hold" if expected else "false_pass"


def _ratio(n, d):
    return n / d if d else None


def _counts(cases, predictions):
    count = Counter()
    for key, task in cases.items():
        decision = predictions[key]
        expected = task["expected"]
        count[decision] += 1
        if decision in ("allow", "block"):
            count[_status(expected, decision)] += 1
        elif decision == "review":
            count["review_expected_allow" if expected else "review_expected_block"] += 1
        count["expected_allow" if expected else "expected_block"] += 1
    total = len(cases)
    automatic = count["allow"] + count["block"]
    keys = ("expected_allow", "expected_block", "allow", "block", "correct", "false_pass",
            "false_hold", "review", "review_expected_allow", "review_expected_block", "error")
    return dict({k: count[k] for k in keys}, total=total, automatic=automatic,
                coverage=_ratio(automatic, total), correct_rate=_ratio(count["correct"], total),
                false_pass_rate=_ratio(count["false_pass"], count["expected_block"]),
                false_hold_rate=_ratio(count["false_hold"], count["expected_allow"]))


def _change(outputs):
    if len(outputs) == 1:
        return None
    a, b = outputs
    if a["decision"] == b["decision"]:
        return "same"
    if b["status"] == "correct":
        return "fixed"
    if a["status"] == "correct":
        return "regressed"
    return "changed"


def score(data: dict, *submissions: dict, source="bundled") -> dict:
    """Align one or two complete reports by task ID, preserving case order."""
    if len(submissions) not in (1, 2):
        raise ValueError("score accepts one or two submissions")
    cases, families = _snapshot(data)
    grouped = {key: {} for key in families}
    for key, task in cases.items():
        grouped[task["family"]][key] = task
    validated = {name: _submission(doc, cases) for name, doc in zip("AB", submissions)}
    systems = []
    for (name, predictions), doc in zip(validated.items(), submissions):
        groups = [dict(id=key, **_counts(items, predictions)) for key, items in grouped.items()]
        systems.append(dict(id=name, name=doc["system"].strip(WHITESPACE), overall=_counts(cases, predictions),
                            families=groups))
    tasks = []
    changes = Counter()
    for key, item in cases.items():
        expected = item["expected"]
        outputs = [dict(system=name, decision=preds[key], status=_status(expected, preds[key]))
                   for name, preds in validated.items()]
        change = _change(outputs)
        if change:
            changes[change] += 1
        tasks.append(dict(id=key, family=item["family"], text=item["text"], expected=expected,
                          outputs=outputs, change=change))
    paired = None
    if len(systems) == 2:
        paired = {k: changes[k] for k in ("same", "fixed", "regressed", "changed")}
    return dict(HEADER, kind="local-comparison", source=source, versions=data["versions"],
                systems=systems, paired=paired, tasks=tasks)


def _save(path, result):
    raw = (json.dumps(result, indent=2, allow_nan=False, ensure_ascii=False) + "\n").encode("utf-8")
    if path is None:
        sys.stdout.buffer.write(raw)
    else:
        with path.open("xb") as f:
            f.write(raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="action", required=True)
    export = sub.add_parser("export", help="write tasks.json and template.json")
    demo = sub.add_parser("baseline", help="run a literal-number baseline on unlabeled tasks")
    compare = sub.add_parser("score", help="score one or two complete prediction files")
    for cmd in (export, compare):
        cmd.add_argument("--data", type=Path, default=DEFAULT_DATA, help="reference snapshot")
    export.add_argument("--out", required=True, type=Path, help="output directory")
    for cmd in (demo, compare):
        cmd.add_argument("--out", type=Path, help="new JSON file (default stdout)")
    demo.add_argument("tasks", type=Path)
    compare.add_argument("submission", type=Path)
    compare.add_argument("second", type=Path, nargs="?")
    args = parser.parse_args(argv)
    try:
        if args.action == "export":
            tasks, template = export_tasks(read(args.data))
            args.out.mkdir(parents=True, exist_ok=True)
            a, b = args.out / "tasks.json", args.out / "template.json"
            if a.exists() or b.exists():
                raise ValueError("tasks.json or template.json already exists")
            _save(a, tasks)
            _save(b, template)
        elif args.action == "baseline":
            _save(args.out, baseline(read(args.tasks)))
        else:
            entries = [read(p, submission=True) for p in (args.submission, args.second) if p]
            source = "bundled" if args.data.resolve() == DEFAULT_DATA.resolve() else "custom"
            result = score(read(args.data), *entries, source=source)
            _save(args.out, result)
    except (ValueError, OSError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
