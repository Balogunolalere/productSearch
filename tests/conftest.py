import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from app.main import app
from app.services.job_manager import job_manager, JobStatus

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def mock_qdrant_service():
    with patch("app.api.endpoints.qdrant_service") as mock:
        yield mock

@pytest.fixture
def mock_background_tasks():
    with patch("fastapi.BackgroundTasks.add_task") as mock:
        yield mock

@pytest.fixture(autouse=True)
def reset_job_manager():
    # Reset singleton state before each test
    job_manager._job_state.status = JobStatus.IDLE
    job_manager._job_state.message = "Ready"
    job_manager._job_state.details = {}
    yield

@pytest.fixture
def mock_model_manager():
    with patch("app.services.qdrant.model_manager") as mock:
        # Mock Text Model
        mock_text_model = MagicMock()
        # embed return a generator, so we mock it to return a list
        mock_text_model.embed.return_value = [[0.1] * 384] 
        mock.get_text_model.return_value = mock_text_model
        
        # Mock Image Model
        mock_img_model = MagicMock()
        mock_img_model.encode.return_value = [0.1] * 512
        mock.get_image_model.return_value = mock_img_model
        
        yield mock
