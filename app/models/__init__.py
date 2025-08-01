"""Data models for SupportBot Pro agent state management."""

from .agent_state import (
    EcommerceAgentState,
    Message,
    UIMessage,
    CustomerContext,
    OrderData,
    ProductData,
    SupportMetrics,
    SessionMetadata,
    MessageRole,
    UIComponentType,
    CustomerTier,
    OrderStatus,
    Address,
    OrderItem,
    ProductVariant,
    ProductReviews,
    NotificationSettings,
    CustomerPreferences,
    OrderSummary,
    IssueMetric,
    AgentMetrics
)

from .state_reducers import StateReducers
from .state_manager import AgentStateManager, state_manager

__all__ = [
    "EcommerceAgentState",
    "Message",
    "UIMessage", 
    "CustomerContext",
    "OrderData",
    "ProductData",
    "SupportMetrics",
    "SessionMetadata",
    "MessageRole",
    "UIComponentType",
    "CustomerTier",
    "OrderStatus",
    "Address",
    "OrderItem",
    "ProductVariant",
    "ProductReviews",
    "NotificationSettings",
    "CustomerPreferences",
    "OrderSummary",
    "IssueMetric",
    "AgentMetrics",
    "StateReducers",
    "AgentStateManager",
    "state_manager"
]