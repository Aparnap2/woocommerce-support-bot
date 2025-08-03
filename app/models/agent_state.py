"""Core agent state management models with typed interfaces."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class MessageRole(str, Enum):
    """Message role enumeration."""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class Message(BaseModel):
    """Individual message in conversation."""
    id: str = Field(default_factory=lambda: str(uuid4()))
    role: MessageRole
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class UIComponentType(str, Enum):
    """UI component type enumeration."""
    ORDER_STATUS = "orderStatus"
    REFUND_PROCESSOR = "refundProcessor"
    PRODUCT_INFO = "productInfo"
    SUPPORT_ANALYTICS = "supportAnalytics"
    SHIPPING_TRACKER = "shippingTracker"
    DELIVERY_ESTIMATOR = "deliveryEstimator"
    RETURN_LABEL_GENERATOR = "returnLabelGenerator"
    REFUND_STATUS_TRACKER = "refundStatusTracker"
    PRODUCT_CAROUSEL = "productCarousel"
    RECOMMENDATION_GRID = "recommendationGrid"
    METRICS_DASHBOARD = "metricsDashboard"
    PERFORMANCE_CHART = "performanceChart"


class UIMessage(BaseModel):
    """UI component message for generative interface."""
    id: str = Field(default_factory=lambda: str(uuid4()))
    name: UIComponentType
    props: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class CustomerTier(str, Enum):
    """Customer support tier levels."""
    STANDARD = "standard"
    PREMIUM = "premium"
    ENTERPRISE = "enterprise"


class NotificationSettings(BaseModel):
    """Customer notification preferences."""
    email_enabled: bool = True
    sms_enabled: bool = False
    push_enabled: bool = True
    marketing_enabled: bool = False


class CustomerPreferences(BaseModel):
    """Customer preferences and settings."""
    communication_channel: str = "chat"
    language: str = "en"
    timezone: str = "UTC"
    notifications: NotificationSettings = Field(default_factory=NotificationSettings)
    ui_theme: str = "auto"


class OrderSummary(BaseModel):
    """Summary of customer order for context."""
    order_id: str
    total: float
    status: str
    created_at: datetime
    item_count: int


class CustomerContext(BaseModel):
    """Customer context and profile information."""
    customer_id: str
    email: str
    name: Optional[str] = None
    phone: Optional[str] = None
    order_history: List[OrderSummary] = Field(default_factory=list)
    support_tier: CustomerTier = CustomerTier.STANDARD
    preferences: CustomerPreferences = Field(default_factory=CustomerPreferences)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_active: datetime = Field(default_factory=datetime.utcnow)


class OrderStatus(str, Enum):
    """Order status enumeration."""
    PENDING = "pending"
    PROCESSING = "processing"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class Address(BaseModel):
    """Address information."""
    street: str
    city: str
    state: str
    postal_code: str
    country: str
    is_default: bool = False


class OrderItem(BaseModel):
    """Individual item in an order."""
    product_id: str
    name: str
    sku: str
    quantity: int
    price: float
    variant: Optional[Dict[str, str]] = None
    image: Optional[str] = None


class OrderData(BaseModel):
    """Complete order information."""
    id: str
    customer_id: str
    status: OrderStatus
    items: List[OrderItem]
    subtotal: float
    tax: float
    shipping: float
    total: float
    shipping_address: Address
    billing_address: Address
    tracking_number: Optional[str] = None
    estimated_delivery: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class ProductVariant(BaseModel):
    """Product variant information."""
    id: str
    name: str
    price: float
    sku: str
    inventory: int
    attributes: Dict[str, str] = Field(default_factory=dict)


class ProductReviews(BaseModel):
    """Product review summary."""
    average_rating: float
    total_reviews: int
    rating_distribution: Dict[str, int] = Field(default_factory=dict)


class ProductData(BaseModel):
    """Product information."""
    id: str
    name: str
    description: str
    price: float
    compare_at_price: Optional[float] = None
    sku: str
    inventory: int
    images: List[str] = Field(default_factory=list)
    variants: List[ProductVariant] = Field(default_factory=list)
    categories: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    reviews: Optional[ProductReviews] = None
    in_stock: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class IssueMetric(BaseModel):
    """Support issue metric."""
    issue_type: str
    count: int
    percentage: float


class AgentMetrics(BaseModel):
    """Agent performance metrics."""
    agent_id: str
    resolution_rate: float
    avg_response_time: float
    satisfaction_score: float
    tickets_handled: int


class SupportMetrics(BaseModel):
    """Support analytics and metrics."""
    ticket_count: int
    avg_response_time: str
    satisfaction_score: float
    top_issues: List[IssueMetric] = Field(default_factory=list)
    resolution_rate: float
    agent_performance: List[AgentMetrics] = Field(default_factory=list)
    period_start: datetime
    period_end: datetime


class SessionMetadata(BaseModel):
    """Session metadata and tracking information."""
    session_id: str = Field(default_factory=lambda: str(uuid4()))
    user_agent: Optional[str] = None
    ip_address: Optional[str] = None
    referrer: Optional[str] = None
    device_type: Optional[str] = None
    browser: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_activity: datetime = Field(default_factory=datetime.utcnow)
    expires_at: Optional[datetime] = None


class ConversationState(BaseModel):
    """Current conversation state and context."""
    current_intent: str = "general"
    confidence_score: float = 0.0
    context_data: Dict[str, Any] = Field(default_factory=dict)
    last_agent: Optional[str] = None
    requires_escalation: bool = False
    session_id: Optional[str] = None


class AgentAction(BaseModel):
    """Agent action tracking for audit and analysis."""
    action_id: str = Field(default_factory=lambda: str(uuid4()))
    agent_type: str
    action_type: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    result: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    execution_time_ms: Optional[int] = None
    success: bool = True
    error_message: Optional[str] = None


class AgentState(BaseModel):
    """Complete agent state for e-commerce support interactions."""
    conversation_id: str = Field(default_factory=lambda: str(uuid4()))
    customer_context: Optional[CustomerContext] = None
    conversation_state: Optional[ConversationState] = None
    messages: List[Message] = Field(default_factory=list)
    ui_messages: List[UIMessage] = Field(default_factory=list)
    agent_actions: List[AgentAction] = Field(default_factory=list)
    escalation_level: int = 0
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert state to dictionary for serialization."""
        return {
            "conversation_id": self.conversation_id,
            "customer_context": self.customer_context.model_dump() if self.customer_context else None,
            "conversation_state": self.conversation_state.model_dump() if self.conversation_state else None,
            "messages": [msg.model_dump() for msg in self.messages],
            "ui_messages": [ui_msg.model_dump() for ui_msg in self.ui_messages],
            "agent_actions": [action.model_dump() for action in self.agent_actions],
            "escalation_level": self.escalation_level,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }


class EcommerceAgentState(BaseModel):
    """Core agent state with typed message and UI arrays."""
    messages: List[Message] = Field(default_factory=list)
    ui: List[UIMessage] = Field(default_factory=list)
    customer_context: Optional[CustomerContext] = None
    order_data: Optional[OrderData] = None
    product_data: Optional[ProductData] = None
    support_metrics: Optional[SupportMetrics] = None
    conversation_id: str = Field(default_factory=lambda: str(uuid4()))
    session_metadata: SessionMetadata = Field(default_factory=SessionMetadata)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        """Pydantic configuration."""
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            UUID: lambda v: str(v)
        }