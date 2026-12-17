from PySide6.QtCore import QCoreApplication

from app.controllers.project_controller import ProjectController
from domain.project import Project


def test_project_controller_creates_saves_and_reopens(tmp_path):
    app = QCoreApplication.instance() or QCoreApplication([])
    controller = ProjectController()
    controller.new_project("Training")
    project_path = tmp_path / "training.scproj"

    assert controller.save(project_path) == project_path
    assert project_path.is_file()

    loaded = controller.open_project(project_path)
    assert loaded.name == "Training"
    assert isinstance(controller.project, Project)
    assert controller.file_path == project_path
    app.processEvents()
