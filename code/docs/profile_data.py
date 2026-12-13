import csv
import glob
import os
import sqlite3

def main():
    print("=== CSV FILES ===")
    for path in [
        "dataset/marketing_requests.csv",
        "dataset/sample_marketing_requests.csv",
        "dataset/sample_output.csv",
    ]:
        with open(path, "r", encoding="utf-8") as f:
            r = csv.reader(f)
            header = next(r)
            rows = list(r)
            print(f"{path}: {len(rows)} rows, cols={header}")

    print("\n=== SQLITE FILES ===")
    for db_path in sorted(glob.glob("dataset/*.sqlite")):
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        tables = [
            x[0]
            for x in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        ]
        print(f"\nDB: {os.path.basename(db_path)} -> tables: {tables}")
        for t in tables:
            cnt = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            cols = cur.execute(f'PRAGMA table_info("{t}")').fetchall()
            col_str = ", ".join(f"{c[1]}({c[2]})" for c in cols)
            sample = cur.execute(f'SELECT * FROM "{t}" LIMIT 3').fetchall()
            print(f"  {t} ({cnt} rows): {col_str}")
            for s in sample:
                print(f"    sample: {s}")
        conn.close()

if __name__ == "__main__":
    main()
