import httpx
from bs4 import BeautifulSoup
import json
import time

OUTPUT_FILE = 'jumia_products.json'
BASE_URL = "https://www.jumia.com.ng/groceries/"
MAX_PAGES = 50  # Limiting to 5 pages for preview

def scrape():
    all_products = []
    
    with httpx.Client(follow_redirects=True, timeout=60.0) as client:
        for page in range(1, MAX_PAGES + 1):
            url = f"{BASE_URL}?page={page}"
            print(f"Scraping page {page}: {url}...", end="", flush=True)
            
            try:
                resp = client.get(url)
                if resp.status_code != 200:
                    print(f" Failed with {resp.status_code}")
                    break
                
                soup = BeautifulSoup(resp.text, 'html.parser')
                
                # User requested to target a specific container class
                container = soup.find('div', class_='-phs -pvxs row _no-g _4cl-3cm-shs')
                if container:
                    articles = container.find_all('article', class_='prd')
                else:
                    articles = []
                
                if not articles:
                    print(" No products found in target container. Stopping.")
                    break
                
                print(f" Found {len(articles)} products.")
                
                for art in articles:
                    try:
                        link_tag = art.find('a', class_='core')
                        if not link_tag: continue
                        
                        href = link_tag.get('href')
                        if href and not href.startswith('http'):
                            href = "https://www.jumia.com.ng" + href
                            
                        name_tag = link_tag.find('h3', class_='name')
                        name = name_tag.get_text(strip=True) if name_tag else "Unknown"
                        
                        # Price
                        price_tag = link_tag.find('div', class_='prc')
                        price = price_tag.get_text(strip=True) if price_tag else "0"
                        
                        # Image
                        # Use data-src if available (lazy loading), else src
                        img_tag = link_tag.find('img', class_='img')
                        img_url = ""
                        if img_tag:
                            img_url = img_tag.get('data-src') or img_tag.get('src') or ""
                        
                        all_products.append({
                            'name': name,
                            'price': price,
                            'url': href,
                            'image': img_url
                        })
                        
                    except Exception as e:
                        continue
                
                time.sleep(1) # Be polite
                
            except Exception as e:
                print(f" Error: {e}")
                break
    
    # Transform to column format
    print(f"\nTotal products scraped: {len(all_products)}")
    
    formatted_data = {
        'image': {},
        'name': {},
        'price': {},
        'url': {}
    }
    
    for idx, item in enumerate(all_products):
        idx_str = str(idx)
        formatted_data['image'][idx_str] = item['image']
        formatted_data['name'][idx_str] = item['name']
        formatted_data['price'][idx_str] = item['price']
        formatted_data['url'][idx_str] = item['url']
        
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(formatted_data, f, indent=4)
    
    print(f"Saved to {OUTPUT_FILE}")

if __name__ == "__main__":
    scrape()
