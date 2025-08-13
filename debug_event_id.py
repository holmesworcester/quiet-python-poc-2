#!/usr/bin/env python3
"""Debug event ID calculation."""
import sys
sys.path.insert(0, 'src')

from quiet_protocol.core.crypto import compute_event_id, sign_event, verify_signature, generate_keypair
import json

# The event from handler.json
event = {
    "type": "invite",
    "network_id": "test_network_789",
    "invite_public_key": "6aabb5e5003fec3e791e0d0951bc76921aa8c58996c3954b7c51859e83bc70ee",
    "max_uses": 5,
    "ttl_ms": 3600000,
    "created_at_ms": 1000,
    "peer_id": "a24af1c69d30573adb6d4f5e1e4eea891256d86fac70486e625cbf3662e65ab6",
    "signature": "06df31a20480c60bd3ec2c55610a982ee73fd48147ec28aab265a2d75ed79b67ce74de30d0d82e96a8afddb73553e974c1abf16f380e20e9285a9a1b51ebeb00",
    "id": "2754258a9a1014debb468b3dc43ac6b4",
    "due_ms": 1000
}

print("Event from handler.json:")
print(f"  ID in event: {event['id']}")

# Compute what the ID should be
computed_id = compute_event_id(event)
print(f"  Computed ID: {computed_id}")
print(f"  IDs match: {event['id'] == computed_id}")

# Let's see what fields are used for ID computation
print("\nChecking what fields are used for event ID...")
event_copy = event.copy()
# Remove fields that shouldn't affect ID
for field in ['id', 'due_ms', 'signature']:
    event_copy.pop(field, None)
print(f"Fields used for ID: {sorted(event_copy.keys())}")

# Now let's verify the signature
print("\nVerifying signature...")
try:
    peer_public_key = bytes.fromhex(event['peer_id'])
    signature = bytes.fromhex(event['signature'])
    is_valid = verify_signature(event, signature, peer_public_key)
    print(f"Signature valid: {is_valid}")
except Exception as e:
    print(f"Signature verification error: {e}")

# Generate a fresh event with the same data
print("\nGenerating fresh event with same data...")
private_key, public_key = generate_keypair()
print(f"New keypair public: {public_key.hex()}")

fresh_event = {
    "type": "invite",
    "network_id": "test_network_789", 
    "invite_public_key": "6aabb5e5003fec3e791e0d0951bc76921aa8c58996c3954b7c51859e83bc70ee",
    "max_uses": 5,
    "ttl_ms": 3600000,
    "created_at_ms": 1000,
    "peer_id": public_key.hex()
}

# Sign it
fresh_signature = sign_event(fresh_event, private_key)
fresh_event['signature'] = fresh_signature.hex()

# Compute ID
fresh_event['id'] = compute_event_id(fresh_event)
fresh_event['due_ms'] = 1000

print(f"\nFresh event for handler.json:")
print(json.dumps(fresh_event, indent=2))