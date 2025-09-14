#!/usr/bin/env python3
"""
Session management and listing functionality.
"""

from storage import create_storage_backend


def list_crawl_sessions(storage_config="./downloads"):
    """List all stored crawl sessions."""
    try:
        storage_backend = create_storage_backend(storage_config)
        sessions = storage_backend.list_sessions()
        
        if not sessions:
            print("📭 No crawl sessions found.")
            return
        
        print("📚 Stored Crawl Sessions:")
        print("="*60)
        
        for session in sessions:
            print(f"\n🔗 {session.get('session_id', 'Unknown ID')}")
            print(f"   📄 URL: {session.get('url', 'Unknown')}")
            print(f"   🕷️  Strategy: {session.get('strategy', 'Unknown').upper()}")
            print(f"   📅 Date: {session.get('timestamp', 'Unknown')}")
            print(f"   📊 Pages: {session.get('total_pages', 'Unknown')}")
            
            if session.get('max_depth'):
                print(f"   🔍 Depth: {session.get('max_depth')}")
            if session.get('include_external'):
                print(f"   🌐 External: {session.get('include_external')}")
        
        print(f"\n💡 Total sessions found: {len(sessions)}")
        
    except Exception as e:
        print(f"❌ Error listing sessions: {e}")
        print("💡 Make sure the storage location is accessible.")