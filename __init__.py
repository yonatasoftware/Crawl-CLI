#!/usr/bin/env python3
"""
Multi-Strategy Web Crawler CLI Package

A command-line web crawler built on top of Crawl4AI that organizes 
crawled content based on URL structure with dynamic categorization.
"""

__version__ = "0.1.0"
__author__ = "Web Crawler CLI"

from .config import create_argument_parser, validate_arguments, show_strategy_help
from .crawler import crawl_with_strategy
from .sessions import list_crawl_sessions
from .strategies import create_strategy
from .storage import create_storage_backend

__all__ = [
    "create_argument_parser",
    "validate_arguments", 
    "show_strategy_help",
    "crawl_with_strategy",
    "list_crawl_sessions",
    "create_strategy",
    "create_storage_backend"
]