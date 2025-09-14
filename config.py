#!/usr/bin/env python3
"""
Configuration and argument parsing for the web crawler CLI.
"""

import argparse
import sys
from dotenv import load_dotenv
load_dotenv()  # Load environment variables from .env file


def create_argument_parser():
    """
    Create and configure the command-line argument parser.
    
    This function sets up all CLI arguments for the web crawler, including
    basic crawling parameters, advanced options, storage backends, and the
    new incremental saving features.
    
    Returns:
        argparse.ArgumentParser: Configured parser ready for parsing args
    """
    ap = argparse.ArgumentParser(
        description="Multi-Strategy Web Crawler using Crawl4AI with Incremental Saving",
        epilog="""
Examples:
  %(prog)s https://example.com                                    # Basic crawl with incremental saving
  %(prog)s https://docs.python.org --depth 2 --max-files 50     # Documentation crawl
  %(prog)s https://blog.com --unlimited --timeout 300           # Unlimited crawl with timeout
  %(prog)s https://site.com --storage-root s3://bucket/crawls    # S3 storage with incremental saving
  %(prog)s https://example.com --batch-save                     # Use legacy batch saving
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    # ===== POSITIONAL ARGUMENTS =====
    ap.add_argument("url", nargs='?', 
                    help="Starting/root URL to crawl")
    
    # ===== BASIC CRAWLING PARAMETERS =====
    ap.add_argument("--depth", type=int, default=1, 
                    help="How many link levels to traverse (default: 1)")
    ap.add_argument("--max-files", type=int, default=100,
                    help="Cap on number of files to download (default: 100)")
    ap.add_argument("--unlimited", action="store_true",
                    help="Allow unlimited crawling - ignore max-files limit")
    ap.add_argument("--timeout", type=int, default=None,
                    help="Maximum crawl time in seconds (default: 120s limited, 600s unlimited)")
    
    # ===== STORAGE CONFIGURATION =====
    ap.add_argument("--storage-root", default="./downloads",
                    help="Storage location: local path, s3://bucket/path, gs://bucket/path, or db://path.sqlite")
    
    # ===== CRAWLING STRATEGY AND BEHAVIOR =====
    ap.add_argument("--strategy", choices=['bfs', 'dfs', 'best'], default='bfs',
                    help="Crawling strategy: bfs (breadth-first), dfs (depth-first), best (best-first)")
    ap.add_argument("--include-external", action="store_true",
                    help="Follow links to external domains (default: False)")
    
    # ===== SAVING OPTIONS (NEW: INCREMENTAL VS BATCH) =====
    ap.add_argument("--no-save", action="store_true",
                    help="Don't save crawl results to storage")
    ap.add_argument("--batch-save", action="store_true",
                    help="Use legacy batch saving instead of incremental (default: False, incremental enabled)")
    ap.add_argument("--save-to-json",
                    help="Save only titles and URLs to NDJSON file (e.g., --save-to-json articles.jsonl)")
    
    # ===== SESSION MANAGEMENT =====
    ap.add_argument("--list-sessions", action="store_true",
                    help="List all stored crawl sessions and exit")
    ap.add_argument("--verbose", "-v", action="store_true",
                    help="Show detailed strategy information and progress")
    
    # ===== CONTENT EXTRACTION METHODS =====
    # These options control which extraction method to use (mutually exclusive)
    ap.add_argument("--use-markdown", action="store_true",
                    help="Use DefaultMarkdownGenerator for clean single-page extraction")
    ap.add_argument("--use-llm", action="store_true",
                    help="Use LLM-based extraction for intelligent content analysis and summarization")
    
    # ===== LLM-SPECIFIC CONFIGURATION =====
    # Options for AI-powered content extraction and analysis
    ap.add_argument("--llm-provider", choices=['openai', 'anthropic', 'groq', 'ollama'], 
                    default='openai', 
                    help="LLM provider for AI extraction (default: openai)")
    ap.add_argument("--llm-model", default="gpt-3.5-turbo",
                    help="LLM model to use for content analysis (default: gpt-3.5-turbo)")
    ap.add_argument("--llm-api-key", 
                    help="API key for LLM provider (can also set via environment variable)")
    ap.add_argument("--llm-prompt", 
                    help="Custom extraction prompt to guide LLM analysis")
    
    return ap


def validate_arguments(args):
    """
    Validate and process command-line arguments with intelligent defaults.
    
    This function performs argument validation, sets smart defaults based on
    user choices, and ensures argument combinations make sense.
    
    Args:
        args: Parsed arguments from argparse
        
    Returns:
        Processed and validated arguments
        
    Exits:
        Calls sys.exit(1) if validation fails with clear error messages
    """
    
    # ===== VALIDATE REQUIRED ARGUMENTS =====
    # URL is required for all crawling operations (but not for listing sessions)
    if not args.list_sessions and not args.url:
        print("❌ Error: URL is required for crawling operations.")
        print("💡 Use --list-sessions to view stored sessions, or provide a URL to crawl.")
        sys.exit(1)
    
    # ===== SET INTELLIGENT TIMEOUT DEFAULTS =====
    # Provide different default timeouts based on crawl mode
    if args.timeout is None:
        # Unlimited crawls need more time, limited crawls can be shorter
        args.timeout = 600 if args.unlimited else 120  # 10min unlimited, 2min limited
        
    # ===== VALIDATE ARGUMENT COMBINATIONS =====
    # Check for conflicting extraction methods
    if args.use_markdown and args.use_llm:
        print("❌ Error: --use-markdown and --use-llm are mutually exclusive.")
        print("💡 Choose either markdown extraction OR LLM extraction, not both.")
        sys.exit(1)
    
    # Validate LLM configuration if LLM extraction is requested
    if args.use_llm:
        # Check that required LLM parameters are available
        #if args.llm_provider != 'ollama' and not args.llm_api_key:
            import os
            env_key = "OPENAI_API_KEY"
            print(os.getenv("OPENAI_API_KEY"))
            if not os.getenv(env_key):
                print(f"❌ Error: LLM extraction requires API key for {args.llm_provider}")
                print(f"💡 Provide --llm-api-key or set {env_key} environment variable")
                sys.exit(1)
    
    # ===== VALIDATE STORAGE CONFIGURATION =====
    # Warn about batch saving with incremental-capable storage backends
    if args.batch_save and not args.no_save:
        print("⚠️  Using legacy batch saving mode (--batch-save)")
        print("💡 Remove --batch-save flag to enable memory-efficient incremental saving")
    
    return args


def show_strategy_help():
    """Display strategy information."""
    print("🕷️  Available Crawling Strategies:")
    print("="*50)
    print("BFS  - Breadth-First Search")
    print("       • Explores all pages at current depth before going deeper")
    print("       • Good for: Site mapping, discovering all pages at same level")
    print()
    print("DFS  - Depth-First Search") 
    print("       • Follows links as deep as possible before backtracking")
    print("       • Good for: Following content chains, deep exploration")
    print()
    print("BEST - Best-First Search")
    print("       • Uses scoring to prioritize which links to follow")
    print("       • Good for: Finding most relevant/important content")
    print("="*50)
    print()