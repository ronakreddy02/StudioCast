
import pytest

from domain.project import Project
from uuid import UUID
from datetime import timezone


@pytest.fixture
def project():
    return Project("StudioCast")


def test_project_creation(project):

    assert project.name == "StudioCast"
    assert isinstance(project.id, UUID)


def test_project_uuid_uniqueness(project):

    project1 = Project("StudioCast")

    assert project.id != project1.id


def test_project_created_at_utc(project):

    assert project.created_at.tzinfo == timezone.utc


def test_project_initial_modified_at(project):

    assert project.modified_at == project.created_at


def test_project_rejects_empty_name():

    with pytest.raises(ValueError):
        Project("")


def test_project_rejects_whitespace_name():

    with pytest.raises(ValueError):
        Project("     ")


def test_project_rejects_non_string_name():

    with pytest.raises(TypeError):
        Project(2)
