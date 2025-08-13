"""Event registry for discovering and loading handlers."""
import json
import os
import importlib.util
from pathlib import Path


class Handler:
    """Base handler class that loads from handler.json and Python implementations."""
    
    def __init__(self, handler_json, impl_module):
        self.spec = handler_json
        self.commands = handler_json.get('commands', [])
        self.validator_command = handler_json.get('validator_command', 'validator')
        self.jobs = handler_json.get('jobs', [])
        self.dependencies = handler_json.get('dependencies', [])
        self.tests = handler_json.get('tests', [])
        
        # Bind command implementations from module
        for command in self.commands:
            command_name = command['name']
            # Convert camelCase to snake_case for Python function names
            func_name = self._camel_to_snake(command_name)
            if hasattr(impl_module, func_name):
                setattr(self, command_name, getattr(impl_module, func_name))
    
    def _camel_to_snake(self, name):
        """Convert camelCase to snake_case."""
        result = []
        for i, char in enumerate(name):
            if char.isupper() and i > 0:
                result.append('_')
            result.append(char.lower())
        return ''.join(result)


class EventRegistry:
    """Registry that discovers and manages event handlers."""
    
    def __init__(self, base_path='src/quiet_protocol/event_types'):
        self.base_path = Path(base_path)
        self.handlers = {}
        self.type_map = {}  # Maps type names to handlers
        self._scan_handlers()
    
    def _scan_handlers(self):
        """Recursively scan for handler.json files."""
        for root, dirs, files in os.walk(self.base_path):
            if 'handler.json' in files:
                handler_path = Path(root)
                relative_path = handler_path.relative_to(self.base_path)
                type_name = str(relative_path).replace(os.sep, '.')
                
                # Load handler.json
                with open(handler_path / 'handler.json', 'r') as f:
                    handler_json = json.load(f)
                
                # Load implementation module
                impl_module = self._load_implementation(handler_path, type_name)
                
                if impl_module:
                    handler = Handler(handler_json, impl_module)
                    self.handlers[type_name] = handler
                    self.type_map[type_name] = handler
    
    def _load_implementation(self, handler_path, type_name):
        """Load Python implementation for a handler."""
        # Look for Python files in the handler directory
        py_files = list(handler_path.glob('*.py'))
        if not py_files:
            return None
        
        # Create a namespace module to hold all implementations
        import types
        module = types.ModuleType(f'handler_{type_name}')
        
        # Load all .py files in the directory
        for py_file in py_files:
            if py_file.name == '__init__.py':
                continue
            
            spec = importlib.util.spec_from_file_location(
                f"{type_name}.{py_file.stem}",
                py_file
            )
            if spec and spec.loader:
                submodule = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(submodule)
                
                # Copy all functions to the main module
                for name in dir(submodule):
                    if not name.startswith('_'):
                        setattr(module, name, getattr(submodule, name))
        
        return module
    
    def get_handler(self, event_type):
        """Get handler for a specific event type."""
        return self.type_map.get(event_type)