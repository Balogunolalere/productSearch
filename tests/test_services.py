import pytest
from unittest.mock import MagicMock, patch, ANY
from app.services.qdrant import QdrantService
from app.core.config import settings

@patch("app.services.qdrant.QdrantClient")
@patch("app.services.qdrant.model_manager")
def test_upsert_batch_success(mock_model_manager, MockQdrantClient):
    # Setup
    service = QdrantService()
    # Mock methods
    service.init_collection = MagicMock()
    
    # Mock Models
    # Text Model Embed: returns generator of objects with .tolist() (like numpy arrays)
    mock_text_vec = MagicMock()
    mock_text_vec.tolist.return_value = [0.1]*384
    
    mock_text_model = MagicMock()
    mock_text_model.embed.return_value = [mock_text_vec] # list for generator
    mock_model_manager.get_text_model.return_value = mock_text_model
    
    mock_img_model = MagicMock()
    # Encode returns object with .tolist()
    mock_img_vec = MagicMock()
    mock_img_vec.tolist.return_value = [0.2]*512
    mock_img_model.encode.return_value = mock_img_vec
    mock_model_manager.get_image_model.return_value = mock_img_model

    # Input Data
    products = [
        {"id": 1, "name": "Item 1", "local_path": "/tmp/img1.jpg", "image_url": "http://img1.jpg"},
    ]

    # Mock File IO
    with patch("os.path.exists", return_value=True), \
         patch("app.services.qdrant.Image.open") as mock_open:
        
        count = service.upsert_batch(products)
        
        assert count == 1
        service.init_collection.assert_called_once()
        service.client.upsert.assert_called_once()
        
        # Verify call arguments
        call_args = service.client.upsert.call_args
        kw = call_args.kwargs
        points = kw['points']
        assert len(points) == 1
        assert points[0].vector['text'] == [0.1]*384
        assert points[0].vector['image'] == [0.2]*512

@patch("app.services.qdrant.QdrantClient")
def test_init_collection_recreates_on_mismatch(MockQdrantClient):
    # Check that delete_collection is called if schema mismatch
    mock_client = MockQdrantClient.return_value
    service = QdrantService()
    
    # Setup Mocks
    # FIX: Set .name attribute correctly
    col_mock = MagicMock()
    col_mock.name = settings.COLLECTION_NAME
    
    mock_collections = MagicMock()
    mock_collections.collections = [col_mock]
    mock_client.get_collections.return_value = mock_collections
    
    # Mock Bad Schema
    mock_info = MagicMock()
    mock_info.config.params.vectors = "old_vector_style" # Not a dict
    mock_client.get_collection.return_value = mock_info
    
    service.init_collection()
    
    mock_client.delete_collection.assert_called_with(settings.COLLECTION_NAME)
    mock_client.create_collection.assert_called()

@patch("app.services.qdrant.QdrantClient")
def test_init_collection_skips_if_valid(MockQdrantClient):
    mock_client = MockQdrantClient.return_value
    service = QdrantService()
    
    # FIX: Set .name attribute correctly
    col_mock = MagicMock()
    col_mock.name = settings.COLLECTION_NAME
    
    mock_collections = MagicMock()
    mock_collections.collections = [col_mock]
    mock_client.get_collections.return_value = mock_collections
    
    mock_info = MagicMock()
    mock_info.config.params.vectors = {"image": {}, "text": {}} # Valid
    mock_client.get_collection.return_value = mock_info
    
    service.init_collection()
    
    mock_client.delete_collection.assert_not_called()
    mock_client.create_collection.assert_not_called()
