#!/usr/bin/env python3
"""Test script to verify backend foundation setup."""

import asyncio
import sys
from pathlib import Path

# Add app directory to Python path
sys.path.insert(0, str(Path(__file__).parent))

from app.config import settings
from app.redis_client import redis_client
from app.services.openrouter import openrouter_service


async def test_configuration():
    """Test configuration loading."""
    print("Testing configuration...")
    print(f"App Name: {settings.app_name}")
    print(f"App Version: {settings.app_version}")
    print(f"Database URL: {settings.database_url[:20]}...")
    print(f"Redis URL: {settings.redis_url}")
    print(f"OpenRouter Primary Model: {settings.openrouter_primary_model}")
    print(f"Fallback Models: {settings.fallback_models_list}")
    print("✓ Configuration loaded successfully\n")


async def test_redis_connection():
    """Test Redis connection and basic operations."""
    print("Testing Redis connection...")
    try:
        await redis_client.connect()
        
        # Test basic operations
        test_key = "test:setup"
        test_value = {"message": "Hello Redis!", "timestamp": "2024-01-01"}
        
        # Set value
        success = await redis_client.set(test_key, test_value, ttl=60)
        assert success, "Failed to set Redis value"
        
        # Get value
        retrieved = await redis_client.get(test_key)
        assert retrieved == test_value, "Retrieved value doesn't match"
        
        # Test session operations
        session_id = "test_session_123"
        session_data = {"user_id": "user123", "conversation_id": "conv456"}
        
        success = await redis_client.set_session(session_id, session_data)
        assert success, "Failed to set session data"
        
        retrieved_session = await redis_client.get_session(session_id)
        assert retrieved_session == session_data, "Session data doesn't match"
        
        # Cleanup
        await redis_client.delete(test_key)
        await redis_client.delete_session(session_id)
        
        await redis_client.disconnect()
        print("✓ Redis connection and operations working correctly\n")
        
    except Exception as e:
        print(f"⚠ Redis test failed (service may not be running): {e}")
        print("  This is expected if Redis is not installed/running locally\n")
        return False
    
    return True


async def test_openrouter_service():
    """Test OpenRouter service configuration."""
    print("Testing OpenRouter service...")
    try:
        # Test service initialization
        assert openrouter_service.api_key, "OpenRouter API key not configured"
        assert openrouter_service.primary_model, "Primary model not configured"
        assert openrouter_service.fallback_models, "Fallback models not configured"
        
        print(f"Primary Model: {openrouter_service.primary_model}")
        print(f"Fallback Models: {openrouter_service.fallback_models}")
        print("✓ OpenRouter service configured correctly\n")
        
        # Note: We don't test actual API calls here to avoid using API credits
        # The health check in the main application will test actual connectivity
        
    except Exception as e:
        print(f"✗ OpenRouter service test failed: {e}\n")
        return False
    
    return True


async def main():
    """Run all tests."""
    print("=== Backend Foundation Setup Test ===\n")
    
    try:
        await test_configuration()
        
        redis_ok = await test_redis_connection()
        openrouter_ok = await test_openrouter_service()
        
        if redis_ok and openrouter_ok:
            print("=== All Tests Passed! ===")
            print("Backend foundation is set up correctly.")
            print("\nNext steps:")
            print("1. Set up your .env file with actual credentials")
            print("2. Start PostgreSQL and Redis services")
            print("3. Run: uvicorn app.main:app --reload")
            return True
        else:
            print("=== Some Tests Failed ===")
            print("Please check the error messages above.")
            return False
            
    except Exception as e:
        print(f"Test execution failed: {e}")
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)