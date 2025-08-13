"""Cryptographic utilities for the Quiet Protocol."""
import hashlib
import nacl.bindings
import nacl.signing
import nacl.public
import nacl.secret
import nacl.utils
from nacl.bindings import crypto_sign_ed25519_sk_to_pk
from typing import Tuple, Optional
import json


def generate_keypair() -> Tuple[bytes, bytes]:
    """Generate an Ed25519 keypair for a peer.
    Returns (private_key, public_key) as 32-byte values."""
    signing_key = nacl.signing.SigningKey.generate()
    # Return the 32-byte seed (not the full 64-byte key)
    return bytes(signing_key)[:32], bytes(signing_key.verify_key)


def sign_event(event_dict: dict, private_key: bytes) -> bytes:
    """Sign an event with a private key.
    Returns the 64-byte signature."""
    # Serialize event deterministically
    event_bytes = serialize_event(event_dict)
    signing_key = nacl.signing.SigningKey(private_key)
    sig = signing_key.sign(event_bytes)
    return sig.signature


def verify_signature(event_dict: dict, signature: bytes, public_key: bytes) -> bool:
    """Verify an event signature."""
    try:
        event_bytes = serialize_event(event_dict)
        verify_key = nacl.signing.VerifyKey(public_key)
        verify_key.verify(event_bytes, signature)
        return True
    except Exception:
        return False


def compute_event_id(event_dict: dict) -> str:
    """Compute the event ID as a hash of the event.
    Returns hex string of the hash."""
    event_bytes = serialize_event(event_dict)
    return hashlib.blake2b(event_bytes, digest_size=16).hexdigest()


def serialize_event(event_dict: dict) -> bytes:
    """Serialize an event deterministically for hashing/signing."""
    # Remove fields that shouldn't be part of the hash
    # (signature, received_at_ms, etc.)
    clean_event = {k: v for k, v in event_dict.items() 
                   if k not in ['signature', 'received_at_ms', 'id']}
    # Sort keys for deterministic serialization
    return json.dumps(clean_event, sort_keys=True, separators=(',', ':')).encode('utf-8')


# SPAKE2-Ed25519 implementation
def spake2_generate_x_and_X(password: bytes, network_id: bytes, is_alice: bool = True) -> Tuple[bytes, bytes]:
    """Generate SPAKE2 values for one side.
    Returns (x, X) where x is the scalar and X is the point."""
    # Hash to get M or N
    if is_alice:
        h2c_input = b"quiet-M|" + network_id
    else:
        h2c_input = b"quiet-N|" + network_id
    
    M_or_N = hash_to_curve(h2c_input)
    
    # Derive password scalar
    pw_bytes = hashlib.blake2b(b"quiet-invite" + password + network_id, digest_size=64).digest()
    pw = nacl.bindings.crypto_core_ed25519_scalar_reduce(pw_bytes)
    
    # Generate random scalar x
    x_bytes = nacl.utils.random(64)
    x = nacl.bindings.crypto_core_ed25519_scalar_reduce(x_bytes)
    
    # Compute X = g^x + M*pw (or N*pw for Bob)
    gx = nacl.bindings.crypto_scalarmult_ed25519_base_noclamp(x)
    Mpw = nacl.bindings.crypto_scalarmult_ed25519_noclamp(pw, M_or_N)
    X = nacl.bindings.crypto_core_ed25519_add(gx, Mpw)
    
    return x, X


def spake2_compute_shared_key(x: bytes, Y: bytes, password: bytes, network_id: bytes, is_alice: bool = True) -> bytes:
    """Compute SPAKE2 shared key.
    Returns 32-byte shared key."""
    # Hash to get M or N (opposite of what we used)
    if is_alice:
        h2c_input = b"quiet-N|" + network_id  # Alice uses N for Bob's value
    else:
        h2c_input = b"quiet-M|" + network_id  # Bob uses M for Alice's value
    
    N_or_M = hash_to_curve(h2c_input)
    
    # Derive password scalar
    pw_bytes = hashlib.blake2b(b"quiet-invite" + password + network_id, digest_size=64).digest()
    pw = nacl.bindings.crypto_core_ed25519_scalar_reduce(pw_bytes)
    
    # Compute K = (Y - N*pw)^x
    Npw = nacl.bindings.crypto_scalarmult_ed25519_noclamp(pw, N_or_M)
    Y_sub = nacl.bindings.crypto_core_ed25519_sub(Y, Npw)
    K = nacl.bindings.crypto_scalarmult_ed25519_noclamp(x, Y_sub)
    
    # Derive final key
    sk = hashlib.blake2b(b"quiet-pake" + K, digest_size=32).digest()
    
    # Clean up sensitive data
    nacl.bindings.sodium_memzero(x)
    nacl.bindings.sodium_memzero(K)
    
    return sk


def hash_to_curve(data: bytes) -> bytes:
    """Hash data to a curve point."""
    counter = 0
    while True:
        candidate = hashlib.sha512(data + counter.to_bytes(4, 'little')).digest()[:32]
        if nacl.bindings.crypto_core_ed25519_is_valid_point(candidate):
            return candidate
        counter += 1


# KEM functions for key encapsulation
def seal_to_ephemeral_key(message: bytes, ephemeral_public_key: bytes) -> bytes:
    """Seal a message to a recipient's ephemeral X25519 public key.
    Returns the sealed box (ciphertext + mac)."""
    # ephemeral_public_key is already an X25519 key, no conversion needed
    box = nacl.public.SealedBox(nacl.public.PublicKey(ephemeral_public_key))
    return bytes(box.encrypt(message))


def seal_to_public_key(message: bytes, recipient_public_key: bytes) -> bytes:
    """Seal a message to a recipient's Ed25519 public key.
    Returns the sealed box (ciphertext + mac)."""
    # Convert Ed25519 public key to X25519 for encryption
    x25519_public = nacl.bindings.crypto_sign_ed25519_pk_to_curve25519(recipient_public_key)
    box = nacl.public.SealedBox(nacl.public.PublicKey(x25519_public))
    return bytes(box.encrypt(message))


def open_sealed_ephemeral(sealed: bytes, ephemeral_private_key: bytes) -> Optional[bytes]:
    """Open a sealed box with an ephemeral X25519 private key.
    Returns the plaintext or None if decryption fails."""
    try:
        # ephemeral_private_key is already an X25519 key, no conversion needed
        keypair = nacl.public.PrivateKey(ephemeral_private_key)
        box = nacl.public.SealedBox(keypair)
        return bytes(box.decrypt(sealed))
    except Exception:
        return None


def ed25519_sk_to_x25519_sk(seed32_or_64: bytes) -> bytes:
    """Convert Ed25519 signing key to X25519 encryption key.
    
    Args:
        seed32_or_64: Either 32-byte seed or 64-byte full Ed25519 private key
        
    Returns:
        32-byte X25519 private key
    """
    if len(seed32_or_64) == 32:
        # Reconstruct full key from seed
        signing_key = nacl.signing.SigningKey(seed32_or_64)
        vk = bytes(signing_key.verify_key)
        ed64 = seed32_or_64 + vk
    elif len(seed32_or_64) == 64:
        ed64 = seed32_or_64
    else:
        raise ValueError("Ed25519 sk must be 32 or 64 bytes")
    return nacl.bindings.crypto_sign_ed25519_sk_to_curve25519(ed64)


def open_sealed_box(sealed: bytes, private_key: bytes) -> Optional[bytes]:
    """DEPRECATED: Use open_sealed_ephemeral for new code.
    
    Open a sealed box with an Ed25519 private key.
    Returns the plaintext or None if decryption fails."""
    try:
        encryption_private = ed25519_sk_to_x25519_sk(private_key)
        keypair = nacl.public.PrivateKey(encryption_private)
        box = nacl.public.SealedBox(keypair)
        return bytes(box.decrypt(sealed))
    except Exception:
        return None


# Symmetric encryption for events
def encrypt_event(plaintext: bytes, key: bytes, nonce: Optional[bytes] = None) -> Tuple[bytes, bytes]:
    """Encrypt data with XChaCha20-Poly1305.
    Returns (ciphertext, nonce)."""
    if nonce is None:
        nonce = nacl.utils.random(24)  # 24 bytes for XChaCha20
    
    ciphertext = nacl.bindings.crypto_aead_xchacha20poly1305_ietf_encrypt(
        plaintext, None, nonce, key
    )
    return ciphertext, nonce


def decrypt_event(ciphertext: bytes, nonce: bytes, key: bytes) -> Optional[bytes]:
    """Decrypt data with XChaCha20-Poly1305.
    Returns plaintext or None if decryption fails."""
    try:
        plaintext = nacl.bindings.crypto_aead_xchacha20poly1305_ietf_decrypt(
            ciphertext, None, nonce, key
        )
        return plaintext
    except Exception:
        return None


def compute_key_hint(key: bytes, nonce: bytes) -> bytes:
    """Compute a hint for finding the right key.
    Returns 8-byte hint."""
    return hashlib.blake2b(nonce + key, digest_size=8).digest()