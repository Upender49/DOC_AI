"""Utility classes for the test fixture application."""
from typing import Any, Optional


class DataProcessor:
    """Processes data items for the TestAPI application.
    
    This class handles data transformation and validation.
    It is designed to be reusable across multiple API endpoints.
    """

    def __init__(self, name: str, max_items: int = 1000) -> None:
        """Initialize the DataProcessor.
        
        Args:
            name: Processor identifier
            max_items: Maximum number of items to process
        """
        self.name = name
        self.max_items = max_items
        self._processed_count = 0

    def process(self, data: Any) -> Any:
        """Process a data item.
        
        Args:
            data: The data to process (int or dict)
            
        Returns:
            Processed result
        """
        if self._processed_count >= self.max_items:
            raise RuntimeError(f"Processor '{self.name}' has reached its limit of {self.max_items} items")
        
        self._processed_count += 1
        
        if isinstance(data, int):
            return data * 2
        elif isinstance(data, dict):
            return {k: str(v).upper() for k, v in data.items()}
        return data

    def reset(self) -> None:
        """Reset the processed item counter."""
        self._processed_count = 0

    @property
    def processed_count(self) -> int:
        """Number of items processed so far."""
        return self._processed_count


class ItemValidator:
    """Validates items before processing."""

    REQUIRED_FIELDS = ["name", "type"]

    @classmethod
    def validate(cls, item: dict) -> tuple[bool, Optional[str]]:
        """Validate an item dictionary.
        
        Returns:
            (is_valid, error_message)
        """
        for field in cls.REQUIRED_FIELDS:
            if field not in item:
                return False, f"Missing required field: '{field}'"
        
        if not isinstance(item.get("name"), str):
            return False, "Field 'name' must be a string"
        
        return True, None
