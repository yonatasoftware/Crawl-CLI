#!/usr/bin/env python3
"""
Deep Crawling Strategies Demo - BFS and DFS with Crawl4AI
"""

import asyncio
from crawl4ai.async_webcrawler import AsyncWebCrawler
from crawl4ai.deep_crawling import BFSDeepCrawlStrategy, DFSDeepCrawlStrategy

async def demo_bfs_strategy():
    """Demonstrate BFS (Breadth-First Search) deep crawling"""
    
    print("🌊 BFS (Breadth-First Search) Strategy Demo")
    print("="*60)
    print("BFS explores all pages at the current depth before moving deeper")
    print("Perfect for: Site mapping, finding all pages at same level\n")
    
    # Configure BFS strategy
    bfs_strategy = BFSDeepCrawlStrategy(
        max_depth=2,          # Maximum crawl depth
        max_pages=10,         # Maximum total pages to crawl
        include_external=False # Stay within the same domain
    )
    
    async with AsyncWebCrawler(verbose=True) as crawler:
        print("🔍 Starting BFS crawl from https://example.com...")
        
        # The strategy should be passed through the arun method
        result = await crawler.arun(
            url="https://example.com",
            bypass_cache=True,
            deep_crawl_config={
                "strategy": bfs_strategy,
                "allowed_domains": ["example.com", "iana.org"],
                "exclude_patterns": ["*.pdf", "*.jpg", "*.png"]
            }
        )
        
        # Handle single or multiple results
        results = [result] if not isinstance(result, list) else result
        
        print(f"\n📊 BFS Crawl Results:")
        print(f"Total pages crawled: {len(results)}")
        
        for i, page_result in enumerate(results, 1):
            if hasattr(page_result, 'url'):
                print(f"\n{i}. URL: {page_result.url}")
                if hasattr(page_result, 'metadata'):
                    print(f"   Title: {page_result.metadata.get('title', 'N/A')}")
                if hasattr(page_result, 'markdown'):
                    print(f"   Content length: {len(page_result.markdown) if page_result.markdown else 0}")

async def demo_dfs_strategy():
    """Demonstrate DFS (Depth-First Search) deep crawling"""
    
    print("\n\n🌲 DFS (Depth-First Search) Strategy Demo")
    print("="*60)
    print("DFS explores as far as possible along each branch before backtracking")
    print("Perfect for: Following specific paths, deep content exploration\n")
    
    # Configure DFS strategy
    dfs_strategy = DFSDeepCrawlStrategy(
        max_depth=3,          # Maximum crawl depth
        max_pages=15,         # Maximum total pages to crawl
        include_external=True  # Allow external domains
    )
    
    async with AsyncWebCrawler(verbose=True) as crawler:
        print("🔍 Starting DFS crawl from https://www.iana.org/help/example-domains...")
        
        result = await crawler.arun(
            url="https://www.iana.org/help/example-domains",
            bypass_cache=True,
            deep_crawl_config={
                "strategy": dfs_strategy,
                "allowed_domains": ["iana.org", "example.com", "example.org"],
                "exclude_patterns": ["*.pdf", "*.zip"]
            }
        )
        
        # Handle results
        results = [result] if not isinstance(result, list) else result
        
        print(f"\n📊 DFS Crawl Results:")
        print(f"Total pages crawled: {len(results)}")
        
        for i, page_result in enumerate(results, 1):
            if hasattr(page_result, 'url'):
                print(f"\n{i}. URL: {page_result.url}")
                if hasattr(page_result, 'metadata'):
                    print(f"   Title: {page_result.metadata.get('title', 'N/A')}")

async def demo_custom_strategy():
    """Demonstrate custom crawling with filters and scoring"""
    
    print("\n\n🎯 Custom Strategy with Filters Demo")
    print("="*60)
    print("Using BFS with custom filters for targeted crawling\n")
    
    # Create a more sophisticated BFS strategy
    custom_strategy = BFSDeepCrawlStrategy(
        max_depth=2,
        max_pages=20,
        include_external=False
    )
    
    async with AsyncWebCrawler(
        browser_type="chromium",
        headless=True,
        verbose=True
    ) as crawler:
        
        print("🔍 Starting custom crawl with content filtering...")
        
        result = await crawler.arun(
            url="https://en.wikipedia.org/wiki/Web_crawler",
            bypass_cache=True,
            deep_crawl_config={
                "strategy": custom_strategy,
                "allowed_domains": ["wikipedia.org"],
                "exclude_patterns": [
                    "*/talk:*",      # Exclude talk pages
                    "*/user:*",      # Exclude user pages
                    "*/special:*",   # Exclude special pages
                    "*.jpg", "*.png", "*.gif"  # Exclude images
                ],
                "include_patterns": [
                    "*/wiki/*"       # Only include wiki articles
                ],
                "min_content_length": 500,  # Minimum content length
                "max_content_length": 50000 # Maximum content length
            }
        )
        
        results = [result] if not isinstance(result, list) else result
        
        print(f"\n📊 Custom Crawl Results:")
        print(f"Total pages crawled: {len(results)}")
        
        # Analyze content
        total_content = 0
        for page in results:
            if hasattr(page, 'markdown') and page.markdown:
                total_content += len(page.markdown)
        
        print(f"Total content extracted: {total_content:,} characters")

async def compare_strategies():
    """Compare BFS vs DFS crawling patterns"""
    
    print("\n\n📊 Strategy Comparison")
    print("="*60)
    
    print("""
    BFS (Breadth-First) Characteristics:
    ------------------------------------
    • Explores level by level
    • Finds all pages at depth 1, then depth 2, etc.
    • Better for discovering site structure
    • More memory intensive (stores all nodes at current level)
    • Example crawl order: A → B,C → D,E,F,G
    
    DFS (Depth-First) Characteristics:
    ----------------------------------
    • Explores one path completely before backtracking
    • Follows links deeply before exploring siblings
    • Better for following specific content paths
    • Less memory intensive
    • Example crawl order: A → B → D → E → C → F → G
    
    Use Cases:
    ----------
    BFS: Site mapping, SEO analysis, finding all related pages
    DFS: Content research, following article chains, deep diving topics
    """)

def create_manual_deep_crawl():
    """Show how to implement deep crawling manually"""
    
    print("\n\n🔧 Manual Deep Crawling Implementation")
    print("="*60)
    
    print("""
    If deep crawling strategies aren't working due to import issues,
    here's how to implement it manually:
    
    ```python
    async def manual_bfs_crawl(start_url, max_depth=2, max_pages=10):
        visited = set()
        queue = [(start_url, 0)]  # (url, depth)
        results = []
        
        async with AsyncWebCrawler() as crawler:
            while queue and len(results) < max_pages:
                url, depth = queue.pop(0)  # BFS: pop from front
                
                if url in visited or depth > max_depth:
                    continue
                    
                visited.add(url)
                result = await crawler.arun(url=url, bypass_cache=True)
                
                if result.success:
                    results.append(result)
                    
                    # Extract links and add to queue
                    if hasattr(result, 'links') and depth < max_depth:
                        for link_data in result.links.get('internal', []):
                            link_url = link_data.get('href', '')
                            if link_url and link_url not in visited:
                                queue.append((link_url, depth + 1))
        
        return results
    ```
    
    For DFS, simply change `queue.pop(0)` to `queue.pop()` (LIFO instead of FIFO)
    """)

async def main():
    """Run all strategy demonstrations"""
    
    print("🕷️  Deep Crawling Strategies with Crawl4AI")
    print("Demonstrating BFS and DFS strategies for web crawling\n")
    
    try:
        # Try BFS strategy
        await demo_bfs_strategy()
    except Exception as e:
        print(f"\n⚠️  BFS Strategy Error: {e}")
        print("Note: Deep crawling might need specific configuration or the feature might be in development")
    
    try:
        # Try DFS strategy
        await demo_dfs_strategy()
    except Exception as e:
        print(f"\n⚠️  DFS Strategy Error: {e}")
        print("Note: Deep crawling might need specific configuration or the feature might be in development")
    
    try:
        # Try custom strategy
        await demo_custom_strategy()
    except Exception as e:
        print(f"\n⚠️  Custom Strategy Error: {e}")
    
    # Show comparisons and manual implementation
    await compare_strategies()
    create_manual_deep_crawl()
    
    print("\n\n✨ Deep Crawling Strategy Demo Complete!")
    print("\n💡 Key Points:")
    print("   • BFS explores breadth-first (level by level)")
    print("   • DFS explores depth-first (follow paths deeply)")
    print("   • Strategies can be customized with filters and limits")
    print("   • Manual implementation is possible if built-in strategies fail")

if __name__ == "__main__":
    asyncio.run(main())