#!/usr/bin/env python3
"""Test libsodium crypto operations to get correct outputs."""
import nacl.bindings
import nacl.signing
import nacl.public
import nacl.utils

# Generate Ed25519 keypair
print("=== Ed25519 Keypair Generation ===")
signing_key = nacl.signing.SigningKey.generate()
# The signing key object stores only the seed internally
signing_seed = bytes(signing_key)  # 32 bytes seed
signing_public = bytes(signing_key.verify_key)  # 32 bytes

# To get the full 64-byte private key for conversion, we need to use the internal libsodium function
# The full key is seed (32 bytes) + public key (32 bytes)
signing_private_full = signing_seed + signing_public

print(f"Ed25519 seed: {len(signing_seed)} bytes")
print(f"Ed25519 private (full): {len(signing_private_full)} bytes")
print(f"Ed25519 public: {len(signing_public)} bytes")
print(f"Public key hex: {signing_public.hex()}")

# Convert to X25519 for encryption
print("\n=== Ed25519 to X25519 Conversion ===")
# For the private key, we need the full 64-byte signing key
x25519_private = nacl.bindings.crypto_sign_ed25519_sk_to_curve25519(signing_private_full)
x25519_public = nacl.bindings.crypto_sign_ed25519_pk_to_curve25519(signing_public)

print(f"X25519 private: {len(x25519_private)} bytes")
print(f"X25519 public: {len(x25519_public)} bytes")
print(f"X25519 public hex: {x25519_public.hex()}")

# Test sealed box
print("\n=== Sealed Box Test ===")
message = b"Hello, World!"

# Create sealed box using X25519 public key
sealed = nacl.bindings.crypto_box_seal(message, x25519_public)
print(f"Sealed message length: {len(sealed)} bytes")
print(f"Sealed hex (first 32 bytes): {sealed[:32].hex()}")

# Open sealed box using X25519 private key
decrypted = nacl.bindings.crypto_box_seal_open(sealed, x25519_public, x25519_private)
print(f"Decrypted: {decrypted}")
print(f"Success: {decrypted == message}")

# Test with PyNaCl high-level API
print("\n=== PyNaCl High-Level API Test ===")
# Create PrivateKey from X25519 private key
private_key = nacl.public.PrivateKey(x25519_private)
public_key = nacl.public.PublicKey(x25519_public)

# Create sealed box
box = nacl.public.SealedBox(public_key)
sealed2 = box.encrypt(message)
print(f"PyNaCl sealed length: {len(sealed2)} bytes")

# Open with private key
box2 = nacl.public.SealedBox(private_key)
decrypted2 = box2.decrypt(sealed2)
print(f"PyNaCl decrypted: {decrypted2}")
print(f"Success: {decrypted2 == message}")

# Test key generation flow for our crypto.py
print("\n=== Our Implementation Test ===")
# Generate keypair
ed_private_seed = nacl.utils.random(32)  # Just the seed
ed_signing_key = nacl.signing.SigningKey(ed_private_seed)
ed_public = bytes(ed_signing_key.verify_key)

print(f"Seed: {ed_private_seed.hex()[:32]}...")
print(f"Public: {ed_public.hex()}")

# For sealed box, we need to convert
full_private = bytes(ed_signing_key)  # Get full 64-byte key for conversion
x_private = nacl.bindings.crypto_sign_ed25519_sk_to_curve25519(full_private)
x_public = nacl.bindings.crypto_sign_ed25519_pk_to_curve25519(ed_public)

# Seal and open
sealed3 = nacl.bindings.crypto_box_seal(message, x_public)
decrypted3 = nacl.bindings.crypto_box_seal_open(sealed3, x_public, x_private)
print(f"Our impl success: {decrypted3 == message}")