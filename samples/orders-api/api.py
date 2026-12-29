import os
import sqlite3
from flask import Flask, request
app = Flask(__name__)

def connect():
    db = sqlite3.connect(os.environ["DATABASE_PATH"])
    db.execute("CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, item TEXT)")
    return db

@app.post("/orders")
def create():
    item = request.get_json().get("item")
    if not item:
        return {}, 400
    with connect() as db:
        db.execute("INSERT INTO orders (item) VALUES (?)", (item,))
    return {"item": item}, 201

@app.get("/orders")
def orders():
    with connect() as db:
        rows = db.execute("SELECT item FROM orders ORDER BY id").fetchall()
    return {"items": [r[0] for r in rows]}

@app.delete("/orders/<int:order_id>")
def remove(order_id):
    with connect() as db:
        db.execute("DELETE FROM orders WHERE id=?", (order_id,))
    return "", 204
