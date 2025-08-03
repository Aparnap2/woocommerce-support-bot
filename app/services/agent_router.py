"""Intelligent agent routing system for e-commerce support."""

import logging
from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel

from app.models import EcommerceAgentState, Message, CustomerContext
from app.services.openrouter import openrouter_service, LLMResponse
from app.utils.security import sanitize_log_input

logger = logging.getLogger(__name__)


class AgentType(str, Enum):
    """Available specialist agent types."""
    ORDER_STATUS = "order_status"
    REFUND_PROCESSING = "refund_processing"
    PRODUCT_INFO = "product_info"
    SUPPORT_ANALYTICS = "support_analytics"
    GENERAL_SUPPORT = "general_support"


class IntentClassification(BaseModel):
    """Intent classification result."""
    intent: AgentType
    confidence: float
    entities: Dict[str, Any]
    reasoning: str


class RoutingDecision(BaseModel):
    """Agent routing decision with context."""
    agent_type: AgentType
    confidence: float
    context_factors: Dict[str, Any]
    routing_reason: str
    fallback_agents: List[AgentType]


class AgentRouter:
    """Intelligent routing system for directing queries to specialist agents."""
    
    def __init__(self):
        self.intent_patterns = {
            AgentType.ORDER_STATUS: [
                "order status", "track order", "where is my order", "order tracking",
                "delivery status", "shipping status", "order update", "order progress",
                "order #", "order number", "tracking number", "when will it arrive",
                "status of my order", "check order", "order arrived"
            ],
            AgentType.REFUND_PROCESSING: [
                "refund", "return", "cancel order", "money back", "exchange",
                "damaged item", "wrong item", "defective", "not satisfied",
                "want to return", "process refund", "return policy"
            ],
            AgentType.PRODUCT_INFO: [
                "product information", "product details", "specifications", "features",
                "availability", "in stock", "price", "compare products", "recommend",
                "product search", "find product", "product catalog", "variants"
            ],
            AgentType.SUPPORT_ANALYTICS: [
                "analytics", "metrics", "performance", "statistics", "reports",
                "dashboard", "kpi", "support metrics", "agent performance",
                "customer satisfaction", "resolution rate"
            ]
        }
        
        # Context factors that influence routing decisions
        self.context_weights = {
            "customer_tier": 0.2,
            "order_history": 0.15,
            "previous_interactions": 0.25,
            "urgency_indicators": 0.3,
            "complexity_score": 0.1
        }

    async def classify_intent(self, message: str, conversation_history: List[Message]) -> IntentClassification:
        """
        Classify user intent using LLM with pattern matching fallback.
        
        Args:
            message: User message to classify
            conversation_history: Previous conversation messages
            
        Returns:
            IntentClassification with intent, confidence, and entities
        """
        # Build context from conversation history
        context = self._build_conversation_context(conversation_history)
        
        # Create system prompt for intent classification
        system_prompt = f"""You are an intent classification system for e-commerce customer support.
        
Available agent types:
- order_status: Order tracking, delivery status, shipping inquiries
- refund_processing: Returns, refunds, exchanges, damaged items
- product_info: Product details, availability, recommendations, search
- support_analytics: Metrics, reports, performance data (admin only)
- general_support: General questions, account issues, other support

Conversation context: {context}

Analyze the user message and respond with JSON containing:
- intent: one of the agent types above
- confidence: float between 0.0 and 1.0
- entities: dict with extracted entities (order_id, product_id, etc.)
- reasoning: brief explanation of classification decision

Be precise and consider the conversation context."""

        try:
            response = await openrouter_service.process_with_fallback(
                prompt=f"User message: {message}",
                system_message=system_prompt,
                structured_output=IntentClassification,
                max_tokens=200,
                temperature=0.1
            )
            
            if response.success and response.structured_data:
                return IntentClassification(**response.structured_data)
            else:
                logger.warning(f"LLM intent classification failed: {sanitize_log_input(response.error)}")
                return self._fallback_pattern_matching(message)
                
        except Exception as e:
            logger.error(f"Intent classification error: {sanitize_log_input(e)}")
            return self._fallback_pattern_matching(message)

    def _build_conversation_context(self, conversation_history: List[Message]) -> str:
        """Build conversation context summary for intent classification."""
        if not conversation_history:
            return "No previous conversation"
        
        recent_messages = conversation_history[-3:]  # Last 3 messages
        context_parts = []
        
        for msg in recent_messages:
            role = "User" if msg.role.value == "user" else "Assistant"
            content = msg.content[:100] + "..." if len(msg.content) > 100 else msg.content
            context_parts.append(f"{role}: {content}")
        
        return " | ".join(context_parts)

    def _fallback_pattern_matching(self, message: str) -> IntentClassification:
        """Fallback intent classification using pattern matching."""
        message_lower = message.lower()
        best_match = AgentType.GENERAL_SUPPORT
        best_score = 0.0
        matched_patterns = []
        
        for agent_type, patterns in self.intent_patterns.items():
            score = 0.0
            matches = []
            
            for pattern in patterns:
                if pattern in message_lower:
                    score += 1.0
                    matches.append(pattern)
            
            # Normalize score by number of patterns
            normalized_score = score / len(patterns) if patterns else 0.0
            
            if normalized_score > best_score:
                best_score = normalized_score
                best_match = agent_type
                matched_patterns = matches
        
        # Extract basic entities
        entities = self._extract_basic_entities(message)
        
        confidence = min(0.8, best_score * 2)  # Cap at 0.8 for pattern matching
        reasoning = f"Pattern matching found {len(matched_patterns)} matches: {matched_patterns[:3]}"
        
        return IntentClassification(
            intent=best_match,
            confidence=confidence,
            entities=entities,
            reasoning=reasoning
        )

    def _extract_basic_entities(self, message: str) -> Dict[str, Any]:
        """Extract basic entities using regex patterns."""
        import re
        entities = {}
        
        # Order ID patterns
        order_patterns = [
            r'order\s*#?\s*([A-Za-z0-9]{6,})',
            r'order\s+(?:number|id)\s*:?\s*([A-Za-z0-9]{6,})',
            r'\b([A-Za-z0-9]{8,})\b'  # Generic alphanumeric ID
        ]
        
        for pattern in order_patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                entities["order_id"] = match.group(1)
                break
        
        # Amount patterns for refunds
        amount_pattern = r'\$?(\d+(?:\.\d{2})?)'
        amount_match = re.search(amount_pattern, message)
        if amount_match:
            entities["amount"] = float(amount_match.group(1))
        
        # Product name patterns (simple word extraction)
        if any(word in message.lower() for word in ["product", "item", "buy", "purchase"]):
            # Extract potential product names (capitalized words)
            product_matches = re.findall(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b', message)
            if product_matches:
                entities["product_name"] = product_matches[0]
        
        return entities

    def _analyze_context_factors(self, state: EcommerceAgentState) -> Dict[str, float]:
        """Analyze conversation context factors for routing decisions."""
        factors = {}
        
        # Customer tier factor
        if state.customer_context:
            tier_scores = {"standard": 0.3, "premium": 0.7, "enterprise": 1.0}
            factors["customer_tier"] = tier_scores.get(state.customer_context.support_tier.value, 0.3)
        else:
            factors["customer_tier"] = 0.3
        
        # Order history factor
        if state.customer_context and state.customer_context.order_history:
            order_count = len(state.customer_context.order_history)
            factors["order_history"] = min(1.0, order_count / 10)  # Normalize to 0-1
        else:
            factors["order_history"] = 0.0
        
        # Previous interactions factor
        message_count = len(state.messages)
        factors["previous_interactions"] = min(1.0, message_count / 20)  # Normalize to 0-1
        
        # Urgency indicators
        urgency_keywords = ["urgent", "asap", "immediately", "emergency", "critical", "help"]
        recent_messages = state.messages[-3:] if state.messages else []
        urgency_score = 0.0
        
        for msg in recent_messages:
            if msg.role.value == "user":
                urgency_count = sum(1 for keyword in urgency_keywords if keyword in msg.content.lower())
                urgency_score += urgency_count * 0.2
        
        factors["urgency_indicators"] = min(1.0, urgency_score)
        
        # Complexity score based on message length and technical terms
        complexity_score = 0.0
        if recent_messages:
            avg_length = sum(len(msg.content) for msg in recent_messages) / len(recent_messages)
            complexity_score = min(1.0, avg_length / 200)  # Normalize based on 200 char average
        
        factors["complexity_score"] = complexity_score
        
        return factors

    async def route_to_agent(
        self, 
        message: str, 
        state: EcommerceAgentState
    ) -> RoutingDecision:
        """
        Route user message to appropriate specialist agent.
        
        Args:
            message: User message to route
            state: Current conversation state
            
        Returns:
            RoutingDecision with agent assignment and reasoning
        """
        # Classify intent
        intent_result = await self.classify_intent(message, state.messages)
        
        # Analyze context factors
        context_factors = self._analyze_context_factors(state)
        
        # Calculate weighted confidence score
        base_confidence = intent_result.confidence
        context_boost = sum(
            context_factors[factor] * weight 
            for factor, weight in self.context_weights.items()
        )
        
        final_confidence = min(1.0, base_confidence + (context_boost * 0.2))
        
        # Determine fallback agents
        fallback_agents = self._get_fallback_agents(intent_result.intent)
        
        # Build routing reason
        routing_reason = f"Intent: {intent_result.intent.value} (confidence: {intent_result.confidence:.2f}). "
        routing_reason += f"Context boost: {context_boost:.2f}. "
        routing_reason += f"Reasoning: {intent_result.reasoning}"
        
        # Special routing logic for admin-only features
        if intent_result.intent == AgentType.SUPPORT_ANALYTICS:
            if not state.customer_context or state.customer_context.support_tier != "enterprise":
                logger.info("Redirecting analytics request to general support (insufficient permissions)")
                return RoutingDecision(
                    agent_type=AgentType.GENERAL_SUPPORT,
                    confidence=0.9,
                    context_factors=context_factors,
                    routing_reason="Analytics access restricted to enterprise customers",
                    fallback_agents=[AgentType.GENERAL_SUPPORT]
                )
        
        return RoutingDecision(
            agent_type=intent_result.intent,
            confidence=final_confidence,
            context_factors=context_factors,
            routing_reason=routing_reason,
            fallback_agents=fallback_agents
        )

    def _get_fallback_agents(self, primary_agent: AgentType) -> List[AgentType]:
        """Get fallback agents for a primary agent type."""
        fallback_map = {
            AgentType.ORDER_STATUS: [AgentType.GENERAL_SUPPORT, AgentType.REFUND_PROCESSING],
            AgentType.REFUND_PROCESSING: [AgentType.ORDER_STATUS, AgentType.GENERAL_SUPPORT],
            AgentType.PRODUCT_INFO: [AgentType.GENERAL_SUPPORT, AgentType.ORDER_STATUS],
            AgentType.SUPPORT_ANALYTICS: [AgentType.GENERAL_SUPPORT],
            AgentType.GENERAL_SUPPORT: [AgentType.ORDER_STATUS, AgentType.PRODUCT_INFO]
        }
        
        return fallback_map.get(primary_agent, [AgentType.GENERAL_SUPPORT])

    def should_escalate_to_human(self, state: EcommerceAgentState, routing_decision: RoutingDecision) -> bool:
        """
        Determine if conversation should be escalated to human agent.
        
        Args:
            state: Current conversation state
            routing_decision: Current routing decision
            
        Returns:
            bool: True if escalation is recommended
        """
        # Escalation criteria
        escalation_factors = []
        
        # Low confidence in routing
        if routing_decision.confidence < 0.4:
            escalation_factors.append("Low routing confidence")
        
        # Multiple failed attempts
        failed_attempts = sum(1 for msg in state.messages[-6:] 
                            if msg.role.value == "assistant" and "sorry" in msg.content.lower())
        if failed_attempts >= 2:
            escalation_factors.append("Multiple failed attempts")
        
        # High urgency indicators
        if routing_decision.context_factors.get("urgency_indicators", 0) > 0.7:
            escalation_factors.append("High urgency indicators")
        
        # Premium/Enterprise customer with complex issue
        if (state.customer_context and 
            state.customer_context.support_tier.value in ["premium", "enterprise"] and
            routing_decision.context_factors.get("complexity_score", 0) > 0.7):
            escalation_factors.append("Premium customer with complex issue")
        
        # Long conversation without resolution
        if len(state.messages) > 15:
            escalation_factors.append("Extended conversation")
        
        should_escalate = len(escalation_factors) >= 2
        
        if should_escalate:
            logger.info(f"Recommending human escalation: {escalation_factors}")
        
        return should_escalate


# Global agent router instance
agent_router = AgentRouter()