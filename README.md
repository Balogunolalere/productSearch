# ⚡ Product Search Engine: The "Recall-o-Matic" 3000 ⚡

*> "Because Ctrl+F is so 2005"*

Welcome, Traveler! 🧙‍♂️ 
You have stumbled upon a **High-Performance Hybrid Search Engine** built for speed, accuracy, and pure Pythonic joy. 

This isn't just a search bar; it's a multi-dimensional warp drive through vector space! 🌌

---

## 🎮 The "Choose Your Adventure" Setup Guide

### Level 1: Equip Your Gear 🛠️
Before we raid the dungeon, you need the right loot in your inventory.

**Prerequisites:**
- 🐍 Python 3.10+
- 🦾 A CPU (GPU is bonus, but we are *FastEmbed* optimized!)

**Quest 1: Install the Magic Spells (Dependencies)**
```bash
# Summon the UV package manager (optional but recommended)
pip install uv 

# Cast the installation spell
uv sync 
# OR old school:
pip install -r requirements.txt
```

### Level 2: The Awakening 🕯️
Wake the sleeping giant (The API Server).

```bash
# Ignite the engines
uv run main.py
# OR
python main.py
```
*Look for the "Application startup complete" signal on port `8000`.*

---

## 🕹️ Interactive Control Panel

Once the server is running, warp to **The Dashboard**:
👉 [http://localhost:8000/docs](http://localhost:8000/docs)

### 🧪 Mission 1: The Great Indexing (Do this first!)
The brain is empty. We need to feed it data.

1.  Locate `POST /api/v1/index`
2.  Click **Try it out** -> **Execute**
3.  Watch the logs fly! 💸
    *   *System is streaming JSON...*
    *   *Downloading images in Async Batches...*
    *   *Vectorizing with quantization...*
    *   *Upserting to Qdrant...*

### 🧪 Mission 2: The Hybrid Hunt
Now for the fun part.

**Option A: The Telepath (Text Search)**
*   Go to `GET /api/v1/search`
*   Query: `"Red Running Shoes"`
*   *Observation:* The system uses `BAAI/bge-small-en` to understand semantic meaning, not just keywords!

**Option B: The Doppelgänger (Image Search)**
*   Go to `POST /api/v1/search/image`
*   Upload a photo of a sneaker.
*   *Observation:* The system uses `CLIP` to find visually similar items in the database.

---

## 🧠 Under the Hood (For the Wizards)

This project implements a **Next-Gen Production Architecture**:

```mermaid
graph TD
    User[👽 User] -->|Search Request| API[⚡ FastAPI Node]
    
    subgraph " The Brain 🧠 "
        API -->|Dispatch| ThreadPool[🧵 ThreadPool Executor]
        ThreadPool -->|Text| BERT[🔡 BAAE/FastEmbed Model]
        ThreadPool -->|Image| CLIP[🖼️ CLIP Vision Model]
    end
    
    subgraph " The Vault 🏦 "
        BERT -->|Vector 384d| Qdrant[(🦾 Qdrant DB)]
        CLIP -->|Vector 512d| Qdrant
    end
    
    subgraph " The Factory 🏭 "
        Indexer[🌊 Streaming Indexer] -->|Async DL| Internet((☁️ Web))
        Indexer -->|Batch| ThreadPool
    end
```

### ✨ Shiny Features
*   **🧩 Hybrid Named Vectors**: We store text meaning AND visual style separately in the same point.
*   **🏎️ Non-Blocking Inference**: Heavy ML tasks run in a threadpool so the API never lags.
*   **📉 CPU Quantization**: Uses `FastEmbed` to run decent LLM-class embeddings without melting your laptop.
*   **🌊 Reactive Indexing**: Streams data line-by-line. Index 10GB of data on a machine with 512MB RAM? *Yes we can.*

---

## 📜 The Scrolls of Wisdom (Logs)
Check your terminal for colorful logs.
- 🟢 **INFO**: Things are going well.
- 🟡 **WARNING**: We skipped a bad image (or strict schema migration occurred).
- 🔴 **ERROR**: Something exploded (probably a timeout).

---
*Built with 💖, Caffeine, and Fast Vectors.*
