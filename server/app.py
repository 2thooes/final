import os
from flask import Flask, jsonify, request
from db import ChatDatabase

def create_app() -> Flask:
    app = Flask(__name__)
    db_path = os.getenv("CHAT_DB_PATH", "/data/chatroom.db")
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    database = ChatDatabase(db_path)
    database.initialize()

    @app.get("/health")
    def health() -> tuple:
        return jsonify({"status": "ok"}), 200

    @app.post("/register")
    def register() -> tuple:
        payload = request.get_json(silent=True) or {}
        username = str(payload.get("username", "")).strip()
        password = str(payload.get("password", ""))
        if not username or not password:
            return jsonify({"error": "Username and password are required"}), 400
        ok, message = database.create_user(username, password)
        if not ok:
            status_code = 409 if "exists" in message.lower() else 500
            return jsonify({"error": message}), status_code

        return jsonify({"message": message, "username": username}), 201

    @app.post("/login")
    def login() -> tuple:
        payload = request.get_json(silent=True) or {}
        username = str(payload.get("username", "")).strip()
        password = str(payload.get("password", ""))
        if not username or not password:
            return jsonify({"error": "Username and password are required"}), 400
        ok, message = database.verify_user(username, password)
        if not ok:
            status_code = 401 if "Invalid" in message else 500
            return jsonify({"error": message}), status_code

        return jsonify({"message": message, "username": username}), 200

    @app.post("/messages")
    def post_message() -> tuple:
        payload = request.get_json(silent=True) or {}
        username = str(payload.get("username", "")).strip()
        content = str(payload.get("content", "")).strip()
        if not username or not content:
            return jsonify({"error": "Username and content are required"}), 400
        ok, result = database.save_message(username, content)
        if not ok:
            status_code = 404 if "does not exist" in str(result) else 500
            return jsonify({"error": result}), status_code
        
        return jsonify({"message": result}), 201

    @app.get("/messages")
    def list_messages() -> tuple:
        raw_after_id = request.args.get("after_id", "0")
        try:
            after_id = int(raw_after_id)
            if after_id < 0:
                raise ValueError
        except ValueError:
            return jsonify({"error": "after_id must be a non-negative integer"}), 400
        ok, result = database.get_messages_after(after_id)
        if not ok:
            return jsonify({"error": result}), 500
        return jsonify({"messages": result}), 200

    return app


app = create_app()

if __name__ == "__main__":
    host = os.getenv("SERVER_HOST", "0.0.0.0")
    port = int(os.getenv("SERVER_PORT", "5000"))
    app.run(host=host, port=port)