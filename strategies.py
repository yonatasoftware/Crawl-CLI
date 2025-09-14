#!/usr/bin/env python3
"""
Crawling strategy creation and management.
"""

from crawl4ai.deep_crawling import BFSDeepCrawlStrategy, DFSDeepCrawlStrategy, BestFirstCrawlingStrategy


def create_strategy(strategy_type, max_depth=2, max_pages=10, include_external=False, unlimited=False):
    """Create a crawling strategy based on type."""
    
    print(f"🕷️  Creating {strategy_type.upper()} strategy...")
    print(f"   Max Depth: {max_depth}")
    print(f"   Max Pages: {max_pages}" + (" (ignored in unlimited mode)" if unlimited else ""))
    print(f"   Include External: {include_external}")
    print(f"   Unlimited Mode: {unlimited}")
    print()
    
    # If unlimited mode, use a very high max_pages for the strategy
    strategy_max_pages = 10000 if unlimited else max_pages
    
    if strategy_type.lower() == "bfs":
        return BFSDeepCrawlStrategy(
            max_depth=max_depth,
            max_pages=strategy_max_pages,
            include_external=include_external
        )
    elif strategy_type.lower() == "dfs":
        return DFSDeepCrawlStrategy(
            max_depth=max_depth,
            max_pages=strategy_max_pages,
            include_external=include_external
        )
    elif strategy_type.lower() == "best":
        return BestFirstCrawlingStrategy(
            max_depth=max_depth,
            max_pages=strategy_max_pages,
            include_external=include_external
        )
    else:
        raise ValueError(f"Unknown strategy type: {strategy_type}")