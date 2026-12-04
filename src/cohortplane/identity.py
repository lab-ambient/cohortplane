import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from cohortplane.contracts import canonical


def signing_key(db):
    row = db.execute("SELECT value FROM meta WHERE key='signing_key'").fetchone()
    if row:
        return Ed25519PrivateKey.from_private_bytes(base64.b64decode(row[0]))
    key = Ed25519PrivateKey.generate()
    raw = key.private_bytes(
        serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()
    )
    db.execute("INSERT INTO meta VALUES ('signing_key',?)", (base64.b64encode(raw).decode(),))
    return key


def public_key(key):
    return base64.b64encode(
        key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    ).decode()


def sign(key, payload):
    return {"payload": payload, "signature": base64.b64encode(key.sign(canonical(payload).encode())).decode()}


def verify(key, envelope):
    Ed25519PublicKey.from_public_bytes(base64.b64decode(key)).verify(
        base64.b64decode(envelope["signature"]), canonical(envelope["payload"]).encode()
    )
    return envelope["payload"]
