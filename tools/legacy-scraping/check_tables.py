import sqlite3
import glob

db_files = glob.glob('c:/Automation_project/scrapper/*/database/*.sqlite3')

for db_path in db_files[:10]:
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [t[0] for t in cur.fetchall()]
    print(f"\n{db_path.split('scrapper')[-1]}: {tables}")
    for t in tables:
        cur.execute(f"PRAGMA table_info({t})")
        cols = [c[1] for c in cur.fetchall()]
        img_cols = [c for c in cols if any(k in c.lower() for k in ['img', 'image', 'pic', 'cover', 'url', 'photo'])]
        print(f"  table '{t}': {img_cols}")
    conn.close()
