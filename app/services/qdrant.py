import os
from PIL import Image
from typing import List, Union, Optional
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from app.core.config import settings
from app.services.model import model_manager

from app.utils.logger import logger

class QdrantService:
    def __init__(self):
        self.client = QdrantClient(path=settings.DB_PATH)

    def init_collection(self):
        try:
            collections = self.client.get_collections().collections
            exists = any(c.name == settings.COLLECTION_NAME for c in collections)
            
            recreate = False
            if exists:
                # Check if schema matches current requirement (Hybrid: 'image' and 'text')
                collection_info = self.client.get_collection(settings.COLLECTION_NAME)
                config = collection_info.config.params.vectors
                # If config is not a dict (i.e. single unnamed vector) or keys don't match
                if not isinstance(config, dict) or "image" not in config or "text" not in config:
                    logger.warning(f"Collection '{settings.COLLECTION_NAME}' schema mismatch. Recreating for Hybrid Search...")
                    recreate = True
            
            if not exists or recreate:
                if recreate:
                    self.client.delete_collection(settings.COLLECTION_NAME)

                # Hybrid Search Configuration: Multiple Named Vectors
                vectors_config = {
                    "image": VectorParams(size=settings.VECTOR_SIZE, distance=Distance.COSINE),
                    "text": VectorParams(size=settings.TEXT_VECTOR_SIZE, distance=Distance.COSINE),
                }
                
                self.client.create_collection(
                    collection_name=settings.COLLECTION_NAME,
                    vectors_config=vectors_config,
                )
                logger.info(f"Created Qdrant collection with Hybrid Config: {settings.COLLECTION_NAME}")
        except Exception as e:
            logger.error(f"Failed to init Qdrant collection: {e}")
            raise

    def upsert_batch(self, products: List[dict]) -> int:
        """
        Upserts a pre-processed batch of products (images already downloaded).
        This method is designed to be called iteratively for streaming.
        """
        self.init_collection()
        img_model = model_manager.get_image_model()
        text_model = model_manager.get_text_model()
        
        valid_products = [p for p in products if p.get('local_path') and os.path.exists(p['local_path'])]
        if not valid_products:
            return 0

        points = []
        
        # 1. Vectorize Text (Batch - FastEmbed is fast)
        names = [p.get("name", "Unknown") for p in valid_products]
        # list(...) needed because embed is a generator
        text_vectors = list(text_model.embed(names))

        # 2. Vectorize Images (Iterative or Batch if memory allows)
        # Using iterative here to be safe with memory on CPU, or careful batching
        image_vectors = []
        for p in valid_products:
            try:
                with Image.open(p['local_path']) as img:
                    img = img.convert("RGB")
                    img = img.resize(settings.IMAGE_SIZE, Image.Resampling.LANCZOS)
                    # encode returns numpy array or tensor
                    vec = img_model.encode(img, show_progress_bar=False)
                    image_vectors.append(vec.tolist())
            except Exception as e:
                logger.warning(f"Image load failed for {p.get('name')}: {e}")
                image_vectors.append([0.0] * settings.VECTOR_SIZE) # Dummy vector or skip? 
                # Ideally skip, but we need to align with text_vectors. 
                # Let's handle alignment carefully.

        # Re-align logic: currently simplistic. 
        # If image fails, we might still want to index text? 
        # For this demo, let's assume image validity for simplicity, or we filter earlier.
        
        for idx_in_batch, product in enumerate(valid_products):
            # If we had a dummy vector, maybe skip?
            # Start ID needs to be unique globally. 
            # We assume 'id' is passed in product dict from the streamer
            p_id = product.get('id') 
            
            payload = {
                "name": product.get("name", "Unknown Product"),
                "price": product.get("price", "N/A"),
                "image_path": product.get("local_path"),
                "url": product.get("image_url", "")
            }
            
            # Hybrid Vector Point
            point = PointStruct(
                id=p_id, 
                vector={
                    "image": image_vectors[idx_in_batch],
                    "text": text_vectors[idx_in_batch].tolist()
                },
                payload=payload
            )
            points.append(point)

        if points:
            self.client.upsert(collection_name=settings.COLLECTION_NAME, points=points)
            
        return len(points)

    def search(self, query: Union[str, Image.Image], limit: int = 3):
        # ... (Implementation handles Hybrid logic) ...
        # If text -> search "text" vector
        # If image -> search "image" vector
        
        try:
            vector_name = "text"
            query_vector = None
            
            if isinstance(query, Image.Image):
                model = model_manager.get_image_model()
                img = query.convert("RGB")
                img = img.resize(settings.IMAGE_SIZE, Image.Resampling.LANCZOS)
                query_vector = model.encode(img).tolist()
                vector_name = "image"
            else:
                model = model_manager.get_text_model()
                # FastEmbed returns generator of numpy arrays
                query_vector = list(model.embed([str(query)]))[0].tolist()
                vector_name = "text"

            response = self.client.query_points(
                collection_name=settings.COLLECTION_NAME,
                query=query_vector,
                using=vector_name, # Specify which vector to search!
                limit=limit,
                with_payload=True
            )
            return response.points
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []

qdrant_service = QdrantService()
