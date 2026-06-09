#!/usr/bin/env python3
"""
Test script to verify LLM integration is working
"""

import asyncio
import os
import sys

# Add the project root to Python path
sys.path.append('/Users/rittik.basumerckgroup.com/Documents/My_Data/Topicforpost/RobotSkillOrchestrator')

async def test_groq_integration():
    """Test Groq LLM integration"""
    try:
        from neuraflow.llm.groq_client import GroqClient, GroqConfig
        
        # Initialize with API key
        GROQ_API_KEY = os.getenv('GROQ_API_KEY')
        
        if not GROQ_API_KEY:
            print("❌ No Groq API key found")
            return False
            
        print(f"🔑 Using Groq API Key: {GROQ_API_KEY[:20]}...")
        
        groq_config = GroqConfig(
            api_key=GROQ_API_KEY, 
            model="llama-3.1-70b-versatile", 
            max_tokens=500,
            temperature=0.7
        )
        groq_client = GroqClient(groq_config)
        print("✅ Groq client initialized")
        
        # Test with a simple robotics prompt
        prompt = "You are the Orchestrator Agent in a multi-robot factory. Task: Move item from Shelf-A3 to Pack-Station-2. Analyze this task in 1-2 sentences about orchestrating robots."
        
        print("🧠 Testing LLM call...")
        response = await groq_client.generate_async(
            system_prompt="You are a specialized AI agent in a multi-robot factory system.",
            user_message=prompt,
            temperature=0.7
        )
        
        print("✅ LLM Response received:")
        print(f"📝 Content: {response.get('response', 'No response')}")
        print(f"🔢 Tokens used: {response.get('usage', {}).get('total_tokens', 'Unknown')}")
        
        return True
        
    except Exception as e:
        print(f"❌ LLM integration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_agent_reasoning():
    """Test the agent reasoning function from the demo server"""
    try:
        # Import the function from our demo server
        from demo_websocket_server import get_real_agent_reasoning, REAL_LLM_AVAILABLE
        
        print(f"🤖 Real LLM Available: {REAL_LLM_AVAILABLE}")
        
        # Test each agent
        agents = ["Orchestrator", "Perception", "Planning", "Skill Discovery", "Safety", "Execution", "Feedback"]
        task = "Move item from Shelf-A3 to Pack-Station-2"
        
        for agent in agents:
            print(f"\n🎯 Testing {agent} agent...")
            result = await get_real_agent_reasoning(agent, task)
            print(f"   💭 Reasoning: {result['reasoning']}")
            print(f"   📊 Confidence: {result['confidence']:.2%}")
            
        return True
        
    except Exception as e:
        print(f"❌ Agent reasoning test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Run all tests"""
    print("🚀 Starting LLM Integration Tests")
    print("=" * 50)
    
    # Test 1: Direct Groq client
    print("\n1️⃣ Testing Direct Groq Client:")
    groq_success = await test_groq_integration()
    
    # Test 2: Agent reasoning functions
    print("\n2️⃣ Testing Agent Reasoning Functions:")
    agent_success = await test_agent_reasoning()
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 TEST SUMMARY:")
    print(f"   Groq Client: {'✅ PASS' if groq_success else '❌ FAIL'}")
    print(f"   Agent Reasoning: {'✅ PASS' if agent_success else '❌ FAIL'}")
    
    if groq_success and agent_success:
        print("\n🎉 ALL TESTS PASSED - LLM Integration is working!")
        return True
    else:
        print("\n⚠️ Some tests failed - Check error messages above")
        return False

if __name__ == "__main__":
    asyncio.run(main())
