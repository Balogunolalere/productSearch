import os
import aiohttp
import asyncio
import re
from tqdm import tqdm
from typing import List, Tuple
from app.core.config import settings

def sanitize_filename(name: str) -> str:
    """
    Sanitizes the product name to be safe for filenames.
    """
    if not name:
        return "unknown_product"
    s = re.sub(r'[^\w\-_]', '_', str(name))
    s = re.sub(r'_+', '_', s)
    return s.strip('_')

from app.utils.logger import logger

async def download_image(session: aiohttp.ClientSession, url: str, path: str) -> bool:
    try:
        async with session.get(url, timeout=10) as response:
            if response.status == 200:
                content = await response.read()
                # Use standard IO for file writing as it's typically fast enough for this batch size
                # or could wrap in run_in_executor if blocking is an issue, but for simple script migration this is fine.
                with open(path, 'wb') as f:
                    f.write(content)
                return True
            logger.warning(f"Download failed {response.status}: {url}")
            return False
    except Exception as e:
        logger.warning(f"Error downloading {url}: {e}")
        return False

async def process_downloads(products: List[dict]) -> Tuple[List[dict], int]:
    if not os.path.exists(settings.IMAGE_DIR):
        os.makedirs(settings.IMAGE_DIR)

    to_download = []
    
    for idx, product in enumerate(products):
        img_url = product.get('image_url')
        if not img_url:
            continue
        
        product_name = product.get('name', f'prod_{idx}')
        safe_name = sanitize_filename(product_name)
        
        if len(safe_name) > 100:
             # Ensure we don't cut in the middle of a multi-byte character if any
            safe_name = safe_name[:100]

        ext = "jpg"
        if img_url.lower().endswith(".png"):
            ext = "png"
            
        filename = f"{safe_name}_{idx}.{ext}"
        filepath = os.path.join(settings.IMAGE_DIR, filename)
        
        product['local_path'] = filepath
        
        if not os.path.exists(filepath):
            to_download.append((img_url, filepath))

    if to_download:
        logger.info(f"Downloading {len(to_download)} new images...")
        async with aiohttp.ClientSession() as session:
            # tqdm is nice for CLI, but for background tasks logging is better
            # We'll log every 10% or so in a real app, here checking chunks
            for i in range(0, len(to_download), settings.BATCH_SIZE):
                chunk = to_download[i:i + settings.BATCH_SIZE]
                tasks = [download_image(session, url, path) for url, path in chunk]
                await asyncio.gather(*tasks)
    else:
        logger.info("No new images to download.")
    
    return products, len(to_download)
