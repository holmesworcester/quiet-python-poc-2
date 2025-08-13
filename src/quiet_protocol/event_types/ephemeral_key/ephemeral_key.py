"""Ephemeral key event handler for forward secrecy."""
import time
import nacl.public
import nacl.utils
from quiet_protocol.core.crypto import sign_event, verify_signature, compute_event_id


def create_ephemeral_key(ctx, params):
    """Create an ephemeral key event for forward secrecy.
    
    Ephemeral keys are X25519 keys used only for encryption (not signing).
    They enable forward secrecy by being deleted after use.
    """
    # Get our peer keypair for signing
    keypair = ctx.db.get('peer_keypair', {})
    if not keypair or 'private_key' not in keypair:
        raise ValueError("No peer keypair found")
    
    private_key = bytes.fromhex(keypair['private_key'])
    public_key = bytes.fromhex(keypair['public_key'])
    
    # Generate X25519 keypair for encryption
    ephemeral_private = nacl.utils.random(32)
    ephemeral_keypair = nacl.public.PrivateKey(ephemeral_private)
    ephemeral_public = bytes(ephemeral_keypair.public_key)
    
    # Create event
    ttl_ms = params.get('ttl_ms', 86400000)  # Default 24 hours
    created_at_ms = ctx.time_ms or int(time.time() * 1000)
    expires_at_ms = created_at_ms + ttl_ms
    
    event = {
        'type': 'ephemeral_key',
        'group_id': params['group_id'],
        'ephemeral_public': ephemeral_public.hex(),
        'ttl_ms': ttl_ms,
        'expires_at_ms': expires_at_ms,
        'peer_id': public_key.hex(),  # The peer publishing this ephemeral key
        'created_at_ms': created_at_ms
    }
    
    # Sign the event
    signature = sign_event(event, private_key)
    event['signature'] = signature.hex()
    
    # Compute event ID for local storage only
    event_id = compute_event_id(event)
    
    # Store the private key locally (not sent over network)
    ctx.db.setdefault('my_ephemeral_keys', {})[event_id] = {
        'private_key': ephemeral_private.hex(),
        'expires_at_ms': expires_at_ms,
        'used': False
    }
    
    # Set due time for sending
    event['due_ms'] = event['created_at_ms']
    
    return event


def validator(ctx, event):
    """Validate and project ephemeral key event."""
    # Verify required fields
    required = ['type', 'group_id', 'ephemeral_public', 'ttl_ms', 
                'expires_at_ms', 'created_at_ms', 'peer_id', 'signature']
    for field in required:
        if field not in event:
            return False
    
    # Verify signature
    try:
        peer_public = bytes.fromhex(event['peer_id'])
        signature = bytes.fromhex(event['signature'])
        if not verify_signature(event, signature, peer_public):
            return False
    except Exception:
        return False
    
    # Verify ephemeral key is valid X25519 key
    try:
        ephemeral_public = bytes.fromhex(event['ephemeral_public'])
        if len(ephemeral_public) != 32:
            return False
        # Try to create a public key object to verify it's valid
        nacl.public.PublicKey(ephemeral_public)
    except Exception:
        return False
    
    # Verify TTL is reasonable (max 30 days)
    if event['ttl_ms'] > 30 * 24 * 60 * 60 * 1000:
        return False
    
    # Check if already expired
    current_time = ctx.time_ms or int(time.time() * 1000)
    if current_time > event['expires_at_ms']:
        return False  # Already expired
    
    # Project into database
    ctx.db.setdefault('ephemeral_keys', {})[event['id']] = {
        'group_id': event['group_id'],
        'ephemeral_public': event['ephemeral_public'],
        'peer_id': event['peer_id'],  # The peer who published this key
        'ttl_ms': event['ttl_ms'],
        'expires_at_ms': event['expires_at_ms'],
        'created_at_ms': event['created_at_ms']
    }
    
    # Check if any blocked key events can now be unblocked
    blocked = ctx.db.get('blocked_events', [])
    to_unblock = []
    
    for blocked_event in blocked:
        if (blocked_event.get('type') == 'key' and 
            blocked_event.get('ephemeral_key_id') == event['id']):
            to_unblock.append(blocked_event)
    
    # Move from blocked to unblocked
    for event_to_unblock in to_unblock:
        blocked.remove(event_to_unblock)
        ctx.db.setdefault('unblocked_events', []).append(event_to_unblock)
    
    return True


def replenish_ephemeral_keys(ctx, params=None):
    """Job to create new ephemeral keys when running low."""
    # Check how many active ephemeral keys we have per group
    my_keys = ctx.db.get('my_ephemeral_keys', {})
    ephemeral_keys = ctx.db.get('ephemeral_keys', {})
    
    # Count our active keys by group
    active_by_group = {}
    current_time = int(time.time() * 1000)
    
    for key_id, key_data in ephemeral_keys.items():
        # Only count our own keys that haven't expired
        if (key_id in my_keys and 
            key_data['peer_id'] == ctx.db.get('peer_keypair', {}).get('public_key')):
            if key_data.get('expires_at_ms', 0) > current_time and not my_keys[key_id].get('used', False):
                group_id = key_data['group_id']
                active_by_group[group_id] = active_by_group.get(group_id, 0) + 1
    
    # Replenish if we have fewer than 5 keys for any group we know about
    MIN_KEYS = 5
    groups = ctx.db.get('groups', {})
    
    for group_id in groups:
        if active_by_group.get(group_id, 0) < MIN_KEYS:
            # Create new ephemeral keys
            keys_to_create = MIN_KEYS - active_by_group.get(group_id, 0)
            for _ in range(keys_to_create):
                event = create_ephemeral_key(ctx, {
                    'group_id': group_id,
                    'ttl_ms': 86400000  # 24 hours
                })
                ctx.db.setdefault('outgoing_events', []).append(event)