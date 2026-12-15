
import pytest

from domain.project import Project
from domain.timeline import Timeline
from domain.track import Track
from uuid import UUID
from datetime import timezone


@pytest.fixture
def project():
    return Project("StudioCast")


# 1. Create a project
def test_project_creation(project):

    assert project.name == "StudioCast"
    assert isinstance(project.id, UUID)


# 2. Give each project a unique ID
def test_project_uuid_uniqueness(project):

    project1 = Project("StudioCast")

    assert project.id != project1.id


# 3. Set the creation time to UTC
def test_project_created_at_utc(project):

    assert project.created_at.tzinfo == timezone.utc


# 4. Set the initial modified time
def test_project_initial_modified_at(project):

    assert project.modified_at == project.created_at


# 5. Reject empty name
def test_project_rejects_empty_name():

    with pytest.raises(ValueError):
        Project("")


# 6. Reject whitespace name
def test_project_rejects_whitespace_name():

    with pytest.raises(ValueError):
        Project("     ")


# 7. Reject non-string name
def test_project_rejects_non_string_name():

    with pytest.raises(TypeError):
        Project(2)


# Project-Timeline Integration Tests

# 8. Give the project a timeline
def test_project_has_timeline(project):

    assert isinstance(project.timeline, Timeline)


# 9. Keep project timelines separate
def test_projects_have_independent_timelines():

    project1 = Project("Project A")
    project2 = Project("Project B")

    assert project1.timeline is not project2.timeline
    assert project1.timeline.id != project2.timeline.id


# 10. Keep project tracks separate
def test_project_timelines_have_independent_tracks():

    project1 = Project("Project A")
    project2 = Project("Project B")

    track = Track("Video 1")

    project1.timeline.add_track(track)

    assert len(project1.timeline.tracks) == 1
    assert len(project2.timeline.tracks) == 0
