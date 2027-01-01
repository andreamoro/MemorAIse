# /// script
# requires-python = ">=3.11"
# dependencies = ["lancedb>=0.42,<0.43", "pyarrow>=16"]
# ///
"""Keeps a second copy of every project's entries in Lance, to compare it with SQLite. server.py starts this program when
[lance] is enabled, so Lance is only installed and loaded then, and can't stop the server.

It reads the SQLite file and never writes to it. It looks for changes every second. Each line on stdin is a search, as JSON,
answered with a line on stdout. It ends when stdin closes.
"""
import argparse, hashlib, json, os, pathlib, queue, sqlite3, sys, threading, time
from datetime import timedelta

os.environ.setdefault("LANCEDB_LOG", "error")      # before lancedb is loaded; it warns about every search otherwise
import lancedb
import pyarrow as pa
from lancedb.index import FTS
from lancedb.query import FullTextOperator, MatchQuery
from lancedb.rerankers import RRFReranker

COLUMNS = ("topic", "kind", "area", "content", "reason", "author", "agent_version", "model", "created_at", "retired_at", "retired_by",
           "retired_reason", "retired_model", "status")


def read(con, t, models):
    """A project's entries as SQLite has them, and the size of the vectors of each model. models is {column: model}."""
    rows = {r["id"]: dict(r) | {"text": f"{r['topic']}\n{r['content']}\n{r['reason']}"} for r in
            con.execute(f"SELECT id, replaced_by, {', '.join(COLUMNS)} FROM {t}").fetchall()}
    sizes = {}
    for column, model in models.items():
        for id, vector in con.execute(f"SELECT entry_id, embedding FROM {t}_vectors WHERE model=? ORDER BY entry_id DESC", (model,)).fetchall():
            if len(vector) == sizes.setdefault(column, len(vector)) and id in rows:     # the newest entry decides the size
                rows[id][column] = vector
    for row in rows.values():
        row["seal"] = hashlib.sha1(repr(sorted(row.items())).encode()).hexdigest()      # to see at once which rows changed
    return rows, {column: size // 4 for column, size in sizes.items()}


def to_arrow(rows, sizes):
    fields = [pa.field("id", pa.int64()), pa.field("replaced_by", pa.int64()), *(pa.field(c, pa.string()) for c in (*COLUMNS, "text", "seal")),
              *(pa.field(c, pa.list_(pa.float32(), n)) for c, n in sorted(sizes.items()))]
    arrays = []
    for f in fields:
        values = [r.get(f.name) for r in rows]
        if f.name in sizes:             # the bytes are handed over as they are
            n = sizes[f.name]
            flat = pa.array([], pa.float32()) if not rows else pa.Array.from_buffers(pa.float32(), n * len(rows), [
                None, pa.py_buffer(b"".join(v or bytes(4 * n) for v in values))])
            arrays.append(pa.FixedSizeListArray.from_arrays(flat, n, mask=pa.array([v is None for v in values], pa.bool_())))
        else:
            arrays.append(pa.array(values, f.type))
    return pa.Table.from_arrays(arrays, schema=pa.schema(fields))


def copy(con, lance, models):
    """Brings Lance up to date: only rows that differ are written. A project deleted in SQLite goes here too."""
    con.execute("BEGIN")                # all projects as of one moment
    try:
        projects = {f"memory_{id}": read(con, f"memory_{id}", models) for (id,) in con.execute("SELECT id FROM memories").fetchall()}
    finally:
        con.execute("COMMIT")
    existing = set(lance.list_tables())
    for t in existing - set(projects):
        lance.drop_table(t)
    for t, (rows, sizes) in projects.items():
        schema = to_arrow([], sizes).schema
        table = lance.open_table(t) if t in existing else None
        if table is None or table.schema != schema:         # new, or a search model came or changed
            table = lance.create_table(t, to_arrow(list(rows.values()), sizes), mode="overwrite", on_bad_vectors="null")
            # Words are matched as in SQLite: accents don't count, and no rules for one language.
            table.create_index("text", config=FTS(stem=False, remove_stop_words=False, ascii_folding=True))
            continue
        have = {r["id"]: r["seal"] for r in table.search().select(["id", "seal"]).limit(None).to_list()}
        changed = [r for id, r in rows.items() if have.get(id) != r["seal"]]
        gone = sorted(set(have) - set(rows))                # after a restore
        if changed:
            table.merge_insert("id").when_matched_update_all().when_not_matched_insert_all().execute(
                to_arrow(changed, sizes), on_bad_vectors="null")          # an entry without a vector from this model yet
        if gone:
            table.delete(f"id IN ({','.join(map(str, gone))})")
        if changed or gone:
            table.optimize(cleanup_older_than=timedelta(minutes=1))


def search(lance, t, text, words, column, vector, where, limit):
    table = lance.open_table(t)
    started = time.perf_counter()
    match = MatchQuery(words, "text", operator=FullTextOperator.AND if vector else FullTextOperator.OR) if words else None
    if vector and match:
        q = table.search(query_type="hybrid", vector_column_name=column).vector(vector).text(match).rerank(RRFReranker()).distance_type("cosine")
    elif vector:
        q = table.search(vector, vector_column_name=column).distance_type("cosine")
    elif match:
        q = table.search(match)
    else:
        return {"ids": [], "ms": 0, "entries": table.count_rows()}
    found = q.where(where).select(["id"]).limit(limit).to_list()
    return {"ids": [r["id"] for r in found], "ms": (time.perf_counter() - started) * 1000, "entries": table.count_rows()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("database")
    ap.add_argument("folder")
    ap.add_argument("models", type=json.loads)
    o = ap.parse_args()
    con = sqlite3.connect(pathlib.Path(o.database).as_uri() + "?mode=ro", uri=True, timeout=15, isolation_level=None)
    con.row_factory = sqlite3.Row
    lance = lancedb.connect(o.folder)
    waiting = queue.Queue()

    def listen():
        for line in sys.stdin:
            waiting.put(json.loads(line))
        os._exit(0)                     # the server is gone
    threading.Thread(target=listen, daemon=True).start()

    seen = None
    while True:
        try:
            ask = waiting.get(timeout=1)
        except queue.Empty:
            ask = None
        version = con.execute("PRAGMA data_version").fetchone()[0]          # another number after every change by the server
        if version != seen:
            copy(con, lance, o.models)
            if seen is None:
                print(json.dumps({"ready": True}), flush=True)
            seen = version
        if ask:
            try:
                reply = search(lance, **ask["search"])
            except Exception as e:
                reply = {"error": f"{type(e).__name__}: {e}"}
            print(json.dumps({"id": ask["id"]} | reply), flush=True)


if __name__ == "__main__":
    main()
