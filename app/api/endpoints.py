from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.concurrency import run_in_threadpool
from PIL import Image
import io
import json
from typing import List
import os

from app.core.config import settings
from app.services.qdrant import qdrant_service
from app.services.downloader import process_downloads
from app.schemas.product import SearchResponse, SearchResult, IndexStats
from app.services.job_manager import job_manager, JobStatus, IndexingJob
from app.utils.logger import logger

router = APIRouter()

async def run_indexing_task(products: List[dict]):
    """Background task for processing data"""
    job_manager.start_job()
    logger.info(f"Starting background indexing execution for {len(products)} items")
    
    try:
        # Step 1: Download (IO Bound - safe for async loop)
        job_manager.update_progress("Downloading missing images...")
        products, download_count = await process_downloads(products)
        
        # Step 2: Index (CPU Bound - MUST run in threadpool)
        job_manager.update_progress("Vectorizing and Indexing...")
        logger.info("Starting batch upsert to Qdrant...")
        
        # run_in_threadpool moves this blocking call off the main event loop
        # ensuring the API remains responsive for searches during indexing
        indexed_count = await run_in_threadpool(qdrant_service.upsert_products, products)
        
        job_manager.complete_job({
            "total_scanned": len(products),
            "new_downloads": download_count,
            "indexed_count": indexed_count
        })
        logger.info(f"Indexing job finished. Indexed: {indexed_count}")
        
    except Exception as e:
        logger.error(f"Indexing job failed: {e}", exc_info=True)
        job_manager.fail_job(str(e))

@router.get("/search", response_model=SearchResponse)
async def search_text(q: str, limit: int = 3):
    """
    Search for products using text query.
    """
    hits = qdrant_service.search(q, limit=limit)
    
    results = []
    for hit in hits:
        results.append(SearchResult(
            id=hit.id,
            name=hit.payload.get("name", "Unknown"),
            price=str(hit.payload.get("price", "N/A")),
            score=hit.score,
            image_url=hit.payload.get("url")
        ))
        
    return SearchResponse(query=q, type="text", results=results)

@router.post("/search/image", response_model=SearchResponse)
async def search_image(file: UploadFile = File(...), limit: int = 3):
    """
    Search for products by uploading an image.
    """
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    try:
        contents = await file.read()
        image = Image.open(io.BytesIO(contents))
        
        hits = qdrant_service.search(image, limit=limit)
        
        results = []
        for hit in hits:
            results.append(SearchResult(
                id=hit.id,
                name=hit.payload.get("name", "Unknown"),
                price=str(hit.payload.get("price", "N/A")),
                score=hit.score,
                image_url=hit.payload.get("url")
            ))
            
        return SearchResponse(query=file.filename, type="image", results=results)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/index", status_code=202)
async def trigger_indexing(background_tasks: BackgroundTasks):
    """
    Trigger the indexing process in background.
    """
    current_status = job_manager.get_status()
    if current_status.status == JobStatus.RUNNING:
        raise HTTPException(status_code=409, detail="Indexing already in progress")

    # 1. Load Data (Validating file existence synchronously is fine)
    if not os.path.exists(settings.JSON_FILE):
        logger.error(f"Data file not found: {settings.JSON_FILE}")
        raise HTTPException(status_code=404, detail="Data file not found")
        
    try:
        # Loading huge JSON might block, but usually acceptable for <100MB
        # Ideally using a stream parser like ijson for GB-sized files
        with open(settings.JSON_FILE, 'r', encoding='utf-8') as f:
            raw_data = json.load(f)
    except Exception as e:
        logger.error(f"Failed to load JSON: {e}")
        raise HTTPException(status_code=500, detail="Invalid JSON file")

    # Convert columnar JSON to list
    products = []
    if 'image' in raw_data:
        for idx, img_url in raw_data['image'].items():
            products.append({
                'name': raw_data.get('name', {}).get(idx),
                'price': raw_data.get('price', {}).get(idx),
                'image_url': img_url,
                'source_url': raw_data.get('url', {}).get(idx)
            })
    else:
        products = raw_data if isinstance(raw_data, list) else []

    if not products:
        raise HTTPException(status_code=400, detail="No products found in data file")

    # Trigger Background Task
    background_tasks.add_task(run_indexing_task, products)
    
    return {"message": "Indexing started", "status_endpoint": "/api/v1/index/status"}

@router.get("/index/status", response_model=IndexingJob)
async def get_indexing_status():
    """
    Get the status of the current or last indexing job.
    """
    return job_manager.get_status()
