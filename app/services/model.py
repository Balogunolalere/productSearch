from sentence_transformers import SentenceTransformer
from app.core.config import settings

class ModelManager:
    _model = None

    @classmethod
    def get_model(cls) -> SentenceTransformer:
        if cls._model is None:
            print(f"Loading model: {settings.MODEL_NAME} (Device: {settings.DEVICE})")
            cls._model = SentenceTransformer(settings.MODEL_NAME, device=settings.DEVICE)
        return cls._model

    @classmethod
    def get_vector_size(cls) -> int:
        model = cls.get_model()
        d = model.get_sentence_embedding_dimension()
        return d if d is not None else settings.VECTOR_SIZE

model_manager = ModelManager()
