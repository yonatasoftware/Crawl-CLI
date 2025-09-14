#!/usr/bin/env python3
"""
Extract URLs and titles from crawled markdown files and generate JSON format in markdown.
"""

import os
import re
import json

def extract_url_title_from_md(file_path):
    """Extract URL and title from a markdown file."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        # First line should contain URL
        url = None
        title = None

        for line in lines[:20]:  # Check first 20 lines
            line = line.strip()

            # URL is in the first line starting with #
            if line.startswith('# http') and url is None:
                url = line[2:].strip()  # Remove "# " prefix

            # Title is in the line starting with **Title:**
            if line.startswith('**Title:**') and title is None:
                title = line[11:].strip()  # Remove "**Title:** " prefix

            if url and title:
                break

        return url, title
    except Exception as e:
        print(f"Error reading {file_path}: {e}")
        return None, None

def main():
    crawl_dir = "./medium_crawl_saved/BFS_dtunkelang_medium_com_20250913_234228"

    url_title_pairs = []

    # Walk through all markdown files
    for root, dirs, files in os.walk(crawl_dir):
        for file in files:
            if file.endswith('.md') and file != 'README.md':
                file_path = os.path.join(root, file)
                url, title = extract_url_title_from_md(file_path)

                if url and title:
                    url_title_pairs.append({
                        "title": title,
                        "url": url
                    })

    # Sort by title
    url_title_pairs.sort(key=lambda x: x['title'])

    # Create markdown content with JSON format
    markdown_content = f"""# Daniel Tunkelang Medium Articles - URL Collection

**Total Articles:** {len(url_title_pairs)}
**Extracted:** {len([p for p in url_title_pairs if p['title'] and p['url']])} complete entries
**Source:** BFS crawl of dtunkelang.medium.com

## JSON Format Data

```json
{json.dumps(url_title_pairs, indent=2, ensure_ascii=False)}
```

## Summary Statistics
- **Total URLs extracted:** {len(url_title_pairs)}
- **Unique articles:** {len(set(p['url'] for p in url_title_pairs))}
- **Domain:** dtunkelang.medium.com

---
*Generated automatically from crawled data*
"""

    # Write to markdown file
    output_file = "./daniel_tunkelang_urls.md"
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(markdown_content)

    print(f"✅ Extracted {len(url_title_pairs)} URL-title pairs")
    print(f"📄 Saved to: {output_file}")

if __name__ == "__main__":
    main()