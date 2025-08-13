#!/usr/bin/env python3
"""Generate a valid invite event with proper signature."""
import sys
sys.path.insert(0, 'src')

from quiet_protocol.core.crypto import generate_keypair, sign_event, compute_event_id
import json

# Generate a keypair
private_key, public_key = generate_keypair()

# Create the invite event
event = {
    "type": "invite",
    "network_id": "test_network_789",
    "invite_public_key": "76bbb15f5f306d511f270f608e170b57d2179ac96de93430bc017bdab48faf4a",
    "max_uses": 5,
    "ttl_ms": 3600000,
    "created_at_ms": 1000,
    "peer_id": public_key.hex()
}

# Sign it
signature = sign_event(event, private_key)
event['signature'] = signature.hex()

# Compute event ID
event['id'] = compute_event_id(event)

# Add transport metadata
event['due_ms'] = 1000

print("Valid invite event for handler.json:")
print(json.dumps(event, indent=2))

print("\n\nFor the expected state in handler.json:")
print(json.dumps({
    "invite_public_key": event["invite_public_key"],
    "max_uses": event["max_uses"],
    "uses": 0,
    "ttl_ms": event["ttl_ms"],
    "created_at_ms": event["created_at_ms"],
    "peer_id": event["peer_id"]
}, indent=2))