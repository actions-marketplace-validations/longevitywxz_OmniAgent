"""Request-local hybrid retrieval over host-authorized text snapshots."""
import math
import re
import unicodedata
from collections import Counter
from heapq import nlargest


_EMPTY = "未找到足够的原文依据，请换用文档中的关键词或补充资料。"
_WORDS = re.compile(r"[一-鿿㐀-䶿]+|[a-z]+(?:\d+(?:\.\d+)*)?|\d+(?:\.\d+)*")
_FILLER = re.compile(r"请问|请告诉我|是多少|多少|是什么|什么|有哪些|如何|怎样|何时|哪里|哪个|[的呢吗]")
_STOP = frozenset("is an the what where which when how much does do of are was were for in on".split())
_BOUNDARY = re.compile(r"[。！？!?；;\n]|\.(?=\s|$)")


def _normalize(s):
    return unicodedata.normalize("NFKC", s).casefold()


def _terms(s):
    for word in _WORDS.findall(s):
        if word in _STOP:
            continue
        if word[0].isascii() or len(word) == 1:
            yield word
        else:
            for i in range(len(word) - 1):
                yield word[i:i + 2]
            yield from word


def _vector(s):
    # Sparse character bigrams retain punctuation and space boundaries.
    return Counter(map("".join, zip(s, s[1:]))) if len(s) > 1 else Counter(s)


def _cosine(a, b):
    norm = math.hypot(*a.values()) * math.hypot(*b.values())
    if not norm:
        return 0.
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b.get(k, 0) for k, v in a.items()) / norm


def _dense(embed, strings):
    vectors = list(embed(strings))
    if len(vectors) != len(strings):
        raise ValueError("向量条数不匹配")
    for vector in vectors:
        if not 1 <= len(vector) <= 4096 or any(not math.isfinite(v) or abs(v) > 1e12 for v in vector):
            raise ValueError("向量维度或数值无效")
        norm = math.hypot(*vector)
        yield [v / norm for v in vector] if norm else [0.] * len(vector)


def _recall(docs, question, terms, embed):
    # Retain only query-term frequencies per window, not a corpus-wide index.
    chunks, scores, df = [], [], Counter()
    qvec = _vector(question)
    for row in docs:
        for start in range(0, len(row["text"]), 304):
            text = row["text"][start:start + 384]
            normalized = _normalize(text)
            counts = Counter(_terms(normalized))
            matched = {k: counts[k] for k in terms if k in counts}
            chunks.append((row, start, text, matched, counts.total()))
            df.update(matched.keys())
            if embed is None:
                scores.append(_cosine(qvec, _vector(normalized)))
            if start + 384 >= len(row["text"]):
                break
    if not chunks:
        return []
    if embed is not None:
        query, = _dense(embed, [question])
        for start in range(0, len(chunks), 32):
            for vec in _dense(embed, [c[2] for c in chunks[start:start + 32]]):
                scores.append(sum(a*b for a, b in zip(query, vec, strict=True)))

    n = len(chunks)
    avg = max(1., sum(c[4] for c in chunks) / n)
    idf = {k: math.log((n + 1) / (freq + .5)) for k, freq in df.items()}
    bm25 = [sum(idf[k] * tf * 2.2 / (tf + 1.2 * (.25 + .75 * length / avg))
                for k, tf in matched.items()) for _, _, _, matched, length in chunks]
    fusion = Counter()
    for ranking in (bm25, scores):
        for rank, i in enumerate(nlargest(40, range(n), key=ranking.__getitem__), 1):
            if ranking[i] > 0:
                fusion[i] += 1 / (60 + rank)
    return [(chunks[i][:3], score) for i, score in fusion.most_common()]


def _passages(source, offset, window):
    # Grow across the block edge to avoid citing only part of a number or
    # dropping a negation. Refuse overlong unpunctuated fragments.
    start = max(0, offset - 384)
    stop = min(len(source), offset + len(window) + 384)
    complete = start == 0
    for boundary in _BOUNDARY.finditer(source, start, stop):
        if complete and boundary.end() > offset and boundary.end() - start <= 768:
            yield start, boundary.end()
        complete = True
        start = boundary.end()
        if start >= offset + len(window):
            return
    if complete and stop == len(source) and 0 < stop - start <= 768:
        yield start, stop


def validate(docs, query):
    if type(query) is not str or not query.strip() or len(query) > 256:
        raise ValueError("请输入 1 至 256 个字符的问题")
    if type(docs) is not list or len(docs) > 30:
        raise ValueError("最多检索 30 篇文档")
    seen = set()
    for row in docs:
        if (type(row) is not dict or any(type(row.get(k)) is not str for k in ("id", "title", "text"))
                or not row["id"] or row["id"] in seen or len(row["text"]) > 32000):
            raise ValueError("文档标识、标题或正文无效，单篇上限 32000 字符")
        seen.add(row["id"])


def search(docs: list[dict], query: str, *, embed=None) -> dict:
    """Return source excerpts with Python code-point offsets [start, end)."""
    validate(docs, query)
    clean = _FILLER.sub(" ", _normalize(query)).strip(" ?")
    terms = set(_terms(clean))
    # English tokens, identifiers and periods must be present verbatim. CJK
    # bigrams carry more context than single characters such as 年 or 元.
    required = {k for k in terms if k.isascii() or len(k) == 1}
    grams = {k for k in terms if not k.isascii() and len(k) == 2}
    if not terms:
        return {"answer": _EMPTY, "hits": []}
    candidates = {}
    for (row, offset, text), fused in _recall(docs, clean, terms, embed):
        for left, right in _passages(row["text"], offset, text):
            segment = row["text"][left:right]
            excerpt = segment.strip()
            if not excerpt or excerpt.endswith(("?", "？")):
                continue
            normalized = _normalize(excerpt)
            actual = set(_terms(normalized))
            if not required.issubset(actual):
                continue
            coverage = len(terms & actual) / len(terms)
            if coverage < .75 or (grams and len(grams & actual) < .65 * len(grams)):
                continue
            if len(actual - terms) == 0:
                continue
            start = left + len(segment) - len(segment.lstrip())
            score = round(coverage + .12 * (clean in normalized) + 5 * fused, 6)
            key = (row["id"], start, excerpt)
            candidates.setdefault(key, dict(id=row["id"], title=row["title"], start=start,
                                            end=start + len(excerpt), text=excerpt, score=score))
    hits = []
    for hit in sorted(candidates.values(), key=lambda h: -h["score"]):
        if any(hit["id"] == h["id"] and hit["start"] < h["end"] and h["start"] < hit["end"]
               for h in hits):
            continue
        hits.append(hit)
        if len(hits) == 5:
            break
    answer = "\n".join(f"[{i}] {h['text']}" for i, h in enumerate(hits, 1))
    return {"answer": answer or _EMPTY, "hits": hits}
