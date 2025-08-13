#!/usr/bin/env python3
"""Generate valid test events without IDs."""
import sys
sys.path.insert(0, 'src')

from quiet_protocol.core.crypto import generate_keypair, sign_event
import json

# Generate invite event
print("=== Generating Invite Event ===")
private_key, public_key = generate_keypair()

invite_event = {
    "type": "invite",
    "network_id": "test_network_789",
    "invite_public_key": "6aabb5e5003fec3e791e0d0951bc76921aa8c58996c3954b7c51859e83bc70ee",
    "max_uses": 5,
    "ttl_ms": 3600000,
    "created_at_ms": 1000,
    "peer_id": public_key.hex()
}

signature = sign_event(invite_event, private_key)
invite_event['signature'] = signature.hex()

print("For handler.json incoming_events:")
print(json.dumps(invite_event, indent=12))

print("\n\nFor handler.json expected invites projection:")
print(json.dumps({
    "invite_public_key": invite_event["invite_public_key"],
    "max_uses": invite_event["max_uses"],
    "uses": 0,
    "ttl_ms": invite_event["ttl_ms"],
    "created_at_ms": invite_event["created_at_ms"],
    "peer_id": invite_event["peer_id"]
}, indent=12))

# Save the keypair for user event
invite_private = private_key.hex()
invite_public = public_key.hex()