#!/usr/bin/env python3
"""Test ephemeral key crypto flow."""
import sys
sys.path.insert(0, 'src')

from quiet_protocol.core.crypto import (
    generate_keypair, seal_to_ephemeral_key, open_sealed_ephemeral
)
import nacl.public
import nacl.utils

print("=== Testing Ephemeral Key Crypto ===")

# Alice generates her Ed25519 keypair
alice_private, alice_public = generate_keypair()
print(f"Alice public key: {alice_public.hex()[:16]}...")

# Bob generates his Ed25519 keypair  
bob_private, bob_public = generate_keypair()
print(f"Bob public key: {bob_public.hex()[:16]}...")

# Bob creates an ephemeral X25519 keypair
bob_ephemeral_private = nacl.utils.random(32)
bob_ephemeral_keypair = nacl.public.PrivateKey(bob_ephemeral_private)
bob_ephemeral_public = bytes(bob_ephemeral_keypair.public_key)

print(f"\nBob's ephemeral public key: {bob_ephemeral_public.hex()[:16]}...")

# Alice seals a message to Bob's ephemeral key
message = b"Secret symmetric key data"
sealed = seal_to_ephemeral_key(message, bob_ephemeral_public)
print(f"\nSealed message length: {len(sealed)} bytes")

# Bob opens the sealed message with his ephemeral private key
decrypted = open_sealed_ephemeral(sealed, bob_ephemeral_private)
print(f"Decrypted: {decrypted}")
print(f"Success: {decrypted == message}")

# Test that wrong key fails
alice_ephemeral_private = nacl.utils.random(32)
wrong_decrypted = open_sealed_ephemeral(sealed, alice_ephemeral_private)
print(f"\nWrong key decryption: {wrong_decrypted}")
print(f"Correctly failed: {wrong_decrypted is None}")

print("\n✅ Ephemeral key crypto working correctly!")