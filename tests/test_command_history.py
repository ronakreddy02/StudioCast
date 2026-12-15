import pytest

from editing.command_history import CommandHistory
from editing.edit_command import EditCommand


class AddValueCommand(EditCommand):
    def __init__(self, values: list[str], value: str, fail: bool = False):
        self.values = values
        self.value = value
        self.fail = fail

    def execute(self) -> None:
        if self.fail:
            raise RuntimeError("command failed")
        self.values.append(self.value)

    def undo(self) -> None:
        self.values.remove(self.value)


# 1. Apply a command and enable undo
def test_execute_command():
    values = []
    history = CommandHistory()

    history.execute(AddValueCommand(values, "first"))

    assert values == ["first"]
    assert history.can_undo is True
    assert history.can_redo is False


# 2. Undo the last command
def test_undo_command():
    values = ["first"]
    history = CommandHistory()
    history.execute(AddValueCommand(values, "second"))

    assert history.undo() is True
    assert values == ["first"]
    assert history.can_redo is True


# 3. Redo an undone command
def test_redo_command():
    values = []
    history = CommandHistory()
    history.execute(AddValueCommand(values, "first"))
    history.undo()

    assert history.redo() is True
    assert values == ["first"]
    assert history.can_undo is True


# 4. Return false at the undo and redo boundaries
def test_undo_redo_boundaries():
    history = CommandHistory()

    assert history.undo() is False
    assert history.redo() is False


# 5. Clear redo history after a new command
def test_new_command_clears_redo_branch():
    values = []
    history = CommandHistory()
    history.execute(AddValueCommand(values, "first"))
    history.execute(AddValueCommand(values, "second"))
    history.undo()

    history.execute(AddValueCommand(values, "third"))

    assert values == ["first", "third"]
    assert history.can_redo is False
    assert history.undo() is True
    assert values == ["first"]
    assert history.undo() is True
    assert values == []


# 6. Keep redo history when a new command fails
def test_failed_command_keeps_redo_branch():
    values = []
    history = CommandHistory()
    history.execute(AddValueCommand(values, "first"))
    history.undo()

    with pytest.raises(RuntimeError, match="command failed"):
        history.execute(AddValueCommand(values, "broken", fail=True))

    assert values == []
    assert history.can_redo is True
    assert history.redo() is True
    assert values == ["first"]


# 7. Keep history position when undo fails
def test_failed_undo_keeps_history_position():
    class BrokenUndoCommand(AddValueCommand):
        def undo(self) -> None:
            raise RuntimeError("undo failed")

    history = CommandHistory()
    history.execute(BrokenUndoCommand([], "first"))

    with pytest.raises(RuntimeError, match="undo failed"):
        history.undo()

    assert history.can_undo is True
    assert history.can_redo is False


# 8. Keep history position when redo fails
def test_failed_redo_keeps_history_position():
    class BrokenRedoCommand(AddValueCommand):
        def execute(self) -> None:
            if self.values:
                raise RuntimeError("redo failed")
            self.values.append(self.value)

    values = []
    history = CommandHistory()
    history.execute(BrokenRedoCommand(values, "first"))
    history.undo()
    values.append("outside change")

    with pytest.raises(RuntimeError, match="redo failed"):
        history.redo()

    assert history.can_redo is True


# 9. Reject values that are not commands
def test_reject_non_command():
    history = CommandHistory()

    with pytest.raises(TypeError, match="EditCommand"):
        history.execute("not a command")
