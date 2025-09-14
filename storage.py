#!/usr/bin/env python3
"""
Storage backends for crawl results
Supports local files, S3, and databases
"""

import json
import os
import re
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional
import hashlib
from urllib.parse import urlparse
import sqlite3
import tempfile

OUTPUT_FILE = "crawl_results.ndjson"


def extract_url_path_for_folder(url: str, base_url: str) -> str:
    """
    Extract meaningful path components from URL for organized folder structure.
    
    This function converts URL paths into filesystem-friendly folder hierarchies
    by analyzing the URL structure and creating logical categorization.
    
    Args:
        url (str): The full URL to extract path from
        base_url (str): The base URL to determine relative paths
        
    Returns:
        str: A folder path like 'blog/2024' or 'docs/api'
        
    Example:
        url: 'https://example.com/blog/2024/my-post'
        base_url: 'https://example.com'
        returns: 'blog/2024'
    """
    from urllib.parse import urlparse
    
    # Parse both URLs to extract path components
    parsed_url = urlparse(url)
    base_parsed = urlparse(base_url)
    
    # Get the path relative to the base URL
    path = parsed_url.path
    
    # Remove file extensions for cleaner folder names
    # Convert '/docs/api.html' to '/docs/api'
    if path.endswith(('.html', '.htm', '.php', '.asp', '.jsp')):
        path = path.rsplit('.', 1)[0]
    
    # Clean up leading/trailing slashes
    path = path.strip('/')
    
    # Handle root/empty path - categorize as 'home'
    if not path:
        return 'home'
    
    # Split path into components for folder structure
    # '/blog/2024/post' becomes ['blog', '2024', 'post']
    path_parts = path.split('/')
    
    # Filter out common meaningless segments that don't add organizational value
    filtered_parts = []
    skip_segments = {'index', 'default', 'home', 'page'}
    
    for part in path_parts:
        # Skip empty parts and common generic page names
        if part and part.lower() not in skip_segments:
            # Remove query parameters and anchors from path segments
            # 'category?sort=date#top' becomes 'category'
            clean_part = part.split('?')[0].split('#')[0]
            if clean_part:
                # Limit length for filesystem compatibility (max 50 chars)
                clean_part = clean_part[:50]
                filtered_parts.append(clean_part)
    
    # Fallback to 'home' if no meaningful path components found
    if not filtered_parts:
        return 'home'
    
    # Prevent extremely deep folder nesting for filesystem compatibility
    max_depth = 3
    if len(filtered_parts) > max_depth:
        # Keep first few levels and hash the rest to avoid deep nesting
        # ['blog', 'category', 'subcategory', 'item', 'details'] becomes
        # ['blog', 'category', 'subcategory', 'hash123']
        remaining = '/'.join(filtered_parts[max_depth:])
        hash_suffix = hashlib.md5(remaining.encode()).hexdigest()[:8]
        filtered_parts = filtered_parts[:max_depth] + [hash_suffix]
    
    # Join components with '/' to create folder path
    return '/'.join(filtered_parts)


def categorize_page_dynamic(url: str, base_url: str, all_urls: List[str]) -> str:
    """
    Dynamically categorize pages based on URL structure, content type, and relationships.
    
    This function analyzes URLs to automatically organize crawled content into logical
    folder structures. It handles special cases like external domains, user profiles,
    API endpoints, media files, and standard content hierarchies.
    
    Args:
        url (str): The URL to categorize
        base_url (str): The base/root URL for the crawl session
        all_urls (List[str]): All URLs in the current crawl (for relationship analysis)
        
    Returns:
        str: A category path like 'external/github_com', 'profiles/john', 'api', or 'blog/2024'
        
    Categories handled:
        - External domains: 'external/domain_com'
        - User profiles: 'profiles/username' 
        - API endpoints: 'api'
        - Media files: 'media'
        - Documents: 'documents'
        - RSS/feeds: 'feeds'
        - Regular content: Based on URL path structure
    """
    from urllib.parse import urlparse, parse_qs
    
    # Parse the URL to extract components
    parsed = urlparse(url)
    path = parsed.path.lower()
    
    # STEP 1: Check for external domains first (highest priority)
    # External links get their own organized subdirectories
    if parsed.netloc != urlparse(base_url).netloc:
        # Convert domain to filesystem-safe name: 'github.com' -> 'github_com'
        domain = parsed.netloc.replace('www.', '').replace('.', '_')
        return f'external/{domain}'
    
    # STEP 2: Check for user profile patterns (social media, forums, etc.)
    # Patterns: /@username, /user/username, /users/username
    if re.match(r'^/@[^/]+/?.*$', path) or re.match(r'^/u(ser)?/[^/]+/?.*$', path):
        # Extract username from path, removing @ symbol if present
        username = path.split('/')[1].lstrip('@')
        return f'profiles/{username[:30]}'  # Limit username length for filesystem safety
    
    # STEP 3: Check for API and data endpoints
    # Modern web apps often have API endpoints that should be grouped separately
    if path.startswith(('/api/', '/data/', '/v1/', '/v2/')) or path.endswith('.json'):
        return 'api'
    
    # STEP 4: Check for media files
    # Images, videos, and other media should be in dedicated media folder
    media_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.svg', '.webp', '.mp4', '.webm'}
    if any(path.endswith(ext) for ext in media_extensions):
        return 'media'
    
    # STEP 5: Check for document files
    # Office documents, PDFs, and text files get their own category
    doc_extensions = {'.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.txt'}
    if any(path.endswith(ext) for ext in doc_extensions):
        return 'documents'
    
    # STEP 6: Check for RSS feeds and syndication
    # Blog feeds, news feeds, and other syndication formats
    if path.endswith(('.xml', '.rss', '.atom')) or 'feed' in path:
        return 'feeds'
    
    # STEP 7: Use intelligent path-based categorization for regular content
    # This handles the majority of web content by analyzing URL structure
    folder_path = extract_url_path_for_folder(url, base_url)
    
    return folder_path


def create_dynamic_folder_structure(session_dir: Path, category_paths: set) -> Dict[str, Path]:
    """Create dynamic folder structure based on discovered URL paths"""
    folders = {}
    
    # Always create metadata folder
    metadata_folder = session_dir / 'metadata'
    metadata_folder.mkdir(exist_ok=True)
    folders['metadata'] = metadata_folder
    
    # Create folders for each unique category path
    for category_path in category_paths:
        # Handle nested paths
        path_parts = category_path.split('/')
        current_path = session_dir
        
        # Create nested directories
        for part in path_parts:
            current_path = current_path / part
            current_path.mkdir(exist_ok=True, parents=True)
        
        folders[category_path] = session_dir / category_path
    
    return folders


class StorageBackend(ABC):
    """Abstract base class for storage backends"""
    
    @abstractmethod
    def save_results(self, results: List[Any], metadata: Dict[str, Any]) -> str:
        """Save crawl results and return location identifier"""
        pass
    
    @abstractmethod
    def initialize_session(self, metadata: Dict[str, Any]) -> str:
        """Initialize a new crawl session and return session identifier"""
        pass
    
    @abstractmethod
    def save_page_incrementally(self, session_id: str, page: Any, page_number: int, base_url: str) -> None:
        """Save a single page incrementally during crawling"""
        pass
    
    @abstractmethod
    def finalize_session(self, session_id: str, total_pages: int) -> None:
        """Finalize session after all pages are saved"""
        pass
    
    @abstractmethod
    def list_sessions(self) -> List[Dict[str, Any]]:
        """List all stored crawl sessions"""
        pass
    
    @abstractmethod
    def get_session(self, session_id: str) -> Dict[str, Any]:
        """Retrieve a specific crawl session"""
        pass


class LocalFileStorage(StorageBackend):
    """Local filesystem storage backend"""
    
    def __init__(self, base_path: str = "Downloads"):
        self.base_path = Path(base_path)
        self.base_path.mkdir(exist_ok=True)
        # Track incremental session state
        self._session_state = {}
    
    def save_results(self, results: List[Any], metadata: Dict[str, Any]) -> str:
        """Save results to local filesystem with organized folder structure"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        domain = urlparse(metadata['url']).netloc.replace(".", "_")
        session_id = f"{metadata['strategy']}_{domain}_{timestamp}"
        
        # Create session directory
        session_dir = self.base_path / session_id
        session_dir.mkdir(exist_ok=True)
        
        # First pass: categorize all pages to determine needed folders
        categories = set()
        page_categories = []
        base_url = metadata['url']
        
        # CHANGE: Handle both crawl result objects and dict format from new helper methods
        # The new extraction methods return dictionaries instead of crawl result objects
        if results and isinstance(results[0], dict):
            all_urls = [page.get('url', '') for page in results]
        else:
            all_urls = [page.url for page in results]
        
        for page in results:
            try:
                # CHANGE: Support dict format from crawl_with_markdown_generator and crawl_with_llm_extraction
                if isinstance(page, dict):
                    page_url = page.get('url', '')
                else:
                    page_url = page.url
                    
                category = categorize_page_dynamic(page_url, base_url, all_urls)
                # Ensure category is not None
                if category is None or category == '':
                    category = 'general'
                categories.add(category)
                page_categories.append(category)
            except Exception as e:
                print(f"Error categorizing page: {e}")
                category = 'general'
                categories.add(category)
                page_categories.append(category)
        
        # Create dynamic folder structure
        folders = create_dynamic_folder_structure(session_dir, categories)
        
        # Save metadata in dedicated metadata folder
        metadata_enhanced = metadata.copy()
        metadata_enhanced['categories'] = list(categories)
        metadata_enhanced['total_pages'] = len(results)
        
        metadata_path = folders['metadata'] / "session_metadata.json"
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata_enhanced, f, indent=2, ensure_ascii=False)
        
        # Save individual pages in categorized folders
        category_counts = {}
        for i, (page, category) in enumerate(zip(results, page_categories), 1):
            # Count files per category for naming
            category_counts[category] = category_counts.get(category, 0) + 1
            
            # CHANGE: Handle both crawl result objects and dict format from new helper methods
            # Dictionary format is used by the new extraction methods
            if isinstance(page, dict):
                page_url = page.get('url', '')
                page_markdown = page.get('markdown', '')
                page_metadata = page.get('metadata', {})
                llm_response = page.get('llm_response', None)  # NEW: LLM analysis result
            else:
                # Original format from crawl_with_strategy
                page_url = page.url
                page_markdown = page.markdown if hasattr(page, 'markdown') else ''
                page_metadata = page.metadata if hasattr(page, 'metadata') and page.metadata else {}
                llm_response = None
            
            # Create meaningful filename
            title = page_metadata.get('title', 'No title') if page_metadata else 'No title'
            # Handle None titles
            if title is None:
                title = 'No title'
            # Clean title for filename
            clean_title = re.sub(r'[^\w\s-]', '', str(title)).strip()
            clean_title = re.sub(r'[-\s]+', '-', clean_title)[:50]  # Limit length
            
            if clean_title and clean_title != 'No-title':
                page_filename = f"{category_counts[category]:03d}_{clean_title}.md"
            else:
                page_filename = f"{category_counts[category]:03d}_page.md"
            
            page_path = folders[category] / page_filename
            
            # Create page content with enhanced metadata
            page_content = f"# {page_url}\n\n"
            page_content += f"**Location:** {category}\n"
            page_content += f"**Crawled:** {timestamp}\n"
            
            if page_metadata:
                page_title = page_metadata.get('title', 'No title')
                if page_title is None:
                    page_title = 'No title'
                page_content += f"**Title:** {page_title}\n"
            
            # NEW: Add extraction method info if available (for new helper methods)
            if 'method' in metadata:
                page_content += f"**Extraction Method:** {metadata['method']}\n"
                if metadata['method'] == 'llm_extraction':
                    page_content += f"**LLM Provider:** {metadata.get('provider', 'N/A')}\n"
                    page_content += f"**Model:** {metadata.get('model', 'N/A')}\n"
            
            page_content += f"**Content Length:** {len(page_markdown) if page_markdown else 0} chars\n\n"
            page_content += "---\n\n"
            
            # NEW: Include LLM analysis section if available
            if llm_response:
                page_content += "## LLM Analysis\n\n"
                page_content += llm_response + "\n\n---\n\n"
            
            if page_markdown:
                page_content += page_markdown
            
            # Save page
            with open(page_path, 'w', encoding='utf-8') as f:
                f.write(page_content)
        
        # Save enhanced summary
        self._save_organized_summary(session_dir, folders, results, metadata_enhanced, page_categories)
        
        return str(session_dir)
    
    def initialize_session(self, metadata: Dict[str, Any]) -> str:
        """
        Initialize a new incremental crawl session with folder structure and metadata.
        
        This method sets up the foundation for incremental saving by creating the
        session directory structure and initializing tracking state. It's called
        once at the beginning of each crawl.
        
        Args:
            metadata (Dict[str, Any]): Crawl configuration including strategy, URL, limits
            
        Returns:
            str: Unique session identifier for use in subsequent incremental operations
            
        Creates:
            - Session directory with timestamp
            - Metadata subfolder for session tracking files
            - Initial session state for incremental operations
            - session_metadata.json with 'in_progress' status
        """
        # Generate unique session identifier from strategy, domain, and timestamp
        # Format: 'bfs_example_com_20250909_143022'
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        domain = urlparse(metadata['url']).netloc.replace(".", "_")
        session_id = f"{metadata['strategy']}_{domain}_{timestamp}"
        
        # Create the main session directory
        session_dir = self.base_path / session_id
        session_dir.mkdir(exist_ok=True)
        
        # Create dedicated metadata folder for session tracking files
        metadata_folder = session_dir / 'metadata'
        metadata_folder.mkdir(exist_ok=True)
        
        # Initialize in-memory session state for tracking incremental operations
        # This tracks progress and categorization as pages are saved
        self._session_state[session_id] = {
            'session_dir': session_dir,           # Main session directory path
            'metadata_folder': metadata_folder,   # Metadata subfolder path
            'metadata': metadata.copy(),          # Original crawl configuration
            'pages_saved': 0,                     # Counter of pages saved so far
            'categories': set(),                  # Unique categories discovered
            'page_categories': [],                # Category for each page (ordered)
            'folders': {'metadata': metadata_folder},  # Category -> folder mapping
            'category_counts': {},                # Pages per category counter
            'pages_info': []                      # Detailed page information list
        }
        
        # Create initial metadata file with session startup information
        metadata_enhanced = metadata.copy()
        metadata_enhanced['session_id'] = session_id
        metadata_enhanced['created_at'] = timestamp
        metadata_enhanced['status'] = 'in_progress'  # Indicates active crawling
        
        # Save initial metadata to disk for session tracking
        metadata_path = metadata_folder / "session_metadata.json"
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata_enhanced, f, indent=2, ensure_ascii=False)
        
        return session_id
    
    def save_page_incrementally(self, session_id: str, page: Any, page_number: int, base_url: str) -> None:
        """
        Save a single page immediately during crawling (core incremental saving method).
        
        This is the heart of incremental saving - called for each page as it's discovered
        during crawling. It immediately categorizes the page, creates appropriate folder
        structure, and saves the content to disk. Memory is freed immediately after saving.
        
        Args:
            session_id (str): Active session identifier from initialize_session()
            page (Any): Page data (either CrawlResult object or dict format)
            page_number (int): Sequential page number in the crawl
            base_url (str): Base URL for categorization and relative path analysis
            
        Raises:
            ValueError: If session_id was not properly initialized
            
        Process:
            1. Extract page data (handles both object and dict formats)
            2. Categorize page using dynamic URL analysis
            3. Create category folder structure if needed
            4. Generate meaningful filename from page title
            5. Create formatted page content with metadata
            6. Save immediately to disk
            7. Update session tracking state
            8. Display real-time progress to user
        """
        # Validate that session was properly initialized
        if session_id not in self._session_state:
            raise ValueError(f"Session {session_id} not initialized")
        
        # Get session state for tracking and folder management
        state = self._session_state[session_id]
        session_dir = state['session_dir']
        
        # STEP 1: Extract page data - handle both dict and object formats
        # Dict format comes from LLM extraction, object format from standard crawling
        if isinstance(page, dict):
            # Dictionary format (from LLM extraction or manual construction)
            page_url = page.get('url', '')
            page_markdown = page.get('markdown', '')
            page_metadata = page.get('metadata', {})
            llm_response = page.get('llm_response', None)
        else:
            # CrawlResult object format (from standard crawl4ai results)
            page_url = page.url
            page_markdown = page.markdown if hasattr(page, 'markdown') else ''
            page_metadata = page.metadata if hasattr(page, 'metadata') and page.metadata else {}
            llm_response = None
        
        # STEP 2: Categorize page for folder organization
        # Use dynamic categorization to determine where this page should be saved
        # For incremental crawling, we pass a simplified URL list for performance
        category = categorize_page_dynamic(page_url, base_url, [page_url])
        if category is None or category == '':
            category = 'general'  # Fallback category for uncategorizable content
        
        # STEP 3: Update session tracking state
        state['categories'].add(category)              # Track unique categories found
        state['page_categories'].append(category)      # Maintain ordered category list
        state['pages_saved'] += 1                      # Increment saved page counter
        
        # STEP 4: Create category folder structure if this is a new category
        if category not in state['folders']:
            # Build nested folder path: 'blog/2024' creates 'session_dir/blog/2024/'
            category_path = session_dir
            for part in category.split('/'):
                category_path = category_path / part
                category_path.mkdir(exist_ok=True, parents=True)
            # Cache the folder path for future pages in this category
            state['folders'][category] = session_dir / category
        
        # STEP 5: Generate sequential filename within category
        state['category_counts'][category] = state['category_counts'].get(category, 0) + 1
        
        # Create meaningful filename from page title
        title = page_metadata.get('title', 'No title') if page_metadata else 'No title'
        if title is None:
            title = 'No title'
        
        # Clean title for filesystem compatibility
        # Remove special characters, limit length, handle spaces
        clean_title = re.sub(r'[^\w\s-]', '', str(title)).strip()
        clean_title = re.sub(r'[-\s]+', '-', clean_title)[:50]  # Max 50 chars
        
        # Generate final filename with sequential numbering
        if clean_title and clean_title != 'No-title':
            page_filename = f"{state['category_counts'][category]:03d}_{clean_title}.md"
        else:
            page_filename = f"{state['category_counts'][category]:03d}_page.md"
        
        # Construct full file path
        page_path = state['folders'][category] / page_filename
        
        # STEP 6: Create formatted page content with metadata header
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Build page content with metadata header
        page_content = f"# {page_url}\n\n"
        page_content += f"**Location:** {category}\n"
        page_content += f"**Crawled:** {timestamp}\n"
        page_content += f"**Page Number:** {page_number}\n"
        
        # Add page title if available
        if page_metadata:
            page_title = page_metadata.get('title', 'No title')
            if page_title is None:
                page_title = 'No title'
            page_content += f"**Title:** {page_title}\n"

            # Extract storyTitle if available
            story_title = page_metadata.get('storyTitle', None)
        else:
            page_title = 'No title'
            story_title = None

        # Add extraction method info (for LLM extraction tracking)
        if 'method' in state['metadata']:
            page_content += f"**Extraction Method:** {state['metadata']['method']}\n"

        page_content += f"**Content Length:** {len(page_markdown) if page_markdown else 0} chars\n\n"
        page_content += "---\n\n"

        # Create JSON record with storyTitle if available
        record = {
                "title": page_title,
                "url": page_url,
            }

        # Add storyTitle to the record if it exists
        if story_title:
            record["storyTitle"] = story_title

        ## Page Title with URL (and optionally storyTitle) to ndjson file
        with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")

                    print(f"✅ Saved {page_url}")
        
        # Add LLM analysis section if available (for AI-processed content)
        if llm_response:
            page_content += "## LLM Analysis\n\n"
            page_content += llm_response + "\n\n---\n\n"
        
        # Add main page content
        if page_markdown:
            page_content += page_markdown
        
        # STEP 7: Save page immediately to disk
        # This is the key incremental operation - immediate disk write
        with open(page_path, 'w', encoding='utf-8') as f:
            f.write(page_content)
        
        # STEP 8: Update session tracking for summary generation
        state['pages_info'].append({
            "number": page_number,
            "url": page_url,
            "title": title,
            "category": category,
            "filename": page_filename,
            "folder": category,
            "content_length": len(page_markdown) if page_markdown else 0
        })
        
        # STEP 9: Provide real-time feedback to user
        print(f"💾 Saved page {page_number}: {page_url} -> {category}/{page_filename}")
    
    def finalize_session(self, session_id: str, total_pages: int) -> None:
        """Finalize session after all pages are saved"""
        if session_id not in self._session_state:
            raise ValueError(f"Session {session_id} not initialized")
        
        state = self._session_state[session_id]
        session_dir = state['session_dir']
        metadata_folder = state['metadata_folder']
        
        # Update metadata with final counts
        final_metadata = state['metadata'].copy()
        final_metadata['categories'] = list(state['categories'])
        final_metadata['total_pages'] = total_pages
        final_metadata['pages_saved'] = state['pages_saved']
        final_metadata['status'] = 'completed'
        final_metadata['completed_at'] = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Save final metadata
        metadata_path = metadata_folder / "session_metadata.json"
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(final_metadata, f, indent=2, ensure_ascii=False)
        
        # Generate summary files
        self._save_incremental_summary(session_dir, state['folders'], state['pages_info'], 
                                     final_metadata, state['page_categories'])
        
        # Clean up session state
        del self._session_state[session_id]
        
        print(f"✅ Session {session_id} finalized with {total_pages} pages")
    
    def _save_incremental_summary(self, session_dir: Path, folders: Dict[str, Path], 
                                pages_info: List[Dict], metadata: Dict[str, Any], 
                                page_categories: List[str]):
        """Save summary files for incremental crawling"""
        metadata_folder = folders['metadata']
        
        # Create detailed summary with category breakdown
        summary = {
            "session_id": session_dir.name,
            "strategy": metadata['strategy'],
            "url": metadata['url'],
            "timestamp": metadata['timestamp'],
            "total_pages": len(pages_info),
            "max_depth": metadata.get('max_depth', 'N/A'),
            "max_pages": metadata.get('max_pages', 'N/A'),
            "include_external": metadata.get('include_external', False),
            "categories": metadata.get('categories', []),
            "category_breakdown": {},
            "pages": pages_info
        }
        
        # Count pages by category
        for category in metadata.get('categories', []):
            summary["category_breakdown"][category] = page_categories.count(category)
        
        # Save JSON summary
        summary_path = metadata_folder / "session_summary.json"
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        # Save comprehensive text summary
        summary_text_path = metadata_folder / "session_overview.txt"
        with open(summary_text_path, 'w', encoding='utf-8') as f:
            f.write(f"Crawl Session Overview - {metadata['strategy'].upper()}\n")
            f.write("="*60 + "\n")
            f.write(f"Session ID: {session_dir.name}\n")
            f.write(f"URL: {metadata['url']}\n")
            f.write(f"Strategy: {metadata['strategy'].upper()}\n")
            f.write(f"Timestamp: {metadata['timestamp']}\n")
            f.write(f"Total Pages: {len(pages_info)}\n")
            f.write(f"Max Depth: {metadata.get('max_depth', 'N/A')}\n")
            f.write(f"Max Pages: {metadata.get('max_pages', 'N/A')}\n")
            f.write(f"Include External: {metadata.get('include_external', False)}\n\n")
            
            f.write("Location Breakdown:\n")
            f.write("-"*30 + "\n")
            for category, count in sorted(summary["category_breakdown"].items()):
                f.write(f"{category:30s}: {count:3d} pages\n")
            f.write("\n")
            
            # Group pages by category
            f.write("Pages by Category:\n")
            f.write("="*50 + "\n")
            
            for category in sorted(summary["category_breakdown"].keys()):
                category_pages = [p for p in pages_info if p["category"] == category]
                if category_pages:
                    f.write(f"\n📁 {category} ({len(category_pages)} pages)\n")
                    f.write("-" * (len(category) + 15) + "\n")
                    
                    for page in category_pages:
                        page_title = page['title'] if page['title'] is not None else 'No title'
                        f.write(f"{page['number']:3d}. {page_title}\n")
                        f.write(f"     File: {category}/{page['filename']}\n")
                        f.write(f"     URL:  {page['url']}\n")
                        f.write(f"     Size: {page['content_length']} chars\n\n")
        
        # Create README
        index_path = session_dir / "README.md"
        with open(index_path, 'w', encoding='utf-8') as f:
            f.write(f"# Crawl Session: {session_dir.name}\n\n")
            f.write(f"**URL:** {metadata['url']}  \n")
            f.write(f"**Strategy:** {metadata['strategy'].upper()}  \n")
            f.write(f"**Date:** {metadata['timestamp']}  \n")
            f.write(f"**Total Pages:** {len(pages_info)}  \n\n")
            
            f.write("## 📁 Folder Structure\n\n")
            for category in sorted(summary["category_breakdown"].keys()):
                count = summary["category_breakdown"][category]
                f.write(f"- **{category}/** - {count} pages\n")
            
            f.write(f"\n- **metadata/** - Session metadata and summaries\n")
            
            f.write("\n## 📊 Quick Stats\n\n")
            for category, count in sorted(summary["category_breakdown"].items(), key=lambda x: x[1], reverse=True):
                percentage = (count / len(pages_info)) * 100 if pages_info else 0
                f.write(f"- **{category}**: {count} pages ({percentage:.1f}%)\n")
    
    def _save_organized_summary(self, session_dir: Path, folders: Dict[str, Path], results: List[Any], metadata: Dict[str, Any], page_categories: List[str]):
        """Save organized summary files with category breakdown"""
        
        # Create detailed summary with category breakdown
        summary = {
            "session_id": session_dir.name,
            "strategy": metadata['strategy'],
            "url": metadata['url'],
            "timestamp": metadata['timestamp'],
            "total_pages": len(results),
            "max_depth": metadata.get('max_depth', 'N/A'),
            "max_pages": metadata.get('max_pages', 'N/A'),
            "include_external": metadata.get('include_external', False),
            "categories": metadata.get('categories', []),
            "category_breakdown": {},
            "pages": []
        }
        
        # Count pages by category
        for category in metadata.get('categories', []):
            summary["category_breakdown"][category] = page_categories.count(category)
        
        # Add page details
        category_counts = {}
        for i, (page, category) in enumerate(zip(results, page_categories), 1):
            category_counts[category] = category_counts.get(category, 0) + 1
            
            title = page.metadata.get('title', 'No title') if hasattr(page, 'metadata') and page.metadata else 'No title'
            if title is None:
                title = 'No title'
            clean_title = re.sub(r'[^\w\s-]', '', str(title)).strip()
            clean_title = re.sub(r'[-\s]+', '-', clean_title)[:50]
            
            if clean_title and clean_title != 'No-title':
                filename = f"{category_counts[category]:03d}_{clean_title}.md"
            else:
                filename = f"{category_counts[category]:03d}_page.md"
            
            summary["pages"].append({
                "number": i,
                "url": page.url,
                "title": title,
                "category": category,
                "filename": filename,
                "folder": category,
                "content_length": len(page.markdown) if page.markdown else 0
            })
        
        # Save JSON summary in metadata folder
        summary_path = folders['metadata'] / "session_summary.json"
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        # Save comprehensive text summary in metadata folder
        summary_text_path = folders['metadata'] / "session_overview.txt"
        with open(summary_text_path, 'w', encoding='utf-8') as f:
            f.write(f"Crawl Session Overview - {metadata['strategy'].upper()}\n")
            f.write("="*60 + "\n")
            f.write(f"Session ID: {session_dir.name}\n")
            f.write(f"URL: {metadata['url']}\n")
            f.write(f"Strategy: {metadata['strategy'].upper()}\n")
            f.write(f"Timestamp: {metadata['timestamp']}\n")
            f.write(f"Total Pages: {len(results)}\n")
            f.write(f"Max Depth: {metadata.get('max_depth', 'N/A')}\n")
            f.write(f"Max Pages: {metadata.get('max_pages', 'N/A')}\n")
            f.write(f"Include External: {metadata.get('include_external', False)}\n\n")
            
            f.write("Location Breakdown:\n")
            f.write("-"*30 + "\n")
            for category, count in sorted(summary["category_breakdown"].items()):
                f.write(f"{category:30s}: {count:3d} pages\n")
            f.write("\n")
            
            # Group pages by category for better readability
            f.write("Pages by Category:\n")
            f.write("="*50 + "\n")
            
            for category in sorted(summary["category_breakdown"].keys()):
                category_pages = [p for p in summary["pages"] if p["category"] == category]
                if category_pages:
                    f.write(f"\n📁 {category} ({len(category_pages)} pages)\n")
                    f.write("-" * (len(category) + 15) + "\n")
                    
                    for page in category_pages:
                        page_title = page['title'] if page['title'] is not None else 'No title'
                        f.write(f"{page['number']:3d}. {page_title}\n")
                        f.write(f"     File: {category}/{page['filename']}\n")
                        f.write(f"     URL:  {page['url']}\n")
                        f.write(f"     Size: {page['content_length']} chars\n\n")
        
        # Create a simple index file in the root for quick navigation
        index_path = session_dir / "README.md"
        with open(index_path, 'w', encoding='utf-8') as f:
            f.write(f"# Crawl Session: {session_dir.name}\n\n")
            f.write(f"**URL:** {metadata['url']}  \n")
            f.write(f"**Strategy:** {metadata['strategy'].upper()}  \n")
            f.write(f"**Date:** {metadata['timestamp']}  \n")
            f.write(f"**Total Pages:** {len(results)}  \n\n")
            
            f.write("## 📁 Folder Structure\n\n")
            for category in sorted(summary["category_breakdown"].keys()):
                count = summary["category_breakdown"][category]
                f.write(f"- **{category}/** - {count} pages\n")
            
            f.write(f"\n- **metadata/** - Session metadata and summaries\n")
            
            f.write("\n## 📊 Quick Stats\n\n")
            for category, count in sorted(summary["category_breakdown"].items(), key=lambda x: x[1], reverse=True):
                percentage = (count / len(results)) * 100
                f.write(f"- **{category}**: {count} pages ({percentage:.1f}%)\n")
            
            f.write("\n## 📋 Files\n\n")
            f.write("- `metadata/session_metadata.json` - Raw session data\n")
            f.write("- `metadata/session_summary.json` - Detailed summary with categories\n")
            f.write("- `metadata/session_overview.txt` - Human-readable overview\n")
            f.write("- Individual content files organized by category in respective folders\n")
    
    def _save_summary(self, session_dir: Path, results: List[Any], metadata: Dict[str, Any]):
        """Save summary files"""
        # JSON summary
        summary = {
            "session_id": session_dir.name,
            "strategy": metadata['strategy'],
            "url": metadata['url'],
            "timestamp": metadata['timestamp'],
            "total_pages": len(results),
            "max_depth": metadata.get('max_depth', 'N/A'),
            "max_pages": metadata.get('max_pages', 'N/A'),
            "include_external": metadata.get('include_external', False),
            "pages": []
        }
        
        for i, page in enumerate(results, 1):
            summary["pages"].append({
                "number": i,
                "url": page.url,
                "title": page.metadata.get('title', 'No title') if hasattr(page, 'metadata') and page.metadata else 'No title',
                "filename": f"page_{i:03d}.md",
                "content_length": len(page.markdown) if page.markdown else 0
            })
        
        # Save JSON summary
        summary_path = session_dir / "summary.json"
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        # Save text summary
        summary_text_path = session_dir / "summary.txt"
        with open(summary_text_path, 'w', encoding='utf-8') as f:
            f.write(f"Crawl Summary - {metadata['strategy'].upper()}\n")
            f.write("="*50 + "\n")
            f.write(f"Session ID: {session_dir.name}\n")
            f.write(f"URL: {metadata['url']}\n")
            f.write(f"Strategy: {metadata['strategy'].upper()}\n")
            f.write(f"Timestamp: {metadata['timestamp']}\n")
            f.write(f"Total Pages: {len(results)}\n\n")
            
            f.write("Pages:\n")
            f.write("-"*30 + "\n")
            for page_info in summary["pages"]:
                f.write(f"{page_info['number']:3d}. {page_info['title']}\n")
                f.write(f"     URL: {page_info['url']}\n")
                f.write(f"     File: {page_info['filename']}\n")
                f.write(f"     Size: {page_info['content_length']} chars\n\n")
    
    def list_sessions(self) -> List[Dict[str, Any]]:
        """List all stored sessions"""
        sessions = []
        for session_dir in self.base_path.iterdir():
            if session_dir.is_dir():
                metadata_path = session_dir / "metadata.json"
                if metadata_path.exists():
                    with open(metadata_path, 'r', encoding='utf-8') as f:
                        metadata = json.load(f)
                        sessions.append(metadata)
        return sessions
    
    def get_session(self, session_id: str) -> Dict[str, Any]:
        """Retrieve a specific session"""
        session_path = self.base_path / session_id / "metadata.json"
        if session_path.exists():
            with open(session_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        raise FileNotFoundError(f"Session {session_id} not found")


class S3Storage(StorageBackend):
    """AWS S3 storage backend"""
    
    def __init__(self, bucket_name: str, prefix: str = "crawl-results", 
                 aws_access_key_id: Optional[str] = None,
                 aws_secret_access_key: Optional[str] = None,
                 region_name: str = 'us-east-1'):
        try:
            import boto3
        except ImportError:
            raise ImportError("boto3 is required for S3 storage. Install with: pip install boto3")
        
        self.bucket_name = bucket_name
        self.prefix = prefix
        # Track incremental session state
        self._session_state = {}
        
        # Initialize S3 client
        session = boto3.Session(
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key,
            region_name=region_name
        )
        self.s3 = session.client('s3')
        
        # Verify bucket exists
        try:
            self.s3.head_bucket(Bucket=bucket_name)
        except Exception as e:
            raise ValueError(f"Cannot access S3 bucket '{bucket_name}': {e}")
    
    def save_results(self, results: List[Any], metadata: Dict[str, Any]) -> str:
        """Save results to S3"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        domain = urlparse(metadata['url']).netloc.replace(".", "_")
        session_id = f"{metadata['strategy']}_{domain}_{timestamp}"
        
        # Save metadata
        metadata_key = f"{self.prefix}/{session_id}/metadata.json"
        self.s3.put_object(
            Bucket=self.bucket_name,
            Key=metadata_key,
            Body=json.dumps(metadata, indent=2, ensure_ascii=False),
            ContentType='application/json'
        )
        
        # Save individual pages
        for i, page in enumerate(results, 1):
            page_key = f"{self.prefix}/{session_id}/page_{i:03d}.md"
            
            # Create page content
            page_content = f"# {page.url}\n\n"
            if hasattr(page, 'metadata') and page.metadata:
                title = page.metadata.get('title', 'No title')
                page_content += f"**Title:** {title}\n\n"
            
            if page.markdown:
                page_content += page.markdown
            
            # Upload page
            self.s3.put_object(
                Bucket=self.bucket_name,
                Key=page_key,
                Body=page_content.encode('utf-8'),
                ContentType='text/markdown'
            )
        
        # Save summary
        self._save_summary_s3(session_id, results, metadata)
        
        return f"s3://{self.bucket_name}/{self.prefix}/{session_id}"
    
    def initialize_session(self, metadata: Dict[str, Any]) -> str:
        """Initialize a new crawl session in S3"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        domain = urlparse(metadata['url']).netloc.replace(".", "_")
        session_id = f"{metadata['strategy']}_{domain}_{timestamp}"
        
        # Initialize session state
        self._session_state[session_id] = {
            'metadata': metadata.copy(),
            'pages_saved': 0,
            'pages_info': []
        }
        
        # Save initial metadata
        metadata_enhanced = metadata.copy()
        metadata_enhanced['session_id'] = session_id
        metadata_enhanced['created_at'] = timestamp
        metadata_enhanced['status'] = 'in_progress'
        
        metadata_key = f"{self.prefix}/{session_id}/metadata.json"
        self.s3.put_object(
            Bucket=self.bucket_name,
            Key=metadata_key,
            Body=json.dumps(metadata_enhanced, indent=2, ensure_ascii=False),
            ContentType='application/json'
        )
        
        return session_id
    
    def save_page_incrementally(self, session_id: str, page: Any, page_number: int, base_url: str) -> None:
        """Save a single page incrementally to S3"""
        if session_id not in self._session_state:
            raise ValueError(f"Session {session_id} not initialized")
        
        state = self._session_state[session_id]
        
        # Extract page data
        if isinstance(page, dict):
            page_url = page.get('url', '')
            page_markdown = page.get('markdown', '')
            page_metadata = page.get('metadata', {})
            llm_response = page.get('llm_response', None)
        else:
            page_url = page.url
            page_markdown = page.markdown if hasattr(page, 'markdown') else ''
            page_metadata = page.metadata if hasattr(page, 'metadata') and page.metadata else {}
            llm_response = None
        
        # Create page content
        page_key = f"{self.prefix}/{session_id}/page_{page_number:03d}.md"
        
        page_content = f"# {page_url}\n\n"
        page_content += f"**Page Number:** {page_number}\n"
        page_content += f"**Crawled:** {datetime.now().strftime('%Y%m%d_%H%M%S')}\n"
        
        if page_metadata:
            title = page_metadata.get('title', 'No title')
            if title is None:
                title = 'No title'
            page_content += f"**Title:** {title}\n"
        
        if 'method' in state['metadata']:
            page_content += f"**Extraction Method:** {state['metadata']['method']}\n"
        
        page_content += f"**Content Length:** {len(page_markdown) if page_markdown else 0} chars\n\n"
        page_content += "---\n\n"
        
        if llm_response:
            page_content += "## LLM Analysis\n\n"
            page_content += llm_response + "\n\n---\n\n"
        
        if page_markdown:
            page_content += page_markdown
        
        # Upload page to S3
        self.s3.put_object(
            Bucket=self.bucket_name,
            Key=page_key,
            Body=page_content.encode('utf-8'),
            ContentType='text/markdown'
        )
        
        # Update state
        state['pages_saved'] += 1
        title = page_metadata.get('title', 'No title') if page_metadata else 'No title'
        if title is None:
            title = 'No title'
        
        state['pages_info'].append({
            "number": page_number,
            "url": page_url,
            "title": title,
            "filename": f"page_{page_number:03d}.md",
            "content_length": len(page_markdown) if page_markdown else 0
        })
        
        print(f"💾 Saved page {page_number} to S3: {page_url}")
    
    def finalize_session(self, session_id: str, total_pages: int) -> None:
        """Finalize session in S3"""
        if session_id not in self._session_state:
            raise ValueError(f"Session {session_id} not initialized")
        
        state = self._session_state[session_id]
        
        # Update metadata with final counts
        final_metadata = state['metadata'].copy()
        final_metadata['total_pages'] = total_pages
        final_metadata['pages_saved'] = state['pages_saved']
        final_metadata['status'] = 'completed'
        final_metadata['completed_at'] = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Save final metadata
        metadata_key = f"{self.prefix}/{session_id}/metadata.json"
        self.s3.put_object(
            Bucket=self.bucket_name,
            Key=metadata_key,
            Body=json.dumps(final_metadata, indent=2, ensure_ascii=False),
            ContentType='application/json'
        )
        
        # Save summary
        summary = {
            "session_id": session_id,
            "strategy": final_metadata['strategy'],
            "url": final_metadata['url'],
            "timestamp": final_metadata['timestamp'],
            "total_pages": total_pages,
            "pages": state['pages_info']
        }
        
        summary_key = f"{self.prefix}/{session_id}/summary.json"
        self.s3.put_object(
            Bucket=self.bucket_name,
            Key=summary_key,
            Body=json.dumps(summary, indent=2, ensure_ascii=False),
            ContentType='application/json'
        )
        
        # Clean up session state
        del self._session_state[session_id]
        
        print(f"✅ S3 session {session_id} finalized with {total_pages} pages")
    
    def _save_summary_s3(self, session_id: str, results: List[Any], metadata: Dict[str, Any]):
        """Save summary to S3"""
        summary = {
            "session_id": session_id,
            "strategy": metadata['strategy'],
            "url": metadata['url'],
            "timestamp": metadata['timestamp'],
            "total_pages": len(results),
            "max_depth": metadata.get('max_depth', 'N/A'),
            "max_pages": metadata.get('max_pages', 'N/A'),
            "include_external": metadata.get('include_external', False),
            "pages": []
        }
        
        for i, page in enumerate(results, 1):
            summary["pages"].append({
                "number": i,
                "url": page.url,
                "title": page.metadata.get('title', 'No title') if hasattr(page, 'metadata') and page.metadata else 'No title',
                "filename": f"page_{i:03d}.md",
                "content_length": len(page.markdown) if page.markdown else 0
            })
        
        # Save JSON summary
        summary_key = f"{self.prefix}/{session_id}/summary.json"
        self.s3.put_object(
            Bucket=self.bucket_name,
            Key=summary_key,
            Body=json.dumps(summary, indent=2, ensure_ascii=False),
            ContentType='application/json'
        )
    
    def list_sessions(self) -> List[Dict[str, Any]]:
        """List all sessions in S3"""
        sessions = []
        paginator = self.s3.get_paginator('list_objects_v2')
        
        for page in paginator.paginate(Bucket=self.bucket_name, Prefix=f"{self.prefix}/"):
            if 'Contents' in page:
                for obj in page['Contents']:
                    if obj['Key'].endswith('/metadata.json'):
                        try:
                            response = self.s3.get_object(Bucket=self.bucket_name, Key=obj['Key'])
                            metadata = json.loads(response['Body'].read().decode('utf-8'))
                            sessions.append(metadata)
                        except Exception:
                            continue
        
        return sessions
    
    def get_session(self, session_id: str) -> Dict[str, Any]:
        """Retrieve a specific session from S3"""
        metadata_key = f"{self.prefix}/{session_id}/metadata.json"
        try:
            response = self.s3.get_object(Bucket=self.bucket_name, Key=metadata_key)
            return json.loads(response['Body'].read().decode('utf-8'))
        except Exception as e:
            raise FileNotFoundError(f"Session {session_id} not found in S3: {e}")


class GCSStorage(StorageBackend):
    """Google Cloud Storage backend"""
    
    def __init__(self, bucket_name: str, prefix: str = "crawl-results", 
                 credentials_path: Optional[str] = None):
        try:
            from google.cloud import storage
        except ImportError:
            raise ImportError("google-cloud-storage is required for GCS storage. Install with: pip install google-cloud-storage")
        
        self.bucket_name = bucket_name
        self.prefix = prefix
        
        # Initialize GCS client
        if credentials_path:
            self.client = storage.Client.from_service_account_json(credentials_path)
        else:
            # Uses default credentials (GOOGLE_APPLICATION_CREDENTIALS env var or gcloud auth)
            self.client = storage.Client()
        
        # Verify bucket exists
        try:
            self.bucket = self.client.bucket(bucket_name)
            self.bucket.reload()
        except Exception as e:
            raise ValueError(f"Cannot access GCS bucket '{bucket_name}': {e}")
    
    def save_results(self, results: List[Any], metadata: Dict[str, Any]) -> str:
        """Save results to Google Cloud Storage"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        domain = urlparse(metadata['url']).netloc.replace(".", "_")
        session_id = f"{metadata['strategy']}_{domain}_{timestamp}"
        
        # Save metadata
        metadata_key = f"{self.prefix}/{session_id}/metadata.json"
        blob = self.bucket.blob(metadata_key)
        blob.upload_from_string(
            json.dumps(metadata, indent=2, ensure_ascii=False),
            content_type='application/json'
        )
        
        # Save individual pages
        for i, page in enumerate(results, 1):
            page_key = f"{self.prefix}/{session_id}/page_{i:03d}.md"
            blob = self.bucket.blob(page_key)
            
            # Create page content
            page_content = f"# {page.url}\n\n"
            if hasattr(page, 'metadata') and page.metadata:
                title = page.metadata.get('title', 'No title')
                page_content += f"**Title:** {title}\n\n"
            
            if page.markdown:
                page_content += page.markdown
            
            # Upload page
            blob.upload_from_string(page_content, content_type='text/markdown')
        
        # Save summary
        self._save_summary_gcs(session_id, results, metadata)
        
        return f"gs://{self.bucket_name}/{self.prefix}/{session_id}"
    
    def _save_summary_gcs(self, session_id: str, results: List[Any], metadata: Dict[str, Any]):
        """Save summary to GCS"""
        summary = {
            "session_id": session_id,
            "strategy": metadata['strategy'],
            "url": metadata['url'],
            "timestamp": metadata['timestamp'],
            "total_pages": len(results),
            "max_depth": metadata.get('max_depth', 'N/A'),
            "max_pages": metadata.get('max_pages', 'N/A'),
            "include_external": metadata.get('include_external', False),
            "pages": []
        }
        
        for i, page in enumerate(results, 1):
            summary["pages"].append({
                "number": i,
                "url": page.url,
                "title": page.metadata.get('title', 'No title') if hasattr(page, 'metadata') and page.metadata else 'No title',
                "filename": f"page_{i:03d}.md",
                "content_length": len(page.markdown) if page.markdown else 0
            })
        
        # Save JSON summary
        summary_key = f"{self.prefix}/{session_id}/summary.json"
        blob = self.bucket.blob(summary_key)
        blob.upload_from_string(
            json.dumps(summary, indent=2, ensure_ascii=False),
            content_type='application/json'
        )
    
    def list_sessions(self) -> List[Dict[str, Any]]:
        """List all sessions in GCS"""
        sessions = []
        blobs = self.client.list_blobs(self.bucket, prefix=f"{self.prefix}/")
        
        for blob in blobs:
            if blob.name.endswith('/metadata.json'):
                try:
                    metadata_content = blob.download_as_text()
                    metadata = json.loads(metadata_content)
                    sessions.append(metadata)
                except Exception:
                    continue
        
        return sessions
    
    def get_session(self, session_id: str) -> Dict[str, Any]:
        """Retrieve a specific session from GCS"""
        metadata_key = f"{self.prefix}/{session_id}/metadata.json"
        try:
            blob = self.bucket.blob(metadata_key)
            metadata_content = blob.download_as_text()
            return json.loads(metadata_content)
        except Exception as e:
            raise FileNotFoundError(f"Session {session_id} not found in GCS: {e}")


class DatabaseStorage(StorageBackend):
    """SQLite database storage backend"""
    
    def __init__(self, db_path: str = "crawl_results.db"):
        self.db_path = db_path
        self._init_database()
    
    def _init_database(self):
        """Initialize database schema"""
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.cursor()
            
            # Create sessions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    strategy TEXT NOT NULL,
                    url TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    max_depth INTEGER,
                    max_pages INTEGER,
                    include_external BOOLEAN,
                    total_pages INTEGER,
                    metadata_json TEXT
                )
            ''')
            
            # Create pages table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS pages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    page_number INTEGER NOT NULL,
                    url TEXT NOT NULL,
                    title TEXT,
                    content TEXT,
                    content_length INTEGER,
                    FOREIGN KEY (session_id) REFERENCES sessions (session_id)
                )
            ''')
            
            conn.commit()
        finally:
            conn.close()
    
    def save_results(self, results: List[Any], metadata: Dict[str, Any]) -> str:
        """Save results to database"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        domain = urlparse(metadata['url']).netloc.replace(".", "_")
        session_id = f"{metadata['strategy']}_{domain}_{timestamp}"
        
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.cursor()
            
            # Save session metadata
            cursor.execute('''
                INSERT INTO sessions (
                    session_id, strategy, url, timestamp, max_depth, max_pages, 
                    include_external, total_pages, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                session_id,
                metadata['strategy'],
                metadata['url'],
                metadata['timestamp'],
                metadata.get('max_depth'),
                metadata.get('max_pages'),
                metadata.get('include_external', False),
                len(results),
                json.dumps(metadata)
            ))
            
            # Save individual pages
            for i, page in enumerate(results, 1):
                title = page.metadata.get('title', 'No title') if hasattr(page, 'metadata') and page.metadata else 'No title'
                content = page.markdown or ''
                
                cursor.execute('''
                    INSERT INTO pages (
                        session_id, page_number, url, title, content, content_length
                    ) VALUES (?, ?, ?, ?, ?, ?)
                ''', (
                    session_id,
                    i,
                    page.url,
                    title,
                    content,
                    len(content)
                ))
            
            conn.commit()
        finally:
            conn.close()
        
        return f"database://{self.db_path}#{session_id}"
    
    def list_sessions(self) -> List[Dict[str, Any]]:
        """List all sessions in database"""
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT session_id, strategy, url, timestamp, total_pages, metadata_json
                FROM sessions ORDER BY timestamp DESC
            ''')
            
            sessions = []
            for row in cursor.fetchall():
                session_id, strategy, url, timestamp, total_pages, metadata_json = row
                metadata = json.loads(metadata_json) if metadata_json else {}
                metadata.update({
                    'session_id': session_id,
                    'strategy': strategy,
                    'url': url,
                    'timestamp': timestamp,
                    'total_pages': total_pages
                })
                sessions.append(metadata)
            
            return sessions
        finally:
            conn.close()
    
    def get_session(self, session_id: str) -> Dict[str, Any]:
        """Retrieve a specific session from database"""
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM sessions WHERE session_id = ?
            ''', (session_id,))
            
            row = cursor.fetchone()
            if not row:
                raise FileNotFoundError(f"Session {session_id} not found in database")
            
            # Get column names
            columns = [description[0] for description in cursor.description]
            session_data = dict(zip(columns, row))
            
            # Parse metadata JSON if available
            if session_data.get('metadata_json'):
                metadata = json.loads(session_data['metadata_json'])
                session_data.update(metadata)
            
            return session_data
        finally:
            conn.close()


def create_storage_backend(storage_config: str) -> StorageBackend:
    """Factory function to create storage backend from config string"""
    
    if storage_config.startswith('s3://'):
        # Parse S3 URL: s3://bucket-name/prefix
        parts = storage_config[5:].split('/', 1)
        bucket_name = parts[0]
        prefix = parts[1] if len(parts) > 1 else 'crawl-results'
        
        return S3Storage(
            bucket_name=bucket_name,
            prefix=prefix,
            aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
            aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
            region_name=os.getenv('AWS_DEFAULT_REGION', 'us-east-1')
        )
    
    elif storage_config.startswith('gs://'):
        # Parse GCS URL: gs://bucket-name/prefix
        parts = storage_config[5:].split('/', 1)
        bucket_name = parts[0]
        prefix = parts[1] if len(parts) > 1 else 'crawl-results'
        
        return GCSStorage(
            bucket_name=bucket_name,
            prefix=prefix,
            credentials_path=os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
        )
    
    elif storage_config.startswith('db://') or storage_config.startswith('sqlite://'):
        # Parse database URL: db://path/to/database.db
        db_path = storage_config.split('://', 1)[1]
        return DatabaseStorage(db_path=db_path)
    
    else:
        # Treat as local file path
        return LocalFileStorage(base_path=storage_config)


if __name__ == "__main__":
    # Test storage backends
    print("🧪 Testing storage backends...")
    
    # Test local storage
    local_storage = LocalFileStorage("test_downloads")
    print("✅ Local storage initialized")
    
    # Test database storage
    db_storage = DatabaseStorage("test.db")
    print("✅ Database storage initialized")
    
    print("🚀 All storage backends ready!")