#!/usr/bin/env python3
"""Test all handlers in the quiet protocol."""
import sys
import os

# Add src directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..', 'src'))

from quiet_protocol.core.event_registry import EventRegistry
from quiet_protocol.core.test_runner import run_handler_tests


def main():
    # Load handlers from the registry
    registry = EventRegistry('src/quiet_protocol/event_types')
    
    # Run tests for each handler
    all_passed = True
    
    for handler_name, handler in registry.handlers.items():
        print(f"\nTesting {handler_name} handler...")
        passed = run_handler_tests(handler, handler_name)
        if not passed:
            all_passed = False
    
    if all_passed:
        print("\n✅ All handler tests passed!")
        sys.exit(0)
    else:
        print("\n❌ Some handler tests failed!")
        sys.exit(1)


if __name__ == '__main__':
    main()