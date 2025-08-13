#!/usr/bin/env python3
"""Generate a complete test chain for two peers."""
import sys
sys.path.insert(0, 'src')

from quiet_protocol.core.crypto import generate_keypair
from quiet_protocol.core.event_registry import EventRegistry
from quiet_protocol.core.test_runner import TestContext
import json
import time

# Set up registry
registry = EventRegistry('src/quiet_protocol/event_types')

# Generate keypairs for Alice and Bob
alice_private, alice_public = generate_keypair()
bob_private, bob_public = generate_keypair()

print("=== Test Chain for Two Peers ===")
print(f"\nAlice (inviter):")
print(f"  Private: {alice_private.hex()}")
print(f"  Public: {alice_public.hex()}")

print(f"\nBob (joiner):")
print(f"  Private: {bob_private.hex()}")
print(f"  Public: {bob_public.hex()}")

# Create contexts
class MinimalRegistry:
    def __init__(self):
        self.handlers = registry.handlers
        self.type_map = registry.type_map
    def get_handler(self, event_type):
        return self.type_map.get(event_type)

alice_ctx = TestContext(MinimalRegistry())
alice_ctx.db = {
    'peer_keypair': {
        'private_key': alice_private.hex(),
        'public_key': alice_public.hex()
    },
    'invites': {},
    'local_invites': {},
    'outgoing_events': []
}
alice_ctx.time_ms = 1000

# Alice creates an invite
print("\n=== Step 1: Alice creates invite ===")
invite_handler = registry.get_handler('invite')
invite_event = invite_handler.createInvite(alice_ctx, {
    'network_id': 'test_network_789',
    'max_uses': 5,
    'ttl_ms': 3600000
})
print(json.dumps(invite_event, indent=2))

# Get the password from local storage
local_invite = alice_ctx.db['local_invites'][invite_event['id']]
invite_password = local_invite['password']
print(f"\nInvite password (out-of-band): {invite_password}")

# Now create test for invite validation
invite_test = {
    "label": "invite_validation_real_crypto",
    "given": {
        "db_state": {
            "invites": {},
            "incoming_events": [invite_event],
            "valid_events": [],
            "time_ms": 2000  # A bit later
        }
    },
    "then": {
        "db_updated": {
            "invites": {
                invite_event['network_id']: {
                    "invite_public_key": invite_event['invite_public_key'],
                    "max_uses": invite_event['max_uses'],
                    "uses": 0,
                    "ttl_ms": invite_event['ttl_ms'],
                    "created_at_ms": invite_event['created_at_ms'],
                    "peer_id": invite_event['peer_id']
                }
            },
            "incoming_events": [],
            "valid_events": [{"type": "invite"}]
        }
    }
}

print("\n=== Test for invite handler.json ===")
print(json.dumps(invite_test, indent=2))

# Bob's context
bob_ctx = TestContext(MinimalRegistry())
bob_ctx.db = {
    'peer_keypair': {
        'private_key': bob_private.hex(),
        'public_key': bob_public.hex()
    },
    'invites': {
        invite_event['network_id']: {
            'invite_public_key': invite_event['invite_public_key'],
            'max_uses': invite_event['max_uses'],
            'uses': 0,
            'ttl_ms': invite_event['ttl_ms'],
            'created_at_ms': invite_event['created_at_ms'],
            'peer_id': invite_event['peer_id']
        }
    },
    'users': {},
    'outgoing_events': []
}
bob_ctx.time_ms = 3000

# Bob joins with invite
print("\n=== Step 2: Bob joins with invite ===")
user_handler = registry.get_handler('user')
user_event = user_handler.joinWithInvite(bob_ctx, {
    'network_id': invite_event['network_id'],
    'invite_password': invite_password,
    'invite_public_key': invite_event['invite_public_key']
})
print(json.dumps(user_event, indent=2))

# Create test for user join
user_join_test = {
    "label": "user_join_real_crypto",
    "given": {
        "db_state": {
            "peer_keypair": {
                "private_key": bob_private.hex(),
                "public_key": bob_public.hex()
            },
            "invites": {
                invite_event['network_id']: {
                    "invite_public_key": invite_event['invite_public_key'],
                    "max_uses": invite_event['max_uses'],
                    "uses": 0,
                    "ttl_ms": invite_event['ttl_ms'],
                    "created_at_ms": invite_event['created_at_ms'],
                    "peer_id": invite_event['peer_id']
                }
            },
            "users": {},
            "outgoing_events": []
        },
        "command_name": "joinWithInvite",
        "params": {
            "network_id": invite_event['network_id'],
            "invite_password": invite_password,
            "invite_public_key": invite_event['invite_public_key']
        }
    },
    "then": {
        "db_updated": {
            "outgoing_events": [
                {
                    "type": "user",
                    "network_id": invite_event['network_id']
                }
            ]
        }
    }
}

print("\n=== Test for user handler.json (join) ===")
print(json.dumps(user_join_test, indent=2))

# Create test for user validation
user_validation_test = {
    "label": "user_validation_real_crypto",
    "given": {
        "db_state": {
            "users": {},
            "invites": {
                invite_event['network_id']: {
                    "invite_public_key": invite_event['invite_public_key'],
                    "max_uses": invite_event['max_uses'],
                    "uses": 0,
                    "ttl_ms": invite_event['ttl_ms'],
                    "created_at_ms": invite_event['created_at_ms'],
                    "peer_id": invite_event['peer_id']
                }
            },
            "incoming_events": [user_event],
            "valid_events": [],
            "time_ms": 4000
        }
    },
    "then": {
        "db_updated": {
            "users": {
                user_event['peer_id']: {
                    "network_id": user_event['network_id'],
                    "joined_at_ms": user_event['created_at_ms']
                }
            },
            "invites": {
                invite_event['network_id']: {
                    "uses": 1
                }
            },
            "incoming_events": [],
            "valid_events": [{"type": "user"}]
        }
    }
}

print("\n=== Test for user handler.json (validation) ===")
print(json.dumps(user_validation_test, indent=2))