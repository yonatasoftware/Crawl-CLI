#!/usr/bin/env python3
"""
Multi-Strategy Web Crawler CLI
A command-line interface for Crawl4AI deep crawling strategies

MAJOR CHANGES:
1. Refactored from monolithic 300+ line file into modular structure
2. Added support for two new extraction methods via helper functions
3. Implements switching logic based on --use-markdown and --use-llm flags
"""

import asyncio
import os  # Added for environment variable access (LLM API keys)

from config import create_argument_parser, validate_arguments, show_strategy_help
# NEW IMPORTS: Added the two new helper methods for different extraction approaches
from crawler import crawl_with_strategy, crawl_with_markdown_generator, crawl_with_llm_extraction
from sessions import list_crawl_sessions


def main():
    """
    Main entry point for the web crawler CLI with incremental saving support.
    
    This function handles command-line argument parsing, method selection,
    and coordinates the different crawling approaches (traditional strategy-based,
    markdown extraction, and LLM-based extraction) with support for both
    incremental and batch saving modes.
    
    Returns:
        int: Exit code (0 for success, 1 for error)
    """
    
    # ===== ARGUMENT PARSING AND VALIDATION =====
    parser = create_argument_parser()
    args = parser.parse_args()
    args = validate_arguments(args)  # Validates args and sets intelligent defaults
    
    # ===== DISPLAY HELP INFORMATION =====
    if args.verbose:
        show_strategy_help()  # Show detailed strategy information
    
    # ===== HANDLE SESSION MANAGEMENT =====
    if args.list_sessions:
        list_crawl_sessions(args.storage_root)
        return 0
    
    # ===== DISPLAY APPLICATION HEADER =====
    print("🕸️  Multi-Strategy Web Crawler")
    print("Using Crawl4AI Deep Crawling Strategies with Incremental Saving")
    print("="*60)
    print()
    
    try:
        # ===== CRAWLING METHOD SELECTION =====
        # Three different crawling approaches based on user flags
        
        if args.use_markdown:
            # EXTRACTION METHOD 1: Clean markdown extraction for single pages
            # Best for: Documentation, articles, clean content preservation
            # Features: DefaultMarkdownGenerator without LLM processing
            asyncio.run(crawl_with_markdown_generator(
                url=args.url,
                storage_config=args.storage_root,
                include_external=args.include_external,
                exclude_social=True,     # Filter out social media noise
                preserve_links=True      # Maintain link structure
            ))
            
        elif args.use_llm:
            # EXTRACTION METHOD 2: AI-powered content analysis and extraction
            # Best for: Content summarization, structured data extraction, intelligent filtering
            # Features: LLM processing with deep crawling capabilities
            print("🤖 Using LLM-based extraction method")
            # Default LLM settings (hardcoded for convenience)
            default_provider = "openai"
            default_model = "gpt-3.5-turbo"
            default_api_key = ""
            
            api_key = args.llm_api_key or os.getenv("OPENAI_API_KEY") or default_api_key
            asyncio.run(crawl_with_llm_extraction(
                url=args.url,
                storage_config=args.storage_root,
                provider=args.llm_provider or default_provider,
                model=args.llm_model or default_model,
                api_key=api_key,
                prompt=args.llm_prompt,
                max_depth=200,
                max_pages=250,
                 # INCREMENTAL SAVING: Default enabled
            ))
            
        else:
            # EXTRACTION METHOD 3: Traditional multi-page strategy-based crawling
            # Best for: Site mapping, comprehensive crawling, link following
            # Features: BFS/DFS/Best strategies with configurable depth and limits
            asyncio.run(crawl_with_strategy(
                strategy_type=args.strategy,
                url=args.url,
                max_depth=args.depth,
                max_pages=args.max_files,
                include_external=args.include_external,
                save_results=not args.no_save,
                storage_config=args.storage_root,
                unlimited=args.unlimited,
                timeout=args.timeout,
                incremental=not args.batch_save,  # INCREMENTAL SAVING: Default enabled
                json_output_file=args.save_to_json  # NDJSON SAVING: Save only titles and URLs
            ))
            
        return 0  # Success exit code
        
    except Exception as e:
        # ===== ERROR HANDLING =====
        import sys
        print(f"\n❌ Error during crawling: {e}", file=sys.stderr)
        print("\n💡 Try using --verbose to see more details", file=sys.stderr)
        return 1  # Error exit code


if __name__ == "__main__":
    exit(main())