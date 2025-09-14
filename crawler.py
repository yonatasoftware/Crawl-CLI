#!/usr/bin/env python3
"""
Core crawling functionality and execution logic.

This module contains the main crawling functions:
1. crawl_with_strategy - Traditional multi-page crawling with BFS/DFS/Best strategies
2. crawl_with_markdown_generator - Single page extraction with DefaultMarkdownGenerator
3. crawl_with_llm_extraction - Deep crawling with LLM content extraction

Changes made:
- Added two new helper methods for different extraction approaches
- Integrated LLM content extraction with crawl4ai
- Added streaming support for better performance
- Enhanced timeout handling and result limiting
"""

import asyncio
import json
import re
from datetime import datetime

# Core Crawl4AI imports
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, LLMConfig
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
# Import for LLM content filtering - CORRECT PATH
from crawl4ai.content_filter_strategy import LLMContentFilter
# Import for deep crawling
from crawl4ai.deep_crawling import BFSDeepCrawlStrategy

# Local imports
from strategies import create_strategy
from storage import create_storage_backend


def extract_story_title_from_content(crawl_result):
    """
    Extract story title from markdown content if not already present in metadata.

    This function looks for the actual article/story title in the markdown content,
    which is often different from the page title. For Medium articles and similar
    content, it tries to find the main heading or first meaningful text line.

    Args:
        crawl_result: The crawl result object with markdown and metadata

    Returns:
        str or None: The extracted story title, or None if not found
    """
    # Check if storyTitle already exists in metadata
    if (hasattr(crawl_result, 'metadata') and crawl_result.metadata and
        crawl_result.metadata.get('storyTitle')):
        return crawl_result.metadata['storyTitle']

    # Try to extract from markdown content
    if not (hasattr(crawl_result, 'markdown') and crawl_result.markdown):
        return None

    story_title = None
    lines = crawl_result.markdown.strip().split('\n')

    # Look through first 10 lines for title
    for line in lines[:10]:
        line = line.strip()

        # Skip empty lines, images, and links
        if not line or line.startswith('![') or line.startswith('['):
            continue

        # Check for H1 heading (# Title)
        if line.startswith('# '):
            story_title = line[2:].strip()
            break

        # Look for title-like content (not too short, not too long, not a URL)
        elif (len(line) > 10 and len(line) < 200 and
              not line.startswith('http') and not line.startswith('**') and
              '|' not in line and not line.startswith('•')):
            story_title = line
            break

    # Clean up the extracted title
    if story_title:
        # Remove markdown formatting
        story_title = re.sub(r'\*\*|\*|__|_|~~', '', story_title)
        # Remove Medium-specific author attribution
        story_title = re.sub(r'\s*\|\s*by\s+.*$', '', story_title)
        story_title = re.sub(r'\s*[-–—]\s*Medium$', '', story_title)
        story_title = story_title.strip()

        # Add to metadata if we found something meaningful
        if len(story_title) > 5:  # Ensure it's not too short
            if hasattr(crawl_result, 'metadata') and crawl_result.metadata:
                crawl_result.metadata['storyTitle'] = story_title
            return story_title

    return None


async def crawl_with_strategy(strategy_type="bfs", url="https://example.com",
                            max_depth=1, max_pages=100, include_external=False,
                            save_results=True, storage_config="./downloads", unlimited=False, timeout=300,
                            incremental=True, json_output_file=None):
    """
    Multi-page web crawling with configurable strategies and incremental saving.
    
    This is the primary crawling function that uses Crawl4AI's deep crawling strategies
    to systematically discover and extract content from websites. It supports both
    traditional batch saving and modern incremental saving for better performance.
    
    Args:
        strategy_type (str): Crawling strategy - 'bfs', 'dfs', or 'best'
        url (str): Starting URL for the crawl
        max_depth (int): Maximum link depth to follow (1 = just the starting page)
        max_pages (int): Maximum number of pages to crawl (ignored if unlimited=True)
        include_external (bool): Whether to follow links to external domains
        save_results (bool): Whether to save crawled content to storage
        storage_config (str): Storage configuration (local path, s3://, gs://, db://)
        unlimited (bool): If True, ignore max_pages limit and crawl until timeout
        timeout (int): Maximum crawl time in seconds
        incremental (bool): If True, save pages immediately; if False, use batch saving
        
    Returns:
        List[CrawlResult]: List of crawled page results, or None if failed
        
    Key Features:
        - Real-time incremental saving (default) vs batch saving (legacy)
        - Memory-efficient streaming for large crawls
        - Automatic timeout handling with partial result preservation
        - Dynamic folder organization based on URL structure
        - Progress feedback and error handling
        - Support for unlimited crawling with time limits
        
    Strategy Comparison:
        - BFS: Breadth-first (all pages at current depth before going deeper)
        - DFS: Depth-first (follow links as deep as possible before backtracking)
        - BEST: Best-first (uses scoring to prioritize most relevant links)
    """
    
    # STEP 1: Create and configure the crawling strategy
    # Strategy determines how links are discovered and prioritized
    strategy = create_strategy(strategy_type, max_depth, max_pages, include_external, unlimited)
    
    # STEP 2: Create crawler configuration with conditional streaming
    # Streaming is enabled for incremental saving to get results one by one
    run_conf = CrawlerRunConfig(
        deep_crawl_strategy=strategy,
        stream=incremental,  # Enable streaming for incremental saving, disable for batch
        scan_full_page=True,  # Force crawler to scroll entire page, triggering lazy loads
        wait_for_images=True,  # Ensure images are fully loaded before finalizing HTML
        scroll_delay=0.5  # Add small delays between scroll steps
    )
    
    # STEP 3: Display crawl configuration and progress setup
    print(f"🌐 Starting {strategy_type.upper()} crawl from {url}...")
    print(f"⏱️  Timeout: {timeout} seconds ({timeout//60}m {timeout%60}s)")
    if incremental:
        print("🔄 Incremental saving: Pages will be saved as they're discovered")
    if unlimited:
        print("🚀 Unlimited mode: Will crawl until timeout or natural completion")
    print("="*60)
    
    # STEP 4: Initialize incremental storage session (if incremental saving enabled)
    # This creates the session directory and metadata tracking structures
    storage_backend = None
    session_id = None
    json_file_handle = None

    if save_results and incremental:
        storage_backend = create_storage_backend(storage_config)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Prepare session metadata for tracking
        metadata = {
            "strategy": strategy_type,
            "url": url,
            "timestamp": timestamp,
            "max_depth": max_depth,
            "max_pages": max_pages,
            "include_external": include_external
        }

        # Initialize storage session and get session ID for tracking
        session_id = storage_backend.initialize_session(metadata)
        print(f"📁 Initialized session: {session_id}")

    # STEP 4.5: Initialize JSON output file (if specified)
    if json_output_file:
        json_file_handle = open(json_output_file, 'w', encoding='utf-8')
        print(f"📄 JSON output enabled: {json_output_file}")
    
    async def crawl_with_incremental():
        """
        Inner function that handles the actual crawling with both incremental and batch modes.
        This abstracts the crawling logic to handle timeout wrapping properly.
        """
        async with AsyncWebCrawler() as crawler:
            if incremental and save_results:
                # INCREMENTAL MODE: Stream results and save each page immediately
                # This approach uses constant memory regardless of crawl size
                all_results = []  # Keep results for return value and summary
                page_number = 0   # Track page sequence for organized saving
                
                try:
                    # Use arun to get results (streaming handled by strategy)
                    # This gets results based on the configured strategy
                    result = await crawler.arun(url=url, config=run_conf)
                    
                    # Check if result is an async generator (streaming mode)
                    if hasattr(result, '__aiter__'):
                        # Async generator - process results as they come
                        async for single_result in result:
                            if single_result.success:
                                page_number += 1

                                # Extract story title from content
                                extract_story_title_from_content(single_result)

                                all_results.append(single_result)  # Keep for return/summary
                                
                                # INCREMENTAL SAVE: Save page immediately to disk
                                # This frees memory and provides crash resistance
                                try:
                                    storage_backend.save_page_incrementally(
                                        session_id, single_result, page_number, url
                                    )
                                except Exception as e:
                                    print(f"❌ Failed to save page {page_number}: {e}")

                                # JSON SAVE: Save title and URL to NDJSON file
                                if json_file_handle:
                                    try:
                                        title = single_result.metadata.get('title', 'No title') if hasattr(single_result, 'metadata') and single_result.metadata else 'No title'
                                        json_line = json.dumps({"title": title, "url": single_result.url}, ensure_ascii=False)
                                        json_file_handle.write(json_line + '\n')
                                        json_file_handle.flush()
                                    except Exception as e:
                                        print(f"❌ Failed to save JSON {page_number}: {e}")
                                
                                # Enforce page limit during crawling (for controlled crawls)
                                if not unlimited and len(all_results) >= max_pages:
                                    print(f"🛑 Reached max pages limit: {max_pages}")
                                    break
                                    
                            else:
                                # Log failed page attempts for debugging
                                print(f"❌ Failed: {single_result.url} - {single_result.error}")
                                
                    elif hasattr(result, '__iter__') and not isinstance(result, str):
                        # Multiple results - process each one incrementally
                        for single_result in result:
                            if single_result.success:
                                page_number += 1

                                # Extract story title from content
                                extract_story_title_from_content(single_result)

                                all_results.append(single_result)  # Keep for return/summary
                                
                                # INCREMENTAL SAVE: Save page immediately to disk
                                try:
                                    storage_backend.save_page_incrementally(
                                        session_id, single_result, page_number, url
                                    )
                                except Exception as e:
                                    print(f"❌ Failed to save page {page_number}: {e}")

                                # JSON SAVE: Save title and URL to NDJSON file
                                if json_file_handle:
                                    try:
                                        title = single_result.metadata.get('title', 'No title') if hasattr(single_result, 'metadata') and single_result.metadata else 'No title'
                                        json_line = json.dumps({"title": title, "url": single_result.url}, ensure_ascii=False)
                                        json_file_handle.write(json_line + '\n')
                                        json_file_handle.flush()
                                    except Exception as e:
                                        print(f"❌ Failed to save JSON {page_number}: {e}")

                                # Enforce page limit during crawling
                                if not unlimited and len(all_results) >= max_pages:
                                    print(f"🛑 Reached max pages limit: {max_pages}")
                                    break
                                    
                            else:
                                # Log failed page attempts for debugging
                                print(f"❌ Failed: {single_result.url} - {single_result.error}")
                    else:
                        # Single result - handle directly
                        if result.success:
                            page_number = 1

                            # Extract story title from content
                            extract_story_title_from_content(result)

                            all_results.append(result)
                            
                            try:
                                storage_backend.save_page_incrementally(
                                    session_id, result, page_number, url
                                )
                            except Exception as e:
                                print(f"❌ Failed to save page {page_number}: {e}")

                            # JSON SAVE: Save title and URL to NDJSON file
                            if json_file_handle:
                                try:
                                    title = result.metadata.get('title', 'No title') if hasattr(result, 'metadata') and result.metadata else 'No title'
                                    json_line = json.dumps({"title": title, "url": result.url}, ensure_ascii=False)
                                    json_file_handle.write(json_line + '\n')
                                    json_file_handle.flush()
                                except Exception as e:
                                    print(f"❌ Failed to save JSON {page_number}: {e}")
                        else:
                            print(f"❌ Failed: {result.url} - {result.error}")
                
                except Exception as e:
                    print(f"⚠️  Crawling error: {e}")
                    
                return all_results
                
            else:
                # BATCH MODE: Traditional approach that gets all results at once
                # This accumulates all pages in memory before returning
                return await crawler.arun(url=url, config=run_conf)
    
    # STEP 5: Execute crawling with timeout protection
    try:
        # Run the crawling operation with timeout to prevent hanging
        results = await asyncio.wait_for(crawl_with_incremental(), timeout=timeout)
        
    except asyncio.TimeoutError:
        # TIMEOUT HANDLING: Gracefully handle timeout scenarios
        print(f"\n⏰ Crawling timed out after {timeout} seconds")
        
        if incremental and save_results and session_id:
            # For incremental mode: finalize session even on timeout
            # This preserves all pages that were saved before the timeout
            try:
                # Note: 'results' may not be defined here if timeout occurred early
                # We finalize with whatever was saved (tracked in session state)
                storage_backend.finalize_session(session_id, 0)  # Let storage backend determine count
                print("💾 Partial results saved due to timeout")
            except Exception:
                pass  # Don't fail on cleanup errors
                
        print("💡 Try using a larger --timeout value or --max-files limit")

        # Close JSON file if it was opened
        if json_file_handle:
            json_file_handle.close()

        return None  # Return None on timeout
        
    # STEP 6: Handle empty or failed results
    if not results:
        if incremental and save_results and session_id:
            # Clean up empty session
            storage_backend.finalize_session(session_id, 0)
        # Close JSON file if it was opened
        if json_file_handle:
            json_file_handle.close()
        return None
    
    # STEP 7: Apply post-crawl page limits (batch mode only)
    # In incremental mode, limits are enforced during crawling for better performance
    if not incremental and not unlimited and len(results) > max_pages:
        print(f"⚠️  Limiting results from {len(results)} to {max_pages} pages")
        results = results[:max_pages]  # Truncate excess results
    elif not incremental and unlimited and len(results) > max_pages:
        print(f"🚀 Unlimited mode: Found {len(results)} pages (beyond {max_pages} limit)")
        
    # STEP 8: Display results summary and progress feedback
    print(f"\n📊 {strategy_type.upper()} Crawl Results:")
    print("="*60)
    print(f"Total pages crawled: {len(results)}")
    
    # Show preview of first few pages for user feedback
    # Full content was already saved incrementally (if enabled)
    preview_count = min(5, len(results))
    for i, page in enumerate(results[:preview_count], 1):
        print(f"\n{i}. 🔗 {page.url}")
        
        # Display page title if available
        if hasattr(page, 'metadata') and page.metadata:
            title = page.metadata.get('title', 'No title')
            print(f"   📝 Title: {title}")
            
        # Show content preview (truncated for readability)
        if hasattr(page, 'markdown') and page.markdown:
            preview = page.markdown[:150].replace('\n', ' ')
            print(f"   📄 Content: {preview}...")
            print(f"   📏 Length: {len(page.markdown)} chars")
    
    # Indicate if there are more pages beyond the preview
    if len(results) > preview_count:
        print(f"\n... and {len(results) - preview_count} more pages")
    
    # STEP 9: Handle result saving (incremental vs batch)
    if save_results and results:
        if incremental and session_id:
            # INCREMENTAL MODE: Finalize the session that was saving pages in real-time
            # All pages were already saved, this just creates final summary and metadata
            storage_backend.finalize_session(session_id, len(results))
            print(f"✅ Incremental crawl completed - all pages saved in real-time")

        else:
            # BATCH MODE: Save all results at once (traditional approach)
            print(f"\n💾 Saving results using {storage_config}...")
            try:
                # Use traditional batch saving method
                location = save_crawl_results(
                    results=results,
                    strategy=strategy_type,
                    url=url,
                    max_depth=max_depth,
                    max_pages=max_pages,
                    include_external=include_external,
                    storage_config=storage_config
                )
                print(f"📁 Results saved to: {location}")
                print("   • Individual pages: page_001.md, page_002.md, ...")
                print("   • Summary: summary.json, summary.txt")
                
            except Exception as e:
                print(f"❌ Failed to save results: {e}")
                print("💡 Continuing without saving...")

    # STEP 9.5: Close JSON file (if JSON saving enabled)
    if json_file_handle:
        json_file_handle.close()
        print(f"📄 JSON output finalized: {json_output_file}")

    # Return results for programmatic use
    return results


def save_crawl_results(results, strategy, url, max_depth, max_pages, include_external, storage_config):
    """Save crawl results using the configured storage backend."""
    storage_backend = create_storage_backend(storage_config)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    metadata = {
        "strategy": strategy,
        "url": url,
        "timestamp": timestamp,
        "max_depth": max_depth,
        "max_pages": max_pages,
        "include_external": include_external,
        "total_pages": len(results)
    }
    
    # Save using storage backend
    location = storage_backend.save_results(results, metadata)
    return location


async def crawl_with_markdown_generator(url: str, storage_config="./downloads", **kwargs):
    """
    NEW HELPER METHOD #1: Single page extraction with DefaultMarkdownGenerator
    
    Crawl and save using Crawl4AI's DefaultMarkdownGenerator for typical markdown extraction.
    
    This method uses the standard markdown generation that:
    - Preserves document structure
    - Maintains formatting (headers, lists, links)
    - Includes code blocks
    - Extracts images with alt text
    
    Usage: --use-markdown flag activates this method
    Best for: Archiving single pages, documentation extraction
    """
    print(f"📝 Using DefaultMarkdownGenerator for {url}")
    
    # Configure markdown generator without content filter
    markdown_generator = DefaultMarkdownGenerator()
    
    # Create crawler configuration
    config = CrawlerRunConfig(
        markdown_generator=markdown_generator,
        exclude_external_links=not kwargs.get('include_external', False),
        exclude_social_media_links=kwargs.get('exclude_social', True),
        cache_mode=kwargs.get('cache_mode', 'enabled')
    )
    
    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(
            url=url,
            config=config
        )
    
    if result.success:
        print(f"✅ Successfully crawled with markdown: {len(result.markdown)} chars")
        
        # Save the markdown result
        storage_backend = create_storage_backend(storage_config)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        metadata = {
            "method": "markdown_generator",
            "strategy": "markdown",  # Add strategy key for storage compatibility
            "url": url,
            "timestamp": timestamp,
            "markdown_length": len(result.markdown),
            "generator_type": "DefaultMarkdownGenerator"
        }
        
        # Wrap result in a list for compatibility with save_results
        results = [{
            "url": url,
            "markdown": result.markdown,
            "metadata": result.metadata if hasattr(result, 'metadata') and result.metadata else {}
        }]
        
        location = storage_backend.save_results(results, metadata)
        print(f"📁 Markdown saved to: {location}")
        return result
    else:
        print(f"❌ Failed to crawl: {result.error}")
        return None


async def crawl_with_llm_extraction(url: str, storage_config="./downloads", 
                                   provider="openai", model="gpt-3.5-turbo", 
                                   api_key=None, incremental=True, **kwargs):
    """
    Deep crawling with LLM content filtering and incremental saving.
    
    This method uses DefaultMarkdownGenerator with LLMContentFilter for intelligent content analysis.
    Now supports incremental saving - pages are saved immediately as they're processed.
    
    Process:
    1. Create LLMContentFilter with your prompt and model settings
    2. Pass it to DefaultMarkdownGenerator as content_filter
    3. Use BFS deep crawling strategy for multiple pages
    4. Stream results and save incrementally for better performance
    
    Key Pattern:
    - llm_filter = LLMContentFilter(provider, model, api_key, prompt)
    - md_generator = DefaultMarkdownGenerator(content_filter=llm_filter)
    
    Supported providers: openai, anthropic, groq, ollama
    Usage: --use-llm flag activates this method
    """
    print(f"🤖 Using LLM-based extraction with {provider}/{model} for {url}")
    if incremental:
        print("🔄 Incremental saving: LLM-filtered pages will be saved as they're processed")
    
    if not api_key and provider != "ollama":
        raise ValueError(f"API key required for {provider}")
    
    # Configure extraction prompt
    extraction_prompt = kwargs.get('prompt', """
    Extract the following information from this webpage:
    1. Main topic or title
    2. Key points or summary (max 5 bullet points)
    3. Any important dates or numbers
    4. Main conclusions or takeaways
    
    Format the response as structured markdown.
    """)
    
    # Create LLM configuration
    llm_config = LLMConfig(
        provider=f"{provider}/{model}",
        api_token=api_key
    )
    
    # Create LLM content filter for intelligent content analysis
    llm_filter = LLMContentFilter(
        llm_config=llm_config,
        instruction=extraction_prompt,
        chunk_token_threshold=4096
    )
    
    # Create DefaultMarkdownGenerator with LLM content filter
    md_generator = DefaultMarkdownGenerator(content_filter=llm_filter)
    
    # Create crawler configuration with BFS strategy for deep crawling
    config = CrawlerRunConfig(
        markdown_generator=md_generator,  # Uses LLM filtering
        deep_crawl_strategy=BFSDeepCrawlStrategy(
            max_depth=kwargs.get('max_depth', 2),
            max_pages=kwargs.get('max_pages', 300),
            include_external=kwargs.get('include_external', False)
        ),
        stream=True,  # Always stream for LLM extraction
        scan_full_page=True,  # Force crawler to scroll entire page, triggering lazy loads
        wait_for_images=True,  # Ensure images are fully loaded before finalizing HTML
        scroll_delay=0.5,  # Add small delays between scroll steps
        cache_mode=kwargs.get('cache_mode', 'enabled')
    )
    
    # Initialize storage session if incremental saving is enabled
    storage_backend = None
    session_id = None
    if incremental:
        storage_backend = create_storage_backend(storage_config)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        metadata = {
            "method": "llm_extraction",
            "url": url,
            "timestamp": timestamp,
            "provider": provider,
            "model": model,
            "prompt_used": (extraction_prompt[:200] + "...") if extraction_prompt else "No prompt",
            "strategy": "BFS",
            "max_depth": kwargs.get('max_depth', 2),
            "max_pages": kwargs.get('max_pages', 10000)
        }
        session_id = storage_backend.initialize_session(metadata)
        print(f"📁 Initialized LLM extraction session: {session_id}")
    
    async with AsyncWebCrawler() as crawler:
        all_results = []
        page_number = 0
        max_pages = kwargs.get('max_pages', 10000)
        
        try:
            # Use arun with streaming for deep crawling
            result = await crawler.arun(url=url, config=config)
            
            # Process results - check if it's a generator or direct result
            if hasattr(result, '__aiter__'):
                # Async generator - process results as they come
                async for single_result in result:
                    if single_result.success:
                        page_number += 1
                        print(f"📄 Processed with LLM: {single_result.url}")
                        
                        
                        # Create result with LLM response
                        result_dict = {
                            "url": single_result.url,
                            "markdown": single_result.markdown,  # LLM-filtered markdown content
                            "metadata": single_result.metadata if hasattr(single_result, 'metadata') and single_result.metadata else {},
                            "llm_response": single_result.markdown  # The LLM-processed content
                        }
                        
                        all_results.append(single_result)
                        
                        # Save page incrementally if enabled
                        if incremental and storage_backend:
                            try:
                                storage_backend.save_page_incrementally(
                                    session_id, result_dict, page_number, url
                                )
                            except Exception as e:
                                print(f"❌ Failed to save LLM page {page_number}: {e}")
                        
                        # Check max pages limit
                        if len(all_results) >= max_pages:
                            print(f"🛑 Reached max pages limit: {max_pages}")
                            break
                            
                    else:
                        error_msg = getattr(single_result, 'error', 'Unknown error')
                        print(f"❌ Failed: {single_result.url} - {error_msg}")
            else:
                # Single result - handle directly
                if result.success:
                    page_number = 1
                    print(f"📄 Processed with LLM: {result.url}")
                    
                    # Create result with LLM response
                    result_dict = {
                        "url": result.url,
                        "markdown": result.markdown,  # LLM-filtered markdown content
                        "metadata": result.metadata if hasattr(result, 'metadata') and result.metadata else {},
                        "llm_response": result.markdown  # The LLM-processed content
                    }
                    
                    all_results.append(result)
                    
                    # Save page incrementally if enabled
                    if incremental and storage_backend:
                        try:
                            storage_backend.save_page_incrementally(
                                session_id, result_dict, page_number, url
                            )
                        except Exception as e:
                            print(f"❌ Failed to save LLM page {page_number}: {e}")
                            
                else:
                    error_msg = getattr(result, 'error', 'Unknown error')
                    print(f"❌ Failed: {result.url} - {error_msg}")
                    
        except Exception as e:
            print(f"❌ Error in LLM extraction: {e}")
            return None
    
    if all_results:
        print(f"✅ Successfully extracted {len(all_results)} pages with LLM filtering")
        
        if incremental and session_id:
            # Finalize incremental session
            storage_backend.finalize_session(session_id, len(all_results))
            print(f"✅ LLM extraction completed - all pages saved in real-time")
        else:
            # Traditional batch saving (fallback)
            storage_backend = create_storage_backend(storage_config)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            metadata = {
                "method": "llm_extraction",
                "url": url,
                "timestamp": timestamp,
                "provider": provider,
                "model": model,
                "total_pages": len(all_results),
                "prompt_used": (extraction_prompt[:200] + "...") if extraction_prompt else "No prompt",
                "strategy": "BFS",
                "max_depth": kwargs.get('max_depth', 2)
            }
            
            # Convert results to storage format
            storage_results = []
            for result in all_results:
                storage_results.append({
                    "url": result.url,
                    "markdown": result.markdown,  # LLM-filtered markdown content
                    "metadata": result.metadata if hasattr(result, 'metadata') else {},
                    "llm_response": result.markdown
                })
            
            location = storage_backend.save_results(storage_results, metadata)
            print(f"📁 LLM-filtered extraction saved to: {location}")
            
        return all_results
    else:
        if incremental and session_id:
            storage_backend.finalize_session(session_id, 0)
        print(f"❌ No results extracted")
        return None