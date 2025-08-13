#!/usr/bin/env python3
"""Generate test data with real cryptographic values."""
import sys
sys.path.insert(0, 'src')

from quiet_protocol.core.crypto import (
    generate_keypair, sign_event, compute_event_id, seal_to_public_key
)
import json


def main():
    # Generate keypairs
    sender_private, sender_public = generate_keypair()
    recipient_private, recipient_public = generate_keypair()
    
    print("Test Keypairs:")
    print(f"Sender private key: {sender_private.hex()}")
    print(f"Sender public key: {sender_public.hex()}")
    print(f"Recipient private key: {recipient_private.hex()}")
    print(f"Recipient public key: {recipient_public.hex()}")
    
    # Create a sample key event
    key_data = b"test_symmetric_key_32_bytes_long"
    sealed_key = seal_to_public_key(key_data, recipient_public)
    
    event = {
        'type': 'key',
        'group_id': 'group1',
        'recipient_peer_id': recipient_public.hex(),
        'sealed_key': sealed_key.hex(),
        'created_at_ms': 1000,
        'peer_id': sender_public.hex()
    }
    
    # Sign it
    signature = sign_event(event, sender_private)
    event['signature'] = signature.hex()
    
    # Compute ID
    event['id'] = compute_event_id(event)
    
    print("\nSample key event:")
    print(json.dumps(event, indent=2))


if __name__ == '__main__':
    main()