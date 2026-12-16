import sqlite3
import glob

db_files = glob.glob('c:/Automation_project/scrapper/*/database/*.sqlite3')
print(f"Found {len(db_files)} store databases.")

for db_path in db_files[:10]:
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [t[0] for t in cur.fetchall()]
        first_table = tables[0] if tables else None
        if first_table:
            cur.execute(f"PRAGMA table_info({first_table})")
            cols = [c[1] for c in cur.fetchall()]
            img_cols = [c for c in cols if 'img' in c.lower() or 'image' in c.lower() or 'cover' in c.lower() or 'pic' in c.lower()]
            cur.execute(f"SELECT count(*) FROM {first_table}")
            cnt = cur.fetchone()[0]
            print(f"{db_path.split('/')[-1]} -> table: {first_table} ({cnt} rows), img_cols: {img_cols}")
        conn.close()
    except Exception as e:
        print(f"Error {db_path}: {e}")
