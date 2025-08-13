"""Message event handler implementation."""
import hashlib
import time


def create_message(ctx, params):
    """Create a message event."""
    event = {
        'type': 'message',
        'id': _generate_event_id(),
        'channel_id': params['channel_id'],
        'text': params['text'],
        'peer_id': params['peer_id'],
        'created_at_ms': ctx.time_ms or int(time.time() * 1000),
        'due_ms': ctx.time_ms or int(time.time() * 1000)
    }
    
    # In a real implementation, we would encrypt the message with a key
    # For now, we'll just reference a key if one exists
    keys = ctx.db.get('keys', {})
    if keys:
        # Use the first available key for simplicity
        event['key_id'] = list(keys.keys())[0]
    
    # Validate the event we just created
    if validator(ctx, event):
        return event
    else:
        raise ValueError("Failed to create valid message event")


def validator(ctx, event):
    """Validate and project message event."""
    # Basic validation
    if event.get('type') != 'message':
        return False
    
    required_fields = ['id', 'channel_id', 'text', 'peer_id', 'created_at_ms']
    for field in required_fields:
        if field not in event:
            return False
    
    # Check if message requires a key
    if 'key_id' in event:
        # Check if we have the key
        keys = ctx.db.get('keys', {})
        if event['key_id'] not in keys:
            # Message is blocked waiting for key
            return False
    
    # Project to messages table
    if 'messages' not in ctx.db:
        ctx.db['messages'] = []
    
    # Add message to projection
    message_projection = {
        'id': event['id'],
        'channel_id': event['channel_id'],
        'text': event['text'],
        'peer_id': event['peer_id'],
        'created_at_ms': event['created_at_ms']
    }
    
    # Avoid duplicates
    existing_ids = [m['id'] for m in ctx.db['messages']]
    if event['id'] not in existing_ids:
        ctx.db['messages'].append(message_projection)
    
    return True


def _generate_event_id():
    """Generate a unique event ID."""
    import uuid
    return hashlib.sha256(str(uuid.uuid4()).encode()).hexdigest()[:16]