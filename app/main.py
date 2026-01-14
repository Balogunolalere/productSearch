from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.api import endpoints
from app.core.config import settings
from app.services.model import model_manager
from app.services.qdrant import qdrant_service

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Load model and init DB
    print("Startup: Initializing resources...")
    model_manager.get_model()  # Preload model
    qdrant_service.init_collection() # Ensure DB exists
    yield
    # Shutdown
    print("Shutdown: Cleaning up...")

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan
)

app.include_router(endpoints.router, prefix=settings.API_V1_STR)

@app.get("/")
def root():
    return {"message": "Welcome to the Product Search Engine API", "docs": "/docs"}
