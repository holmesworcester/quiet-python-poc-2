#!/usr/bin/env python3
"""Debug the specific invite test event."""
import sys
sys.path.insert(0, 'src')

from quiet_protocol.core.test_runner import TestContext
from quiet_protocol.core.event_registry import EventRegistry
from quiet_protocol.core.utils import tick

# Load registry
registry = EventRegistry('src/quiet_protocol/event_types')
invite_handler = registry.get_handler('invite')

# Create test context
ctx = TestContext(registry)
ctx.db = {
    "invites": {},
    "incoming_events": [
        {
            "type": "invite",
            "network_id": "test_network_789",
            "invite_public_key": "6aabb5e5003fec3e791e0d0951bc76921aa8c58996c3954b7c51859e83bc70ee",
            "max_uses": 5,
            "ttl_ms": 3600000,
            "created_at_ms": 1000,
            "peer_id": "a24af1c69d30573adb6d4f5e1e4eea891256d86fac70486e625cbf3662e65ab6",
            "signature": "06df31a20480c60bd3ec2c55610a982ee73fd48147ec28aab265a2d75ed79b67ce74de30d0d82e96a8afddb73553e974c1abf16f380e20e9285a9a1b51ebeb00",
            "id": "2754258a9a1014debb468b3dc43ac6b4",
            "due_ms": 1000
        }
    ],
    "valid_events": [],
    "time_ms": 2000
}

# Test validator directly
event = ctx.db['incoming_events'][0]
print("Testing validator directly...")
result = invite_handler.validator(ctx, event)
print(f"Result: {result}")
if hasattr(result, 'to_dict'):
    print(f"Details: {result.to_dict()}")

# Run tick
print("\nRunning tick...")
tick(2000, ctx)

print("\nAfter tick:")
print(f"  invites: {ctx.db.get('invites', {})}")
print(f"  blocked_events: {len(ctx.db.get('blocked_events', []))}")
print(f"  valid_events: {len(ctx.db.get('valid_events', []))}")

if hasattr(ctx, 'validation_errors'):
    print("\nValidation errors:")
    for event_id, error in ctx.validation_errors.items():
        print(f"  {event_id}: {error}")