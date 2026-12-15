"""Undo and redo history for timeline editing commands."""

from editing.edit_command import EditCommand


class CommandHistory:
    """Keep the applied commands and the current undo position."""

    def __init__(self) -> None:
        self._commands: list[EditCommand] = []
        self._position = 0

    @property
    def can_undo(self) -> bool:
        return self._position > 0

    @property
    def can_redo(self) -> bool:
        return self._position < len(self._commands)

    def execute(self, command: EditCommand) -> None:
        if not isinstance(command, EditCommand):
            raise TypeError("command must be an EditCommand instance")

        # Keep the old redo branch until the new command succeeds.
        command.execute()
        del self._commands[self._position:]
        self._commands.append(command)
        self._position += 1

    def undo(self) -> bool:
        if not self.can_undo:
            return False

        command = self._commands[self._position - 1]
        command.undo()
        self._position -= 1
        return True

    def redo(self) -> bool:
        if not self.can_redo:
            return False

        command = self._commands[self._position]
        command.execute()
        self._position += 1
        return True
