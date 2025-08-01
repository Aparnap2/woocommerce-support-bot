# Design Document

## Overview

SupportBot Pro is an autonomous e-commerce customer support agent built on LangGraph's orchestration platform with generative UI capabilities. The system combines a robust Python FastAPI backend with TypeScript LangGraph agents that generate contextual React components in real-time based on customer interactions. The architecture leverages existing Python services (OpenRouter integration, state management, database operations) while adding LangGraph's StateGraph orchestration and generative UI capabilities on top.

The system operates without human intervention, using typed data flows between Python services and TypeScript agents to provide customers with interactive support experiences through dynamically generated UI components that adapt to conversation context. The hybrid architecture allows leveraging existing backend infrastructure while gaining LangGraph's powerful agent orchestration and real-time UI generation capabilities.

## Architecture

### High-Level Hybrid Architecture

```mermaid
graph TB
    subgraph "Client Layer (React + LangGraph UI)"
        A[React Chat Interface]
        B[LoadExternalComponent]
        C[useStream Hook]
        D[LangGraph UI Components]
    end
    
    subgraph "LangGraph TypeScript Layer"
        E[StateGraph Orchestrator]
        F[TypeScript Agents]
        G[typedUi Generator]
        H[Agent State Management]
    end
    
    subgraph "Python Backend Services (Existing)"
        I[FastAPI Application]
        J[OpenRouter Service]
        K[State Manager]
        L[Order Status Agent Logic]
        M[Refund Processing Logic]
    end
    
    subgraph "Data & External Services"
        N[Redis Session Store]
        O[PostgreSQL Database]
        P[E-commerce APIs]
        Q[OpenRouter API]
    end
    
    A --> C
    C --> E
    E --> F
    F --> G
    G --> D
    F --> I
    I --> J
    I --> K
    K --> N
    J --> Q
    I --> P
    L --> P
    M --> P
    K --> O
```

### Hybrid Architecture Benefits

The hybrid approach leverages the best of both worlds:

**Python Backend (Existing)**:
- Robust FastAPI application with proven OpenRouter integration
- Comprehensive state management with Redis and PostgreSQL
- Mature agent logic for order processing and refund handling
- Established error handling and fallback mechanisms

**TypeScript LangGraph Layer (New)**:
- True generative UI capabilities with real-time component streaming
- StateGraph orchestration for autonomous agent routing
- Type-safe UI component generation with `typedUi`
- Native React integration with `useStream` and `LoadExternalComponent`

### LangGraph Agent Orchestration

The system uses LangGraph's StateGraph to orchestrate multiple specialized agents:

1. **Intent Classification**: Routes customer queries to appropriate specialist agents
2. **Autonomous Processing**: Each agent operates independently with decision-making capabilities
3. **UI Generation**: Agents emit typed UI components based on processing results
4. **State Synchronization**: Shared state management across all agents with conversation context

### Generative UI Architecture

The generative UI system follows LangGraph's component architecture:

- **Component Definition**: React components defined in `ui.tsx` with TypeScript interfaces
- **Dynamic Generation**: Agents push UI components with typed props during processing
- **Real-time Streaming**: Components update in real-time using LangGraph's streaming capabilities
- **Client Rendering**: `LoadExternalComponent` handles secure component loading and rendering

## Components and Interfaces

### Core Agent State Interface

```typescript
interface EcommerceAgentState {
  messages: Array<Message>;
  ui: Array<UIMessage>;
  customer_context: CustomerContext;
  order_data: OrderData | null;
  product_data: ProductData | null;
  support_metrics: SupportMetrics | null;
  conversation_id: string;
  session_metadata: SessionMetadata;
}

interface CustomerContext {
  customer_id: string;
  email: string;
  order_history: Array<OrderSummary>;
  support_tier: 'standard' | 'premium' | 'enterprise';
  preferences: CustomerPreferences;
}
```

### Generative UI Component Interfaces

```typescript
// Order Status Component
interface OrderStatusProps {
  orderId: string;
  status: 'pending' | 'processing' | 'shipped' | 'delivered' | 'cancelled';
  tracking?: string;
  estimatedDelivery?: string;
  items: Array<OrderItem>;
  shippingAddress: Address;
}

// Refund Processor Component
interface RefundProcessorProps {
  amount: number;
  reason: string;
  orderId: string;
  canAutoApprove: boolean;
  refundMethod: 'original_payment' | 'store_credit' | 'bank_transfer';
  processingTime: string;
}

// Product Information Component
interface ProductInfoProps {
  productId: string;
  name: string;
  price: number;
  inStock: boolean;
  images: Array<string>;
  variants?: Array<ProductVariant>;
  reviews: ProductReviews;
  recommendations: Array<RelatedProduct>;
}

// Support Analytics Component
interface SupportAnalyticsProps {
  ticketCount: number;
  avgResponseTime: string;
  satisfactionScore: number;
  topIssues: Array<IssueMetric>;
  resolutionRate: number;
  agentPerformance: AgentMetrics;
}
```

### Agent Specialization Design

#### Order Status Agent
- **Purpose**: Handle order inquiries, tracking, and status updates
- **Capabilities**: 
  - Extract order IDs from natural language
  - Fetch real-time order data from e-commerce platforms
  - Generate interactive order status components
  - Provide shipping updates and delivery estimates
- **UI Components**: OrderStatusComponent, ShippingTracker, DeliveryEstimator

#### Refund Processing Agent
- **Purpose**: Autonomous refund and return processing
- **Capabilities**:
  - Analyze refund eligibility using business rules
  - Auto-approve refunds within defined limits
  - Generate refund processor UI with approval workflows
  - Handle return shipping label generation
- **UI Components**: RefundProcessorComponent, ReturnLabelGenerator, RefundStatusTracker

#### Product Information Agent
- **Purpose**: Product search, recommendations, and information display
- **Capabilities**:
  - Natural language product search
  - Generate dynamic product cards with purchase options
  - Provide product recommendations based on customer history
  - Handle inventory checks and availability updates
- **UI Components**: ProductInfoComponent, ProductCarousel, RecommendationGrid

#### Analytics Agent
- **Purpose**: Support metrics and business intelligence for administrators
- **Capabilities**:
  - Real-time support performance monitoring
  - Generate analytics dashboards
  - Track customer satisfaction metrics
  - Provide actionable insights for support optimization
- **UI Components**: SupportAnalyticsComponent, MetricsDashboard, PerformanceChart

### OpenRouter Integration Design

```typescript
interface OpenRouterConfig {
  apiKey: string;
  baseUrl: 'https://openrouter.ai/api/v1';
  models: {
    primary: 'anthropic/claude-3-haiku';
    fallback: ['openai/gpt-4o-mini', 'google/gemini-pro'];
  };
  headers: {
    'HTTP-Referer': string;
    'X-Title': string;
  };
}

class OpenRouterService {
  async processWithFallback(
    prompt: string, 
    structuredOutput?: ZodSchema
  ): Promise<LLMResponse> {
    // Attempt primary model
    // Auto-fallback to secondary models on failure
    // Return typed response with confidence scoring
  }
}
```

## Data Models

### Customer Data Model

```typescript
interface Customer {
  id: string;
  email: string;
  name: string;
  phone?: string;
  addresses: Array<Address>;
  orderHistory: Array<Order>;
  supportHistory: Array<SupportTicket>;
  preferences: CustomerPreferences;
  tier: CustomerTier;
  createdAt: Date;
  lastActive: Date;
}

interface CustomerPreferences {
  communicationChannel: 'email' | 'sms' | 'chat';
  language: string;
  timezone: string;
  notifications: NotificationSettings;
  uiTheme: 'light' | 'dark' | 'auto';
}
```

### Order Data Model

```typescript
interface Order {
  id: string;
  customerId: string;
  status: OrderStatus;
  items: Array<OrderItem>;
  subtotal: number;
  tax: number;
  shipping: number;
  total: number;
  shippingAddress: Address;
  billingAddress: Address;
  paymentMethod: PaymentMethod;
  trackingNumber?: string;
  estimatedDelivery?: Date;
  createdAt: Date;
  updatedAt: Date;
}

interface OrderItem {
  productId: string;
  name: string;
  sku: string;
  quantity: number;
  price: number;
  variant?: ProductVariant;
  image: string;
}
```

### Product Data Model

```typescript
interface Product {
  id: string;
  name: string;
  description: string;
  price: number;
  compareAtPrice?: number;
  sku: string;
  inventory: number;
  images: Array<ProductImage>;
  variants: Array<ProductVariant>;
  categories: Array<string>;
  tags: Array<string>;
  reviews: ProductReviews;
  seoMetadata: SEOMetadata;
  createdAt: Date;
  updatedAt: Date;
}

interface ProductVariant {
  id: string;
  name: string;
  price: number;
  sku: string;
  inventory: number;
  attributes: Record<string, string>; // color, size, etc.
}
```

## Error Handling

### Error Classification and Response Strategy

```typescript
enum ErrorType {
  API_UNAVAILABLE = 'api_unavailable',
  AUTHENTICATION_FAILED = 'auth_failed',
  DATA_NOT_FOUND = 'data_not_found',
  RATE_LIMIT_EXCEEDED = 'rate_limit',
  VALIDATION_ERROR = 'validation_error',
  SYSTEM_ERROR = 'system_error'
}

interface ErrorResponse {
  type: ErrorType;
  message: string;
  userMessage: string;
  recoveryActions: Array<RecoveryAction>;
  escalationRequired: boolean;
}

class ErrorHandler {
  async handleError(error: Error, context: AgentContext): Promise<ErrorResponse> {
    // Classify error type
    // Generate user-friendly message
    // Determine recovery actions
    // Log for debugging
    // Escalate if necessary
  }
}
```

### Fallback Strategies

1. **API Failures**: 
   - OpenRouter: Automatic model fallback
   - E-commerce APIs: Cached data with limited functionality
   - Redis: In-memory fallback with session persistence

2. **Component Generation Failures**:
   - Fallback to text-based responses
   - Simplified UI components
   - Error logging with retry mechanisms

3. **Data Processing Errors**:
   - Input validation and sanitization
   - Graceful degradation of features
   - Clear user communication about limitations

## Testing Strategy

### Unit Testing

```typescript
// Agent Testing
describe('OrderStatusAgent', () => {
  test('should extract order ID from natural language', async () => {
    const message = "Can you check my order 123456?";
    const orderId = await extractOrderId(message);
    expect(orderId).toBe('123456');
  });

  test('should generate order status component', async () => {
    const orderData = mockOrderData();
    const component = await generateOrderStatusComponent(orderData);
    expect(component.name).toBe('orderStatus');
    expect(component.props.orderId).toBe(orderData.id);
  });
});

// UI Component Testing
describe('OrderStatusComponent', () => {
  test('should render order information correctly', () => {
    const props = mockOrderStatusProps();
    render(<OrderStatusComponent {...props} />);
    expect(screen.getByText(`Order #${props.orderId}`)).toBeInTheDocument();
  });

  test('should handle tracking button click', () => {
    const mockSubmit = jest.fn();
    const props = mockOrderStatusProps();
    render(<OrderStatusComponent {...props} />);
    fireEvent.click(screen.getByText('Get Updates'));
    expect(mockSubmit).toHaveBeenCalled();
  });
});
```

### Integration Testing

```typescript
// End-to-End Agent Workflow Testing
describe('E-commerce Support Workflow', () => {
  test('should handle complete order inquiry flow', async () => {
    const conversation = await startConversation();
    await conversation.sendMessage("What's the status of order 123456?");
    
    const response = await conversation.getLastResponse();
    expect(response.message).toContain('found your order');
    expect(response.ui).toHaveLength(1);
    expect(response.ui[0].name).toBe('orderStatus');
  });

  test('should process refund request autonomously', async () => {
    const conversation = await startConversation();
    await conversation.sendMessage("I want to return order 123456, it arrived damaged");
    
    const response = await conversation.getLastResponse();
    expect(response.ui[0].name).toBe('refundProcessor');
    expect(response.ui[0].props.canAutoApprove).toBe(true);
  });
});
```

### Performance Testing

```typescript
// Load Testing for Agent Performance
describe('Agent Performance', () => {
  test('should handle concurrent conversations', async () => {
    const conversations = Array.from({ length: 100 }, () => startConversation());
    const responses = await Promise.all(
      conversations.map(conv => conv.sendMessage("Check order status"))
    );
    
    responses.forEach(response => {
      expect(response.responseTime).toBeLessThan(2000); // 2 second SLA
    });
  });

  test('should maintain performance under load', async () => {
    const metrics = await runLoadTest({
      concurrentUsers: 500,
      duration: '5m',
      rampUp: '1m'
    });
    
    expect(metrics.avgResponseTime).toBeLessThan(2000);
    expect(metrics.errorRate).toBeLessThan(0.02);
  });
});
```

### Security Testing

```typescript
// Security Validation Testing
describe('Security Measures', () => {
  test('should validate and sanitize user inputs', async () => {
    const maliciousInput = "<script>alert('xss')</script>";
    const sanitized = await sanitizeInput(maliciousInput);
    expect(sanitized).not.toContain('<script>');
  });

  test('should encrypt sensitive data in storage', async () => {
    const customerData = mockCustomerData();
    const stored = await storeCustomerData(customerData);
    expect(stored.email).not.toBe(customerData.email); // Should be encrypted
  });

  test('should validate API authentication', async () => {
    const invalidToken = 'invalid_token';
    await expect(
      authenticateAPIRequest(invalidToken)
    ).rejects.toThrow('Authentication failed');
  });
});
```

This design provides a comprehensive foundation for building the autonomous e-commerce support agent with generative UI capabilities, ensuring scalability, security, and maintainability while leveraging LangGraph's powerful orchestration features.