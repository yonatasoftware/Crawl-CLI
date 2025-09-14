# Multi-Strategy Web Crawler

A configurable web crawler CLI built with Crawl4AI that supports multiple crawling strategies and storage backends.

## Features

### 🕷️ Crawling Strategies
- **BFS (Breadth-First Search)**: Explores all pages at current depth before going deeper
- **DFS (Depth-First Search)**: Follows links as deep as possible before backtracking  
- **BEST (Best-First Search)**: Uses scoring to prioritize which links to follow

### 💾 Storage Backends
- **Local Files**: Save to local filesystem with dynamic URL-based folder organization
- **AWS S3**: Store results directly in S3 buckets with proper organization
- **Google Cloud Storage**: Store results in GCS buckets
- **SQLite Database**: Structured storage with full-text search capabilities

### 🗂️ Dynamic Folder Organization
- **URL-based categorization**: Automatically organizes content based on URL structure
- **Smart path extraction**: Creates folders matching website hierarchy
- **External domain handling**: Separates external links into organized subfolders

### 🔄 Incremental Saving (NEW)
- **Memory Efficient**: Pages saved immediately as discovered, not accumulated in memory
- **Crash Resistant**: Already-processed pages preserved if crawl fails
- **Real-time Progress**: See results immediately while crawling continues
- **Large Scale Ready**: Handle massive crawls without memory issues
- **Early Visibility**: Review content while crawling is still ongoing

## Installation

### Using UV (Recommended)
```bash
# Basic installation
uv add crawl-small

# With S3 support
uv add crawl-small[s3]

# With all optional dependencies
uv add crawl-small[all]
```

### Using pip
```bash
# Basic installation
pip install -e .

# With S3 support  
pip install -e .[s3]
```

## Usage

### Basic Commands

```bash
# Simple crawl with defaults (BFS, depth=1, max-files=100)
# Uses incremental saving by default
python cli.py https://example.com

# Specify depth and max files
python cli.py https://example.com --depth 3 --max-files 15

# Use different strategy
python cli.py https://example.com --depth 2 --max-files 10 --strategy dfs

# Include external domains
python cli.py https://example.com --depth 1 --max-files 5 --include-external
```

### 🔄 Incremental vs Batch Saving

**Incremental Saving (Default - Recommended)**
```bash
# Pages saved immediately as discovered (default behavior)
python cli.py https://example.com --depth 2 --max-files 50

# Real-time progress messages:
# 💾 Saved page 1: https://example.com -> home/001_Homepage.md
# 💾 Saved page 2: https://example.com/about -> about/001_About-Us.md
# ✅ Incremental crawl completed - all pages saved in real-time
```

**Traditional Batch Saving (Legacy)**
```bash
# Save all pages at the end (legacy behavior)
python cli.py https://example.com --depth 2 --max-files 50 --batch-save

# All pages held in memory until crawl completes, then saved
```

**Key Benefits of Incremental Saving:**
- ✅ **Memory efficient**: Constant memory usage vs. linear growth
- ✅ **Crash resistant**: Partial results preserved on failures
- ✅ **Large scale ready**: Can handle unlimited page counts
- ✅ **Real-time feedback**: See progress and results immediately
- ✅ **Early review**: Examine content while crawling continues

### Storage Options

#### Local File Storage (Default)
```bash
# Default ./downloads folder
python cli.py https://example.com

# Custom local directory
python cli.py https://example.com --storage-root /path/to/results

# Don't save results
python cli.py https://example.com --no-save
```

#### AWS S3 Storage
```bash
# Store in S3 bucket
python cli.py https://example.com --storage-root s3://my-bucket/crawl-results

# Set AWS credentials via environment variables
export AWS_ACCESS_KEY_ID=your_access_key
export AWS_SECRET_ACCESS_KEY=your_secret_key
export AWS_DEFAULT_REGION=us-east-1
```

#### Google Cloud Storage
```bash
# Store in GCS bucket
python cli.py https://example.com --storage-root gs://my-bucket/crawl-results

# Set GCS credentials via environment variable
export GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account.json
```

#### SQLite Database Storage
```bash
# Store in SQLite database
python cli.py https://example.com --storage-root db://results.sqlite

# Use absolute path
python cli.py https://example.com --storage-root db:///full/path/to/database.db
```

### Session Management

```bash
# List all stored sessions
python cli.py --list-sessions

# List sessions in specific storage
python cli.py --list-sessions --storage-root s3://my-bucket/crawls
python cli.py --list-sessions --storage-root db://results.sqlite
```

### Advanced Examples

```bash
# Deep DFS crawl with S3 storage
uv run crawl-small https://docs.python.org 4 20 \
  --strategy dfs \
  --storage s3://python-docs-crawl/results \
  --include-external

# Quick BFS with database storage
uv run crawl-small https://news.ycombinator.com 2 5 \
  --strategy bfs \
  --storage db://news_crawl.sqlite

# Verbose crawl with custom local storage
uv run crawl-small https://github.com/microsoft/vscode 1 3 \
  --strategy best \
  --storage ./github_crawls \
  --verbose
```

## Storage Backend Details

### Local File Storage

Results are organized in timestamped directories with dynamic URL-based folder structure:
```
Downloads/
└── bfs_example_com_20250908_143022/
    ├── README.md              # Session overview with statistics
    ├── home/                  # Main/root pages
    │   └── 001_Homepage.md
    ├── blog/                  # Blog posts (from /blog/ URLs)
    │   ├── 2024/
    │   │   └── 001_First-Post.md
    │   └── 002_Recent-Post.md
    ├── docs/                  # Documentation (from /docs/ URLs)
    │   └── api/
    │       └── 001_API-Reference.md
    ├── external/              # External domains
    │   └── github_com/
    │       └── 001_GitHub-Repo.md
    └── metadata/              # Session metadata
        ├── session_metadata.json
        ├── session_summary.json
        └── session_overview.txt
```

The folder structure automatically mirrors the website's URL hierarchy:
- `/blog/2024/my-post` → `blog/2024/001_my-post.md`
- `/docs/api/reference` → `docs/api/001_reference.md`
- `https://github.com/repo` → `external/github_com/001_repo.md`

### S3 Storage

Results are stored with the same structure in S3:
```
s3://bucket/prefix/
└── bfs_example_com_20250908_143022/
    ├── metadata.json
    ├── page_001.md
    ├── page_002.md
    └── summary.json
```

### Database Storage

Results are stored in normalized tables:
- `sessions`: Crawl session metadata
- `pages`: Individual page content and metadata

Query examples:
```sql
-- List all sessions
SELECT * FROM sessions ORDER BY timestamp DESC;

-- Get pages from specific session
SELECT * FROM pages WHERE session_id = 'bfs_example_com_20250908_143022';

-- Search page content
SELECT * FROM pages WHERE content LIKE '%keyword%';
```

## Environment Variables

### AWS S3 Configuration
- `AWS_ACCESS_KEY_ID`: Your AWS access key
- `AWS_SECRET_ACCESS_KEY`: Your AWS secret key  
- `AWS_DEFAULT_REGION`: AWS region (default: us-east-1)

## CLI Reference

```
usage: cli.py [-h] [--depth DEPTH] [--max-files MAX_FILES] [--unlimited]
              [--timeout TIMEOUT] [--storage-root STORAGE_ROOT] 
              [--strategy {bfs,dfs,best}] [--include-external] [--no-save]
              [--batch-save] [--list-sessions] [--verbose] [--use-markdown]
              [--use-llm] [--llm-provider {openai,anthropic,groq,ollama}]
              [--llm-model LLM_MODEL] [--llm-api-key LLM_API_KEY]
              [--llm-prompt LLM_PROMPT]
              [url]

Multi-Strategy Web Crawler using Crawl4AI

positional arguments:
  url                   Starting/root URL to crawl

options:
  -h, --help            show this help message and exit
  --depth DEPTH         How many link levels to traverse (default: 1)
  --max-files MAX_FILES Cap on number of files to download (default: 100)
  --unlimited           Allow unlimited crawling - ignore max-files limit
  --timeout TIMEOUT     Maximum crawl time in seconds (default: 120s limited, 600s unlimited)
  --storage-root STORAGE_ROOT
                        fs path or s3:// or gs:// (default: ./downloads)
  --strategy {bfs,dfs,best}
                        Crawling strategy to use (default: bfs)
  --include-external    Include external domains (default: False)
  --no-save             Don't save results
  --batch-save          Use traditional batch saving instead of incremental (default: False)
  --list-sessions       List all stored crawl sessions and exit
  --verbose, -v         Show strategy information
  --use-markdown        Use DefaultMarkdownGenerator for single page extraction
  --use-llm             Use LLM-based extraction for intelligent content analysis
  --llm-provider {openai,anthropic,groq,ollama}
                        LLM provider to use (default: openai)
  --llm-model LLM_MODEL LLM model to use (default: gpt-3.5-turbo)
  --llm-api-key LLM_API_KEY
                        API key for LLM provider (or set via env var)
  --llm-prompt LLM_PROMPT
                        Custom extraction prompt for LLM
```

## Examples by Use Case

### Website Documentation Crawling
```bash
# Comprehensive documentation crawl with incremental saving
python cli.py https://docs.python.org --depth 3 --max-files 50 \
  --strategy bfs \
  --storage-root ./python_docs \
  --verbose

# Output shows real-time progress:
# 💾 Saved page 1: https://docs.python.org -> home/001_Python-Documentation.md
# 💾 Saved page 2: https://docs.python.org/3/tutorial -> tutorial/001_Tutorial.md
# ✅ Incremental crawl completed - all pages saved in real-time
```

### Large Scale Crawling with Memory Safety
```bash
# Large crawl that would exhaust memory with batch saving
python cli.py https://example.com --depth 5 --unlimited \
  --timeout 3600 \
  --storage-root ./large_crawl

# Incremental saving handles thousands of pages without memory issues
# Each page saved immediately, progress visible in real-time
```

### News Site Monitoring with Database Storage
```bash
# Quick news headlines with incremental database saves
python cli.py https://news.ycombinator.com --depth 1 --max-files 10 \
  --strategy best \
  --storage-root db://news_monitoring.sqlite

# Pages saved to database immediately as discovered
```

### Research Data Collection with S3 Backup
```bash
# Academic site crawling with incremental S3 storage
python cli.py https://arxiv.org --depth 2 --max-files 25 \
  --strategy dfs \
  --storage-root s3://research-data/arxiv-crawl \
  --include-external

# Pages uploaded to S3 immediately, no local memory accumulation
```

### LLM-Enhanced Content Extraction
```bash
# Intelligent content extraction with incremental saving
python cli.py https://blog.example.com --use-llm \
  --llm-provider openai --llm-api-key $OPENAI_API_KEY \
  --depth 2 --max-files 20

# Each page processed by LLM and saved immediately
# 📄 Processed with LLM: https://blog.example.com/post1
# 💾 Saved page 1: https://blog.example.com/post1 -> blog/001_Post1.md
```

### Crash-Resistant Long-Running Crawls
```bash
# Long crawl with crash protection via incremental saving
python cli.py https://large-site.com --depth 4 --unlimited \
  --timeout 7200 \  # 2 hours
  --storage-root ./robust_crawl

# If crawl crashes after 1000 pages, those 1000 pages are preserved
# Resume by checking already-saved content and continuing
```

## Error Handling

The crawler includes robust error handling:
- Network timeouts and retries
- Invalid URL detection  
- Storage backend failures (graceful degradation)
- Missing dependencies (clear error messages)

## Technical Implementation

### 🔄 Incremental Saving Architecture

The crawler implements incremental saving through a three-phase approach:

**1. Session Initialization**
```python
# Initialize storage session with metadata
session_id = storage_backend.initialize_session(metadata)
# Creates session directory/structure immediately
# Saves initial metadata with status: 'in_progress'
```

**2. Real-time Page Saving**
```python
# Save each page immediately as it's discovered
for page_number, result in enumerate(crawler_stream):
    storage_backend.save_page_incrementally(
        session_id, result, page_number, base_url
    )
    # Page saved immediately to disk/cloud/database
    # Memory freed immediately after saving
```

**3. Session Finalization**
```python
# Complete session with final metadata and summaries
storage_backend.finalize_session(session_id, total_pages)
# Updates metadata with status: 'completed'
# Generates comprehensive summaries and indices
```

**Memory Usage Comparison:**
- **Batch Saving**: Memory = O(n) where n = total pages
- **Incremental Saving**: Memory = O(1) constant regardless of page count

**Storage Backend Support:**
- ✅ **LocalFileStorage**: Full incremental implementation
- ✅ **S3Storage**: Incremental with immediate cloud uploads
- ✅ **DatabaseStorage**: Real-time database inserts
- ✅ **GCSStorage**: Incremental Google Cloud Storage

## Development

### Running Tests
```bash
python3 test_storage.py      # Test storage backends
python3 test_cli.py          # Test CLI functionality
python3 test_incremental.py  # Test incremental saving specifically
```

### Adding New Storage Backends

Implement the `StorageBackend` abstract class in `storage.py`:
```python
class CustomStorage(StorageBackend):
    def save_results(self, results, metadata):
        # Implementation here
        pass
    
    def list_sessions(self):
        # Implementation here  
        pass
    
    def get_session(self, session_id):
        # Implementation here
        pass
```

Then update the factory function in `create_storage_backend()`.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Submit a pull request

## License

MIT License - see LICENSE file for details.# Crawl-CLI
