"""Validator utilities for detailed error reporting."""
from typing import Union, Tuple, Dict, Any, Optional


class ValidationResult:
    """Result of validation with detailed error information."""
    
    def __init__(self, success: bool, error: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        self.success = success
        self.error = error
        self.details = details or {}
    
    def __bool__(self):
        """Allow ValidationResult to be used as a boolean."""
        return self.success
    
    def to_dict(self):
        """Convert to dictionary for JSON serialization."""
        return {
            "success": self.success,
            "error": self.error,
            "details": self.details
        }


def validation_error(error: str, **details) -> ValidationResult:
    """Create a validation error with details."""
    return ValidationResult(False, error, details)


def validation_success() -> ValidationResult:
    """Create a successful validation result."""
    return ValidationResult(True)


def check_required_fields(event: Dict[str, Any], required_fields: list) -> Optional[ValidationResult]:
    """Check if all required fields are present."""
    missing_fields = [field for field in required_fields if field not in event]
    if missing_fields:
        return validation_error(
            "Missing required fields",
            missing_fields=missing_fields,
            event_keys=list(event.keys())
        )
    return None


def wrap_validator(validator_func):
    """
    Decorator to wrap existing validators and capture detailed errors.
    Allows validators to return either bool or ValidationResult.
    """
    def wrapped(ctx, event):
        try:
            result = validator_func(ctx, event)
            
            # Handle different return types
            if isinstance(result, bool):
                return ValidationResult(result, error="Validation failed" if not result else None)
            elif isinstance(result, ValidationResult):
                return result
            else:
                return ValidationResult(False, f"Invalid validator return type: {type(result)}")
                
        except Exception as e:
            return ValidationResult(
                False,
                f"Validator exception: {str(e)}",
                {"exception_type": type(e).__name__, "traceback": str(e)}
            )
    
    return wrapped