"""Experimental English claim projection. No labels, files or model inputs."""
import csv
import re
from collections import defaultdict
from decimal import Decimal
from io import StringIO

from omniagent import Table, audit

NUMBER = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?")
COMPLEX = re.compile(
    r"\b(?:never|no|not|none|except|without|nor|either|neither|unless|all|each|"
    r"every|only|between|while|but|and|or|than|equal|both|difference|total|sum|"
    r"average|together|combined|before|after|over|under|first|last|more|less|"
    r"most|least|fewest|highest|lowest|greatest|smallest|largest|oldest|"
    r"youngest|earliest|latest|best|worst|other|same|different)\b|n't"
)
EMPTY = {"", "-", "--", "?", "na", "n/a", "none", "null", "unknown", "nan"}
SKIP = EMPTY | set("a an the of in to at from for on be by have as with it is yes no".split())


def norm(s):
    return " ".join(s.casefold().split())


def table(rows):
    f = StringIO(newline="")
    csv.writer(f).writerows([["condition", "measurement"], *rows])
    return Table(f.getvalue().encode(), "projection.csv")


def strict_compare(values, expected):
    """Independent comparator for the same group, exact decimal or text."""
    if not values or any(v in EMPTY for v in [*values, expected]):
        return None

    def canonical(v):
        return Decimal(v) if NUMBER.fullmatch(v) else v

    unique = {canonical(v) for v in values}
    if len(unique) != 1:
        return None
    return int(canonical(expected) in unique)


class Adapter:
    """An intentionally narrow, label-free mapping shared by both verifiers."""

    def __init__(self, raw):
        lines = [[norm(x) for x in line.split("#")] for line in raw.splitlines()]
        self.header = lines[0] if lines else []
        self.rows = lines[1:]
        self.valid = bool(self.rows and len(self.header) >= 2 and
                          all(len(row) == len(self.header) for row in self.rows))
        self.index = defaultdict(lambda: defaultdict(list))
        if self.valid:
            for i, row in enumerate(self.rows):
                for j, cell in enumerate(row):
                    if cell not in SKIP and (len(cell) >= 2 or cell.isdigit()):
                        self.index[cell][j].append(i)

    def mentions(self, words):
        """Leftmost longest complete literal cells, with exact column candidates."""
        i = 0
        while i < len(words):
            for end in range(min(i + 12, len(words)), i, -1):
                span = " ".join(words[i:end])
                if span in self.index:
                    yield (span, self.index[span])
                    i = end
                    break
            else:
                if NUMBER.fullmatch(words[i]):
                    yield (words[i], {})
                i += 1

    def project(self, claim):
        if not self.valid:
            return "shape"
        text = norm(claim).removesuffix(" .")
        if COMPLEX.search(text):
            return "logical_operator"
        # Count a single literal category in one column. The adapter computes
        # this statistic, not the SDK. Only the SDK comparison is under test.
        count = re.fullmatch(r"there be ([0-9]+) (.+)", text)
        if count:
            number, phrase = count.groups()
            values = list(self.mentions(phrase.split()))
            if len(values) == 1 and len(values[0][1]) == 1:
                category, locations = values[0]
                col, source_rows = next(iter(locations.items()))
                if not any(row[col] in EMPTY for row in self.rows):
                    return dict(kind="count", key=category, key_col=col, value_col=None,
                                expected=number, hits=source_rows,
                                rows=[[category, str(len(source_rows))]])
            return "ambiguous_count"

        mentions = list(self.mentions(text.split()))
        if len(mentions) != 2:
            return "mention_count"
        # Prefer a unique textual anchor. Multiple possible columns abstain.
        candidates = []
        for (anchor, loc), (value, other) in (mentions, mentions[::-1]):
            if len(loc) != 1 or NUMBER.fullmatch(anchor):
                continue
            key_col, hits = next(iter(loc.items()))
            if len(hits) != 1:
                continue
            if NUMBER.fullmatch(value):
                possible = [j for j in range(len(self.header)) if j != key_col
                            and NUMBER.fullmatch(self.rows[hits[0]][j])]
                named = [j for j in possible if self.header[j] and
                         f" {self.header[j]} " in f" {text} "]
                options = named or possible
            else:
                options = [j for j in other if j != key_col]
            if len(options) == 1:
                candidates.append((key_col, options[0], anchor, value, hits))
        if not candidates:
            return "ambiguous_columns"
        k, v, name, value, hits = candidates[0]
        return dict(kind="cell", key=name, key_col=k, value_col=v, expected=value,
                    hits=hits, rows=[[row[k], row[v]] for row in self.rows])

    def predict(self, claim):
        projection = self.project(claim)
        if isinstance(projection, str):
            return dict(component=None, strict=None, kind="abstain", reason=projection)
        rows = projection.pop("rows")
        key, value = projection["key"], projection["expected"]
        strict = strict_compare([v for k, v in rows if k == key], value)
        answer = audit(table(rows), table([[key, value]]), keys=[[0, 0]], value=[1, 1])
        row = answer["rows"][0]
        return dict(**projection, component={"MATCH": 1, "VALUE_MISMATCH": 0}.get(row["code"]),
                    strict=strict, reason=row["code"], projected_sha=answer["source"]["sha"])
