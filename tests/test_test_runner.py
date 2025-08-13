#!/usr/bin/env python3
"""Tests for the test runner itself."""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from quiet_protocol.core.test_runner import subset_match, run_single_test, TestContext
from quiet_protocol.core.event_registry import Handler
import json


class TestSubsetMatch:
    """Test the subset_match function."""
    
    def test_exact_match(self):
        """Test exact matches."""
        assert subset_match(1, 1) == True
        assert subset_match("hello", "hello") == True
        assert subset_match(1.5, 1.5) == True
        assert subset_match(None, None) == True
        assert subset_match(True, True) == True
        assert subset_match(False, False) == True
        
    def test_mismatch(self):
        """Test mismatches."""
        assert subset_match(1, 2) == False
        assert subset_match("hello", "world") == False
        assert subset_match(True, False) == False
        assert subset_match(1, "1") == False
        assert subset_match(None, 0) == False
        
    def test_dict_subset(self):
        """Test dictionary subset matching."""
        # Subset should match
        assert subset_match(
            {"a": 1, "b": 2, "c": 3},
            {"a": 1, "b": 2}
        ) == True
        
        # Missing key should fail
        assert subset_match(
            {"a": 1},
            {"a": 1, "b": 2}
        ) == False
        
        # Wrong value should fail
        assert subset_match(
            {"a": 1, "b": 3},
            {"a": 1, "b": 2}
        ) == False
        
        # Nested dicts
        assert subset_match(
            {"a": {"x": 1, "y": 2}, "b": 3},
            {"a": {"x": 1}}
        ) == True
        
    def test_list_exact_match(self):
        """Test list matching with strict length."""
        # Exact match should work
        assert subset_match([1, 2, 3], [1, 2, 3]) == True
        
        # Order doesn't matter
        assert subset_match([3, 1, 2], [1, 2, 3]) == True
        
        # Different length should fail
        assert subset_match([1, 2], [1, 2, 3]) == False
        assert subset_match([1, 2, 3, 4], [1, 2, 3]) == False
        
        # Empty lists
        assert subset_match([], []) == True
        assert subset_match([1], []) == False
        assert subset_match([], [1]) == False
        
    def test_list_with_dicts(self):
        """Test lists containing dictionaries."""
        assert subset_match(
            [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}],
            [{"id": 2}, {"id": 1}]
        ) == True
        
        # Missing item
        assert subset_match(
            [{"id": 1}],
            [{"id": 1}, {"id": 2}]
        ) == False
        
    def test_complex_nested(self):
        """Test complex nested structures."""
        actual = {
            "users": [
                {"id": 1, "name": "Alice", "tags": ["admin", "user"]},
                {"id": 2, "name": "Bob", "tags": ["user"]}
            ],
            "count": 2,
            "metadata": {
                "version": "1.0",
                "timestamp": 12345
            }
        }
        
        # Should match subset
        expected = {
            "users": [
                {"id": 1, "tags": ["admin", "user"]},
                {"id": 2}
            ],
            "count": 2
        }
        assert subset_match(actual, expected) == True
        
        # Should fail on wrong list length
        expected_fail = {
            "users": [{"id": 1}]  # Only one user, but actual has two
        }
        assert subset_match(actual, expected_fail) == False


class MockHandler:
    """Mock handler for testing."""
    
    def __init__(self, spec):
        self.spec = spec
        self.tests = spec.get('tests', [])
        self.validator_command = spec.get('validator_command', 'validator')
        self.commands = spec.get('commands', [])
        self.jobs = spec.get('jobs', [])
        self.dependencies = spec.get('dependencies', [])
        
        # Add mock validator
        self.validator = self._create_validator()
        
    def _create_validator(self):
        def validator(ctx, event):
            # Simple mock validator
            if event.get('type') == 'test':
                if event.get('should_block'):
                    return False
                # Project event
                ctx.db.setdefault('test_events', []).append({
                    'id': event['id'],
                    'data': event.get('data', '')
                })
                return True
            return False
        return validator
    
    def createTestEvent(self, ctx, params):
        """Mock command to create test event."""
        return {
            'type': 'test',
            'id': params.get('id', 'test1'),
            'data': params.get('data', ''),
            'should_block': params.get('should_block', False),
            'created_at_ms': ctx.time_ms
        }


class TestRunSingleTest:
    """Test the run_single_test function."""
    
    def test_simple_validation(self):
        """Test simple event validation."""
        handler_spec = {
            'validator_command': 'validator',
            'tests': [{
                'given': {
                    'db_state': {
                        'test_events': [],
                        'incoming_events': [
                            {'type': 'test', 'id': '1', 'data': 'hello'}
                        ],
                        'valid_events': []
                    }
                },
                'then': {
                    'db_updated': {
                        'test_events': [{'id': '1', 'data': 'hello'}],
                        'valid_events': [{'type': 'test', 'id': '1', 'data': 'hello'}],
                        'incoming_events': []
                    }
                }
            }]
        }
        
        handler = MockHandler(handler_spec)
        result = run_single_test(handler_spec['tests'][0], handler)
        assert result == True
        
    def test_command_execution(self):
        """Test command execution in tests."""
        handler_spec = {
            'tests': [{
                'given': {
                    'db_state': {
                        'test_events': [],
                        'outgoing_events': []
                    },
                    'command_name': 'createTestEvent',
                    'params': {'id': 'cmd1', 'data': 'created'}
                },
                'then': {
                    'db_updated': {
                        'outgoing_events': [
                            {'type': 'test', 'id': 'cmd1', 'data': 'created'}
                        ]
                    }
                }
            }]
        }
        
        handler = MockHandler(handler_spec)
        result = run_single_test(handler_spec['tests'][0], handler)
        assert result == True
        
    def test_blocked_events(self):
        """Test event blocking."""
        handler_spec = {
            'tests': [{
                'given': {
                    'db_state': {
                        'incoming_events': [
                            {'type': 'test', 'id': '1', 'should_block': True}
                        ],
                        'blocked_events': [],
                        'valid_events': []
                    }
                },
                'then': {
                    'db_updated': {
                        'blocked_events': [
                            {'type': 'test', 'id': '1', 'should_block': True}
                        ],
                        'valid_events': [],
                        'incoming_events': []
                    }
                }
            }]
        }
        
        handler = MockHandler(handler_spec)
        result = run_single_test(handler_spec['tests'][0], handler)
        assert result == True
        
    def test_permutations(self):
        """Test that permutations produce same result."""
        handler_spec = {
            'tests': [{
                'given': {
                    'db_state': {
                        'test_events': [],
                        'incoming_events': [
                            {'type': 'test', 'id': 'A', 'data': '1'},
                            {'type': 'test', 'id': 'B', 'data': '2'},
                            {'type': 'test', 'id': 'C', 'data': '3'}
                        ],
                        'valid_events': []
                    }
                },
                'then': {
                    'db_updated': {
                        'test_events': [
                            {'id': 'A', 'data': '1'},
                            {'id': 'B', 'data': '2'},
                            {'id': 'C', 'data': '3'}
                        ],
                        'incoming_events': []
                    }
                }
            }]
        }
        
        handler = MockHandler(handler_spec)
        result = run_single_test(handler_spec['tests'][0], handler)
        assert result == True
        
    def test_expected_exception(self):
        """Test expected exceptions."""
        handler_spec = {
            'tests': [{
                'given': {
                    'db_state': {},
                    'command_name': 'nonExistentCommand',
                    'params': {}
                },
                'then': {
                    'raises': 'not found in handler'
                }
            }]
        }
        
        handler = MockHandler(handler_spec)
        # This should return True because it expects the exception
        result = run_single_test(handler_spec['tests'][0], handler)
        assert result == True


def run_all_tests():
    """Run all test runner tests."""
    test_classes = [TestSubsetMatch, TestRunSingleTest]
    
    total_tests = 0
    passed_tests = 0
    
    for test_class in test_classes:
        print(f"\nRunning {test_class.__name__}...")
        instance = test_class()
        
        for method_name in dir(instance):
            if method_name.startswith('test_'):
                total_tests += 1
                try:
                    method = getattr(instance, method_name)
                    method()
                    print(f"  ✓ {method_name}")
                    passed_tests += 1
                except AssertionError as e:
                    print(f"  ✗ {method_name}: {e}")
                except Exception as e:
                    print(f"  ✗ {method_name}: Unexpected error: {e}")
    
    print(f"\n{'='*50}")
    print(f"Total tests: {total_tests}")
    print(f"Passed: {passed_tests}")
    print(f"Failed: {total_tests - passed_tests}")
    
    if passed_tests == total_tests:
        print("\n✅ All test runner tests passed!")
        return True
    else:
        print("\n❌ Some test runner tests failed!")
        return False


if __name__ == '__main__':
    success = run_all_tests()
    sys.exit(0 if success else 1)