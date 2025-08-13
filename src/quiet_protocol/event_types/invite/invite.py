"""Invite event handler implementation with SPAKE2."""
import time
import os
from quiet_protocol.core.crypto import (
    generate_keypair, sign_event, verify_signature, compute_event_id,
    spake2_generate_x_and_X
)


def create_invite(ctx, params):
    """Create an invite event with PAKE setup."""
    # Generate keypair for this device if we don't have one
    if 'peer_keypair' not in ctx.db:
        private_key, public_key = generate_keypair()
        ctx.db['peer_keypair'] = {
            'private_key': private_key.hex(),
            'public_key': public_key.hex()
        }
    
    peer_private_key = bytes.fromhex(ctx.db['peer_keypair']['private_key'])
    peer_public_key = bytes.fromhex(ctx.db['peer_keypair']['public_key'])
    
    # Generate invite password (this would be shared out-of-band)
    invite_password = os.urandom(32)
    network_id_bytes = params['network_id'].encode('utf-8')
    
    # Generate SPAKE2 values for the inviter (Alice)
    x, X = spake2_generate_x_and_X(invite_password, network_id_bytes, is_alice=True)
    
    # Create the event
    event = {
        'type': 'invite',
        'network_id': params['network_id'],
        'invite_public_key': X.hex(),  # This is the SPAKE2 public value
        'max_uses': params['max_uses'],
        'ttl_ms': params['ttl_ms'],
        'created_at_ms': ctx.time_ms or int(time.time() * 1000),
        'peer_id': peer_public_key.hex()
    }
    
    # Sign the event
    signature = sign_event(event, peer_private_key)
    event['signature'] = signature.hex()
    
    # Compute event ID
    event['id'] = compute_event_id(event)
    
    # Store invite data locally (including secret x and password)
    if 'local_invites' not in ctx.db:
        ctx.db['local_invites'] = {}
    
    ctx.db['local_invites'][event['id']] = {
        'x': x.hex(),  # SPAKE2 private value
        'password': invite_password.hex(),  # To share out-of-band
        'uses': 0
    }
    
    # Validate before returning
    if validator(ctx, event):
        # Add transport metadata
        event['due_ms'] = event['created_at_ms']
        return event
    else:
        raise ValueError("Failed to create valid invite event")


def validator(ctx, event):
    """Validate and project invite event."""
    # Basic validation
    if event.get('type') != 'invite':
        return False
    
    required_fields = ['id', 'network_id', 'invite_public_key', 'max_uses', 
                      'ttl_ms', 'created_at_ms', 'peer_id', 'signature']
    for field in required_fields:
        if field not in event:
            return False
    
    # Verify signature
    try:
        peer_public_key = bytes.fromhex(event['peer_id'])
        signature = bytes.fromhex(event['signature'])
        if not verify_signature(event, signature, peer_public_key):
            return False
    except Exception:
        return False
    
    # Check TTL hasn't expired
    current_time = ctx.time_ms or int(time.time() * 1000)
    if event['created_at_ms'] + event['ttl_ms'] < current_time:
        return False  # Invite expired
    
    # Project to invites table
    if 'invites' not in ctx.db:
        ctx.db['invites'] = {}
    
    network_id = event['network_id']
    
    # Store invite by network_id (in real system might want multiple invites per network)
    ctx.db['invites'][network_id] = {
        'invite_public_key': event['invite_public_key'],
        'max_uses': event['max_uses'],
        'uses': 0,
        'ttl_ms': event['ttl_ms'],
        'created_at_ms': event['created_at_ms'],
        'peer_id': event['peer_id']
    }
    
    return True