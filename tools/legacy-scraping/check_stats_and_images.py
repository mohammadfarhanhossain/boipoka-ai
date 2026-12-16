import sys
sys.path.append('c:/Automation_project/on time book data scraping')
import sqlite3
from salesman.catalog_fts import DB_PATH
from salesman.entity_merger import get_merged_publishers_directory, get_merged_authors_directory
from app import get_subjects_directory

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

cur.execute("SELECT count(*), count(DISTINCT book_name) FROM master_store_catalog")
total_rows, total_unique_books = cur.fetchone()

cur.execute("PRAGMA table_info(master_store_catalog)")
columns = [col[1] for col in cur.fetchall()]
print("Columns in master_store_catalog:", columns)

# Check cover_resolver
import os
print("Existing files in project for cover resolution:")
for f in os.listdir('.'):
    if 'cover' in f.lower() or 'image' in f.lower():
        print("  ", f)

pubs = get_merged_publishers_directory(limit=0)
authors = get_merged_authors_directory(limit=0)
subjects = get_subjects_directory()

print(f"Exact total catalog records: {total_rows:,}")
print(f"Exact total unique books: {total_unique_books:,}")
print(f"Exact total merged publications: {len(pubs):,}")
print(f"Exact total merged writers (authors): {len(authors):,}")
print(f"Exact total subjects: {len(subjects):,}")

conn.close()
