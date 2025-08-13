"""Improved test runner with detailed error reporting."""
import copy
import itertools
import json
import traceback
from typing import Any, Dict, List, Tuple, Optional
from .utils import tick, MockUdpTransport
from .command_utils import CommandResult


class TestError:
    """Represents a test error with detailed information."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        self.message = message
        self.details = details or {}
        
    def __str__(self):
        result = self.message
        if self.details:
            result += "\nDetails:"
            for key, value in self.details.items():
                if isinstance(value, (dict, list)):
                    result += f"\n  {key}: {json.dumps(value, indent=4)}"
                else:
                    result += f"\n  {key}: {value}"
        return result


def subset_match_with_path(actual: Any, expected: Any, path: str = "") -> Tuple[bool, Optional[TestError]]:
    """
    Enhanced subset match that returns detailed error information.
    Returns (success, error) tuple.
    """
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return False, TestError(
                f"Type mismatch at {path or 'root'}",
                {"expected_type": "dict", "actual_type": type(actual).__name__, "actual_value": actual}
            )
        
        for key, exp_value in expected.items():
            if key not in actual:
                return False, TestError(
                    f"Missing key at {path or 'root'}",
                    {"missing_key": key, "expected_keys": list(expected.keys()), "actual_keys": list(actual.keys())}
                )
            
            new_path = f"{path}.{key}" if path else key
            success, error = subset_match_with_path(actual[key], exp_value, new_path)
            if not success:
                return False, error
                
        return True, None
        
    elif isinstance(expected, list):
        if not isinstance(actual, list):
            return False, TestError(
                f"Type mismatch at {path or 'root'}",
                {"expected_type": "list", "actual_type": type(actual).__name__, "actual_value": actual}
            )
            
        if len(expected) != len(actual):
            return False, TestError(
                f"List length mismatch at {path or 'root'}",
                {
                    "expected_length": len(expected),
                    "actual_length": len(actual),
                    "expected_items": expected,
                    "actual_items": actual
                }
            )
        
        # Try to match items (order doesn't matter)
        matched = set()
        unmatched_expected = []
        
        for i, exp_item in enumerate(expected):
            found = False
            for j, act_item in enumerate(actual):
                if j not in matched:
                    item_success, _ = subset_match_with_path(act_item, exp_item, f"{path}[{i}]")
                    if item_success:
                        matched.add(j)
                        found = True
                        break
            
            if not found:
                unmatched_expected.append((i, exp_item))
        
        if unmatched_expected:
            unmatched_actual = [actual[j] for j in range(len(actual)) if j not in matched]
            return False, TestError(
                f"List items don't match at {path or 'root'}",
                {
                    "unmatched_expected_items": [item for _, item in unmatched_expected],
                    "unmatched_actual_items": unmatched_actual
                }
            )
            
        return True, None
        
    else:
        if actual != expected:
            return False, TestError(
                f"Value mismatch at {path or 'root'}",
                {"expected": expected, "actual": actual}
            )
        return True, None


# Keep the original for backward compatibility
def subset_match(actual: Any, expected: Any) -> bool:
    """Original subset match function."""
    success, _ = subset_match_with_path(actual, expected)
    return success


class TestContext:
    """Test context for running handler tests."""
    
    def __init__(self, registry):
        self.registry = registry
        self.db = {}
        self.time_ms = 0
        self.retry_counts = {}
        self.mock_transport = MockUdpTransport()
        self.tick_history = []  # Track what happens each tick
    
    def mock_now_ms(self):
        return self.time_ms
    
    def process_ticks(self, steps=None, interval_ms=100):
        """Process ticks until stable or for fixed steps."""
        if steps is None:  # Until stable mode
            max_iterations = 100
            iteration = 0
            while iteration < max_iterations:
                prev_state = copy.deepcopy(self.db)
                tick_info = self._single_tick(interval_ms)
                self.tick_history.append(tick_info)
                
                if self.db == prev_state:
                    break
                    
                if any(count > 100 for count in self.retry_counts.values()):
                    raise ValueError(f"Infinite loop detected after {iteration} iterations")
                    
                iteration += 1
        else:  # Fixed steps
            for i in range(steps):
                tick_info = self._single_tick(interval_ms)
                self.tick_history.append(tick_info)
                
        return self.db
    
    def _single_tick(self, interval_ms):
        """Process a single tick and return info about what happened."""
        self.time_ms += interval_ms
        
        tick_info = {
            "time_ms": self.time_ms,
            "transport_events_sent": 0,
            "events_processed": 0,
            "events_validated": 0,
            "events_blocked": 0
        }
        
        # Simulate transport
        before_transport = len(self.db.get('outgoing_events', []))
        self.mock_transport.simulate_tick(self.db, self.time_ms)
        tick_info["transport_events_sent"] = before_transport - len(self.db.get('outgoing_events', []))
        
        # Count events before tick
        before_incoming = len(self.db.get('incoming_events', []))
        before_unblocked = len(self.db.get('unblocked_events', []))
        
        # Run production tick
        tick(self.time_ms, self)
        
        # Count what happened
        after_incoming = len(self.db.get('incoming_events', []))
        after_unblocked = len(self.db.get('unblocked_events', []))
        tick_info["events_processed"] = (before_incoming - after_incoming) + (before_unblocked - after_unblocked)
        
        return tick_info


def run_single_test(test: Dict, handler) -> Tuple[bool, Optional[TestError]]:
    """
    Run a single test with detailed error reporting.
    Returns (success, error) tuple.
    """
    given = test.get('given', {})
    then = test.get('then', {})
    
    # Create minimal registry for testing
    class MinimalRegistry:
        def __init__(self, handler):
            # Load the full registry to get all handlers
            from .event_registry import EventRegistry
            full_registry = EventRegistry('src/quiet_protocol/event_types')
            self.handlers = full_registry.handlers
            self.type_map = full_registry.type_map
        def get_handler(self, event_type):
            return self.type_map.get(event_type)
    
    try:
        # Get test parameters
        command_name = given.get('command_name')
        params = given.get('params', {})
        steps = given.get('steps')
        interval_ms = given.get('tick_interval_ms', 100)
        
        # Get incoming events for permutation
        incoming = given.get('db_state', {}).get('incoming_events', [])
        
        # Generate permutations
        perms = list(itertools.permutations(incoming)) if incoming else [[]]
        
        # Track results from each permutation
        permutation_results = []
        expected_db = None
        
        for perm_idx, perm in enumerate(perms):
            # Create fresh context for each permutation
            ctx = TestContext(MinimalRegistry(handler))
            ctx.db = copy.deepcopy(given.get('db_state', {}))
            ctx.time_ms = given.get('time_ms', 0)
            
            # Only update incoming_events if we have permutations
            if incoming:
                ctx.db['incoming_events'] = list(perm)
            
            # Run command if specified
            if command_name:
                command_func = getattr(handler, command_name, None)
                if not command_func:
                    return False, TestError(
                        f"Command '{command_name}' not found in handler",
                        {"available_commands": [cmd['name'] for cmd in getattr(handler, 'commands', [])]}
                    )
                
                try:
                    result = command_func(ctx, params)
                    
                    # Handle CommandResult objects
                    if isinstance(result, CommandResult):
                        if result.success and result.value:
                            # Add to outgoing events if it's an event
                            if isinstance(result.value, dict):
                                ctx.db.setdefault('outgoing_events', []).append(result.value)
                            
                            # Log command return value
                            print(f"\n✨ Command '{command_name}' returned:")
                            if isinstance(result.value, dict):
                                print(json.dumps(result.value, indent=2))
                            else:
                                print(f"  {result.value}")
                        elif not result.success:
                            # Command failed - show error details
                            print(f"\n❌ Command '{command_name}' failed:")
                            print(f"  Error: {result.error}")
                            if result.details:
                                print(f"  Details: {json.dumps(result.details, indent=4)}")
                    else:
                        # Handle legacy return values
                        if result and isinstance(result, dict):
                            # Add to outgoing events if it's an event
                            ctx.db.setdefault('outgoing_events', []).append(result)
                        
                        # Log command return value for use in subsequent tests
                        if result is not None:
                            print(f"\n✨ Command '{command_name}' returned:")
                            if isinstance(result, dict):
                                # Pretty print dict results
                                print(json.dumps(result, indent=2))
                            else:
                                print(f"  {result}")
                except Exception as e:
                    # Check if this was an expected exception
                    if 'raises' in then:
                        if then['raises'] in str(e):
                            return True, None  # Expected exception
                        else:
                            return False, TestError(
                                "Wrong exception raised",
                                {
                                    "expected_exception": then['raises'],
                                    "actual_exception": str(e),
                                    "traceback": traceback.format_exc()
                                }
                            )
                    else:
                        return False, TestError(
                            f"Command '{command_name}' raised unexpected exception",
                            {
                                "exception": str(e),
                                "params": params,
                                "traceback": traceback.format_exc()
                            }
                        )
            
            # Process ticks
            final_db = ctx.process_ticks(steps, interval_ms)
            
            # Remove received_at_ms for comparison
            for event_list_key in ['incoming_events', 'valid_events', 'blocked_events', 'unblocked_events']:
                for event in final_db.get(event_list_key, []):
                    event.pop('received_at_ms', None)
            
            # Store permutation result
            permutation_results.append({
                "permutation": perm,
                "final_db": copy.deepcopy(final_db),
                "tick_history": ctx.tick_history
            })
            
            # Check permutation consistency
            if expected_db is None:
                expected_db = final_db
            elif final_db != expected_db:
                return False, TestError(
                    f"Permutation {perm_idx} produced different state",
                    {
                        "first_permutation_result": expected_db,
                        "this_permutation_result": final_db,
                        "permutation_order": perm,
                        "differences": _find_differences(expected_db, final_db)
                    }
                )
        
        # Check assertions
        if 'db_updated' in then:
            success, error = subset_match_with_path(expected_db, then['db_updated'])
            if not success:
                error.details["actual_final_state"] = expected_db
                error.details["expected_final_state"] = then['db_updated']
                error.details["tick_history"] = permutation_results[0]["tick_history"]
                
                # Add validation errors if any
                if hasattr(ctx, 'validation_errors') and ctx.validation_errors:
                    error.details["validation_errors"] = ctx.validation_errors
                    
                return False, error
        
        # Check for unexpected exceptions
        if 'raises' in then:
            return False, TestError(
                "Expected exception was not raised",
                {"expected_exception": then['raises']}
            )
        
        return True, None
        
    except Exception as e:
        return False, TestError(
            "Unexpected error during test execution",
            {
                "exception": str(e),
                "traceback": traceback.format_exc(),
                "test_definition": test
            }
        )


def _find_differences(dict1: Dict, dict2: Dict) -> Dict[str, Any]:
    """Find differences between two dictionaries."""
    differences = {}
    
    all_keys = set(dict1.keys()) | set(dict2.keys())
    for key in all_keys:
        if key not in dict1:
            differences[key] = {"status": "missing_in_first", "value": dict2[key]}
        elif key not in dict2:
            differences[key] = {"status": "missing_in_second", "value": dict1[key]}
        elif dict1[key] != dict2[key]:
            differences[key] = {
                "status": "different",
                "first": dict1[key],
                "second": dict2[key]
            }
    
    return differences


def run_handler_tests(handler, handler_name=None):
    """Run all tests for a handler with detailed error reporting."""
    results = {}
    handler_label = handler_name or 'handler'
    
    print(f"\n{handler_label} Test Results:")
    print("-" * 60)
    
    for idx, test in enumerate(handler.tests):
        label = test.get('label', f"test_{idx}")
        success, error = run_single_test(test, handler)
        
        if success:
            results[label] = 'PASS'
            print(f"✓ {label}")
        else:
            results[label] = f'FAIL: {error}'
            print(f"✗ {label}")
            if error:
                print(f"  {str(error).replace(chr(10), chr(10) + '  ')}")
    
    all_pass = all('PASS' in status for status in results.values())
    
    print("\n" + "=" * 60)
    if all_pass:
        print(f"✅ All {handler_label} tests passed!")
    else:
        failed = [l for l, s in results.items() if 'FAIL' in s]
        print(f"❌ {len(failed)} {handler_label} tests failed: {', '.join(failed)}")
    
    return all_pass