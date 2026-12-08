import os
import sys
import threading
import time
import requests


DEFAULT_SERVER_URL = "http://localhost:5000"
POLL_INTERVAL_SECONDS = 1.0
REQUEST_TIMEOUT_SECONDS = 5.0


class ChatClient:
    def __init__(self, server_url: str) -> None:
        self.server_url = server_url.rstrip("/")
        self.session = requests.Session()
        self.username: str | None = None
        self.last_message_id = 0
        self.stop_event = threading.Event()
        self.print_lock = threading.Lock()
        self.poll_thread: threading.Thread | None = None

    def _print_safe(self, text: str) -> None:
        with self.print_lock:
            print(text, flush=True)

    def _request(self, method: str, path: str, **kwargs) -> tuple[bool, dict | None, str]:
        url = f"{self.server_url}{path}"
        kwargs.setdefault("timeout", REQUEST_TIMEOUT_SECONDS)
        try:
            response = self.session.request(method, url, **kwargs)
        except requests.RequestException as exc:
            return False, None, f"Network error: {exc}"

        try:
            data = response.json()
        except ValueError:
            data = None

        if 200 <= response.status_code < 300:
            return True, data if isinstance(data, dict) else {}, ""

        error_message = ""
        if isinstance(data, dict) and data.get("error"):
            error_message = str(data["error"])
        else:
            error_message = f"Server returned status {response.status_code}"
        return False, data if isinstance(data, dict) else None, error_message

    def _prompt_credentials(self) -> tuple[str, str] | None:
        try:
            username = input("Username: ").strip()
            password = input("Password: ")
        except (KeyboardInterrupt, EOFError):
            return None
        if not username or not password:
            self._print_safe("Username and password cannot be empty.")
            return None
        return username, password

    def authenticate(self) -> bool:
        self._print_safe(f"Connected target: {self.server_url}")
        while not self.stop_event.is_set():
            self._print_safe("1 - Login\n2 - Create account")
            try:
                choice = input("Select option (1/2): ").strip()
            except (KeyboardInterrupt, EOFError):
                return False

            if choice not in ("1", "2"):
                self._print_safe("Invalid selection. Enter 1 or 2.")
                continue

            credentials = self._prompt_credentials()
            if credentials is None:
                continue

            username, password = credentials
            endpoint = "/login" if choice == "1" else "/register"
            ok, _, error_message = self._request(
                "POST",
                endpoint,
                json={"username": username, "password": password},
            )
            if ok:
                self.username = username
                self._print_safe(f"Authenticated as {self.username}. Type messages and press Enter. Press Ctrl+C to exit.")
                return True

            self._print_safe(f"Authentication failed: {error_message}")
        return False

    def _sync_initial_messages(self) -> None:
        ok, data, error_message = self._request("GET", "/messages", params={"after_id": 0})
        if not ok or not isinstance(data, dict):
            self._print_safe(f"Warning: could not load message history ({error_message})")
            return

        messages = data.get("messages", [])
        if not isinstance(messages, list):
            return

        for item in messages:
            if not isinstance(item, dict):
                continue
            msg_id = item.get("id")
            if isinstance(msg_id, int) and msg_id > self.last_message_id:
                self.last_message_id = msg_id
            self._format_and_print(item)

    def _format_and_print(self, item: dict) -> None:
        sender = item.get("sender_username", "unknown")
        content = item.get("content", "")
        sent_at = item.get("sent_at", "")
        timestamp = sent_at[11:19] if len(sent_at) >= 19 else sent_at
        prefix = f"[{timestamp}] " if timestamp else ""
        self._print_safe(f"{prefix}{sender}: {content}")

    def _poll_loop(self) -> None:
        while not self.stop_event.is_set():
            ok, data, _ = self._request(
                "GET",
                "/messages",
                params={"after_id": self.last_message_id},
            )
            if ok and isinstance(data, dict):
                messages = data.get("messages", [])
                if isinstance(messages, list):
                    for item in messages:
                        if not isinstance(item, dict):
                            continue
                        msg_id = item.get("id")
                        if isinstance(msg_id, int) and msg_id > self.last_message_id:
                            self.last_message_id = msg_id
                            self._format_and_print(item)
            self.stop_event.wait(POLL_INTERVAL_SECONDS)

    def _send_message(self, content: str) -> None:
        if not self.username:
            return
        ok, data, error_message = self._request(
            "POST",
            "/messages",
            json={"username": self.username, "content": content},
        )
        if not ok:
            self._print_safe(f"Failed to send message: {error_message}")
            return

        if isinstance(data, dict) and isinstance(data.get("message"), dict):
            msg_id = data["message"].get("id")
            if isinstance(msg_id, int) and msg_id > self.last_message_id:
                self.last_message_id = msg_id

    def run_chat_loop(self) -> None:
        self._sync_initial_messages()
        self.poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self.poll_thread.start()

        try:
            while not self.stop_event.is_set():
                line = input()
                message = line.strip()
                if not message:
                    continue
                self._send_message(message)
        except (KeyboardInterrupt, EOFError):
            pass
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        if self.stop_event.is_set():
            return
        self.stop_event.set()
        if self.poll_thread and self.poll_thread.is_alive():
            self.poll_thread.join(timeout=2.0)
        self.session.close()
        self._print_safe("\nLogged out gracefully. Goodbye!")


def main() -> int:
    server_url = os.getenv("CHAT_SERVER_URL", DEFAULT_SERVER_URL)
    client = ChatClient(server_url)
    try:
        if not client.authenticate():
            client.shutdown()
            return 0
        client.run_chat_loop()
        return 0
    except Exception as exc:
        client.shutdown()
        print(f"Unexpected error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())