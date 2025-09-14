# Web Crawler CLI Examples

## 1. Traditional Multi-Page Crawling (BFS/DFS/Best)

### Basic crawling with depth and file limits:
```bash
# Crawl with BFS strategy (default)
uv run crawl-small https://dtunkelang.medium.com/ --depth 2 --max-files 20

# Use DFS strategy
uv run crawl-small https://example.com --strategy dfs --depth 3 --max-files 50

# Unlimited crawling with timeout
uv run crawl-small https://blog.com --unlimited --timeout 300
```

## 2. DefaultMarkdownGenerator - Single Page Extraction

### Extract clean markdown from a single page:
```bash
# Basic markdown extraction
uv run crawl-small https://example.com/article --use-markdown

# With custom storage location
uv run crawl-small https://blog.com/post --use-markdown --storage-root ./markdown-extracts
```

**What it does:**
- Preserves document structure (headers, lists, paragraphs)
- Maintains formatting and code blocks
- Extracts images with alt text
- Keeps all links intact

## 3. LLM-Based Content Extraction with Deep Crawling

### Extract and analyze content using AI with BFS deep crawling:

```bash
# Using OpenAI (requires OPENAI_API_KEY env var)
export OPENAI_API_KEY="your-api-key"
uv run crawl-small https://example.com/article --use-llm

# Deep crawl with LLM filtering (uses BFS strategy)
uv run crawl-small https://docs.site.com --use-llm --depth 3 --max-files 50

# Specify provider and model
uv run crawl-small https://blog.com/post --use-llm --llm-provider anthropic --llm-model claude-3-haiku --llm-api-key "your-key"

# Custom extraction prompt with deep crawling
uv run crawl-small https://news.site/article --use-llm --llm-prompt "Extract: 1) Main arguments 2) Supporting evidence 3) Counter-arguments 4) Conclusion" --depth 2

# Using local Ollama
uv run crawl-small https://example.com --use-llm --llm-provider ollama --llm-model llama2
```

**LLM extraction features:**
- Uses DefaultMarkdownGenerator with LLM content filter
- Supports deep crawling with BFS strategy (up to 10,000 pages)
- Streams results one by one for better performance
- Each page is processed through the LLM filter
- Respects --depth and --max-files parameters

**Default LLM extraction includes:**
- Main topic or title
- Key points summary (max 5 bullets)
- Important dates or numbers
- Main conclusions or takeaways

## 4. Storage Options

### Local filesystem (default):
```bash
uv run crawl-small https://example.com --storage-root ./my-crawls
```

### Amazon S3:
```bash
uv run crawl-small https://example.com --storage-root s3://my-bucket/crawls
```

### Google Cloud Storage:
```bash
uv run crawl-small https://example.com --storage-root gs://my-bucket/crawls
```

### SQLite Database:
```bash
uv run crawl-small https://example.com --storage-root db://crawls.db
```

## 5. Comparison of Methods

| Method | Best For | Speed | Detail Level | Storage Size |
|--------|----------|-------|--------------|--------------|
| BFS/DFS Crawling | Site mapping, multiple pages | Slower | Full content | Large |
| DefaultMarkdownGenerator | Single page, clean extraction | Fast | Full formatted content | Medium |
| LLM Extraction | Summaries, specific info | Medium | Focused/condensed | Small |

## 6. Advanced Examples

### Crawl a documentation site with BFS:
```bash
uv run crawl-small https://docs.python.org --strategy bfs --depth 2 --max-files 100 --include-external
```

### Extract article with markdown for archiving:
```bash
uv run crawl-small https://medium.com/@user/article-title --use-markdown --storage-root ./articles
```

### Analyze competitor's landing page with LLM:
```bash
uv run crawl-small https://competitor.com --use-llm --llm-prompt "Extract: value propositions, pricing info, target audience, call-to-actions"
```

### List all previous crawl sessions:
```bash
uv run crawl-small --list-sessions
uv run crawl-small --list-sessions --storage-root s3://bucket/crawls

 # Just specify --use-llm, defaults will be used
  uv run crawl-small https://example.com --use-llm

  # Or override specific settings
  uv run crawl-small https://example.com --use-llm --llm-model gpt-4

  python3 cli.py https://dtunkelang.medium.com/ --use-llm --depth 2 --max-files 300 --timeout 600 --storage-root ./medium_crawl_saved
```