import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "Product Search Engine"
    API_V1_STR: str = "/api/v1"
    
    # Data paths
    BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    JSON_FILE: str = os.path.join(BASE_DIR, 'jumia_products.json')
    IMAGE_DIR: str = os.path.join(BASE_DIR, 'product_images')
    DB_PATH: str = os.path.join(BASE_DIR, 'local_qdrant_db')
    
    # Qdrant Settings
    COLLECTION_NAME: str = 'products'
    
    # Model Settings
    # Image Model (CLIP)
    MODEL_NAME: str = 'clip-ViT-B-32'
    VECTOR_SIZE: int = 512
    
    # Text Model (FastEmbed - CPU Optimized)
    TEXT_MODEL_NAME: str = 'BAAI/bge-small-en-v1.5'
    TEXT_VECTOR_SIZE: int = 384
    
    # Processing
    BATCH_SIZE: int = 50
    IMAGE_SIZE: tuple = (224, 224)

    class Config:
        case_sensitive = True

settings = Settings()
