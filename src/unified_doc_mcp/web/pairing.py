"""Local approval for browser installations. No document data during enrollment."""

import hashlib
import json
import os
import secrets
import threading
import time
from pathlib import Path


class Pairings:
    def __init__(self, state: Path):
        self.file = state / "browsers.json"
        self.lock = threading.Lock()
        self.pending = {}
        self.approved = set(
            json.loads(self.file.read_text()) if self.file.exists() else []
        )

    def save(self, approved):
        tmp = self.file.with_suffix("." + secrets.token_hex(8))
        with open(tmp, "x", opener=lambda p, f: os.open(p, f, 0o600)) as stream:
            json.dump(sorted(approved), stream)
        tmp.replace(self.file)
        self.approved = approved

    def check(self, browser):
        with self.lock:
            return browser in self.approved

    def begin(self, token):
        browser = hashlib.sha256(token.encode()).hexdigest()
        with self.lock:
            now = time.monotonic()
            self.pending = {k: v for k, v in self.pending.items() if v[1] > now}
            if browser in self.approved:
                return {"paired": True, "browser": browser}
            for code, (pending, expiry) in self.pending.items():
                if pending == browser:
                    return {"paired": False, "code": code, "seconds": int(expiry - now)}
            if len(self.pending) >= 16:
                raise ValueError("Too many pending requests")
            code = secrets.token_hex(5).upper()
            while code in self.pending:
                code = secrets.token_hex(5).upper()
            self.pending[code] = (browser, now + 300)
            return {"paired": False, "code": code, "seconds": 300}

    def approve(self, code):
        with self.lock:
            browser, expiry = self.pending.pop(code.upper(), (None, 0))
            if browser is None or time.monotonic() >= expiry:
                raise ValueError("Invalid or expired pairing code")
            self.save(self.approved | {browser})
            return {"paired": True, "browser": browser[:12]}

    def revoke(self, prefix):
        with self.lock:
            matches = {item for item in self.approved if item[:12] == prefix}
            if len(matches) != 1:
                raise ValueError("Unknown or ambiguous browser ID")
            self.save(self.approved - matches)
            return {"revoked": prefix}
