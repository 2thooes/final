import sqlite3
from datetime import datetime, timezone
from werkzeug.security import check_password_hash, generate_password_hash

class ChatDatabase:

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sender_username TEXT NOT NULL,
                    content TEXT NOT NULL,
                    sent_at TEXT NOT NULL,
                    FOREIGN KEY (sender_username) REFERENCES users (username)
                )
                """
            )

    def create_user(self, username: str, password: str) -> tuple[bool, str]:
        password_hash = generate_password_hash(password)
        created_at = datetime.now(timezone.utc).isoformat()
        try:
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO users (username, password_hash, created_at)
                    VALUES (?, ?, ?)
                    """,
                    (username, password_hash, created_at),
                )
            return True, "Account created"
        except sqlite3.IntegrityError:
            return False, "Username already exists"
        except sqlite3.Error as exc:
            return False, f"Database error: {exc}"

    def verify_user(self, username: str, password: str) -> tuple[bool, str]:
        try:
            with self._connect() as connection:
                row = connection.execute(
                    """
                    SELECT password_hash FROM users WHERE username = ?
                    """,
                    (username,),
                ).fetchone()
            if row is None:
                return False, "Invalid username or password"
            if not check_password_hash(row["password_hash"], password):
                return False, "Invalid username or password"
            return True, "Authenticated"
        except sqlite3.Error as exc:
            return False, f"Database error: {exc}"

    def save_message(self, sender_username: str, content: str) -> tuple[bool, dict | str]:
        sent_at = datetime.now(timezone.utc).isoformat()
        try:
            with self._connect() as connection:
                user_row = connection.execute(
                    """
                    SELECT username FROM users WHERE username = ?
                    """,
                    (sender_username,),
                ).fetchone()
                if user_row is None:
                    return False, "Sender does not exist"
                cursor = connection.execute(
                    """
                    INSERT INTO messages (sender_username, content, sent_at)
                    VALUES (?, ?, ?)
                    """,
                    (sender_username, content, sent_at),
                )
                message_id = cursor.lastrowid
            return True, {
                "id": message_id,
                "sender_username": sender_username,
                "content": content,
                "sent_at": sent_at,
            }
        except sqlite3.Error as exc:
            return False, f"Database error: {exc}"

    def get_messages_after(self, after_id: int) -> tuple[bool, list[dict] | str]:
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    """
                    SELECT id, sender_username, content, sent_at
                    FROM messages
                    WHERE id > ?
                    ORDER BY id ASC
                    """,
                    (after_id,),
                ).fetchall()
            messages = [
                {
                    "id": row["id"],
                    "sender_username": row["sender_username"],
                    "content": row["content"],
                    "sent_at": row["sent_at"],
                }
                for row in rows
            ]
            return True, messages
        except sqlite3.Error as exc:
            return False, f"Database error: {exc}"