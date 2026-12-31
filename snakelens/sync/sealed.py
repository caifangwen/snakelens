"""Optional client-side encryption with a per-project key."""

from functools import lru_cache
from os import urandom
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag


class Sealed:
    def __init__(self, store, phrase):
        if len(phrase) < 12:
            raise ValueError("同步口令至少 12 个字符")
        self.store = store
        self.phrase = phrase.encode()
        self.names = store.names
        self.ciphers = {}

    def cipher(self, name):
        pid = name[:32]
        if pid not in self.ciphers:
            key = Scrypt(
                salt=b"SnakeLens-v1/" + pid.encode(), length=32, n=2**16, r=8, p=1
            ).derive(self.phrase)
            self.ciphers[pid] = AESGCM(key)
        return self.ciphers[pid]

    def put(self, name, data):
        nonce = urandom(12)
        self.store.put(
            name, b"SL1" + nonce + self.cipher(name).encrypt(nonce, data, name.encode())
        )

    def get(self, name):
        raw = self.store.get(name)
        if not raw.startswith(b"SL1") or len(raw) < 31:
            raise ValueError("此工程未使用加密或数据不完整，请核对同步设置")
        try:
            return self.cipher(name).decrypt(raw[3:15], raw[15:], name.encode())
        except InvalidTag:
            raise ValueError("同步口令错误或数据损坏") from None
