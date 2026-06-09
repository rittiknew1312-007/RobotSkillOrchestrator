#!/usr/bin/env python3
"""
Test script to diagnose Groq API connection issues.
"""

import os
import asyncio
import logging
from dotenv import load_dotenv
from groq import Groq, AsyncGroq

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def test_groq_connection():
    """Test Groq API connection with detailed error reporting."""
    
    # Load environment
    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")
    
    print(f"🔑 API Key present: {'Yes' if api_key else 'No'}")
    if api_key:
        print(f"🔑 API Key starts with: {api_key[:10]}...")
    
    if not api_key:
        print("❌ GROQ_API_KEY not found in environment")
        return False
    
    # Test async client
    print("\n🧪 Testing Async Groq Client...")
    try:
        async_client = AsyncGroq(api_key=api_key, timeout=10)
        
        response = await async_client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": "Hello, just testing connection. Respond briefly."}
            ],
            max_tokens=50,
            temperature=0.5
        )
        
        print("✅ Async client connection successful!")
        print(f"📝 Response: {response.choices[0].message.content}")
        print(f"🔢 Tokens used: {response.usage.total_tokens}")
        
    except Exception as e:
        print(f"❌ Async client failed: {type(e).__name__}: {e}")
        return False
    
    # Test sync client
    print("\n🧪 Testing Sync Groq Client...")
    try:
        sync_client = Groq(api_key=api_key, timeout=10)
        
        response = sync_client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": "Hello, just testing sync connection. Respond briefly."}
            ],
            max_tokens=50,
            temperature=0.5
        )
        
        print("✅ Sync client connection successful!")
        print(f"📝 Response: {response.choices[0].message.content}")
        print(f"🔢 Tokens used: {response.usage.total_tokens}")
        
    except Exception as e:
        print(f"❌ Sync client failed: {type(e).__name__}: {e}")
        return False
    
    return True

def test_network_connectivity():
    """Test basic network connectivity to Groq servers."""
    import urllib.request
    import socket
    
    print("\n🌐 Testing network connectivity...")
    
    # Test DNS resolution
    try:
        socket.gethostbyname('api.groq.com')
        print("✅ DNS resolution for api.groq.com successful")
    except Exception as e:
        print(f"❌ DNS resolution failed: {e}")
        return False
    
    # Test HTTP connection
    try:
        response = urllib.request.urlopen('https://api.groq.com', timeout=10)
        print("✅ HTTPS connection to api.groq.com successful")
    except Exception as e:
        print(f"❌ HTTPS connection failed: {e}")
        return False
    
    return True

if __name__ == "__main__":
    print("🔍 Groq API Connection Diagnostic Tool")
    print("=" * 50)
    
    # Test network first
    network_ok = test_network_connectivity()
    
    if network_ok:
        # Test API connection
        success = asyncio.run(test_groq_connection())
        
        if success:
            print("\n🎉 All tests passed! Groq connection is working.")
        else:
            print("\n❌ Connection tests failed. Check your API key and network.")
    else:
        print("\n❌ Network connectivity issues detected.")