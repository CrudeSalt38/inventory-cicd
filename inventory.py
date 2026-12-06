"""Inventory API.

A tiny REST service backed by SQLite. It exists so the interesting part of
this repo, the Docker + CI/CD pipeline, has something real to build and test.
"""
import os
import sqlite3

from flask import Flask, g, jsonify, request


def create_app(db_path=None):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path or os.environ.get("DB_PATH", "inventory.db")

    def get_db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DB_PATH"])
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    with app.app_context():
        get_db().execute(
            """CREATE TABLE IF NOT EXISTS items (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   name TEXT NOT NULL UNIQUE,
                   quantity INTEGER NOT NULL CHECK (quantity >= 0)
               )"""
        )
        get_db().commit()

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.get("/items")
    def list_items():
        rows = get_db().execute("SELECT id, name, quantity FROM items ORDER BY id").fetchall()
        return jsonify([dict(r) for r in rows])

    @app.post("/items")
    def add_item():
        data = request.get_json(silent=True) or {}
        name = data.get("name")
        quantity = data.get("quantity")
        if not isinstance(name, str) or not name.strip():
            return jsonify(error="name is required"), 400
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 0:
            return jsonify(error="quantity must be a non-negative integer"), 400
        try:
            cur = get_db().execute(
                "INSERT INTO items (name, quantity) VALUES (?, ?)", (name.strip(), quantity)
            )
            get_db().commit()
        except sqlite3.IntegrityError:
            return jsonify(error="item already exists"), 409
        return jsonify(id=cur.lastrowid, name=name.strip(), quantity=quantity), 201

    @app.put("/items/<int:item_id>")
    def update_item(item_id):
        data = request.get_json(silent=True) or {}
        quantity = data.get("quantity")
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 0:
            return jsonify(error="quantity must be a non-negative integer"), 400
        cur = get_db().execute(
            "UPDATE items SET quantity = ? WHERE id = ?", (quantity, item_id)
        )
        get_db().commit()
        if cur.rowcount == 0:
            return jsonify(error="not found"), 404
        return jsonify(id=item_id, quantity=quantity)

    @app.delete("/items/<int:item_id>")
    def delete_item(item_id):
        cur = get_db().execute("DELETE FROM items WHERE id = ?", (item_id,))
        get_db().commit()
        if cur.rowcount == 0:
            return jsonify(error="not found"), 404
        return "", 204

    return app
