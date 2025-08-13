"""Command execution utilities for detailed error reporting."""
from typing import Union, Tuple, Dict, Any, Optional
import traceback


class CommandResult:
    """Result of command execution with detailed error information."""
    
    def __init__(self, success: bool, error: Optional[str] = None, details: Optional[Dict[str, Any]] = None, value: Any = None):
        self.success = success
        self.error = error
        self.details = details or {}
        self.value = value  # For commands that return values (like create commands)
    
    def __bool__(self):
        """Allow CommandResult to be used as a boolean."""
        return self.success
    
    def to_dict(self):
        """Convert to dictionary for JSON serialization."""
        return {
            "success": self.success,
            "error": self.error,
            "details": self.details,
            "value": self.value
        }


def command_error(error: str, **details) -> CommandResult:
    """Create a command error with details."""
    return CommandResult(False, error, details)


def command_success(value: Any = None, **details) -> CommandResult:
    """Create a successful command result."""
    return CommandResult(True, value=value, details=details)


def check_required_fields(data: Dict[str, Any], required_fields: list) -> Optional[CommandResult]:
    """Check if all required fields are present."""
    missing_fields = [field for field in required_fields if field not in data]
    if missing_fields:
        return command_error(
            "Missing required fields",
            missing_fields=missing_fields,
            data_keys=list(data.keys()),
            required=required_fields
        )
    return None


def wrap_command(command_func):
    """
    Decorator to wrap commands and capture detailed errors.
    Allows commands to return different types and converts them to CommandResult.
    """
    def wrapped(*args, **kwargs):
        try:
            result = command_func(*args, **kwargs)
            
            # Handle different return types
            if isinstance(result, bool):
                # For validator commands that return bool
                return CommandResult(result, error="Command returned False" if not result else None)
            elif isinstance(result, CommandResult):
                return result
            elif isinstance(result, dict):
                # For create commands that return events
                return CommandResult(True, value=result)
            elif result is None:
                # For commands that don't return anything
                return CommandResult(True)
            else:
                # For any other return value, assume success
                return CommandResult(True, value=result)
                
        except Exception as e:
            return CommandResult(
                False,
                f"Command exception: {str(e)}",
                {
                    "exception_type": type(e).__name__,
                    "traceback": traceback.format_exc(),
                    "args": args[1:] if len(args) > 1 else [],  # Skip ctx
                    "kwargs": kwargs
                }
            )
    
    return wrapped