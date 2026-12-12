import json
import sqlite3
from pathlib import Path

root = Path("instance") / "storage-lab"
root.mkdir(parents=True, exist_ok=True)

memory = []
memory.append("공부 팁")
print("list:", len(memory))

file = root / "notes.json"
notes = json.loads(file.read_text(encoding="utf-8")) if file.exists() else []
notes.append("공부 팁")
file.write_text(json.dumps(notes, ensure_ascii=False), encoding="utf-8")
print("JSON:", len(notes))

with sqlite3.connect(root / "notes.db") as db:
    db.execute("CREATE TABLE IF NOT EXISTS notes (body TEXT NOT NULL)")
    db.execute("INSERT INTO notes VALUES (?)", ("공부 팁",))
    print("SQLite:", db.execute("SELECT COUNT(*) FROM notes").fetchone()[0])
