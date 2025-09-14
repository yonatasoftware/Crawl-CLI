#!/usr/bin/env python3
"""
Test script to verify incremental saving functionality
"""

from storage import LocalFileStorage
from datetime import datetime

def test_incremental_saving():
    """Test the incremental saving functionality"""
    print("🧪 Testing incremental saving functionality...")
    
    # Create storage backend
    storage = LocalFileStorage("./test_downloads")
    
    # Test metadata
    metadata = {
        "strategy": "test",
        "url": "https://example.com",
        "timestamp": datetime.now().strftime("%Y%m%d_%H%M%S"),
        "max_depth": 1,
        "max_pages": 10,
        "include_external": False
    }
    
    # Initialize session
    print("1. Testing session initialization...")
    session_id = storage.initialize_session(metadata)
    print(f"   ✅ Session initialized: {session_id}")
    
    # Create test pages
    test_pages = [
        {
            "url": "https://example.com",
            "markdown": "# Example Home Page\n\nThis is the home page content.",
            "metadata": {"title": "Example Home"}
        },
        {
            "url": "https://example.com/about",
            "markdown": "# About Us\n\nThis is the about page content.",
            "metadata": {"title": "About Us"}
        },
        {
            "url": "https://example.com/contact",
            "markdown": "# Contact\n\nThis is the contact page content.",
            "metadata": {"title": "Contact"}
        }
    ]
    
    # Save pages incrementally
    print("2. Testing incremental page saving...")
    for i, page in enumerate(test_pages, 1):
        print(f"   Saving page {i}...")
        storage.save_page_incrementally(session_id, page, i, "https://example.com")
    
    # Finalize session
    print("3. Testing session finalization...")
    storage.finalize_session(session_id, len(test_pages))
    print(f"   ✅ Session finalized with {len(test_pages)} pages")
    
    print("\n🎉 Incremental saving test completed successfully!")
    print(f"📁 Check the results in: ./test_downloads/{session_id}")
    return session_id

if __name__ == "__main__":
    test_incremental_saving()