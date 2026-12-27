import sqlite3

conn = sqlite3.connect('data/custody.db')
cur = conn.cursor()
for r in cur.execute("SELECT name, sql FROM sqlite_master WHERE type='table'"):
    print(f"Table: {r[0]}")
    print(r[1])
    print("-" * 40)