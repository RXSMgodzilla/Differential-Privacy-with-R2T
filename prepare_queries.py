"""Import freshly generated TPC-H files and export two R2T input queries.

Python standard library only. Run on the Linux server with --data-dir.
Only columns needed by these queries are imported. No DP mechanism is run yet.
"""

import argparse
import csv
import json
import math
import sqlite3
import time
from datetime import datetime
from pathlib import Path


# (source field count, selected positions, converters, SQL schema)
TABLES = {
    "customer": (8, [0], [int], "c_custkey INTEGER PRIMARY KEY"),
    "supplier": (7, [0], [int], "s_suppkey INTEGER PRIMARY KEY"),
    "orders": (9, [0, 1, 4], [int, int, str],
               "o_orderkey INTEGER PRIMARY KEY, o_custkey INTEGER, o_orderdate TEXT"),
    "part": (9, [0, 4], [int, str], "p_partkey INTEGER PRIMARY KEY, p_type TEXT"),
    "lineitem": (16, [0, 1, 2, 3, 5, 6, 11, 12],
                 [int, int, int, int, float, float, str, str],
                 "l_orderkey INTEGER, l_partkey INTEGER, l_suppkey INTEGER, "
                 "l_linenumber INTEGER, l_extendedprice REAL, l_discount REAL, "
                 "l_commitdate TEXT, l_receiptdate TEXT, "
                 "PRIMARY KEY (l_orderkey, l_linenumber)"),
}

QUERY_A = """
SELECT c.c_custkey AS customer_id,
       l.l_orderkey AS order_id, l.l_linenumber AS line_number,
       1.0 AS weight
FROM customer c
JOIN orders o ON o.o_custkey = c.c_custkey
JOIN lineitem l ON l.l_orderkey = o.o_orderkey
WHERE o.o_orderdate >= '1995-01-01'
  AND o.o_orderdate < '1996-01-01'
  AND l.l_receiptdate > l.l_commitdate
"""

QUERY_B = """
SELECT c.c_custkey AS customer_id, s.s_suppkey AS supplier_id,
       l.l_orderkey AS order_id, l.l_linenumber AS line_number,
       l.l_extendedprice * (1 - l.l_discount) AS weight
FROM customer c
JOIN orders o ON o.o_custkey = c.c_custkey
JOIN lineitem l ON l.l_orderkey = o.o_orderkey
JOIN supplier s ON s.s_suppkey = l.l_suppkey
JOIN part p ON p.p_partkey = l.l_partkey
WHERE o.o_orderdate >= '1995-01-01'
  AND o.o_orderdate < '1996-01-01'
  AND p.p_type LIKE '%BRASS'
"""


def import_table(conn, data_dir, name, spec):
    expected, positions, converters, schema = spec
    conn.execute(f"CREATE TABLE {name} ({schema})")
    insert = f"INSERT INTO {name} VALUES ({','.join('?' for _ in positions)})"
    count = 0
    batch = []
    with (data_dir / f"{name}.tbl").open(encoding="utf-8", newline="") as f:
        for line_number, row in enumerate(csv.reader(f, delimiter="|"), 1):
            if row and row[-1] == "":
                row.pop()
            if len(row) != expected:
                raise ValueError(f"{name}.tbl line {line_number}: expected {expected} fields")
            batch.append(tuple(convert(row[pos]) for pos, convert in zip(positions, converters)))
            count += 1
            if len(batch) >= 10000:
                conn.executemany(insert, batch)
                batch.clear()
        if batch:
            conn.executemany(insert, batch)
    conn.commit()
    return count


def check_references(conn):
    for child, field, parent, key in [
        ("orders", "o_custkey", "customer", "c_custkey"),
        ("lineitem", "l_orderkey", "orders", "o_orderkey"),
        ("lineitem", "l_suppkey", "supplier", "s_suppkey"),
        ("lineitem", "l_partkey", "part", "p_partkey"),
    ]:
        missing = conn.execute(
            f"SELECT 1 FROM {child} c LEFT JOIN {parent} p "
            f"ON c.{field} = p.{key} WHERE p.{key} IS NULL LIMIT 1"
        ).fetchone()
        if missing:
            raise ValueError(f"Broken reference: {child}.{field} -> {parent}.{key}")


def export_query(conn, output_dir, name, sql, entities):
    start = time.perf_counter()
    true_count, true_sum = conn.execute(
        f"SELECT COUNT(*), COALESCE(SUM(weight), 0) FROM ({sql})"
    ).fetchone()
    aggregate_seconds = time.perf_counter() - start
    start = time.perf_counter()
    cursor = conn.execute(sql)
    columns = [d[0] for d in cursor.description]
    distinct = {key: set() for key in entities}
    count = 0
    with (output_dir / f"{name}_contributions.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(columns)

        def weights():
            nonlocal count
            for row in cursor:
                weight = row[-1]
                if not math.isfinite(weight) or weight < 0:
                    raise ValueError(f"{name}: invalid nonnegative weight {weight}")
                writer.writerow(row)
                count += 1
                for key in entities:
                    distinct[key].add(row[columns.index(key)])
                yield weight

        weight_sum = math.fsum(weights())
    if count != true_count or not math.isclose(weight_sum, true_sum, rel_tol=1e-9, abs_tol=1e-6):
        raise ValueError(f"{name}: aggregate/contribution mismatch")
    result = {
        "join_rows": count,
        "true_answer": true_count if name == "case_a" else true_sum,
        "contribution_weight_sum": weight_sum,
        "primary_private_entities": entities,
        "distinct_entities": {key: len(ids) for key, ids in distinct.items()},
        "aggregate_query_seconds": aggregate_seconds,
        "export_and_validation_seconds": time.perf_counter() - start,
        "validation_passed": True,
    }
    (output_dir / f"{name}.sql").write_text(sql.strip() + ";\n", encoding="utf-8")
    print(f"{name}: rows={count:,}, true_answer={result['true_answer']:,.4f}", flush=True)
    if count == 0:
        print(f"WARNING: {name} has no matching rows; unsuitable for relative-error experiments.")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    data_dir = args.data_dir.resolve()
    output_dir = (args.output_dir or Path("runs") / (
        data_dir.name + "_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    )).resolve()
    for name in TABLES:
        if not (data_dir / f"{name}.tbl").is_file():
            parser.error(f"Missing {data_dir / (name + '.tbl')}")
    if output_dir.exists() and any(output_dir.iterdir()):
        parser.error("Output directory must be empty; choose a new directory.")
    output_dir.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    conn = sqlite3.connect(output_dir / "queries.sqlite")
    try:
        counts = {}
        for name, spec in TABLES.items():
            counts[name] = import_table(conn, data_dir, name, spec)
            print(f"Imported {name}: {counts[name]:,} rows", flush=True)
        conn.execute("CREATE INDEX orders_date ON orders(o_orderdate)")
        conn.execute("CREATE INDEX lineitem_part ON lineitem(l_partkey)")
        conn.commit()
        check_references(conn)
        print("Primary keys and query-relevant references checked.", flush=True)
        preparation_seconds = time.perf_counter() - start
        results = {
            "case_a": export_query(conn, output_dir, "case_a", QUERY_A, ["customer_id"]),
            "case_b": export_query(conn, output_dir, "case_b", QUERY_B,
                                   ["customer_id", "supplier_id"]),
        }
        summary = {"data_dir": str(data_dir), "imported_table_rows": counts,
                   "preparation_seconds": preparation_seconds, "queries": results,
                   "note": "True answers and raw contributions; not private outputs. "
                           "Timings are preparation diagnostics, not R2T benchmark timings."}
        (output_dir / "summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"DONE: {output_dir}")
        print("No R2T or noise was applied in this preparation step.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
