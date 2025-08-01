"""OpenRouter LLM service with automatic fallback capabilities."""

import asyncio
import json
import logging
import time
from typing import Any, Dict, List, Optional, Union, Type
from dataclasses import dataclass
from enum import Enum
import httpx
from pydantic import BaseModel, ValidationError

from app.config import settings

logger = logging.getLogger(__name__)


class ErrorType(str, Enum):
    """Error type classification for LLM responses."""
    RATE_LIMIT = "rate_limit"
    AUTHENTICATION = "authentication"
    MODEL_UNAVAILABLE = "model_unavailable"
    VALIDATION_ERROR = "validation_error"
    NETWORK_ERROR = "network_error"
    TIMEOUT = "timeout"
    UNKNOWN = "unknown"


@dataclass
class LLMResponse:
    """Response from LLM with metadata."""
    content: str
    model_used: str
    confidence_score: float
    usage: Dict[str, int]
    success: bool
    response_time: float = 0.0
    error: Optional[str] = None
    error_type: Optional[ErrorType] = None
    structured_data: Optional[Dict[str, Any]] = None


class OpenRouterService:
    """Service for interacting with OpenRouter API with fallback support."""
    
    def __init__(self):
        self.api_key = settings.openrouter_api_key
        self.base_url = settings.openrouter_base_url
        self.primary_model = settings.openrouter_primary_model
        self.fallback_models = settings.fallback_models_list
        
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": settings.http_referer,
            "X-Title": settings.x_title,
            "Content-Type": "application/json",
        }
        
        # Rate limiting and retry configuration
        self.max_retries = 3
        self.retry_delay = 1.0  # seconds
    
    def _classify_error(self, error: Exception) -> ErrorType:
        """Classify error type for better handling."""
        if isinstance(error, httpx.HTTPStatusError):
            status_code = error.response.status_code
            if status_code == 401:
                return ErrorType.AUTHENTICATION
            elif status_code == 429:
                return ErrorType.RATE_LIMIT
            elif status_code in [503, 502, 504]:
                return ErrorType.MODEL_UNAVAILABLE
            else:
                return ErrorType.UNKNOWN
        elif isinstance(error, httpx.TimeoutException):
            return ErrorType.TIMEOUT
        elif isinstance(error, httpx.RequestError):
            return ErrorType.NETWORK_ERROR
        elif isinstance(error, (json.JSONDecodeError, ValidationError)):
            return ErrorType.VALIDATION_ERROR
        else:
            return ErrorType.UNKNOWN

    async def _make_request_with_retry(
        self, 
        model: str, 
        messages: List[Dict[str, str]], 
        **kwargs
    ) -> tuple[Dict[str, Any], float]:
        """
        Make a request to OpenRouter API with retry logic.
        
        Args:
            model: Model identifier
            messages: List of message objects
            **kwargs: Additional parameters
            
        Returns:
            Tuple of (API response dictionary, response time)
        """
        payload = {
            "model": model,
            "messages": messages,
            **kwargs
        }
        
        last_error = None
        for attempt in range(self.max_retries):
            start_time = time.time()
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    response = await client.post(
                        f"{self.base_url}/chat/completions",
                        headers=self.headers,
                        json=payload
                    )
                    response.raise_for_status()
                    response_time = time.time() - start_time
                    return response.json(), response_time
                    
            except httpx.HTTPStatusError as e:
                last_error = e
                if e.response.status_code == 429:  # Rate limit
                    wait_time = self.retry_delay * (2 ** attempt)
                    logger.warning(f"Rate limited, waiting {wait_time}s before retry {attempt + 1}")
                    await asyncio.sleep(wait_time)
                    continue
                else:
                    raise
            except (httpx.RequestError, httpx.TimeoutException) as e:
                last_error = e
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (2 ** attempt)
                    logger.warning(f"Request failed, retrying in {wait_time}s (attempt {attempt + 1})")
                    await asyncio.sleep(wait_time)
                    continue
                else:
                    raise
        
        # If we get here, all retries failed
        raise last_error
    
    def _calculate_confidence_score(self, response: Dict[str, Any], response_time: float, model: str) -> float:
        """
        Calculate confidence score based on response metadata.
        
        Args:
            response: API response
            response_time: Time taken for the response
            model: Model used for the response
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        choice = response.get("choices", [{}])[0]
        finish_reason = choice.get("finish_reason", "")
        content = choice.get("message", {}).get("content", "")
        
        # Base score from finish reason
        base_score = 0.5
        if finish_reason == "stop":
            base_score = 0.9
        elif finish_reason == "length":
            base_score = 0.7
        elif finish_reason == "content_filter":
            base_score = 0.3
        
        # Adjust based on response time (faster responses generally more confident)
        time_factor = 1.0
        if response_time < 1.0:
            time_factor = 1.1
        elif response_time > 10.0:
            time_factor = 0.9
        
        # Adjust based on content length (very short responses might be less reliable)
        content_factor = 1.0
        if len(content.strip()) < 10:
            content_factor = 0.8
        elif len(content.strip()) > 100:
            content_factor = 1.05
        
        # Model-specific adjustments (primary model gets slight boost)
        model_factor = 1.1 if model == self.primary_model else 1.0
        
        # Calculate final score with bounds checking
        final_score = base_score * time_factor * content_factor * model_factor
        return max(0.0, min(1.0, final_score))
    
    def _parse_structured_output(self, content: str, schema: Type[BaseModel]) -> tuple[str, Optional[Dict[str, Any]]]:
        """
        Parse and validate structured output using Pydantic schema.
        
        Args:
            content: Raw content from LLM
            schema: Pydantic model class for validation
            
        Returns:
            Tuple of (processed content, structured data dict)
        """
        try:
            # Try to parse as JSON first
            parsed_content = json.loads(content)
            validated_output = schema(**parsed_content)
            return validated_output.model_dump_json(), validated_output.model_dump()
        except json.JSONDecodeError:
            # If not valid JSON, try to extract JSON from the content
            import re
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                try:
                    parsed_content = json.loads(json_match.group())
                    validated_output = schema(**parsed_content)
                    return validated_output.model_dump_json(), validated_output.model_dump()
                except (json.JSONDecodeError, ValidationError):
                    pass
            raise ValidationError("Could not parse structured output")
        except ValidationError as e:
            raise ValidationError(f"Schema validation failed: {e}")

    async def process_with_fallback(
        self,
        prompt: str,
        system_message: Optional[str] = None,
        structured_output: Optional[Type[BaseModel]] = None,
        **kwargs
    ) -> LLMResponse:
        """
        Process prompt with automatic fallback to alternative models.
        
        Args:
            prompt: User prompt
            system_message: Optional system message
            structured_output: Optional Pydantic model class for structured output
            **kwargs: Additional parameters for the API
            
        Returns:
            LLMResponse with content and metadata
        """
        messages = []
        if system_message:
            messages.append({"role": "system", "content": system_message})
        messages.append({"role": "user", "content": prompt})
        
        # Try primary model first
        models_to_try = [self.primary_model] + self.fallback_models
        last_error = None
        last_error_type = None
        
        for model in models_to_try:
            try:
                logger.info(f"Attempting request with model: {model}")
                
                request_kwargs = kwargs.copy()
                if structured_output:
                    # Add structured output parameters if supported
                    request_kwargs["response_format"] = {"type": "json_object"}
                    # Add instruction for JSON output in system message if not already present
                    if system_message and "json" not in system_message.lower():
                        messages[0]["content"] += "\n\nPlease respond with valid JSON format."
                    elif not system_message:
                        messages.insert(0, {"role": "system", "content": "Please respond with valid JSON format."})
                
                response, response_time = await self._make_request_with_retry(model, messages, **request_kwargs)
                
                content = response["choices"][0]["message"]["content"]
                confidence_score = self._calculate_confidence_score(response, response_time, model)
                usage = response.get("usage", {})
                structured_data = None
                
                # If structured output is requested, validate the response
                if structured_output:
                    try:
                        content, structured_data = self._parse_structured_output(content, structured_output)
                    except ValidationError as e:
                        logger.warning(f"Structured output validation failed for {model}: {e}")
                        last_error = str(e)
                        last_error_type = ErrorType.VALIDATION_ERROR
                        continue
                
                logger.info(f"Successfully processed request with model: {model}")
                return LLMResponse(
                    content=content,
                    model_used=model,
                    confidence_score=confidence_score,
                    usage=usage,
                    success=True,
                    response_time=response_time,
                    structured_data=structured_data
                )
                
            except Exception as e:
                error_type = self._classify_error(e)
                error_msg = str(e)
                
                logger.warning(f"Error with model {model} ({error_type}): {error_msg}")
                last_error = error_msg
                last_error_type = error_type
                
                # For certain error types, don't try other models
                if error_type in [ErrorType.AUTHENTICATION, ErrorType.VALIDATION_ERROR]:
                    break
                
                continue
        
        # All models failed
        error_msg = f"All models failed: {models_to_try}. Last error: {last_error}"
        logger.error(error_msg)
        return LLMResponse(
            content="",
            model_used="",
            confidence_score=0.0,
            usage={},
            success=False,
            error=error_msg,
            error_type=last_error_type
        )
    
    async def health_check(self) -> bool:
        """
        Check if OpenRouter service is available.
        
        Returns:
            bool: True if service is healthy, False otherwise
        """
        try:
            response = await self.process_with_fallback(
                "Hello, this is a health check.",
                max_tokens=10
            )
            return response.success
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False


# Global OpenRouter service instance
openrouter_service = OpenRouterService()