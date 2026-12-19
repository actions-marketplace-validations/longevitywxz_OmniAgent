"""Offline audit for custodians of explicitly reviewed, licensed examples."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import unicodedata


FIELDS = {"family", "at", "prompt", "candidate", "score_bp", "reviews",
          "audit_ok", "train_ok", "redacted", "grant"}
THRESHOLDS = (0, 5000, 8000, 9000, 9500, 9900, 10000)


def _pairs(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("duplicate JSON keys")
    return obj


def _timestamp(s):
    if type(s) is not str or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", s):
        raise ValueError("expected UTC timestamp YYYY-MM-DDTHH:MM:SSZ")
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _token(s):
    return type(s) is str and re.fullmatch("[a-z0-9_-]{1,64}", s)


def _parse(row):
    if type(row) is not dict or set(row) != FIELDS or not _token(row["family"]):
        raise ValueError("expected the complete custodian record")
    if not all(type(row[k]) is bool for k in ("audit_ok", "train_ok", "redacted")):
        raise ValueError("expected explicit boolean permissions")
    if type(row["score_bp"]) is not int or not 0 <= row["score_bp"] <= 10000:
        raise ValueError("score_bp outside 0..10000")
    if row["grant"] is not None and not _token(row["grant"]):
        raise ValueError("invalid grant identifier")
    reviews = row["reviews"]
    if type(reviews) is not dict or len(reviews) > 20 or not all(
            _token(k) and type(v) is bool for k, v in reviews.items()):
        raise ValueError("expected reviewer aliases and boolean verdicts")
    parts = []
    for key in ("prompt", "candidate"):
        text = row[key]
        if type(text) is not str or not text.strip() or len(text) > 16000:
            raise ValueError("invalid text")
        parts.append(unicodedata.normalize("NFC", text.strip().replace("\r\n", "\n")))
    fingerprint = sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()
    return fingerprint, _timestamp(row["at"])


def _curve(rows):
    points = []
    for threshold in THRESHOLDS:
        selected = [r for r in rows if r["score_bp"] >= threshold]
        errors = sum(not r["accepted"] for r in selected)
        points.append(dict(threshold_bp=threshold, total=len(rows), covered=len(selected),
                           errors=errors, coverage=len(selected)/len(rows) if rows else None,
                           observed_risk=errors/len(selected) if selected else None))
    return points


def audit(path, calibration, evaluation, *, export=None):
    """Read the whole snapshot before writing anything. Reject ambiguous records."""
    cal, test = _timestamp(calibration), _timestamp(evaluation)
    if test <= cal:
        raise ValueError("evaluation must start after calibration")
    groups = defaultdict(list)
    windows = defaultdict(set)
    checksum = sha256()
    total = 0
    with Path(path).open("rb") as stream:
        while raw := stream.readline(65537):
            checksum.update(raw)
            total += 1
            if total > 20000 or len(raw) > 65536 or stream.tell() > 32 * 1024 * 1024:
                raise ValueError("input exceeds audit limit")
            try:
                record = json.loads(raw.decode("utf8"), object_pairs_hook=_pairs)
                key, at = _parse(record)
            except (ValueError, UnicodeError, RecursionError):
                raise ValueError(f"invalid custodian record at line {total}") from None
            split = "train" if at < cal else "calibration" if at < test else "evaluation"
            windows[record["family"]].add(split)
            groups[key].append(record)

    if not total:
        raise ValueError("empty input")
    counts = Counter()
    subsets = {"train": [], "calibration": [], "evaluation": []}
    prepared = []
    for key, copies in sorted(groups.items()):
        record = copies[0]
        family = record["family"]
        verdicts = {v for r in copies for v in r["reviews"].values()}
        if any(not r["audit_ok"] or not r["grant"] or not r["redacted"] for r in copies):
            counts["withheld"] += 1
        elif len(verdicts) > 1:
            counts["disagreement"] += 1
        elif any(len(r["reviews"]) < 2 for r in copies):
            counts["insufficient_reviews"] += 1
        elif any(r["family"] != family or r["score_bp"] != record["score_bp"] for r in copies):
            counts["inconsistent_source"] += 1
        elif len(windows[family]) != 1:
            counts["family_crosses_cutoff"] += 1
        else:
            split = next(iter(windows[family]))
            accepted = next(iter(verdicts))
            subsets[split].append(dict(family=family, accepted=accepted, score_bp=record["score_bp"]))
            if split == "train" and accepted and all(r["train_ok"] for r in copies):
                prepared.append(dict(id=key, prompt=record["prompt"], completion=record["candidate"]))

    if export is not None:
        # Exclusive creation protects existing files, including the input.
        with open(export, "x", encoding="utf8", newline="\n",
                  opener=lambda path, flags: os.open(path, flags, 0o600)) as writer:
            for row in prepared:
                writer.write(json.dumps(row, ensure_ascii=False) + "\n")
    return dict(schema=1, input_sha256=checksum.hexdigest(), records=total, unique=len(groups),
                duplicate_rows=total-len(groups), excluded=dict(counts),
                calibration_start=calibration, evaluation_start=evaluation,
                splits={name: dict(rows=len(rows), families=len({r["family"] for r in rows}),
                                   accepted=sum(r["accepted"] for r in rows))
                        for name, rows in subsets.items()},
                curves={name: _curve(subsets[name]) for name in ("calibration", "evaluation")},
                training_candidates=len(prepared), exported=len(prepared) if export is not None else 0,
                training_enabled=False, auto_approval=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--calibration", required=True, help="inclusive UTC start")
    parser.add_argument("--evaluation", required=True, help="inclusive UTC start")
    parser.add_argument("--export", type=Path, help="new private path for reviewed positive train rows")
    args = parser.parse_args(argv)
    try:
        report = audit(args.input, args.calibration, args.evaluation, export=args.export)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
