from unittest.mock import patch, MagicMock
from app.services.job_manager import JobStatus, job_manager
from app.api.endpoints import run_indexing_pipeline

def test_root_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Welcome" in response.json()['message']

def test_search_text_success(client, mock_qdrant_service):
    # Setup mock return
    mock_point = MagicMock()
    mock_point.id = 1
    mock_point.score = 0.95
    mock_point.payload = {"name": "Test Product", "price": 100, "url": "http://example.com/img.jpg"}
    mock_qdrant_service.search.return_value = [mock_point]

    response = client.get("/api/v1/search?q=test")
    assert response.status_code == 200
    data = response.json()
    assert data['type'] == 'text'
    assert len(data['results']) == 1
    assert data['results'][0]['name'] == "Test Product"

def test_search_text_empty(client):
    # FastAPI Validate should catch empty q? No, min_length not set.
    # It passes empty string to qdrant.
    response = client.get("/api/v1/search?q=")
    assert response.status_code == 200

def test_index_conflict(client):
    # Simulate running job
    job_manager._job_state.status = JobStatus.RUNNING
    
    response = client.post("/api/v1/index")
    assert response.status_code == 409
    assert "Indexing already in progress" in response.json()['detail']

def test_index_missing_file(client):
    # Simulate file missing
    with patch("os.path.exists", return_value=False):
        response = client.post("/api/v1/index")
        assert response.status_code == 404
        assert "Data file not found" in response.json()['detail']

def test_index_start_success(client):
    # Simulate file exists
    with patch("os.path.exists", return_value=True):
         response = client.post("/api/v1/index")
         assert response.status_code == 202
         assert response.json()['message'] == "Indexing Pipeline Started"
         # Verify job status changed to running? 
         # Actually background task might not run immediately in TestClient depending on config,
         # but the endpoint sets it up.

def test_image_search_invalid_file(client):
    files = {'file': ('test.txt', b"not an image", 'text/plain')}
    response = client.post("/api/v1/search/image", files=files)
    assert response.status_code == 400
    assert "File must be an image" in response.json()['detail']
