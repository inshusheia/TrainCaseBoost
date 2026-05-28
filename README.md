# Baidu Reverse Image Search Spider

A Python-based web scraper that uses Baidu's image search to find similar images from local image files.

## Features

- **Dual Engine Architecture**
  - Primary: Reverse-engineered API (faster)
  - Fallback: Selenium browser automation (more stable)

- **Batch Processing**
  - Auto-scan `source_images` folder
  - Resume capability with progress tracking
  - Auto-move processed source files

- **Smart Deduplication**
  - URL-based deduplication using MD5 hashing
  - Content-based deduplication using file hashing

- **Anti-Detection Measures**
  - Random request intervals
  - Long rest period every 10 images (30-60 seconds)
  - Browser automation stealth mode

## Project Structure

```
baidu_reverse_image_search/
├── main.py                    # Main program
├── engine/                     # Search engine modules
│   ├── __init__.py
│   ├── baidu_api.py           # API engine (currently disabled)
│   └── baidu_selenium.py      # Selenium engine (fallback)
├── utils/                      # Utility modules
│   ├── __init__.py
│   ├── queue_manager.py       # Queue management
│   └── deduplicator.py        # Deduplication
├── source_images/             # Source images folder (place images to search here)
│   └── .gitkeep
├── processed/                 # Processed source images
│   └── .gitkeep
├── results/                   # Crawled results
│   └── .gitkeep
├── progress.json              # Progress tracking
├── dedup_cache.json           # Deduplication cache
├── requirements.txt
├── .gitignore
└── README.md
```

## Installation

### Prerequisites

- Python 3.8+
- Chrome browser
- ChromeDriver (matching your Chrome version)

### Install Dependencies

```bash
pip install -r requirements.txt
```

### ChromeDriver Setup

1. Check your Chrome version: `chrome://settings/help`
2. Download matching ChromeDriver from: https://chromedriver.chromium.org/downloads
3. Add chromedriver to your system PATH

## Usage

### 1. Prepare Source Images

Place images you want to search in the `source_images/` folder:

```bash
source_images/
├── image1.jpg
├── image2.png
└── ...
```

### 2. Run the Spider

```bash
python main.py
```

### 3. Check Results

Similar images will be saved in the `results/` directory:

```bash
results/
├── image1/
│   ├── 0001_image1.jpg
│   ├── 0002_image1.jpg
│   └── ... (up to 100 images per source)
└── image2/
    └── ...
```

## Configuration

Edit `main.py` to customize settings:

```python
spider = ReverseImageSpider(
    max_results=100,   # Maximum similar images per source
    max_workers=3,     # Concurrent downloads
)
```

## Notes

1. **Supported Formats**: `.jpg`, `.jpeg`, `.png`
2. **Rate Limiting**: Built-in delays to avoid IP blocking
3. **Resume Capability**: Press `Ctrl+C` to interrupt, re-run to skip processed images
4. **Clear Cache**: Delete `progress.json` and `dedup_cache.json` to re-crawl

## Disclaimer

This tool is for educational purposes only. Please respect Baidu's Terms of Service and use responsibly.

## License

MIT License
# TrainCaseBoost
