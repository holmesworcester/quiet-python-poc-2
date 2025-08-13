#!/usr/bin/env python3
"""Debug user validation."""
import sys
sys.path.insert(0, 'src')

from quiet_protocol.core.test_runner import TestContext
from quiet_protocol.core.event_registry import EventRegistry

# Load registry
registry = EventRegistry('src/quiet_protocol/event_types')
user_handler = registry.get_handler('user')

# Create test context like in the test
ctx = TestContext(registry)
ctx.db = {
    "peer_keypair": {
        "private_key": "ee0f5372667e932ae68fa2d64873c1dc873abd27c7d87030d69d11cb5ef6ff2a",
        "public_key": "31949ac9a24b40e9ccd663020a49aac42c0bbb783d799350e13c02f33f47568f"
    },
    "users": {},
    "invites": {
        "test_network_789": {
            "invite_public_key": "6aabb5e5003fec3e791e0d0951bc76921aa8c58996c3954b7c51859e83bc70ee",
            "max_uses": 5,
            "uses": 0,
            "ttl_ms": 3600000,
            "created_at_ms": 1000,
            "peer_id": "a24af1c69d30573adb6d4f5e1e4eea891256d86fac70486e625cbf3662e65ab6"
        }
    },
    "outgoing_events": []
}

# Call join_with_invite
params = {
    "network_id": "test_network_789",
    "invite_password": "66b76d0319b7cac13c5dea8fc6a070c3fb1d66c2575e50e3f835e16e024a62e9",
    "invite_public_key": "6aabb5e5003fec3e791e0d0951bc76921aa8c58996c3954b7c51859e83bc70ee"
}

print("Calling join_with_invite...")
result = user_handler.joinWithInvite(ctx, params)

if hasattr(result, 'to_dict'):
    print(f"Result: {result.to_dict()}")
else:
    print(f"Result: {result}")

# Try to create a user event manually and validate it
print("\n\nCreating user event manually...")
from quiet_protocol.core.crypto import generate_keypair, sign_event, spake2_generate_x_and_X

# Use the test keypair
private_key = bytes.fromhex(ctx.db['peer_keypair']['private_key'])
public_key = bytes.fromhex(ctx.db['peer_keypair']['public_key'])

# Generate SPAKE2 values
invite_password = bytes.fromhex(params['invite_password'])
network_id_bytes = params['network_id'].encode('utf-8')
y, Y = spake2_generate_x_and_X(invite_password, network_id_bytes, is_alice=False)

event = {
    'type': 'user',
    'network_id': params['network_id'],
    'pake_public_key': Y.hex(),
    'peer_id': public_key.hex(),
    'created_at_ms': 1000
}

# Sign it
signature = sign_event(event, private_key)
event['signature'] = signature.hex()

print(f"Created event: {event}")

# Validate it
print("\nValidating event...")
validation_result = user_handler.validator(ctx, event)
print(f"Validation result: {validation_result}")