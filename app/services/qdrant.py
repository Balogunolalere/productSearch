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
            
            if not exists:
                vector_size = model_manager.get_vector_size()
                self.client.create_collection(
                    collection_name=settings.COLLECTION_NAME,
                    vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
                )
                logger.info(f"Created Qdrant collection: {settings.COLLECTION_NAME}")
        except Exception as e:
            logger.error(f"Failed to init Qdrant collection: {e}")
            raise

    def upsert_products(self, products: List[dict]) -> int:
        self.init_collection()
        model = model_manager.get_model()
        
        valid_products = [p for p in products if p.get('local_path') and os.path.exists(p['local_path'])]
        batch_points = []
        indexed_count = 0

        logger.info(f"Vectorizing {len(valid_products)} images...")

        for idx, product in enumerate(valid_products):
            try:
                img_path = product['local_path']
                with Image.open(img_path) as img:
                    img = img.convert("RGB")
                    img = img.resize(settings.IMAGE_SIZE, Image.Resampling.LANCZOS)
                    vector = model.encode(img, show_progress_bar=False)
                
                payload = {
                    "name": product.get("name", "Unknown Product"),
                    "price": product.get("price", "N/A"),
                    "image_path": img_path,
                    "url": product.get("image_url", "")
                }
                
                point = PointStruct(
                    id=idx, 
                    vector=vector.tolist(),
                    payload=payload
                )
                batch_points.append(point)
                indexed_count += 1

                if len(batch_points) >= settings.BATCH_SIZE:
                    self.client.upsert(collection_name=settings.COLLECTION_NAME, points=batch_points)
                    batch_points = []

            except Exception as e:
                logger.warning(f"Error processing {product.get('name')}: {e}")
                continue

        if batch_points:
            self.client.upsert(collection_name=settings.COLLECTION_NAME, points=batch_points)
            
        return indexed_count

    def search(self, query: Union[str, Image.Image], limit: int = 3):
        model = model_manager.get_model()
        
        # Check if query is an Image object (from upload) or string
        if isinstance(query, Image.Image):
            img = query.convert("RGB")
            img = img.resize(settings.IMAGE_SIZE, Image.Resampling.LANCZOS)
            query_vector = model.encode(img).tolist()
        else:
            # It's a string
            query_vector = model.encode(query).tolist()

        try:
            response = self.client.query_points(
                collection_name=settings.COLLECTION_NAME,
                query=query_vector,
                limit=limit,
                with_payload=True
            )
            return response.points
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []

qdrant_service = QdrantService()
