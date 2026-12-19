"""Local CPU embeddings and an owner-scoped SQLite vector cache.

The caller supplies an authenticated owner plus currently authorized documents.
Never search the cache independently of that snapshot.
"""
import hashlib
import math
import os
import sqlite3
import struct
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from threading import RLock

from . import retrieval


MODEL = "15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc"
TOKENIZER = "48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26"
_LOCK = RLock()
_MAX_BLOCKS = 256


def _digest(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def _path():
    return Path(os.environ.get("OA_INDEX_PATH", "workspace-data/vectors.sqlite3"))


def _open():
    path = _path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=3)
    try:
        db.execute("PRAGMA secure_delete=ON")
        db.execute("""CREATE TABLE IF NOT EXISTS oa_vectors(
            scope TEXT, doc TEXT, block INTEGER, signature TEXT, vector BLOB,
            PRIMARY KEY(scope,doc,block))""")
        return db
    except Exception:
        db.close()
        raise


def purge(owner, doc_id):
    """Call after withdrawal. A storage error returns False for host diagnostics."""
    if not _path().is_file():
        return True
    try:
        with _LOCK, closing(_open()) as db, db:
            db.execute("DELETE FROM oa_vectors WHERE scope=? AND doc=?",
                       (_digest(owner), _digest(doc_id)))
        return True
    except (OSError, sqlite3.Error):
        return False


@lru_cache(maxsize=1)
def _encoder(directory):
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer
    folder = Path(directory)
    model = (folder / "model.onnx").read_bytes()
    tokenizer = (folder / "tokenizer.json").read_bytes()
    if hashlib.sha256(model).hexdigest() != MODEL or hashlib.sha256(tokenizer).hexdigest() != TOKENIZER:
        raise ValueError("模型文件和部署版本不匹配")
    tok = Tokenizer.from_str(tokenizer.decode("utf8"))
    tok.enable_truncation(max_length=512)
    tok.enable_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(model, sess_options=options, providers=["CPUExecutionProvider"])

    def embed(batch):
        encoded = tok.encode_batch(batch)
        args = {key: np.asarray([getattr(t, attr) for t in encoded], dtype="int64")
                for key, attr in (("input_ids", "ids"), ("attention_mask", "attention_mask"),
                                  ("token_type_ids", "type_ids"))}
        return session.run(["last_hidden_state"], args)[0][:, 0, :].tolist()

    return embed


def _blocks(docs):
    for row in docs:
        for offset in range(0, len(row["text"]), 304):
            yield row, offset, row["text"][offset:offset + 384]
            if offset + 384 >= len(row["text"]):
                break


def _vectors(owner, blocks, embed):
    scope = _digest(owner)
    missing, vectors = [], {}
    sigs = []
    with closing(_open()) as db:
        for i, (row, start, content) in enumerate(blocks):
            key = scope, _digest(row["id"]), start
            sig = _digest(MODEL + TOKENIZER + content)
            sigs.append((*key, sig))
            prev = db.execute("""SELECT vector FROM oa_vectors
                             WHERE scope=? AND doc=? AND block=? AND signature=?""", sigs[-1]).fetchone()
            if prev:
                vectors[i] = struct.unpack("<512f", prev[0])
            else:
                missing.append(i)
        for start in range(0, len(missing), 8):
            group = missing[start:start+8]
            batch = list(retrieval._dense(embed, [blocks[i][2] for i in group]))
            with db:
                for i, vec in zip(group, batch, strict=True):
                    raw = struct.pack("<512f", *vec)
                    vectors[i] = struct.unpack("<512f", raw)
                    db.execute("INSERT OR REPLACE INTO oa_vectors VALUES(?,?,?,?,?)", (*sigs[i], raw))
        # Remove tails of edited documents that became shorter.
        with db:
            for name, last in {s[1]:s[2] for s in sigs}.items():
                db.execute("DELETE FROM oa_vectors WHERE scope=? AND doc=? AND block>?", (scope, name, last))
    return [vectors[i] for i in range(len(blocks))], len(missing)


def _semantic(owner, docs, query, blocks, directory):
    embed = _encoder(directory)
    q, = retrieval._dense(embed, [query])
    vectors, new = _vectors(owner, blocks, embed)
    # Store vectors are supplied in the same order as the validated request.
    batches = iter(vectors)
    first = True

    def lookup(texts):
        nonlocal first
        if first:
            first = False
            return [q]
        return [next(batches) for _ in texts]

    result = retrieval.search(docs, query, embed=lookup)
    related = []
    seen = set()
    similarities = [sum(a*b for a,b in zip(q, vec, strict=True)) for vec in vectors]
    for i in sorted(range(len(blocks)), key=lambda k: -similarities[k]):
        row, start, text = blocks[i]
        if not math.isfinite(similarities[i]):
            raise ValueError("向量无效")
        if row["id"] in seen or similarities[i] < .45:
            continue
        seen.add(row["id"])
        related.append(dict(id=row["id"], title=row["title"], start=start,
                            end=start+len(text), text=text, score=round(similarities[i],6)))
        if len(related) == 3:
            break
    return dict(**result, retrieval=dict(mode="hybrid", reason="本地语义召回，相关片段须复核",
                                         reused=len(blocks)-new, indexed=new), related=related)


def search_indexed(owner: str, docs: list[dict], query: str) -> dict:
    """Cached hybrid retrieval. Model or index failure preserves the lexical gate."""
    if type(owner) is not str or not owner:
        raise ValueError("账号不能为空")
    retrieval.validate(docs, query)
    directory = os.environ.get("OA_EMBED_DIR")
    reason = "未启用本地语义模型"
    if directory and docs:
        blocks = list(_blocks(docs))
        if len(blocks) <= _MAX_BLOCKS:
            try:
                with _LOCK:
                    return _semantic(owner, docs, query, blocks, directory)
            except Exception:
                reason = "语义模型或索引暂不可用，已回退"
        else:
            reason = "超过 256 块，已切换到全量词法检索"
    elif not docs:
        reason = "当前没有文档"
    return dict(**retrieval.search(docs, query), related=[],
                retrieval=dict(mode="lexical", reason=reason, reused=0, indexed=0))
