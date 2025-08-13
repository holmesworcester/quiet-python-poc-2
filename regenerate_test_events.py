#!/usr/bin/env python3
"""Regenerate test events with proper timestamps."""
import sys
sys.path.insert(0, 'src')

from quiet_protocol.core.crypto import generate_keypair, sign_event
import json

# Realistic timestamps
invite_created_at = 1700000000000
user_created_at = 1700000002000

# Generate invite event
print("=== Invite Event ===")
invite_private, invite_public = generate_keypair()

invite_event = {
    "type": "invite",
    "network_id": "test_network_789",
    "invite_public_key": "6aabb5e5003fec3e791e0d0951bc76921aa8c58996c3954b7c51859e83bc70ee",
    "max_uses": 5,
    "ttl_ms": 3600000,
    "created_at_ms": invite_created_at,
    "peer_id": invite_public.hex()
}

invite_signature = sign_event(invite_event, invite_private)
invite_event['signature'] = invite_signature.hex()

print("For invite handler.json incoming_events:")
print(json.dumps(invite_event, indent=12))

print("\n\nFor invite expected state:")
print(json.dumps({
    "invite_public_key": invite_event["invite_public_key"],
    "max_uses": invite_event["max_uses"],
    "uses": 0,
    "ttl_ms": invite_event["ttl_ms"],
    "created_at_ms": invite_event["created_at_ms"],
    "peer_id": invite_event["peer_id"]
}, indent=12))

# Generate user event
print("\n\n=== User Event ===")
user_private, user_public = generate_keypair()

user_event = {
    "type": "user",
    "network_id": "test_network_789",
    "pake_public_key": "0db5d34ec9253cb615b5ebf9fb4bd38ba1dee4d5698400bfab20f02e69c50803",
    "peer_id": user_public.hex(),
    "created_at_ms": user_created_at
}

user_signature = sign_event(user_event, user_private)
user_event['signature'] = user_signature.hex()

print("For user handler.json incoming_events:")
print(json.dumps(user_event, indent=12))

print("\n\nFor user expected state:")
print(json.dumps({
    user_public.hex(): {
        "network_id": "test_network_789",
        "joined_at_ms": user_created_at
    }
}, indent=8))