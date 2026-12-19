"""Deterministic, offline, paired evaluation of oa-delivery/1 final artifacts."""
import argparse
from collections import defaultdict
import csv
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import time
import uuid


VERSION = "delivery-pairs-1"
SCHEMA = "oa-delivery/1"
DOMAINS = {
    "retail": ("门店", "静安", "徐汇", "CNY"),
    "shipping": ("port", "Busan", "Göteborg", "kg"),
    "energy": ("site", "Zürich", "Montréal", "kWh"),
    "factory": ("工場", "東京", "京都", "JPY"),
    "compute": ("zone", "GPU East", "CPU West", "seconds"),
    "lab": ("lot", "Δelta", "Σigma", "mg"),
}
FAULTS = (
    "wrong_total", "wrong_sign", "wrong_unit", "wrong_group",
    "same_value_wrong_ref", "missing_ref", "reversed_refs", "invented_ref",
    "row_order", "dropped_row", "duplicate_row", "noncanonical_total",
    "old_source", "old_unused_column", "changed_identity", "duplicate_key",
    "inconsistent_unit", "source_scientific", "csv_only", "markdown_only",
    "json_only", "extra_prose", "extra_file", "missing_file",
)
FILENAMES = {"report.json", "report.csv", "report.md"}


def dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha(data):
    return sha256(data).hexdigest()


def encode_table(records, nl):
    out = io.StringIO(newline="")
    csv.writer(out, lineterminator=nl).writerows(records)
    return out.getvalue()


def canonical(value):
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def fixture(domain, index, damaged):
    """Compute the answer by construction before separately permuting the two tables."""
    dim, first, second, unit = DOMAINS[domain]
    n = 24 * list(DOMAINS).index(domain) + index + 1
    fault = FAULTS[index] if damaged else None
    nl = "\r\n" if n % 2 else "\n"
    groups = [dim, "period"] if n % 3 else [dim]
    spec = dict(schema=SCHEMA, sources={"orders": "orders.csv", "rates": "rates.csv"},
                join=["id", "version"], group=groups, left="qty", right="price", unit="currency")
    # Groups contain +, -, 0 totals, and the first two records have equal
    # amounts but different version keys. Rate rows are deliberately shuffled.
    serial = (n % 5) + 1
    a = f"{n}.00000001" if n % 4 else f"{10**17 + n}.00000001"
    q = [a, a, "-3.5", "0", str(n), str(-n)]
    r = [str(serial), str(serial), "0.00000001", "5", "0.25", "0.25"]
    keys = [(first, "Q1"), (second, "Q2"), (first, "Q3")]
    if len(groups) == 1:
        keys = [(first,), (second,), (first + "-Test",)]
    orders = [["version", "id", "qty", *groups, "memo"]]
    rates = [["currency", "price", "id", "version"]]
    seq = [3, 0, 5, 2, 1, 4]
    seq = seq[n % 6:] + seq[:n % 6]
    perm = [4, 1, 3, 5, 2, 0]
    perm = perm[(n // 6) % 6:] + perm[:(n // 6) % 6]
    for i in seq:
        orders.append([f"v{i%2}", f"item-{n}-{i//2}", q[i], *keys[i//2], "note, detail"])
    for i in perm:
        rates.append([unit, r[i], f"item-{n}-{i//2}", f"v{i%2}"])
    sources = dict(orders=encode_table(orders, nl), rates=encode_table(rates, nl))
    hashes = {k: sha(v.encode()) for k, v in sources.items()}
    rows = []
    with localcontext() as ctx:
        ctx.prec = 80
        for j, group in enumerate(keys):
            indexes = (2*j, 2*j+1)
            total = sum(Decimal(q[i])*Decimal(r[i]) for i in indexes)
            refs = sorted([seq.index(i)+1, perm.index(i)+1] for i in indexes)
            rows.append(dict(group=list(group), total=canonical(total), refs=refs, unit=unit))
    head = rows[0]
    if fault == "wrong_total":
        head["total"] = "0"
    elif fault == "wrong_sign":
        head["total"] = "-" + head["total"]
    elif fault == "wrong_unit":
        head["unit"] = "other"
    elif fault == "wrong_group":
        head["group"][0] += "-other"
    elif fault == "same_value_wrong_ref":
        left, right = head["refs"]
        left[1], right[1] = right[1], left[1]
    elif fault == "missing_ref":
        head["refs"].pop()
    elif fault == "reversed_refs":
        head["refs"].reverse()
    elif fault == "invented_ref":
        head["refs"][0][1] = 99
    elif fault == "noncanonical_total":
        head["total"] += "0"
    rows.sort(key=lambda row: row["group"])
    if fault == "row_order":
        rows.reverse()
    elif fault == "dropped_row":
        rows.pop()
    elif fault == "duplicate_row":
        rows.append(rows[0])
    elif fault in ("old_source", "old_unused_column"):
        orders[seq.index(0)+1][2 if fault == "old_source" else -1] = "9"
        sources["orders"] = encode_table(orders, nl)
    elif fault in ("changed_identity", "duplicate_key", "inconsistent_unit", "source_scientific"):
        row = rates[perm.index(0)+1]
        if fault == "changed_identity":
            row[-1] = "v3"
        elif fault == "duplicate_key":
            row[-1] = "v1"
        elif fault == "inconsistent_unit":
            row[0] = "other"
        else:
            row[1] += "e0"
        sources["rates"] = encode_table(rates, nl)
        hashes["rates"] = sha(sources["rates"].encode())
    grid = [["group", "total", "unit", "refs"]]
    for row in rows:
        refs = ";".join(f"{i}:{j}" for i,j in row["refs"])
        grid.append([" / ".join(row["group"]), row["total"], row["unit"], refs])
    table = encode_table(grid, nl)
    md = "".join("| " + " | ".join(line) + " |" + nl
                 for line in [grid[0], ["---"]*4, *grid[1:]])
    if fault == "json_only":
        rows[0]["total"] = "999"
    files = {"report.csv": table, "report.md": md,
             "report.json": dump(dict(schema=SCHEMA, sources=hashes, rows=rows)) + nl}
    if fault == "csv_only":
        files["report.csv"] = table.replace(unit, "other", 1)
    elif fault == "markdown_only":
        files["report.md"] = md.replace(unit, "other", 1)
    elif fault == "extra_prose":
        files["report.md"] += "All rows were approved." + nl
    elif fault == "extra_file":
        files["note.txt"] = "draft"
    elif fault == "missing_file":
        del files["report.csv"]
    case = dict(version=VERSION, policy=spec, sources=sources, files=files)
    ident = sha(dump(case).encode())
    return dict(id=ident, **case), dict(id=ident, domain=domain, pair=n,
                                        fault=fault or "clean", expected=not damaged)


def data():
    pairs = [fixture(d, i, bad) for d in DOMAINS for i in range(len(FAULTS)) for bad in (False, True)]
    return sorted(pairs, key=lambda pair: pair[0]["id"])


def _table(text):
    return list(csv.DictReader(io.StringIO(text, newline=""), strict=True))


def totals(case, evidence):
    # Contrast with the constructor: rebuild via an actual key join and
    # scaled rational values, without consulting generation metadata.
    p, src = case["policy"], case["sources"]
    orders, prices = _table(src["orders"]), _table(src["rates"])
    def key(row):
        return tuple(row[k] for k in p["join"])
    lookup = {key(r): (i,r) for i,r in enumerate(prices,1)}
    if len(lookup) != len(prices) or len(orders) != len(prices) or set(lookup) != set(map(key,orders)):
        return False
    sums, refs, units = defaultdict(Fraction), defaultdict(list), {}
    for i, row in enumerate(orders,1):
        j, rate = lookup[key(row)]
        group = tuple(row[k] for k in p["group"])
        count, price = row[p["left"]], rate[p["right"]]
        if evidence and "e" in (count+price).lower():
            return False
        sums[group] += Fraction(count)*Fraction(price)
        refs[group].append([i,j])
        if units.setdefault(group,rate[p["unit"]]) != rate[p["unit"]] and evidence:
            return False
    files = case["files"]
    report = json.loads(files["report.json"])
    if not evidence:
        return sorted(sums.values()) == sorted(Fraction(r["total"]) for r in report["rows"])
    if set(files) != FILENAMES:
        return False
    csv_lines = ["group,total,unit,refs"]
    md_lines = ["| group | total | unit | refs |","| --- | --- | --- | --- |"]
    expected = []
    for group, amount in sorted(sums.items()):
        scaled = amount*10**16
        if scaled.denominator != 1:
            return False
        whole, part = divmod(abs(scaled.numerator),10**16)
        value = ("-" if scaled < 0 else "") + f"{whole}.{part:016}".rstrip("0").rstrip(".")
        expected.append(dict(group=list(group), total=value, unit=units[group], refs=refs[group]))
        cells = [" / ".join(group), value, units[group], ";".join("%s:%s"%tuple(r) for r in refs[group])]
        csv_lines.append(",".join(cells))
        md_lines.append("| " + " | ".join(cells) + " |")
    return (report == dict(schema=SCHEMA, sources={k:sha(v.encode()) for k,v in src.items()}, rows=expected)
            and files["report.csv"].replace("\r\n","\n") == "\n".join(csv_lines)+"\n"
            and files["report.md"].replace("\r\n","\n") == "\n".join(md_lines)+"\n")


def encode_lines(items):
    return "".join(dump(item)+"\n" for item in items).encode()


def strict_object(items):
    if len(dict(items)) != len(items):
        raise ValueError("Duplicate JSON key")
    return dict(items)


def read_lines(path):
    return [json.loads(line, object_pairs_hook=strict_object)
            for line in path.read_text("utf8").splitlines()]


def metrics(gold, predictions):
    if len(gold) != len(predictions):
        raise ValueError("Submission must cover all case IDs once")
    index = {}
    for r in predictions:
        if (type(r) is not dict or set(r) != {"id","allowed"} or type(r["id"]) is not str
                or r["id"] in index or (type(r["allowed"]) is not bool and r["allowed"] is not None)):
            raise ValueError("Expected unique ID and boolean allowed (or null for failure)")
        index[r["id"]] = r["allowed"]
    if set(index) != {r["id"] for r in gold}:
        raise ValueError("Unknown or missing case IDs")
    result = {}
    for row in gold:
        expected, got = row["expected"], index[row["id"]]
        for key in ["all", "domain/"+row["domain"], "fault/"+row["fault"]]:
            counts = result.setdefault(key,dict(total=0,positive=0,negative=0,correct=0,
                                                 false_allow=0,false_block=0,errors=0))
            counts["total"] += 1
            counts["positive" if expected else "negative"] += 1
            if got is None:
                counts["errors"] += 1
            elif got == expected:
                counts["correct"] += 1
            else:
                counts["false_allow" if got else "false_block"] += 1
    return result


def predict(inputs, method):
    if method == "component":
        from omniagent.delivery import inspect_bytes
    entries, details = [], []
    for item in inputs:
        try:
            if method == "component":
                answer = inspect_bytes(dict(item["policy"]),
                                       {k:s.encode() for k,s in item["sources"].items()},
                                       {k:s.encode() for k,s in item["files"].items()})
                allowed = answer["allowed"]
                if type(allowed) is not bool:
                    raise ValueError("Invalid decision")
                code = answer["code"]
            else:
                allowed = method=="last_tool" or totals(item, method=="strict")
                code = method
        except Exception as exc:
            allowed, code = None, type(exc).__name__
        entries.append(dict(id=item["id"],allowed=allowed))
        details.append(dict(id=item["id"],code=code,allowed=allowed))
    return entries,details


def freeze(out):
    cases, gold = zip(*data())
    raw = {"tasks.jsonl":encode_lines(cases), "reference.jsonl":encode_lines(gold)}
    for name, content in raw.items():
        (out/name).write_bytes(content)
    lock = {name:sha(content) for name,content in raw.items()}
    (out/"lock.json").write_bytes(dump(lock).encode())
    return lock


def load(root):
    expected = json.loads((root/"lock.json").read_text("utf8"))
    tasks, gold = zip(*data())
    for file, items in [("tasks.jsonl",tasks),("reference.jsonl",gold)]:
        content = (root/file).read_bytes()
        if sha(content)!=expected[file] or encode_lines(items)!=content:
            raise ValueError("Fixture drift: "+file)
    return tasks,gold


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command",required=True)
    for name in ("freeze","run","score"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--out",type=Path,required=True)
        if name!="freeze":
            cmd.add_argument("--suite",type=Path,required=True)
        if name=="run":
            cmd.add_argument("--baselines-only",action="store_true")
        if name=="score":
            cmd.add_argument("--predictions",type=Path,required=True)
    args = parser.parse_args(argv)
    out = args.out
    out.mkdir(parents=True,exist_ok=False)
    manifest = dict(id=uuid.uuid4().hex,version=VERSION,python=sys.version,started=time.time(),
                    command=sys.argv[1:] if argv is None else argv,source=sha(Path(__file__).read_bytes()),
                    status="prepared",budget="CPU only; one pass per method; no network",seed=None)
    (out/"prepared.json").write_bytes(dump(manifest).encode())
    manifest["status"]="failed"
    try:
        if args.command=="freeze":
            manifest["hashes"]=freeze(out)
            print(manifest["hashes"])
        else:
            tasks,gold=load(args.suite)
            manifest["suite"]=sha((args.suite/"lock.json").read_bytes())
            if args.command=="score":
                methods=["submission"]
                manifest["predictions"]=sha(args.predictions.read_bytes())
            else:
                methods=["last_tool","numeric","strict"]
                if not args.baselines_only:
                    methods.append("component")
            summary={}
            for method in methods:
                if method=="submission":
                    entries=read_lines(args.predictions)
                else:
                    entries,details=predict(tasks,method)
                    (out/(method+".jsonl")).write_bytes(encode_lines(entries))
                    (out/(method+"-details.jsonl")).write_bytes(encode_lines(details))
                summary[method]=metrics(gold,entries)
                print(method, summary[method]["all"])
            (out/"summary.json").write_bytes(dump(summary).encode())
        manifest["status"]="completed"
    finally:
        manifest["ended"]=time.time()
        (out/"manifest.json").write_bytes(dump(manifest).encode())


if __name__ == "__main__":
    main()
