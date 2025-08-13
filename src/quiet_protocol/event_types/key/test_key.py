#!/usr/bin/env python3
"""Integration tests for key handler with real crypto."""
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'src'))

from quiet_protocol.core.crypto import generate_keypair, open_sealed_box
from quiet_protocol.core.event_registry import EventRegistry
from quiet_protocol.core.test_runner import TestContext, run_single_test


def test_key_exchange():
    """Test real key exchange between two peers."""
    # Set up registry
    registry = EventRegistry('src/quiet_protocol/event_types')
    key_handler = registry.get_handler('key')
    
    # Create test context
    class TestRegistry:
        def __init__(self):
            self.handlers = registry.handlers
            self.type_map = registry.type_map
        def get_handler(self, event_type):
            return self.type_map.get(event_type)
    
    ctx = TestContext(TestRegistry())
    
    # Generate keypairs for Alice and Bob
    alice_private, alice_public = generate_keypair()
    bob_private, bob_public = generate_keypair()
    
    # Set up Alice's context
    ctx.db = {
        'peer_keypair': {
            'private_key': alice_private.hex(),
            'public_key': alice_public.hex()
        },
        'keys': {},
        'decrypted_keys': {},
        'outgoing_events': []
    }
    
    # Alice creates a key for Bob
    key_event = key_handler.createKey(ctx, {
        'group_id': 'test_group',
        'peer_id': bob_public.hex(),
        'key_data': ''
    })
    
    print("Alice created key event:")
    print(f"  ID: {key_event['id']}")
    print(f"  Sealed key length: {len(key_event['sealed_key'])} chars")
    
    # Verify Alice signed it
    assert key_event['peer_id'] == alice_public.hex()
    assert 'signature' in key_event
    
    # Now Bob receives it
    bob_ctx = TestContext(TestRegistry())
    bob_ctx.db = {
        'peer_keypair': {
            'private_key': bob_private.hex(),
            'public_key': bob_public.hex()
        },
        'keys': {},
        'decrypted_keys': {},
        'incoming_events': [key_event],
        'valid_events': []
    }
    
    # Process the event
    bob_ctx.process_ticks()
    
    # Check Bob decrypted the key
    assert len(bob_ctx.db['decrypted_keys']) == 1
    assert key_event['id'] in bob_ctx.db['decrypted_keys']
    
    decrypted = bob_ctx.db['decrypted_keys'][key_event['id']]
    print(f"\nBob decrypted the key!")
    print(f"  Key data length: {len(decrypted['key_data'])} chars")
    print(f"  From peer: {decrypted['from_peer_id'][:8]}...")
    
    # Verify the key was validated
    assert len(bob_ctx.db['valid_events']) == 1
    assert key_event['id'] in bob_ctx.db['keys']
    
    print("\n✅ Key exchange test passed!")


if __name__ == '__main__':
    test_key_exchange()