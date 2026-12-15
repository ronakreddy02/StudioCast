"""Base class for changes that can be applied and undone."""

from abc import ABC, abstractmethod


class EditCommand(ABC):
    """A single editing action with matching apply and undo operations."""

    @abstractmethod
    def execute(self) -> None:
        """Apply the edit."""
        raise NotImplementedError

    @abstractmethod
    def undo(self) -> None:
        """Restore the state from before the edit."""
        raise NotImplementedError
