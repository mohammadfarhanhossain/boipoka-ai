import sqlite3
import glob

db_files = glob.glob('c:/Automation_project/scrapper/*/database/*.sqlite3')
total_images = 0

for db_path in db_files:
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("SELECT count(*) FROM books WHERE image_url IS NOT NULL AND image_url != ''")
        cnt = cur.fetchone()[0]
        total_images += cnt
        store_name = db_path.split('\\')[-3]
        print(f"{store_name}: {cnt:,} books with image_url")
        conn.close()
    except Exception as e:
        print(f"Error {db_path}: {e}")

print(f"\nTOTAL IMAGES ACROSS ALL STORE DATABASES: {total_images:,}!")
