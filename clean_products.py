# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "httpx",
#     "tqdm",
# ]
# ///

import json
import asyncio
import httpx
from tqdm import tqdm

INPUT_FILE = 'jumia_products.json'
OUTPUT_FILE = 'jumia_products_cleaned.json'
INVALID_FILE = 'invalid_links.json'
CONCURRENCY = 10 # Reduced to be safer
RETRIES = 3
TIMEOUT = 15.0

async def check_url(client, idx, url, progress):
    valid = False
    reason = "Unknown"
    
    # Clean the URL - remove newlines if present
    if url:
        clean_url = url.replace('\n', '').strip()
    else:
        clean_url = ""
        reason = "Empty URL"

    if clean_url:
        for attempt in range(RETRIES):
            try:
                # Using HEAD request first
                response = await client.head(clean_url, timeout=TIMEOUT, follow_redirects=True)
                
                if response.status_code == 200:
                    valid = True
                    break
                elif response.status_code == 429: # Rate limit
                    wait_time = int(response.headers.get("Retry-After", 2 ** (attempt + 1)))
                    # Cap wait time
                    wait_time = min(wait_time, 10)
                    await asyncio.sleep(wait_time)
                    reason = f"429 Rate Limit (Last Attempt)"
                    continue
                elif response.status_code >= 500: # Server error
                    await asyncio.sleep(2 ** attempt)
                    reason = f"{response.status_code} Server Error (Last Attempt)"
                    continue
                elif response.status_code == 405: # Method Not Allowed
                    # Fallback to GET
                    response = await client.get(clean_url, timeout=TIMEOUT, follow_redirects=True)
                    if response.status_code == 200:
                        valid = True
                        break
                    else:
                        reason = f"GET fallback failed with {response.status_code}"
                else:
                    # 404 and other client errors are permanent failures
                    reason = f"{response.status_code} Client Error"
                    break

            except (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.ConnectError) as e:
                # Network issues - wait and retry
                reason = f"Network Error: {type(e).__name__}"
                if attempt < RETRIES - 1:
                    await asyncio.sleep(2 ** attempt)
                continue
            except Exception as e:
                # Other errors (SSL, etc)
                reason = f"Error: {str(e)}"
                break
    
    progress.update(1)
    # Return tuple: (original_index, is_valid, url, failure_reason)
    return (idx, valid, url, reason)

async def main():
    print(f"Reading {INPUT_FILE}...")
    try:
        with open(INPUT_FILE, 'r') as f:
            data = json.load(f)
    except FileNotFoundError:
        print("File not found.")
        return

    # Check structure
    if not all(k in data for k in ['image', 'name', 'price', 'url']):
        print("Invalid JSON structure.")
        return

    keys = sorted(data['image'].keys(), key=lambda x: int(x))
    total_items = len(keys)
    print(f"Total items to process: {total_items}")

    # Configure Limits for httpx
    limits = httpx.Limits(max_keepalive_connections=CONCURRENCY, max_connections=CONCURRENCY)
    
    print("Verifying image URLs...")
    async with httpx.AsyncClient(limits=limits) as client:
        with tqdm(total=total_items) as pbar:
            sem = asyncio.Semaphore(CONCURRENCY)
            
            async def protected_check(idx, url):
                async with sem:
                    return await check_url(client, idx, url, pbar)

            # Create coroutines
            aws = [protected_check(k, data['image'][k]) for k in keys]
            
            # Run
            results = await asyncio.gather(*aws)
            
    valid_results = [r for r in results if r[1]]
    invalid_results = [r for r in results if not r[1]]
    
    print(f"\nValid items found: {len(valid_results)}")
    print(f"Removed: {len(invalid_results)}")

    print(f"Saving invalid links to {INVALID_FILE}...")
    with open(INVALID_FILE, 'w') as f:
        # Create a report format
        report = [{'id': r[0], 'url': r[2], 'reason': r[3]} for r in invalid_results]
        json.dump(report, f, indent=4)

    # Rebuild data structure with new sequential indices
    cleaned_data = {
        'image': {},
        'name': {},
        'price': {},
        'url': {}
    }

    print("Rebuilding dataset...")
    for new_idx_int, r in enumerate(valid_results):
        old_idx_str = r[0] # r is (idx, valid, url, reason)
        new_idx_str = str(new_idx_int)
        
        # We need to clean the image URL newline issue in the final dataset too
        original_img = data['image'][old_idx_str]
        clean_img = original_img.replace('\n', '').strip() if original_img else ""
        
        cleaned_data['image'][new_idx_str] = clean_img
        cleaned_data['name'][new_idx_str] = data['name'][old_idx_str]
        cleaned_data['price'][new_idx_str] = data['price'][old_idx_str]
        cleaned_data['url'][new_idx_str] = data['url'][old_idx_str]

    print(f"Saving to {OUTPUT_FILE}...")
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(cleaned_data, f, indent=4)
    print("Done!")

if __name__ == "__main__":
    asyncio.run(main())
