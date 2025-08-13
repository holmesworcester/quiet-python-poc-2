"""Key event handler implementation."""
import time
import os
from quiet_protocol.core.crypto import (
    generate_keypair, sign_event, verify_signature, compute_event_id,
    seal_to_public_key, open_sealed_box, seal_to_ephemeral_key, open_sealed_ephemeral
)


def create_key(ctx, params):
    """Create a key event for sharing symmetric keys."""
    # Generate keypair for this device if we don't have one
    if 'peer_keypair' not in ctx.db:
        private_key, public_key = generate_keypair()
        ctx.db['peer_keypair'] = {
            'private_key': private_key.hex(),
            'public_key': public_key.hex()
        }
    
    peer_private_key = bytes.fromhex(ctx.db['peer_keypair']['private_key'])
    peer_public_key = bytes.fromhex(ctx.db['peer_keypair']['public_key'])
    
    # Generate a random symmetric key if not provided
    if 'key_data' in params and params['key_data']:
        key_data = params['key_data']
    else:
        key_data = os.urandom(32).hex()  # 256-bit key
    
    # Get recipient's public key
    recipient_peer_id = params['peer_id']
    
    # Check if we should use an ephemeral key
    ephemeral_key_id = params.get('ephemeral_key_id')
    if ephemeral_key_id:
        # Use ephemeral key for forward secrecy
        ephemeral_keys = ctx.db.get('ephemeral_keys', {})
        if ephemeral_key_id not in ephemeral_keys:
            raise ValueError(f"Ephemeral key {ephemeral_key_id} not found")
        
        eph_key = ephemeral_keys[ephemeral_key_id]
        # Verify it's for the right recipient and not expired
        if eph_key['peer_id'] != recipient_peer_id:
            raise ValueError(f"Ephemeral key {ephemeral_key_id} is not for recipient {recipient_peer_id}")
        
        current_time = ctx.time_ms or int(time.time() * 1000)
        if current_time > eph_key.get('expires_at_ms', float('inf')):
            raise ValueError(f"Ephemeral key {ephemeral_key_id} has expired")
        
        ephemeral_public = bytes.fromhex(eph_key['ephemeral_public'])
        sealed_key = seal_to_ephemeral_key(bytes.fromhex(key_data), ephemeral_public)
    else:
        # Fall back to direct peer key encryption
        recipient_public_key = bytes.fromhex(recipient_peer_id)
        sealed_key = seal_to_public_key(bytes.fromhex(key_data), recipient_public_key)
    
    event = {
        'type': 'key',
        'group_id': params['group_id'],
        'recipient_peer_id': recipient_peer_id,
        'sealed_key': sealed_key.hex(),
        'created_at_ms': ctx.time_ms or int(time.time() * 1000),
        'peer_id': peer_public_key.hex()  # Sender's peer ID
    }
    
    # Add ephemeral key ID if used
    if ephemeral_key_id:
        event['ephemeral_key_id'] = ephemeral_key_id
    
    # Sign the event
    signature = sign_event(event, peer_private_key)
    event['signature'] = signature.hex()
    
    # Validate the event we just created
    if validator(ctx, event):
        event['due_ms'] = event['created_at_ms']
        return event
    else:
        raise ValueError("Failed to create valid key event")


def validator(ctx, event):
    """Validate and project key event. Never drops events - stores first, then tries to decrypt."""
    # Basic validation
    if event.get('type') != 'key':
        return False
    
    # Check required fields (ephemeral_key_id is optional)
    required_fields = ['type', 'group_id', 'recipient_peer_id', 'sealed_key', 
                      'created_at_ms', 'peer_id', 'signature']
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
    
    # Compute event ID for storage
    event_id = compute_event_id(event)
    
    # Store the key event first (even if we can't decrypt it yet)
    ctx.db.setdefault('keys', {})[event_id] = {
        'group_id': event['group_id'],
        'recipient_peer_id': event['recipient_peer_id'],
        'sealed_key': event['sealed_key'],
        'from_peer_id': event['peer_id'],
        'created_at_ms': event['created_at_ms']
    }
    if 'ephemeral_key_id' in event:
        ctx.db['keys'][event_id]['ephemeral_key_id'] = event['ephemeral_key_id']
    
    # Now try to decrypt if this key is for us
    if 'peer_keypair' in ctx.db:
        our_public_key = ctx.db['peer_keypair']['public_key']
        if event['recipient_peer_id'] == our_public_key:
            decrypted = False
            should_block = False
            
            # Try to decrypt the key
            try:
                sealed_key = bytes.fromhex(event['sealed_key'])
                decrypted_key = None
                
                # Check if it uses an ephemeral key
                ephemeral_key_id = event.get('ephemeral_key_id')
                if ephemeral_key_id:
                    # Check if we have the private key for this ephemeral key
                    my_ephemeral_keys = ctx.db.get('my_ephemeral_keys', {})
                    ephemeral_keys = ctx.db.get('ephemeral_keys', {})
                    
                    if ephemeral_key_id in my_ephemeral_keys:
                        my_eph = my_ephemeral_keys[ephemeral_key_id]
                        
                        # Check if expired or already used
                        current_time = ctx.time_ms or int(time.time() * 1000)
                        if current_time > my_eph.get('expires_at_ms', float('inf')):
                            # Expired - don't block, just can't decrypt
                            pass
                        elif my_eph.get('used', False):
                            # Already used - don't block, just can't decrypt
                            pass
                        else:
                            # Try to decrypt
                            ephemeral_private = bytes.fromhex(my_eph['private_key'])
                            decrypted_key = open_sealed_ephemeral(sealed_key, ephemeral_private)
                            if decrypted_key:
                                # Mark as used
                                my_eph['used'] = True
                                decrypted = True
                    elif ephemeral_key_id not in ephemeral_keys:
                        # We don't have the ephemeral key yet - block this event
                        should_block = True
                else:
                    # Use our peer private key
                    our_private_key = bytes.fromhex(ctx.db['peer_keypair']['private_key'])
                    decrypted_key = open_sealed_box(sealed_key, our_private_key)
                    if decrypted_key:
                        decrypted = True
                
                if decrypted and decrypted_key:
                    # Store the decrypted key
                    ctx.db.setdefault('decrypted_keys', {})[event['id']] = {
                        'group_id': event['group_id'],
                        'key_data': decrypted_key.hex(),
                        'from_peer_id': event['peer_id'],
                        'created_at_ms': event['created_at_ms']
                    }
                elif should_block:
                    # Block this event until we get the ephemeral key
                    ctx.db.setdefault('blocked_events', []).append(event)
                    
            except Exception:
                pass  # Failed to decrypt, but event is still valid
    
    # Check for blocked messages that might be unblocked by this key
    if 'blocked_events' in ctx.db and 'decrypted_keys' in ctx.db:
        unblocked = []
        for blocked_event in ctx.db['blocked_events'][:]:
            if _can_unblock_with_key(blocked_event, event, ctx):
                unblocked.append(blocked_event)
                ctx.db['blocked_events'].remove(blocked_event)
        
        if unblocked:
            if 'unblocked_events' not in ctx.db:
                ctx.db['unblocked_events'] = []
            ctx.db['unblocked_events'].extend(unblocked)
    
    return True


def _can_unblock_with_key(blocked_event, key_event, ctx):
    """Check if a blocked event can be unblocked with this key."""
    # Check if we have the decrypted key for this key event
    decrypted_keys = ctx.db.get('decrypted_keys', {})
    return (blocked_event.get('type') == 'message' and 
            blocked_event.get('key_id') == key_event['id'] and
            key_event['id'] in decrypted_keys)