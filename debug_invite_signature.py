#!/usr/bin/env python3
"""Debug invite signature verification."""
import sys
sys.path.insert(0, 'src')

from quiet_protocol.core.crypto import verify_signature, sign_event, generate_keypair

# Test event from handler.json
event = {
    "type": "invite",
    "network_id": "test_network_789",
    "invite_public_key": "76bbb15f5f306d511f270f608e170b57d2179ac96de93430bc017bdab48faf4a",
    "max_uses": 5,
    "ttl_ms": 3600000,
    "created_at_ms": 1000,
    "peer_id": "2ef6fd16a9fb8286500529cc2aaa648da49c38e1f5b489c8a64e33a2f3041f94",
    "signature": "79b7dd78b0cf7d853fbb1b6f866bb28284ad2cf982ce1e29fc7f4c2cb0c00c77d4bb37f5c2ed013ea05fb83ad960be72ddc8df1b45b0b988f35c4da1bd1b070b",
    "id": "9e8c893c5a0bb20e2ca8e9f7b0db6fc8",
    "due_ms": 1000
}

# Extract signature and verify
try:
    peer_public_key = bytes.fromhex(event['peer_id'])
    signature = bytes.fromhex(event['signature'])
    
    # Verify the signature
    is_valid = verify_signature(event, signature, peer_public_key)
    print(f"Signature verification result: {is_valid}")
    
    # Let's try generating a fresh signature with a known keypair
    private_key, public_key = generate_keypair()
    
    # Create a fresh event
    fresh_event = {
        "type": "invite",
        "network_id": "test_network_789",
        "invite_public_key": "76bbb15f5f306d511f270f608e170b57d2179ac96de93430bc017bdab48faf4a",
        "max_uses": 5,
        "ttl_ms": 3600000,
        "created_at_ms": 1000,
        "peer_id": public_key.hex()
    }
    
    # Sign it
    fresh_signature = sign_event(fresh_event, private_key)
    fresh_event['signature'] = fresh_signature.hex()
    
    # Verify the fresh signature
    is_fresh_valid = verify_signature(fresh_event, fresh_signature, public_key)
    print(f"Fresh signature verification result: {is_fresh_valid}")
    
    print(f"\nFresh invite event for handler.json:")
    print(f'{{"type": "invite", "network_id": "test_network_789", "invite_public_key": "76bbb15f5f306d511f270f608e170b57d2179ac96de93430bc017bdab48faf4a", "max_uses": 5, "ttl_ms": 3600000, "created_at_ms": 1000, "peer_id": "{public_key.hex()}", "signature": "{fresh_signature.hex()}", "id": "test_id", "due_ms": 1000}}')
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()