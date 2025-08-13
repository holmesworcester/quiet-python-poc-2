"""User event handler implementation with SPAKE2."""
import time
from quiet_protocol.core.crypto import (
    generate_keypair, sign_event, verify_signature, compute_event_id,
    spake2_generate_x_and_X, spake2_compute_shared_key
)
from quiet_protocol.core.command_utils import (
    CommandResult, command_error, command_success
)


def join_with_invite(ctx, params):
    """Join a network using PAKE invite."""
    # Generate keypair for this device if we don't have one
    if 'peer_keypair' not in ctx.db:
        private_key, public_key = generate_keypair()
        ctx.db['peer_keypair'] = {
            'private_key': private_key.hex(),
            'public_key': public_key.hex()
        }
    
    peer_private_key = bytes.fromhex(ctx.db['peer_keypair']['private_key'])
    peer_public_key = bytes.fromhex(ctx.db['peer_keypair']['public_key'])
    
    # Get invite password and network ID
    invite_password = bytes.fromhex(params['invite_password'])
    network_id_bytes = params['network_id'].encode('utf-8')
    
    # Generate SPAKE2 values for the joiner (Bob)
    y, Y = spake2_generate_x_and_X(invite_password, network_id_bytes, is_alice=False)
    
    # Create the user event
    event = {
        'type': 'user',
        'network_id': params['network_id'],
        'pake_public_key': Y.hex(),  # Bob's SPAKE2 public value
        'peer_id': peer_public_key.hex(),
        'created_at_ms': ctx.time_ms or int(time.time() * 1000)
    }
    
    # Sign the event
    signature = sign_event(event, peer_private_key)
    event['signature'] = signature.hex()
    
    # Store PAKE data locally to complete handshake later
    if 'pending_pake' not in ctx.db:
        ctx.db['pending_pake'] = {}
    
    ctx.db['pending_pake'][params['network_id']] = {
        'y': y.hex(),  # Our SPAKE2 private value
        'invite_public_key': params['invite_public_key'],  # Alice's X
        'password': invite_password.hex()
    }
    
    # Validate before returning
    validation_result = validator(ctx, event)
    if validation_result:
        # Add transport metadata
        event['due_ms'] = event['created_at_ms']
        return command_success(event)
    else:
        return command_error("Failed to create valid user event", 
                           network_id=params['network_id'],
                           db_invites=list(ctx.db.get('invites', {}).keys()))


def validator(ctx, event):
    """Validate and project user event."""
    # Basic validation
    if event.get('type') != 'user':
        return False
    
    required_fields = ['type', 'network_id', 'pake_public_key', 'peer_id', 
                      'created_at_ms', 'signature']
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
    
    # Check if we have a valid invite for this network
    invites = ctx.db.get('invites', {})
    network_id = event['network_id']
    
    if network_id not in invites:
        return False  # No invite for this network
    
    invite = invites[network_id]
    
    # Check if invite is still valid
    current_time = ctx.time_ms or int(time.time() * 1000)
    if invite['created_at_ms'] + invite['ttl_ms'] < current_time:
        return False  # Invite expired
    
    # Check if invite has remaining uses
    if invite['uses'] >= invite['max_uses']:
        return False  # Invite exhausted
    
    # If we're the inviter, complete the PAKE handshake
    if 'local_invites' in ctx.db:
        for invite_id, local_invite in ctx.db['local_invites'].items():
            # Find matching invite
            if network_id == event['network_id']:
                # Compute shared key from PAKE
                x = bytes.fromhex(local_invite['x'])
                Y = bytes.fromhex(event['pake_public_key'])
                password = bytes.fromhex(local_invite['password'])
                
                shared_key = spake2_compute_shared_key(
                    x, Y, password, network_id.encode('utf-8'), is_alice=True
                )
                
                # Store the shared key for this user
                if 'pake_keys' not in ctx.db:
                    ctx.db['pake_keys'] = {}
                
                ctx.db['pake_keys'][event['peer_id']] = {
                    'network_id': network_id,
                    'shared_key': shared_key.hex()
                }
                break
    
    # Project to users table
    if 'users' not in ctx.db:
        ctx.db['users'] = {}
    
    ctx.db['users'][event['peer_id']] = {
        'network_id': network_id,
        'joined_at_ms': event['created_at_ms']
    }
    
    # Increment invite uses
    invite['uses'] += 1
    
    return True