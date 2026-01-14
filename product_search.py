import os
import json
import asyncio
import aiohttp
import re
from PIL import Image
from typing import List, Union
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sentence_transformers import SentenceTransformer
from tqdm import tqdm
import torch

# Configuration
JSON_FILE = 'jumia_products.json'
IMAGE_DIR = 'product_images'
DB_PATH = './local_qdrant_db'
COLLECTION_NAME = 'products'
MODEL_NAME = 'clip-ViT-B-32'
BATCH_SIZE = 50
IMAGE_SIZE = (224, 224)
DEVICE = "cpu"  # Explicitly set for CPU optimization

async def download_image(session: aiohttp.ClientSession, url: str, path: str) -> bool:
    """
    Downloads a single image to the specified path asynchronously.
    """
    try:
        async with session.get(url, timeout=10) as response:
            if response.status == 200:
                content = await response.read()
                # Verify it's an image
                with open(path, 'wb') as f:
                    f.write(content)
                return True
            else:
                return False
    except Exception:
        return False

def sanitize_filename(name: str) -> str:
    """
    Sanitizes the product name to be safe for filenames.
    Replaces non-alphanumeric characters with underscores.
    """
    if not name:
        return "unknown_product"
    # Replace anything that isn't alphanumeric, dash, or underscore with an underscore
    s = re.sub(r'[^\w\-_]', '_', name)
    # Collapse multiple underscores
    s = re.sub(r'_+', '_', s)
    return s.strip('_')

async def download_images(products: List[dict]):
    """
    Downloads images for all products in batches of BATCH_SIZE using asyncio.
    """
    if not os.path.exists(IMAGE_DIR):
        os.makedirs(IMAGE_DIR)

    # Identify needed downloads
    to_download = []
    
    print(f"Scanning {len(products)} products for image URLs...")
    for idx, product in enumerate(products):
        img_url = product.get('image_url')
        if not img_url:
            continue
        
        # Generate a safe local filename based on the product name.
        product_name = product.get('name', f'prod_{idx}')
        safe_name = sanitize_filename(str(product_name))
        
        # Truncate strictly to avoid filesystem errors (max 255 usually, keeping it lower to be safe)
        if len(safe_name) > 100:
            safe_name = safe_name[:100]

        ext = "jpg" # Defaulting to jpg, PIL will handle format detection on load
        if img_url.lower().endswith(".png"):
            ext = "png"
            
        # Append idx to ensure uniqueness even if names are identical
        filename = f"{safe_name}_{idx}.{ext}"
        filepath = os.path.join(IMAGE_DIR, filename)
        
        # Determine strict local path
        product['local_path'] = os.path.abspath(filepath)
        
        if not os.path.exists(filepath):
            to_download.append((img_url, filepath))

    if not to_download:
        print("All images are already downloaded or no URLs found.")
        return

    print(f"Downloading {len(to_download)} new images in batches of {BATCH_SIZE}...")
    
    async with aiohttp.ClientSession() as session:
        # Process in chunks to avoid overwhelming the connection
        for i in tqdm(range(0, len(to_download), BATCH_SIZE), desc="Downloading Batches"):
            chunk = to_download[i:i + BATCH_SIZE]
            tasks = [download_image(session, url, path) for url, path in chunk]
            await asyncio.gather(*tasks)

def get_qdrant_client():
    """Returns a QdrantClient instance configured for local persistence."""
    return QdrantClient(path=DB_PATH)

def init_collection(vector_size: int):
    """Initializes the Qdrant collection if it does not exist."""
    client = get_qdrant_client()
    collections = client.get_collections().collections
    exists = any(c.name == COLLECTION_NAME for c in collections)
    
    if not exists:
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
        )
        print(f"Created Qdrant collection: {COLLECTION_NAME}")
    else:
        print(f"Qdrant collection {COLLECTION_NAME} already exists.")

def index_products(products: List[dict]):
    """
    Vectorizes images and stores them in Qdrant.
    """
    print(f"\nLoading model: {MODEL_NAME} (Device: {DEVICE})")
    # Initialize the model
    model = SentenceTransformer(MODEL_NAME, device=DEVICE)
    vector_size = model.get_sentence_embedding_dimension()
    
    # Fallback if dimension is not set in config
    if vector_size is None:
        vector_size = 512  # Known dimension for clip-ViT-B-32
    
    # Ensure DB is ready
    init_collection(vector_size)
    client = get_qdrant_client()
    
    points_to_upsert = []
    valid_products = [p for p in products if p.get('local_path') and os.path.exists(p['local_path'])]
    
    print(f"Starting vectorization for {len(valid_products)} images. This may take a while on CPU...")
    
    batch_points = []
    
    for idx, product in enumerate(tqdm(valid_products, desc="Vectorizing")):
        try:
            img_path = product['local_path']
            
            # Open, resize, and convert image
            with Image.open(img_path) as img:
                img = img.convert("RGB")
                img = img.resize(IMAGE_SIZE, Image.Resampling.LANCZOS)
                
                # Create embedding
                vector = model.encode(img, show_progress_bar=False)
                
            # Prepare payload
            payload = {
                "name": product.get("name", "Unknown Product"),
                "price": product.get("price", "N/A"),
                "image_path": img_path,
                "url": product.get("image_url", "")
            }
            
            point = PointStruct(
                id=idx, # Simple integer ID
                vector=vector.tolist(),
                payload=payload
            )
            batch_points.append(point)

            # Upsert in chunks to keep memory usage low
            if len(batch_points) >= BATCH_SIZE:
                client.upsert(collection_name=COLLECTION_NAME, points=batch_points)
                batch_points = []

        except Exception as e:
            # Skip corrupted images
            continue

    # Upsert remaining
    if batch_points:
        client.upsert(collection_name=COLLECTION_NAME, points=batch_points)
        
    print("Indexing complete.")

def search(query: Union[str, os.PathLike]):
    """
    Searches for the top 3 matches for a given text or image path query.
    """
    client = get_qdrant_client()
    model = SentenceTransformer(MODEL_NAME, device=DEVICE)
    
    query_vector = None
    query_type = "text"

    # Check if input is a valid file path (Image Search)
    if os.path.exists(query) and os.path.isfile(query):
        try:
            with Image.open(query) as img:
                img = img.convert("RGB")
                img = img.resize(IMAGE_SIZE, Image.Resampling.LANCZOS)
                query_vector = model.encode(img).tolist()
                query_type = "image"
        except Exception:
            # Not a valid image, fall back to text
            pass
            
    # If not an image, treat as Text Search
    if query_vector is None:
        # Encode returns numpy array, convert to list
        query_vector = model.encode(query).tolist()

    print(f"\nSearching for '{query}' ({query_type})...")
    
    # Use query_points for qdrant-client v1.x+
    # Returns a QueryResponse object which contains 'points'
    try:
        response = client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector,
            limit=3,
            with_payload=True
        )
        hits = response.points
    except AttributeError:
        # Fallback for older clients if necessary (though we expect v1.x+)
        if hasattr(client, 'search'):
             hits = client.search(
                collection_name=COLLECTION_NAME,
                query_vector=query_vector,
                limit=3
            )
        else:
             raise

    print("\n" + "="*40)
    print(f"TOP 3 RESULTS")
    print("="*40)
    
    if not hits:
        print("No matches found.")
        return

    for i, hit in enumerate(hits, 1):
        name = hit.payload.get("name", "Unknown")
        price = hit.payload.get("price", "N/A")
        score = hit.score
        print(f"{i}. {name}")
        print(f"   Price: {price}")
        print(f"   Score: {score:.4f}")
        print("-" * 40)

def main_cli():
    """Main execution flow."""
    # Check for data file
    if not os.path.exists(JSON_FILE):
        print(f"ERROR: '{JSON_FILE}' not found in current directory.")
        return

    # 1. Load Data
    print(f"Loading data from {JSON_FILE}...")
    with open(JSON_FILE, 'r', encoding='utf-8') as f:
        raw_data = json.load(f)

    # Convert columnar JSON to list of records
    products = []
    # Use keys from 'image' as the source for valid indices
    if 'image' in raw_data:
        for idx, img_url in raw_data['image'].items():
            products.append({
                'name': raw_data.get('name', {}).get(idx),
                'price': raw_data.get('price', {}).get(idx),
                'image_url': img_url,
                'source_url': raw_data.get('url', {}).get(idx)
            })
    else:
        # Fallback if it is already a list (just in case)
        products = raw_data if isinstance(raw_data, list) else []

    print(f"Loaded {len(products)} products.")

    # 2. Download Images (Async)
    asyncio.run(download_images(products))

    # 3. Index Data
    # Only index if DB is empty or user wants to re-index. 
    # For this script we'll just run it, qdrant upsert is idempotent mostly.
    index_products(products)

    # 4. Interactive Search Loop
    while True:
        try:
            q = input("\n[SEARCH] Enter product name OR path to image file (Ctrl+C to quit): ").strip()
            if not q: continue
            if q.lower() in ('exit', 'quit'): break
            
            search(q)
        except KeyboardInterrupt:
            print("\nExiting.")
            break

if __name__ == "__main__":
    main_cli()
