#!/usr/bin/env python3
"""
JSON saving utilities for the web crawler.
Provides NDJSON format saving for title and URL data only.
"""

import json
import os
from datetime import datetime


class JsonSaver:
    """Handles saving crawl results to NDJSON format with title and URL only."""

    def __init__(self, json_file_path):
        """
        Initialize JSON saver with output file path.

        Args:
            json_file_path (str): Path to the NDJSON output file
        """
        self.json_file_path = json_file_path
        self.entries_saved = 0

        # Ensure directory exists
        os.makedirs(os.path.dirname(json_file_path) if os.path.dirname(json_file_path) else '.', exist_ok=True)

        # Initialize empty file
        with open(self.json_file_path, 'w', encoding='utf-8') as f:
            pass  # Create empty file

        print(f"📄 JSON saver initialized: {self.json_file_path}")

    def save_page_json(self, page_result):
        """
        Save a single page result to NDJSON format.

        Args:
            page_result: Crawl result object with url, title, and metadata
        """
        try:
            # Extract title from metadata or use URL as fallback
            title = None
            url = getattr(page_result, 'url', 'Unknown URL')

            # Try to get title from metadata
            if hasattr(page_result, 'metadata') and page_result.metadata:
                title = page_result.metadata.get('title', url)

            # If no title in metadata, try to extract from content
            if not title or title == url:
                if hasattr(page_result, 'markdown') and page_result.markdown:
                    # Try to find title in first few lines of markdown
                    lines = page_result.markdown.split('\n')[:10]
                    for line in lines:
                        line = line.strip()
                        if line.startswith('# ') and len(line) > 3:
                            title = line[2:].strip()
                            break
                        elif '<title>' in line.lower():
                            # Extract from HTML title tag
                            import re
                            match = re.search(r'<title[^>]*>(.*?)</title>', line, re.IGNORECASE)
                            if match:
                                title = match.group(1).strip()
                                break

            # Use URL as fallback if still no title
            if not title:
                title = url

            # Create JSON entry
            json_entry = {
                "title": title,
                "url": url
            }

            # Append to NDJSON file (one JSON object per line)
            with open(self.json_file_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps(json_entry, ensure_ascii=False) + '\n')

            self.entries_saved += 1
            print(f"💾 JSON saved ({self.entries_saved}): {title[:60]}{'...' if len(title) > 60 else ''}")

        except Exception as e:
            print(f"❌ Error saving JSON entry: {e}")

    def finalize_json(self):
        """Finalize the JSON file and show summary."""
        print(f"✅ JSON file complete: {self.json_file_path}")
        print(f"📊 Total entries saved: {self.entries_saved}")

        # Add a summary comment at the end
        summary = {
            "_summary": {
                "total_entries": self.entries_saved,
                "generated_at": datetime.now().isoformat(),
                "format": "NDJSON (Newline Delimited JSON)",
                "description": "Each line contains a JSON object with title and url fields"
            }
        }

        with open(self.json_file_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(summary, ensure_ascii=False) + '\n')


def create_json_saver(json_file_path):
    """
    Create a JsonSaver instance.

    Args:
        json_file_path (str): Path to the NDJSON output file

    Returns:
        JsonSaver: Configured JSON saver instance
    """
    return JsonSaver(json_file_path)