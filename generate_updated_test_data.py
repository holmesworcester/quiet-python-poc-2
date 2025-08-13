#!/usr/bin/env python3
"""Generate updated test data with new field names."""
import sys
sys.path.insert(0, 'src')

from quiet_protocol.core.crypto import generate_keypair
import json

# Generate Bob's keypair
bob_private, bob_public = generate_keypair()

print("=== Updated test data for ephemeral_key ===")
print(f"Bob's keypair:")
print(f"  private: {bob_private.hex()}")
print(f"  public: {bob_public.hex()}")

# Update ephemeral_key test
ephemeral_test = {
    "label": "ephemeral_key_two_peer_flow",
    "given": {
        "db_state": {
            "peer_keypair": {
                "private_key": bob_private.hex(),
                "public_key": bob_public.hex()
            },
            "ephemeral_keys": {},
            "outgoing_events": [],
            "incoming_events": [],
            "valid_events": []
        },
        "command_name": "createEphemeralKey",
        "params": {
            "group_id": "test_group",
            "ttl_ms": 3600000
        }
    },
    "then": {
        "db_updated": {
            "outgoing_events": [
                {
                    "type": "ephemeral_key",
                    "group_id": "test_group",
                    "owner_peer_id": bob_public.hex()
                }
            ],
            "ephemeral_keys": {},
            "valid_events": []
        }
    }
}

print("\nTest for ephemeral_key handler.json:")
print(json.dumps(ephemeral_test, indent=2))

# Generate Alice's keypair
alice_private, alice_public = generate_keypair()

print(f"\n\nAlice's keypair:")
print(f"  private: {alice_private.hex()}")
print(f"  public: {alice_public.hex()}")

# Test for key creation with ephemeral
key_test = {
    "label": "key_creation_with_ephemeral",
    "given": {
        "db_state": {
            "peer_keypair": {
                "private_key": alice_private.hex(),
                "public_key": alice_public.hex()
            },
            "ephemeral_keys": {
                "dummy_eph_id": {
                    "group_id": "test_group",
                    "ephemeral_public": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
                    "owner_peer_id": bob_public.hex(),
                    "ttl_ms": 3600000,
                    "expires_at_ms": 9999999999999,
                    "created_at_ms": 1000
                }
            },
            "keys": {},
            "outgoing_events": []
        },
        "command_name": "createKey",
        "params": {
            "group_id": "test_group",
            "peer_id": bob_public.hex(),
            "ephemeral_key_id": "dummy_eph_id"
        }
    },
    "then": {
        "db_updated": {
            "outgoing_events": [
                {
                    "type": "key",
                    "ephemeral_key_id": "dummy_eph_id"
                }
            ]
        }
    }
}

print("\nTest for key handler.json:")
print(json.dumps(key_test, indent=2))