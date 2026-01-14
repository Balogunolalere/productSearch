from sentence_transformers import SentenceTransformer
from fastembed import TextEmbedding
from app.core.config import settings
from app.utils.logger import logger

class ModelManager:
    _img_model = None
    _text_model = None

    @classmethod
    def get_image_model(cls) -> SentenceTransformer:
        if cls._img_model is None:
            logger.info(f"Loading Image Model: {settings.MODEL_NAME}")
            # DeviceMap automatically handles CPU/GPU in newer versions, or explictly specified 
            cls._img_model = SentenceTransformer(settings.MODEL_NAME)
        return cls._img_model

    @classmethod
    def get_text_model(cls) -> TextEmbedding:
        if cls._text_model is None:
            logger.info(f"Loading Text Model: {settings.TEXT_MODEL_NAME} (FastEmbed/Quantized)")
            # FastEmbed models are usually quantized and optimized for CPU by default
            cls._text_model = TextEmbedding(model_name=settings.TEXT_MODEL_NAME)
        return cls._text_model

model_manager = ModelManager()
