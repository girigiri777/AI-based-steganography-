import database as db
conn = db.get_db_connection()
tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
print('Tables:', [t['name'] for t in tables])
cols = conn.execute("PRAGMA table_info(messages)").fetchall()
print('messages columns:', [c['name'] for c in cols])
conn.close()
print('All OK.')
