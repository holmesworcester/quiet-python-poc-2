#!/usr/bin/env python3
"""Generate test data for two peers with real crypto."""
import sys
sys.path.insert(0, 'src')

from quiet_protocol.core.crypto import (
    generate_keypair, sign_event, compute_event_id, 
    seal_to_ephemeral_key, seal_to_public_key
)
from quiet_protocol.event_types.ephemeral_key.ephemeral_key import create_ephemeral_key
from quiet_protocol.event_types.key.key import create_key
import nacl.public
import nacl.utils
import json
import time


def main():
    # Generate keypairs for Alice and Bob
    alice_private, alice_public = generate_keypair()
    bob_private, bob_public = generate_keypair()
    
    print("=== Two Peer Test Data ===")
    print(f"\nAlice:")
    print(f"  Private key: {alice_private.hex()}")
    print(f"  Public key: {alice_public.hex()}")
    
    print(f"\nBob:")
    print(f"  Private key: {bob_private.hex()}")
    print(f"  Public key: {bob_public.hex()}")
    
    # Create a mock context for Alice
    alice_ctx = type('Context', (), {
        'db': {
            'peer_keypair': {
                'private_key': alice_private.hex(),
                'public_key': alice_public.hex()
            },
            'ephemeral_keys': {},
            'my_ephemeral_keys': {}
        },
        'time_ms': 1000
    })()
    
    # Alice creates an ephemeral key
    print("\n=== Alice creates ephemeral key ===")
    alice_ephemeral = create_ephemeral_key(alice_ctx, {
        'group_id': 'test_group',
        'ttl_ms': 3600000
    })
    print(json.dumps(alice_ephemeral, indent=2))
    
    # Bob's context sees Alice's ephemeral key
    bob_ctx = type('Context', (), {
        'db': {
            'peer_keypair': {
                'private_key': bob_private.hex(),
                'public_key': bob_public.hex()
            },
            'ephemeral_keys': {
                alice_ephemeral['id']: {
                    'group_id': alice_ephemeral['group_id'],
                    'ephemeral_public': alice_ephemeral['ephemeral_public'],
                    'peer_id': alice_ephemeral['peer_id'],
                    'ttl_ms': alice_ephemeral['ttl_ms'],
                    'created_at_ms': alice_ephemeral['created_at_ms']
                }
            }
        },
        'time_ms': 2000
    })()
    
    # Bob creates a key event for Alice using her ephemeral key
    print("\n=== Bob creates key for Alice using ephemeral key ===")
    bob_key = create_key(bob_ctx, {
        'group_id': 'test_group',
        'peer_id': alice_public.hex(),
        'ephemeral_key_id': alice_ephemeral['id'],
        'key_data': ''  # Will generate random key
    })
    print(json.dumps(bob_key, indent=2))
    
    # Test data for handler.json
    print("\n=== Test data for ephemeral_key handler.json ===")
    print("Replace the ephemeral_key_validation test with:")
    test_data = {
        "label": "ephemeral_key_validation",
        "given": {
            "db_state": {
                "ephemeral_keys": {},
                "incoming_events": [alice_ephemeral],
                "valid_events": []
            }
        },
        "then": {
            "db_updated": {
                "ephemeral_keys": {
                    alice_ephemeral['id']: {
                        "group_id": alice_ephemeral['group_id'],
                        "ephemeral_public": alice_ephemeral['ephemeral_public'],
                        "peer_id": alice_ephemeral['peer_id'],
                        "ttl_ms": alice_ephemeral['ttl_ms'],
                        "created_at_ms": alice_ephemeral['created_at_ms']
                    }
                },
                "incoming_events": [],
                "valid_events": [{"type": "ephemeral_key"}]
            }
        }
    }
    print(json.dumps(test_data, indent=2))
    
    print("\n=== Test data for key handler.json with ephemeral key ===")
    key_test = {
        "label": "key_creation_with_ephemeral",
        "given": {
            "db_state": {
                "peer_keypair": {
                    "private_key": bob_private.hex(),
                    "public_key": bob_public.hex()
                },
                "ephemeral_keys": {
                    alice_ephemeral['id']: {
                        "group_id": alice_ephemeral['group_id'],
                        "ephemeral_public": alice_ephemeral['ephemeral_public'],
                        "peer_id": alice_ephemeral['peer_id'],
                        "ttl_ms": alice_ephemeral['ttl_ms'],
                        "created_at_ms": alice_ephemeral['created_at_ms']
                    }
                },
                "keys": {},
                "outgoing_events": []
            },
            "command_name": "createKey",
            "params": {
                "group_id": "test_group",
                "peer_id": alice_public.hex(),
                "ephemeral_key_id": alice_ephemeral['id']
            }
        },
        "then": {
            "db_updated": {
                "outgoing_events": [{"type": "key", "ephemeral_key_id": alice_ephemeral['id']}]
            }
        }
    }
    print(json.dumps(key_test, indent=2))


if __name__ == '__main__':
    main()