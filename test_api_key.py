#!/usr/bin/env python3
"""
Test script to specifically validate Groq API key.
"""

import os
import requests
from dotenv import load_dotenv

def test_api_key():
    """Test if the API key is valid by making a direct HTTP request."""
    
    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")
    
    if not api_key:
        print("❌ GROQ_API_KEY not found")
        return False
    
    print(f"🔑 Testing API key: {api_key[:10]}...")
    
    # Direct API call to test authentication
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": "llama-3.1-8b-instant",
        "messages": [{"role": "user", "content": "test"}],
        "max_tokens": 10
    }
    
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        
        print(f"📡 Response status: {response.status_code}")
        print(f"📝 Response headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            print("✅ API key is valid and working!")
            data = response.json()
            print(f"🤖 Response: {data['choices'][0]['message']['content']}")
            return True
        elif response.status_code == 401:
            print("❌ API key is invalid or expired")
            print(f"Error: {response.text}")
            return False
        elif response.status_code == 403:
            print("❌ API access forbidden (possible network/geographic restriction)")
            print(f"Error: {response.text}")
            return False
        else:
            print(f"❌ Unexpected error: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Network error: {e}")
        return False

def suggest_solutions():
    """Suggest potential solutions based on the error."""
    print("\n🔧 Potential Solutions:")
    print("1. Check if you're behind a corporate firewall blocking external APIs")
    print("2. Try connecting from a different network (mobile hotspot)")
    print("3. Verify your API key at https://console.groq.com/")
    print("4. Check if your region has access to Groq APIs")
    print("5. Try using a VPN if geographic restrictions apply")
    print("6. Generate a new API key if the current one is expired")

if __name__ == "__main__":
    print("🔍 Groq API Key Validation Test")
    print("=" * 40)
    
    success = test_api_key()
    
    if not success:
        suggest_solutions()
        
        # Alternative: suggest using a fallback LLM
        print("\n🔄 Alternative Solution:")
        print("Configure the system to use Gemini as fallback when Groq fails")