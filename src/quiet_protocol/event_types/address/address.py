"""Address event handler implementation."""
import hashlib
import time
import ipaddress


def create_address(ctx, params):
    """Create an address event for a peer."""
    # Validate IP address
    try:
        ipaddress.ip_address(params['ip'])
    except ValueError:
        raise ValueError(f"Invalid IP address: {params['ip']}")
    
    # Validate port
    port = params['port']
    if not isinstance(port, int) or port < 1 or port > 65535:
        raise ValueError(f"Invalid port: {port}")
    
    event = {
        'type': 'address',
        'id': _generate_event_id(),
        'peer_id': params['peer_id'],
        'ip': params['ip'],
        'port': params['port'],
        'created_at_ms': ctx.time_ms or int(time.time() * 1000),
        'due_ms': ctx.time_ms or int(time.time() * 1000)
    }
    
    # Validate the event we just created
    if validator(ctx, event):
        return event
    else:
        raise ValueError("Failed to create valid address event")


def validator(ctx, event):
    """Validate and project address event."""
    # Basic validation
    if event.get('type') != 'address':
        return False
    
    required_fields = ['id', 'peer_id', 'ip', 'port', 'created_at_ms']
    for field in required_fields:
        if field not in event:
            return False
    
    # Validate IP address format
    try:
        ipaddress.ip_address(event['ip'])
    except ValueError:
        return False
    
    # Validate port range
    if not isinstance(event['port'], int) or event['port'] < 1 or event['port'] > 65535:
        return False
    
    # Project to addresses table
    if 'addresses' not in ctx.db:
        ctx.db['addresses'] = {}
    
    peer_id = event['peer_id']
    
    # Only update if this is newer than existing address
    existing = ctx.db['addresses'].get(peer_id)
    if not existing or existing['created_at_ms'] < event['created_at_ms']:
        ctx.db['addresses'][peer_id] = {
            'ip': event['ip'],
            'port': event['port'],
            'created_at_ms': event['created_at_ms']
        }
    
    return True


def _generate_event_id():
    """Generate a unique event ID."""
    import uuid
    return hashlib.sha256(str(uuid.uuid4()).encode()).hexdigest()[:16]