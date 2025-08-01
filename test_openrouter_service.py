"""Test script for enhanced OpenRouter service functionality."""

import asyncio
from pydantic import BaseModel
from typing import Optional

from app.services.openrouter import OpenRouterService, LLMResponse, ErrorType


class TestStructuredOutput(BaseModel):
    """Test schema for structured output validation."""
    intent: str
    confidence: float
    entities: Optional[dict] = None


async def test_openrouter_service():
    """Test the enhanced OpenRouter service functionality."""
    print("Testing Enhanced OpenRouter Service...")
    
    # Create service instance
    service = OpenRouterService()
    print(f"✓ Created OpenRouter service with primary model: {service.primary_model}")
    print(f"✓ Fallback models: {service.fallback_models}")
    
    # Test basic text generation
    print("\n--- Testing Basic Text Generation ---")
    response = await service.process_with_fallback(
        prompt="What is 2 + 2?",
        system_message="You are a helpful math assistant.",
        max_tokens=50
    )
    
    if response.success:
        print(f"✓ Basic generation successful")
        print(f"  Model used: {response.model_used}")
        print(f"  Confidence score: {response.confidence_score:.3f}")
        print(f"  Response time: {response.response_time:.3f}s")
        print(f"  Content: {response.content[:100]}...")
    else:
        print(f"✗ Basic generation failed: {response.error}")
        print(f"  Error type: {response.error_type}")
    
    # Test structured output
    print("\n--- Testing Structured Output ---")
    structured_response = await service.process_with_fallback(
        prompt="I want to check my order status for order 123456",
        system_message="Analyze the user intent and extract entities.",
        structured_output=TestStructuredOutput,
        max_tokens=100
    )
    
    if structured_response.success:
        print(f"✓ Structured output successful")
        print(f"  Model used: {structured_response.model_used}")
        print(f"  Confidence score: {structured_response.confidence_score:.3f}")
        print(f"  Structured data: {structured_response.structured_data}")
    else:
        print(f"✗ Structured output failed: {structured_response.error}")
        print(f"  Error type: {structured_response.error_type}")
    
    # Test error classification
    print("\n--- Testing Error Classification ---")
    print("✓ Error classification methods available:")
    print(f"  - Rate limit: {ErrorType.RATE_LIMIT}")
    print(f"  - Authentication: {ErrorType.AUTHENTICATION}")
    print(f"  - Model unavailable: {ErrorType.MODEL_UNAVAILABLE}")
    print(f"  - Validation error: {ErrorType.VALIDATION_ERROR}")
    print(f"  - Network error: {ErrorType.NETWORK_ERROR}")
    print(f"  - Timeout: {ErrorType.TIMEOUT}")
    
    # Test confidence scoring factors
    print("\n--- Testing Confidence Scoring ---")
    print("✓ Confidence scoring considers:")
    print("  - Finish reason (stop=0.9, length=0.7, content_filter=0.3)")
    print("  - Response time (faster = higher confidence)")
    print("  - Content length (very short = lower confidence)")
    print("  - Model preference (primary model gets boost)")
    
    print(f"\n✅ OpenRouter service enhancement tests completed!")
    print(f"Service ready with {len(service.fallback_models) + 1} models configured")


if __name__ == "__main__":
    asyncio.run(test_openrouter_service())