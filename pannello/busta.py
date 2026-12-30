"""Copia di due pezzi di app/chiavi.py: la pagina chiude la chiave e non la puo' piu' riaprire. Il collaudo controlla che siano uguali all'originale."""
import base64, json, re, time


# --- web: inizio (copiabile da solo) ---
def _segreto(privata, sua, effimera, pubblica):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    k = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"studio-video busta 1" + effimera + pubblica).derive(privata.exchange(sua))
    return ChaCha20Poly1305(k)


def sigilla(pubblica, chiave, servizio):
    """Busta che apre solo l'operaio: X25519 usa e getta + ChaCha20-Poly1305, legata al servizio e all'ora, sempre lunga uguale."""
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
    dentro = json.dumps({"c": chiave, "t": int(time.time())}).encode()
    if len(dentro) > 600:
        raise ValueError("chiave troppo lunga")
    p, e = base64.urlsafe_b64decode(pubblica), X25519PrivateKey.generate()
    eff = e.public_key().public_bytes_raw()
    # nonce fisso: la chiave di cifratura vale per una busta sola
    c = _segreto(e, X25519PublicKey.from_public_bytes(p), eff, p).encrypt(b"\0" * 12, dentro.ljust(600), servizio.encode())
    return base64.urlsafe_b64encode(b"\1" + eff + c).decode()
# --- web: fine ---


def riconosci(chiave):
    """Servizi possibili dal prefisso; vuoto = non si sa (DeepSeek non dichiara il suo)."""
    for r, s in ((r"sk-ant-", ["claude"]), (r"xai-", ["grok"]), (r"AIza|AQ\.", ["gemini"]), (r"\d{6,}:[\w-]{30,}$", ["telegram"]), (r"\d{5,10}-[0-9a-f]{20,40}$", ["pixabay"]),
                 (r"sk-proj-", ["openai"]), (r"sk-", ["openai", "deepseek"])):
        if re.match(r, chiave):
            return s
    return []
