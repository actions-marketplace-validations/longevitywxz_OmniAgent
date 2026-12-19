"""Pinned TabFact validation replay. No archive extraction, network or training."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import platform
from pathlib import Path
import subprocess
import sys
from uuid import uuid4
from zipfile import ZipFile

REV = "2ab782ba42b5808076ac91fec846473aa5315a79"
PREFIX = f"Table-Fact-Checking-{REV}/"
VAL_HASH = "a01c1b3fee6eab8138bc91bcb2f7a35f13b4c04c83f3b2dc37c17f501374f74e"
IDS_HASH = "b1ff48860fee016b0a5cdea093c2046d8333038ed6dff04a58a135b8719a6f7f"
TABLE_HASH = "62798e4931e5b0aae6379e6f4dd7cfb8046cfdaeba68afedc607d9e762cff100"
TOTAL = 12792


def digest(raw):
    return sha256(raw).hexdigest()


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf8")


def lines(path):
    with path.open(encoding="utf8") as f:
        for line in f:
            yield json.loads(line)


def emit(f, obj):
    f.write(json.dumps(obj, sort_keys=True) + "\n")


def prepare(archive, out):
    with ZipFile(archive) as z:
        raw = z.read(PREFIX + "tokenized_data/val_examples.json")
        ids = z.read(PREFIX + "data/val_id.json")
        if digest(raw) != VAL_HASH or digest(ids) != IDS_HASH:
            raise ValueError("Unexpected validation split")
        samples = json.loads(raw)
        names = sorted(json.loads(ids))
        if len(names) != 1696 or sorted(samples) != names:
            raise ValueError("Table IDs differ")
        hashes = {}
        n = 0
        with (out / "inputs.jsonl").open("x", encoding="utf8") as x, \
                (out / "labels.jsonl").open("x", encoding="utf8") as y:
            for name in names:
                rows = z.read(PREFIX + "data/all_csv/" + name)
                hashes[name] = digest(rows)
                facts, labels, _caption = samples[name]
                if len(facts) != len(labels) or not set(labels) <= {0, 1}:
                    raise ValueError(name)
                emit(x, dict(name=name, table=rows.decode(), facts=facts, sha=hashes[name]))
                for i, label in enumerate(labels):
                    emit(y, dict(id=f"{name}/{i}", label=label))
                n += len(facts)
        combined = "".join(f"{k} {v}\n" for k, v in hashes.items())
        if digest(combined.encode()) != TABLE_HASH or n != TOTAL:
            raise ValueError("Changed evidence or statement count")


def predict(inputs, output):
    from .adapter import Adapter
    with output.open("x", encoding="utf8") as f:
        for item in lines(inputs):
            adapter = Adapter(item["table"])
            for i, statement in enumerate(item["facts"]):
                emit(f, dict(id=f'{item["name"]}/{i}', **adapter.predict(statement)))


def evaluate(labels, predictions, field):
    if labels.keys() != predictions.keys():
        raise ValueError("Missing or extra prediction")
    yes, no = sum(labels.values()), len(labels) - sum(labels.values())
    result = Counter()
    for key, truth in labels.items():
        guess = predictions[key][field]
        if guess is not None and (type(guess) is not int or guess not in (0, 1)):
            raise ValueError("Expected binary decision or null")
        result[truth, guess] += 1
    correct = result[1, 1] + result[0, 0]
    covered = len(labels) - result[0, None] - result[1, None]
    return dict(total=len(labels), entailed=yes, refuted=no, covered=covered,
                correct=correct, true_allow=result[1, 1], true_block=result[0, 0],
                false_allow=result[0, 1], false_block=result[1, 0],
                abstain_positive=result[1, None], abstain_negative=result[0, None],
                abstained=len(labels)-covered, coverage=covered / len(labels),
                decided_accuracy=correct / covered if covered else None,
                false_allow_per_negative=result[0, 1] / no if no else None,
                correct_per_input=correct / len(labels))


def unique(records):
    by_id = {}
    for item in records:
        if item["id"] in by_id:
            raise ValueError("Duplicate statement ID")
        by_id[item["id"]] = item
    return by_id


def score(out):
    labels = {k: row["label"] for k, row in unique(lines(out / "labels.jsonl")).items()}
    pred = unique(lines(out / "predictions.jsonl"))
    if len(labels) != TOTAL:
        raise ValueError("Wrong denominator")
    summary = {k: evaluate(labels, pred, k) for k in ("component", "strict")}
    summary["disagreements"] = sum(row["component"] != row["strict"] for row in pred.values())
    summary["reasons"] = Counter(row["reason"] for row in pred.values())
    summary["tables_decided"] = len({k.split("/")[0] for k, row in pred.items()
                                     if row["component"] is not None})
    for kind in ("cell", "count"):
        sub = {k: row for k, row in pred.items() if row["kind"] == kind}
        if sub:
            summary[kind] = evaluate({k: labels[k] for k in sub}, sub, "component")
    dump(out / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid4().hex[:8]
    out = args.destination / run_id
    out.mkdir(parents=True)
    print(out, flush=True)
    files = [*Path("bench/external60").glob("*.py"), Path("omniagent/batch.py"),
             Path("omniagent/tables.py"), Path("omniagent/__init__.py")]
    manifest = dict(run_id=run_id, python=sys.version, platform=platform.platform(),
                    environment="CPU, deterministic, no sampling or model, 1 validation pass",
                    command=["python", "-B", "-m", "bench.external60.run", *sys.argv[1:]],
                    revision=REV, split="validation", val_sha=VAL_HASH, ids_sha=IDS_HASH,
                    tables_sha=TABLE_HASH, n=TOTAL, status="prepared",
                    code={p.as_posix(): digest(p.read_bytes()) for p in files},
                    version_control="working tree, possibly uncommitted, hashed above")
    dump(out / "manifest.prepared.json", manifest)
    try:
        prepare(args.archive, out)
        subprocess.run([sys.executable, "-B", "-m", "bench.external60.predict",
                        str(out / "inputs.jsonl"), str(out / "predictions.jsonl")],
                       check=True, timeout=180)
        dump(out / "frozen.json", {p.name: digest(p.read_bytes()) for p in out.glob("*.jsonl")})
        summary = score(out)
        if any(digest(Path(p).read_bytes()) != s for p, s in manifest["code"].items()):
            raise RuntimeError("Sources changed during replay")
        manifest.update(status="completed", exit_code=0,
                        summary_sha=digest((out / "summary.json").read_bytes()))
        print(json.dumps(summary))
    except BaseException as exc:
        manifest.update(status="failed", error=str(exc), exit_code=1)
        raise
    finally:
        dump(out / "manifest.json", manifest)


if __name__ == "__main__":
    main()
