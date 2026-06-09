#!/usr/bin/env python3
"""
Test script for the unified LLM client with automatic fallback.
"""

import asyncio
import logging
import json
from neuraflow.llm.unified_client import unified_llm_client, generate_response, parse_intent_unified

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def test_unified_client():
    """Test the unified client functionality."""
    
    print("🧪 Testing Unified LLM Client")
    print("=" * 50)
    
    # Check client status
    status = unified_llm_client.get_status()
    print("📊 Client Status:")
    print(json.dumps(status, indent=2, default=str))
    
    if not unified_llm_client.is_available:
        print("❌ No LLM clients available - check your API keys")
        return False
    
    # Test 1: Simple generation
    print("\n🧪 Test 1: Simple LLM Generation")
    try:
        result = await generate_response(
            system_prompt="You are a helpful assistant for robot operations.",
            user_message="Hello, can you help me understand robot tasks?",
            temperature=0.7,
            max_tokens=100
        )
        
        print(f"✅ Response generated successfully")
        print(f"🤖 LLM Client Used: {result.get('llm_client', 'unknown')}")
        print(f"🔄 Fallback Used: {result.get('fallback_used', False)}")
        print(f"📝 Response: {result.get('response', '')[:200]}...")
        print(f"🔢 Tokens: {result.get('usage', {}).get('total_tokens', 0)}")
        
    except Exception as e:
        print(f"❌ Test 1 failed: {e}")
        return False
    
    # Test 2: Intent parsing
    print("\n🧪 Test 2: Intent Parsing")
    try:
        intent_result = await parse_intent_unified(
            user_instruction="Move the blue box from shelf A2 to the shipping area",
            context={"warehouse_layout": "3-zone warehouse", "available_robots": ["cobot1", "mobile1"]}
        )
        
        print(f"✅ Intent parsed successfully")
        print(f"🤖 LLM Client Used: {intent_result.get('llm_client', 'unknown')}")
        print(f"🎯 Intent: {intent_result.get('intent', 'unknown')}")
        print(f"📦 Objects: {intent_result.get('objects', [])}")
        print(f"📍 Locations: {intent_result.get('locations', [])}")
        print(f"⚡ Urgency: {intent_result.get('urgency', 'unknown')}")
        print(f"🎯 Confidence: {intent_result.get('confidence', 0.0)}")
        
    except Exception as e:
        print(f"❌ Test 2 failed: {e}")
        return False
    
    # Test 3: Conversation history
    print("\n🧪 Test 3: Conversation with History")
    try:
        conversation = [
            {"role": "user", "content": "What robots are available?"},
            {"role": "assistant", "content": "I can see cobot1 and mobile1 are available."}
        ]
        
        result = await generate_response(
            system_prompt="You are managing warehouse robots.",
            user_message="Which one should I use for picking tasks?",
            conversation_history=conversation,
            max_tokens=150
        )
        
        print(f"✅ Conversation response generated")
        print(f"🤖 LLM Client Used: {result.get('llm_client', 'unknown')}")
        print(f"📝 Response: {result.get('response', '')[:200]}...")
        
    except Exception as e:
        print(f"❌ Test 3 failed: {e}")
        return False
    
    # Test 4: Check fallback statistics
    print("\n📊 Fallback Statistics:")
    final_status = unified_llm_client.get_status()
    print(f"Fallback count: {final_status['unified']['fallback_count']}")
    
    return True

async def test_gemini_preference():
    """Test switching to prefer Gemini over Groq."""
    
    print("\n🔄 Testing Gemini Preference Switch")
    print("-" * 40)
    
    # Switch to prefer Gemini
    unified_llm_client.prefer_gemini()
    
    try:
        result = await generate_response(
            system_prompt="You are a robot operations assistant.",
            user_message="Explain the importance of safety in robotics briefly.",
            max_tokens=100
        )
        
        print(f"✅ Response with Gemini preference")
        print(f"🤖 LLM Client Used: {result.get('llm_client', 'unknown')}")
        print(f"📝 Response: {result.get('response', '')[:150]}...")
        
    except Exception as e:
        print(f"❌ Gemini preference test failed: {e}")
    
    # Reset to default
    unified_llm_client.reset_preference()
    print("🔄 Reset to default preference (Groq first)")

if __name__ == "__main__":
    print("🚀 Starting Unified LLM Client Tests")
    
    async def run_all_tests():
        success = await test_unified_client()
        
        if success:
            await test_gemini_preference()
            print("\n🎉 All tests completed successfully!")
            print(f"Final status: {unified_llm_client.get_status()}")
        else:
            print("\n❌ Tests failed - check your configuration")
    
    asyncio.run(run_all_tests())