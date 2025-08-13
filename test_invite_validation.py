#!/usr/bin/env python3
"""Test invite validation to see detailed errors."""
import sys
sys.path.insert(0, 'src')

from quiet_protocol.core.test_runner import TestContext
from quiet_protocol.core.event_registry import EventRegistry
from quiet_protocol.core.utils import tick

# Load registry
registry = EventRegistry('src/quiet_protocol/event_types')
invite_handler = registry.get_handler('invite')

# Create test context with full registry
ctx = TestContext(registry)
ctx.db = {
    "invites": {},
    "incoming_events": [
        {
            "type": "invite",
            "network_id": "test_network_789",
            "invite_public_key": "76bbb15f5f306d511f270f608e170b57d2179ac96de93430bc017bdab48faf4a",
            "max_uses": 5,
            "ttl_ms": 3600000,
            "created_at_ms": 1000,
            "peer_id": "a3537a1ba33a3398b4bca446b3af7451d0420de7764121e021043207e6a78694",
            "signature": "622349ee20ba35ca9ea69a1de1cf31fc64cb82853d64d3a24205b6719e0653bde9c0e44e51b5779d72ac7669b2ae86e4c35b81584053ac7f426a5683eb088301",
            "id": "9e8c893c5a0bb20e2ca8e9f7b0db6fc8",
            "due_ms": 1000
        }
    ],
    "valid_events": [],
    "time_ms": 2000
}

# Run tick to process the event
print("Before tick:")
print(f"  incoming_events: {len(ctx.db.get('incoming_events', []))}")
print(f"  blocked_events: {len(ctx.db.get('blocked_events', []))}")
print(f"  valid_events: {len(ctx.db.get('valid_events', []))}")

tick(2000, ctx)

print("\nAfter tick:")
print(f"  incoming_events: {len(ctx.db.get('incoming_events', []))}")
print(f"  blocked_events: {len(ctx.db.get('blocked_events', []))}")
print(f"  valid_events: {len(ctx.db.get('valid_events', []))}")

if hasattr(ctx, 'validation_errors'):
    print("\nValidation errors:")
    for event_id, error in ctx.validation_errors.items():
        print(f"  Event {event_id}:")
        print(f"    Error: {error.get('error')}")
        print(f"    Details: {error.get('details')}")
else:
    print("\nNo validation errors captured")

# Also test the validator directly
print("\n\nTesting validator directly:")
event = ctx.db['blocked_events'][0] if ctx.db.get('blocked_events') else ctx.db['incoming_events'][0]
result = invite_handler.validator(ctx, event)
print(f"Validator result: {result}")
if hasattr(result, 'to_dict'):
    print(f"Result details: {result.to_dict()}")