/**
 * LangGraph Multi-Agent E-commerce Support System with Full Orchestration
 * Leverages LangGraph's complete StateGraph capabilities for autonomous agent workflows
 */

import {
  typedUi,
  uiMessageReducer,
} from "@langchain/langgraph-sdk/react-ui/server";
import { ChatOpenAI } from "@langchain/openai";
import { v4 as uuidv4 } from "uuid";
import { z } from "zod";
import axios from "axios";
import {
  Annotation,
  MessagesAnnotation,
  StateGraph,
  END,
  START,
  type LangGraphRunnableConfig,
} from "@langchain/langgraph";

import {
  EcommerceAgentState,
  EcommerceAgentStateSchema,
  OrderData,
  OrderDataSchema,
  DeliveryEstimate,
  DeliveryEstimateSchema,
  OrderTimelineEvent,
  OrderTimelineEventSchema,
  RefundData,
  RefundDataSchema,
  ProductData,
  ProductDataSchema,
  AgentIntent,
  IntentClassification,
  IntentClassificationSchema,
  AgentDecision,
  AgentDecisionSchema,
  MessageRole,
} from "./types.js";

// Enhanced Multi-Agent State with Full LangGraph Orchestration
const AgentState = Annotation.Root({
  ...MessagesAnnotation.spec,
  ui: Annotation({ reducer: uiMessageReducer, default: () => [] }),
  
  // Customer and context
  customer_context: Annotation(),
  conversation_id: Annotation({ default: () => uuidv4() }),
  
  // Agent orchestration
  current_agent: Annotation(),
  intent_classification: Annotation(),
  agent_decision: Annotation(),
  
  // Domain-specific data
  order_data: Annotation(),
  product_data: Annotation(),
  refund_data: Annotation(),
  
  // Search and recommendations
  search_query: Annotation(),
  search_result: Annotation(),
  recommendations: Annotation(),
  
  // Workflow state
  current_step: Annotation({ default: () => "intent_classification" }),
  workflow_history: Annotation({ default: () => [] }),
  
  // Error handling
  error_message: Annotation(),
  retry_count: Annotation({ default: () => 0 }),
  
  // Performance tracking
  processing_start_time: Annotation(),
  confidence_scores: Annotation({ default: () => ({}) }),
  
  // Human escalation
  escalation_required: Annotation({ default: () => false }),
  escalation_reason: Annotation(),
});

// OpenRouter LLM Configuration (matching existing Python backend)
const llm = new ChatOpenAI({
  modelName: process.env.OPENROUTER_PRIMARY_MODEL || "anthropic/claude-3-haiku",
  openaiApiBase: "https://openrouter.ai/api/v1",
  openaiApiKey: process.env.OPENROUTER_API_KEY,
  defaultHeaders: {
    "HTTP-Referer": process.env.HTTP_REFERER || "https://supportbot-pro.com",
    "X-Title": process.env.X_TITLE || "SupportBot Pro"
  }
});

// Python backend API client
const PYTHON_API_BASE = process.env.PYTHON_API_BASE || "http://localhost:8000";

class PythonBackendClient {
  private baseUrl: string;

  constructor(baseUrl: string = PYTHON_API_BASE) {
    this.baseUrl = baseUrl;
  }

  // Authentication methods
  async checkAuthRequired(conversationId: string, message: string): Promise<{
    auth_required: boolean;
    data_type: string | null;
    conversation_id: string;
  }> {
    try {
      const response = await axios.get(`${this.baseUrl}/auth/wordpress/auth-required/${conversationId}`, {
        params: { message }
      });
      return response.data;
    } catch (error) {
      console.error("Error checking auth requirement:", error);
      return {
        auth_required: false,
        data_type: null,
        conversation_id: conversationId
      };
    }
  }

  async generateAuthUrl(conversationId: string, dataType: string): Promise<{
    auth_url: string;
    conversation_id: string;
    requested_data_type: string;
  }> {
    try {
      const response = await axios.post(`${this.baseUrl}/auth/wordpress/auth-url`, {
        conversation_id: conversationId,
        requested_data_type: dataType
      });
      return response.data;
    } catch (error) {
      console.error("Error generating auth URL:", error);
      throw new Error("Failed to generate authentication URL");
    }
  }

  async getUserContext(userId: number, conversationId?: string): Promise<{
    authenticated: boolean;
    user: any | null;
    permissions: Record<string, boolean>;
    conversation_id?: string;
  }> {
    try {
      const response = await axios.get(`${this.baseUrl}/auth/wordpress/user/${userId}`, {
        params: { conversation_id: conversationId }
      });
      return response.data;
    } catch (error) {
      console.error("Error getting user context:", error);
      return {
        authenticated: false,
        user: null,
        permissions: {},
        conversation_id: conversationId
      };
    }
  }

  async checkAuthStatus(userId: number, dataType: string): Promise<{
    authenticated: boolean;
    user: any | null;
    requires_reauth: boolean;
  }> {
    try {
      const response = await axios.post(`${this.baseUrl}/auth/wordpress/check-auth`, {
        user_id: userId,
        data_type: dataType
      });
      return response.data;
    } catch (error) {
      console.error("Error checking auth status:", error);
      return {
        authenticated: false,
        user: null,
        requires_reauth: true
      };
    }
  }

  // Real Neo4j operations methods
  async trackCustomerBehavior(
    customerId: number,
    sessionId: string,
    behaviorType: string,
    productId?: number,
    searchQuery?: string,
    interactionData: any = {}
  ): Promise<boolean> {
    try {
      const response = await axios.post(`${this.baseUrl}/api/neo4j-real/track-behavior`, {
        customer_id: customerId,
        session_id: sessionId,
        behavior_type: behaviorType,
        product_id: productId,
        search_query: searchQuery,
        interaction_data: interactionData
      });
      return response.data.success;
    } catch (error) {
      console.error("Error tracking customer behavior:", error);
      return false;
    }
  }

  async getRealProductRecommendations(
    customerId: number,
    userId: number,
    limit: number = 5,
    categoryFilter?: string
  ): Promise<any[]> {
    try {
      const response = await axios.get(`${this.baseUrl}/api/neo4j-real/recommendations/${customerId}`, {
        params: {
          user_id: userId,
          limit,
          category_filter: categoryFilter
        }
      });
      return response.data.recommendations || [];
    } catch (error) {
      console.error("Error getting real product recommendations:", error);
      return [];
    }
  }

  async getRealCustomerInsights(customerId: number, userId: number): Promise<any[]> {
    try {
      const response = await axios.get(`${this.baseUrl}/api/neo4j-real/insights/${customerId}`, {
        params: { user_id: userId }
      });
      return response.data.insights || [];
    } catch (error) {
      console.error("Error getting real customer insights:", error);
      return [];
    }
  }

  async getRealCustomerJourney(customerId: number, userId: number): Promise<any> {
    try {
      const response = await axios.get(`${this.baseUrl}/api/neo4j-real/journey-analysis/${customerId}`, {
        params: { user_id: userId }
      });
      return response.data.analysis || {};
    } catch (error) {
      console.error("Error getting real customer journey:", error);
      return {};
    }
  }

  async extractOrderIds(message: string, conversationHistory: any[]): Promise<{
    order_ids: string[];
    confidence: number;
    extraction_method: string;
    context: string;
  }> {
    try {
      const response = await axios.post(`${this.baseUrl}/api/agents/order-status/extract-ids`, {
        message,
        conversation_history: conversationHistory
      });
      return response.data;
    } catch (error) {
      console.error("Error extracting order IDs:", error);
      // Fallback to simple regex extraction
      return this.fallbackOrderIdExtraction(message);
    }
  }

  async fetchOrderData(orderId: string, userId?: number, forceRefresh: boolean = false): Promise<OrderData | null> {
    try {
      const params: any = {};
      if (userId) params.user_id = userId;
      if (forceRefresh) params.force_refresh = true;
      
      const response = await axios.get(`${this.baseUrl}/api/agents/order-status/order/${orderId}`, {
        params
      });
      return OrderDataSchema.parse(response.data);
    } catch (error) {
      console.error(`Error fetching order data for ${orderId}:`, error);
      return null;
    }
  }

  async getFreshOrderStatus(orderId: string, userId: number): Promise<OrderData | null> {
    try {
      const response = await axios.get(`${this.baseUrl}/api/fresh-data/order-status/${orderId}`, {
        params: { user_id: userId }
      });
      return OrderDataSchema.parse(response.data);
    } catch (error) {
      console.error(`Error fetching fresh order status for ${orderId}:`, error);
      return null;
    }
  }

  async calculateDeliveryEstimate(orderData: OrderData): Promise<DeliveryEstimate> {
    try {
      const response = await axios.post(`${this.baseUrl}/api/agents/order-status/delivery-estimate`, {
        order_data: orderData
      });
      return DeliveryEstimateSchema.parse(response.data);
    } catch (error) {
      console.error("Error calculating delivery estimate:", error);
      // Fallback estimate
      return {
        estimated_date: undefined,
        confidence: "low" as const,
        factors: ["Unable to calculate estimate"],
        business_days: undefined
      };
    }
  }

  async generateOrderTimeline(orderData: OrderData): Promise<OrderTimelineEvent[]> {
    try {
      const response = await axios.post(`${this.baseUrl}/api/agents/order-status/timeline`, {
        order_data: orderData
      });
      return z.array(OrderTimelineEventSchema).parse(response.data);
    } catch (error) {
      console.error("Error generating order timeline:", error);
      return [];
    }
  }

  private fallbackOrderIdExtraction(message: string): {
    order_ids: string[];
    confidence: number;
    extraction_method: string;
    context: string;
  } {
    const orderPatterns = [
      /order\s*#?\s*([A-Za-z0-9]{6,20})/i,
      /order\s+(?:number|id|ref|reference)\s*:?\s*([A-Za-z0-9]{6,20})/i,
      /\b([A-Z]{2,3}\d{6,12})\b/,
      /\b(\d{10,15})\b/,
    ];

    const foundIds: string[] = [];
    for (const pattern of orderPatterns) {
      const match = message.match(pattern);
      if (match && match[1]) {
        foundIds.push(match[1]);
        break;
      }
    }

    return {
      order_ids: foundIds,
      confidence: foundIds.length > 0 ? 0.7 : 0.0,
      extraction_method: "fallback_regex",
      context: `Found ${foundIds.length} potential order IDs using fallback patterns`
    };
  }
}

const backendClient = new PythonBackendClient();

// LLM Schemas for Structured Output
const OrderIdExtractionSchema = z.object({
  order_ids: z.array(z.string()),
  confidence: z.number().min(0).max(1),
  reasoning: z.string()
});

const RefundAnalysisSchema = z.object({
  order_id: z.string().optional(),
  amount: z.number().optional(),
  reason: z.string(),
  can_auto_approve: z.boolean(),
  confidence: z.number().min(0).max(1),
  reasoning: z.string()
});

const ProductSearchSchema = z.object({
  keywords: z.array(z.string()),
  category: z.string().optional(),
  price_range: z.object({
    min: z.number().optional(),
    max: z.number().optional()
  }).optional(),
  search_intent: z.string(),
  confidence: z.number().min(0).max(1)
});

// ============================================================================
// INTENT CLASSIFICATION AGENT - Entry point for all conversations
// ============================================================================
const intentClassificationAgent = async (
  state: typeof AgentState.State,
  config: LangGraphRunnableConfig
) => {
  const ui = typedUi(config);
  
  try {
    const lastMessage = state.messages[state.messages.length - 1];
    if (!lastMessage) {
      const response = {
        id: uuidv4(),
        type: "ai" as const,
        content: "Hello! I'm your AI support assistant. I can help you with order status, refunds, product information, and more. How can I assist you today?",
      };
      return { 
        messages: [response],
        current_step: "awaiting_user_input",
        processing_start_time: new Date().toISOString()
      };
    }

    // Check if authentication is required for this message
    const authCheck = await backendClient.checkAuthRequired(
      state.conversation_id || uuidv4(),
      lastMessage.content
    );

    // If authentication is required and user is not authenticated
    if (authCheck.auth_required && authCheck.data_type) {
      // Check if we have user context and if they're authenticated
      const userId = state.customer_context?.customer_id;
      let isAuthenticated = false;

      if (userId) {
        const authStatus = await backendClient.checkAuthStatus(
          parseInt(userId),
          authCheck.data_type
        );
        isAuthenticated = authStatus.authenticated;

        // If user is authenticated, add their context to state
        if (isAuthenticated) {
          const userContext = await backendClient.getUserContext(
            parseInt(userId),
            state.conversation_id
          );
          
          if (userContext.authenticated) {
            // Show user context component
            ui.push({
              name: "userContext",
              props: {
                user: userContext.user,
                permissions: userContext.permissions,
                conversationId: state.conversation_id || ""
              }
            });

            // Update state with user context
            return {
              customer_context: {
                ...state.customer_context,
                authenticated: true,
                user_info: userContext.user,
                permissions: userContext.permissions
              },
              current_step: "authenticated_user",
              processing_start_time: new Date().toISOString()
            };
          }
        }
      }

      // If not authenticated, show authentication required component
      if (!isAuthenticated) {
        try {
          const authUrlData = await backendClient.generateAuthUrl(
            state.conversation_id || uuidv4(),
            authCheck.data_type
          );

          const response = {
            id: uuidv4(),
            type: "ai" as const,
            content: `To help you with your ${authCheck.data_type} request, I need you to sign in to your WordPress account first. This keeps your personal information secure.`,
          };

          ui.push({
            name: "authenticationRequired",
            props: {
              authUrl: authUrlData.auth_url,
              dataType: authCheck.data_type,
              conversationId: state.conversation_id || "",
              message: lastMessage.content,
              userFriendlyDataType: authCheck.data_type === "orders" ? "order information" : authCheck.data_type
            }
          }, { message: response });

          return {
            messages: [response],
            current_step: "authentication_required",
            processing_start_time: new Date().toISOString(),
            auth_required: true,
            auth_data_type: authCheck.data_type
          };

        } catch (error) {
          console.error("Error generating auth URL:", error);
          const errorResponse = {
            id: uuidv4(),
            type: "ai" as const,
            content: "I'm sorry, I encountered an issue with authentication. Please try again or contact support.",
          };
          return { messages: [errorResponse] };
        }
      }
    }

    // Classify user intent using LLM
    const intentResult = await llm
      .withStructuredOutput(IntentClassificationSchema)
      .invoke([
        {
          role: "system",
          content: `You are an intent classification system for e-commerce customer support.
          
          Available intents:
          - order_status: Order tracking, delivery status, shipping inquiries
          - refund_processing: Returns, refunds, exchanges, damaged items
          - product_search: Product details, availability, recommendations, search
          - support_analytics: Metrics, reports, performance data (admin only)
          - general_support: General questions, account issues, other support
          
          Analyze the user message and conversation context to determine the most appropriate intent.
          Extract relevant entities like order IDs, product names, amounts, etc.
          
          Respond with JSON containing:
          - intent: one of the intents above
          - confidence: float between 0.0 and 1.0
          - entities: dict with extracted entities
          - reasoning: brief explanation of classification decision`
        },
        {
          role: "user",
          content: `User message: "${lastMessage.content}"\n\nConversation context: ${
            state.messages.slice(-3).map(m => `${m.role}: ${m.content}`).join(' | ')
          }`
        }
      ]);

    // Update state with intent classification
    const updatedState = {
      intent_classification: intentResult,
      current_agent: intentResult.intent,
      current_step: "intent_classified",
      confidence_scores: {
        ...state.confidence_scores,
        intent_classification: intentResult.confidence
      },
      workflow_history: [...(state.workflow_history || []), "intent_classification"]
    };

    // Log intent classification for debugging
    console.log(`Intent classified: ${intentResult.intent} (confidence: ${intentResult.confidence})`);

    return updatedState;

  } catch (error) {
    console.error("Error in intent classification:", error);
    
    // Fallback to pattern-based classification
    const fallbackIntent = classifyIntentFallback(lastMessage?.content || "");
    
    return {
      intent_classification: {
        intent: fallbackIntent,
        confidence: 0.6,
        entities: {},
        reasoning: "Fallback pattern matching due to LLM error"
      },
      current_agent: fallbackIntent,
      current_step: "intent_classified_fallback",
      error_message: error instanceof Error ? error.message : "Unknown error",
      retry_count: (state.retry_count || 0) + 1
    };
  }
};

// Fallback intent classification using pattern matching
function classifyIntentFallback(message: string): AgentIntent {
  const lowerMessage = message.toLowerCase();
  
  if (lowerMessage.includes('logout') || lowerMessage.includes('log out') || lowerMessage.includes('sign out')) {
    return "logout";
  } else if (lowerMessage.includes('order') || lowerMessage.includes('track') || lowerMessage.includes('delivery')) {
    return "order_status";
  } else if (lowerMessage.includes('refund') || lowerMessage.includes('return') || lowerMessage.includes('cancel')) {
    return "refund_processing";
  } else if (lowerMessage.includes('product') || lowerMessage.includes('search') || lowerMessage.includes('find')) {
    return "product_search";
  } else if (lowerMessage.includes('analytics') || lowerMessage.includes('metrics') || lowerMessage.includes('report')) {
    return "support_analytics";
  } else {
    return "general_support";
  }
}

// ============================================================================
// LOGOUT AGENT - Handle user logout requests
// ============================================================================
const logoutAgent = async (
  state: typeof AgentState.State,
  config: LangGraphRunnableConfig
) => {
  const ui = typedUi(config);
  
  try {
    const lastMessage = state.messages[state.messages.length - 1];
    const userId = state.customer_context?.customer_id;

    if (!userId) {
      const response = {
        id: uuidv4(),
        type: "ai" as const,
        content: "You're not currently signed in, so there's nothing to log out from. Is there anything else I can help you with?",
      };
      return { messages: [response] };
    }

    // Call logout endpoint
    try {
      await axios.post(`${PYTHON_API_BASE}/auth/wordpress/logout/${userId}`);
      
      const response = {
        id: uuidv4(),
        type: "ai" as const,
        content: "You've been successfully logged out. Your session has been cleared for security. If you need to access personal information again, I'll ask you to sign in. How else can I help you today?",
      };

      return {
        messages: [response],
        customer_context: {
          ...state.customer_context,
          authenticated: false,
          user_info: undefined,
          permissions: {}
        },
        current_step: "logged_out"
      };

    } catch (error) {
      console.error("Error during logout:", error);
      const errorResponse = {
        id: uuidv4(),
        type: "ai" as const,
        content: "I encountered an issue while logging you out. For security, please clear your browser cache or contact support if you continue to have issues.",
      };
      return { messages: [errorResponse] };
    }

  } catch (error) {
    console.error("Error in logout agent:", error);
    const errorResponse = {
      id: uuidv4(),
      type: "ai" as const,
      content: "I'm sorry, I encountered an error while processing your logout request. Please try again.",
    };
    return { messages: [errorResponse] };
  }
};

// ============================================================================
// ORDER STATUS AGENT - Complete LangGraph StateGraph workflow
// ============================================================================
const orderStatusAgent = async (
  state: typeof AgentState.State,
  config: LangGraphRunnableConfig
) => {
  const ui = typedUi(config);
  
  try {
    const lastMessage = state.messages[state.messages.length - 1];
    if (!lastMessage) {
      const response = {
        id: uuidv4(),
        type: "ai" as const,
        content: "Hello! I'm here to help you check your order status. Please provide your order number.",
      };
      return { messages: [response] };
    }

    // Check if user is authenticated for order access
    const userId = state.customer_context?.customer_id;
    if (userId) {
      const authStatus = await backendClient.checkAuthStatus(
        parseInt(userId),
        "orders"
      );

      if (!authStatus.authenticated) {
        // Generate auth URL and show authentication required component
        try {
          const authUrlData = await backendClient.generateAuthUrl(
            state.conversation_id || uuidv4(),
            "orders"
          );

          const response = {
            id: uuidv4(),
            type: "ai" as const,
            content: "To check your order status, I need you to sign in to your WordPress account first. This ensures I can securely access your order information.",
          };

          ui.push({
            name: "authenticationRequired",
            props: {
              authUrl: authUrlData.auth_url,
              dataType: "orders",
              conversationId: state.conversation_id || "",
              message: lastMessage.content,
              userFriendlyDataType: "order information"
            }
          }, { message: response });

          return {
            messages: [response],
            current_step: "authentication_required",
            auth_required: true,
            auth_data_type: "orders"
          };

        } catch (error) {
          console.error("Error generating auth URL:", error);
          const errorResponse = {
            id: uuidv4(),
            type: "ai" as const,
            content: "I'm sorry, I encountered an issue with authentication. Please try again or contact support.",
          };
          return { messages: [errorResponse] };
        }
      }
    }

    // Extract order IDs using Python backend
    const extractionResult = await backendClient.extractOrderIds(
      lastMessage.content,
      state.messages.slice(-5) // Last 5 messages for context
    );

    if (!extractionResult.order_ids || extractionResult.order_ids.length === 0) {
      // Try LLM extraction as fallback
      const llmExtraction = await llm
        .withStructuredOutput(OrderIdExtractionSchema)
        .invoke([
          {
            role: "system",
            content: `Extract order IDs, tracking numbers, or reference numbers from user messages.
            Look for patterns like: ORD123456, WC987654321, #12345678, tracking numbers, etc.
            Respond with JSON containing order_ids array, confidence (0-1), and reasoning.`
          },
          {
            role: "user", 
            content: lastMessage.content
          }
        ]);

      if (llmExtraction.order_ids.length === 0) {
        const response = {
          id: uuidv4(),
          type: "ai" as const,
          content: "I'd be happy to help you check your order status! Could you please provide your order number? It usually starts with letters like 'ORD' or 'WC' followed by numbers, or you can provide any tracking number you have.",
        };
        return { messages: [response] };
      }

      extractionResult.order_ids = llmExtraction.order_ids;
      extractionResult.confidence = llmExtraction.confidence;
    }

    // Try to fetch real order data for each extracted ID
    let orderData: OrderData | null = null;
    let foundOrderId: string | null = null;
    const userId = state.customer_context?.customer_id;

    for (const orderId of extractionResult.order_ids) {
      // Use real WooCommerce data instead of mock data
      try {
        const response = await axios.get(`${PYTHON_API_BASE}/api/real-woocommerce/order/${orderId}`, {
          headers: {
            'X-User-ID': userId ? userId.toString() : '0'
          }
        });
        
        if (response.status === 200) {
          orderData = OrderDataSchema.parse(response.data);
          foundOrderId = orderId;
          break;
        }
      } catch (error) {
        console.error(`Error fetching real order data for ${orderId}:`, error);
        continue;
      }
    }

    if (!orderData) {
      const response = {
        id: uuidv4(),
        type: "ai" as const,
        content: `I couldn't find an order with the ID(s) ${extractionResult.order_ids.join(', ')}. Please double-check the order number and try again. You can find your order number in your email confirmation or account dashboard.`,
      };
      return { messages: [response] };
    }

    // Calculate delivery estimate using Python backend
    const deliveryEstimate = await backendClient.calculateDeliveryEstimate(orderData);
    
    // Generate order timeline using Python backend
    const timeline = await backendClient.generateOrderTimeline(orderData);

    // Create response message based on order status
    let responseMessage = `I found your order ${orderData.id}! Here's the current status:`;
    
    switch (orderData.status) {
      case "delivered":
        responseMessage += " 🎉 Your order has been delivered!";
        break;
      case "shipped":
        responseMessage += ` 📦 Your order is on its way!${orderData.tracking_number ? ` Tracking: ${orderData.tracking_number}` : ''}`;
        if (deliveryEstimate.estimated_date) {
          const deliveryDate = new Date(deliveryEstimate.estimated_date).toLocaleDateString();
          responseMessage += ` Expected delivery: ${deliveryDate}`;
        }
        break;
      case "processing":
        responseMessage += " ⚙️ Your order is being processed and will ship soon!";
        break;
      case "pending":
        responseMessage += " ⏳ Your order is confirmed and will be processed shortly.";
        break;
      case "cancelled":
        responseMessage += " ❌ This order has been cancelled.";
        break;
      case "refunded":
        responseMessage += " 💰 This order has been refunded.";
        break;
    }

    const response = {
      id: uuidv4(),
      type: "ai" as const,
      content: responseMessage,
    };

    // Track customer behavior in Neo4j if authenticated
    if (userId) {
      await backendClient.trackCustomerBehavior(
        parseInt(userId),
        state.conversation_id || uuidv4(),
        "order_inquiry",
        undefined,
        undefined,
        {
          order_id: orderData.id,
          order_status: orderData.status,
          inquiry_type: "status_check"
        }
      );
    }

    // Generate Order Status UI Component
    ui.push({
      name: "orderStatus",
      props: {
        orderId: orderData.id,
        status: orderData.status,
        tracking: orderData.tracking_number,
        estimatedDelivery: orderData.estimated_delivery,
        items: orderData.items.map(item => ({
          productId: item.product_id,
          name: item.name,
          sku: item.sku,
          quantity: item.quantity,
          price: item.price,
          variant: item.variant,
          image: item.image
        })),
        shippingAddress: {
          street: orderData.shipping_address.street,
          city: orderData.shipping_address.city,
          state: orderData.shipping_address.state,
          postalCode: orderData.shipping_address.postal_code,
          country: orderData.shipping_address.country
        },
        orderTotal: orderData.total,
        orderDate: orderData.created_at,
        lastUpdate: orderData.updated_at,
        deliveryEstimate: deliveryEstimate.estimated_date ? {
          date: deliveryEstimate.estimated_date,
          confidence: deliveryEstimate.confidence,
          factors: deliveryEstimate.factors,
          businessDays: deliveryEstimate.business_days
        } : undefined,
        timeline: timeline.map(event => ({
          event: event.event,
          date: event.date,
          status: event.status,
          description: event.description
        }))
      }
    }, { message: response });

    return { 
      messages: [response],
      order_data: orderData,
      current_step: "order_found"
    };

  } catch (error) {
    console.error("Error in order status agent:", error);
    
    const errorResponse = {
      id: uuidv4(),
      type: "ai" as const,
      content: "I'm sorry, I encountered an error while checking your order status. Please try again or contact our support team for assistance.",
    };

    return { 
      messages: [errorResponse],
      error_message: error instanceof Error ? error.message : "Unknown error",
      current_step: "error"
    };
  }
};

// Tracking Update Agent (for when users click "Track Package" or "Get Updates")
const trackingUpdateAgent = async (
  state: typeof AgentState.State,
  config: LangGraphRunnableConfig
) => {
  const ui = typedUi(config);
  
  try {
    const lastMessage = state.messages[state.messages.length - 1];
    
    // Check if we have order data from previous interaction
    if (!state.order_data) {
      return orderStatusAgent(state, config);
    }

    const orderData = state.order_data as OrderData;
    
    if (!orderData.tracking_number) {
      const response = {
        id: uuidv4(),
        type: "ai" as const,
        content: `Order ${orderData.id} doesn't have a tracking number yet. This usually means it's still being processed or just shipped. I'll check for updates...`,
      };

      // Refresh order data
      const updatedOrderData = await backendClient.fetchOrderData(orderData.id);
      if (updatedOrderData && updatedOrderData.tracking_number) {
        const trackingResponse = {
          id: uuidv4(),
          type: "ai" as const,
          content: `Great news! Your order now has a tracking number: ${updatedOrderData.tracking_number}`,
        };

        // Generate updated order status component
        const deliveryEstimate = await backendClient.calculateDeliveryEstimate(updatedOrderData);
        const timeline = await backendClient.generateOrderTimeline(updatedOrderData);

        ui.push({
          name: "orderStatus",
          props: {
            orderId: updatedOrderData.id,
            status: updatedOrderData.status,
            tracking: updatedOrderData.tracking_number,
            estimatedDelivery: updatedOrderData.estimated_delivery,
            items: updatedOrderData.items.map(item => ({
              productId: item.product_id,
              name: item.name,
              sku: item.sku,
              quantity: item.quantity,
              price: item.price,
              variant: item.variant,
              image: item.image
            })),
            shippingAddress: {
              street: updatedOrderData.shipping_address.street,
              city: updatedOrderData.shipping_address.city,
              state: updatedOrderData.shipping_address.state,
              postalCode: updatedOrderData.shipping_address.postal_code,
              country: updatedOrderData.shipping_address.country
            },
            orderTotal: updatedOrderData.total,
            orderDate: updatedOrderData.created_at,
            lastUpdate: updatedOrderData.updated_at,
            deliveryEstimate: deliveryEstimate.estimated_date ? {
              date: deliveryEstimate.estimated_date,
              confidence: deliveryEstimate.confidence,
              factors: deliveryEstimate.factors,
              businessDays: deliveryEstimate.business_days
            } : undefined,
            timeline: timeline.map(event => ({
              event: event.event,
              date: event.date,
              status: event.status,
              description: event.description
            }))
          }
        }, { message: trackingResponse });

        return { 
          messages: [response, trackingResponse],
          order_data: updatedOrderData
        };
      }

      return { messages: [response] };
    }

    // Generate detailed tracking information
    const response = {
      id: uuidv4(),
      type: "ai" as const,
      content: `Here's the latest tracking information for your order ${orderData.id}:`,
    };

    // Mock tracking events (in real implementation, this would call carrier APIs)
    const trackingEvents = [
      {
        date: new Date(Date.now() - 2 * 24 * 60 * 60 * 1000).toISOString(),
        location: "Distribution Center",
        status: "Package received",
        description: "Package received at distribution center"
      },
      {
        date: new Date(Date.now() - 1 * 24 * 60 * 60 * 1000).toISOString(),
        location: "In Transit",
        status: "Out for delivery",
        description: "Package is out for delivery"
      }
    ];

    ui.push({
      name: "shippingTracker",
      props: {
        trackingNumber: orderData.tracking_number,
        carrier: "UPS", // This would be determined from tracking number
        status: "Out for delivery",
        location: "Local delivery facility",
        estimatedDelivery: orderData.estimated_delivery,
        trackingEvents
      }
    }, { message: response });

    return { messages: [response] };

  } catch (error) {
    console.error("Error in tracking update agent:", error);
    
    const errorResponse = {
      id: uuidv4(),
      type: "ai" as const,
      content: "I'm sorry, I couldn't retrieve the latest tracking information. Please try again later or contact support.",
    };

    return { messages: [errorResponse] };
  }
};

// ============================================================================
// REFUND PROCESSING AGENT - Complete LangGraph StateGraph workflow
// ============================================================================
const refundProcessingAgent = async (
  state: typeof AgentState.State,
  config: LangGraphRunnableConfig
) => {
  const ui = typedUi(config);
  
  try {
    const lastMessage = state.messages[state.messages.length - 1];
    if (!lastMessage) {
      const response = {
        id: uuidv4(),
        type: "ai" as const,
        content: "I can help you process a refund or return. Please provide your order number and the reason for the refund.",
      };
      return { messages: [response] };
    }

    // Check if user is authenticated for refund access
    const userId = state.customer_context?.customer_id;
    if (userId) {
      const authStatus = await backendClient.checkAuthStatus(
        parseInt(userId),
        "refunds"
      );

      if (!authStatus.authenticated) {
        // Generate auth URL and show authentication required component
        try {
          const authUrlData = await backendClient.generateAuthUrl(
            state.conversation_id || uuidv4(),
            "refunds"
          );

          const response = {
            id: uuidv4(),
            type: "ai" as const,
            content: "To process your refund request, I need you to sign in to your WordPress account first. This ensures I can securely access your order and refund information.",
          };

          ui.push({
            name: "authenticationRequired",
            props: {
              authUrl: authUrlData.auth_url,
              dataType: "refunds",
              conversationId: state.conversation_id || "",
              message: lastMessage.content,
              userFriendlyDataType: "refund processing"
            }
          }, { message: response });

          return {
            messages: [response],
            current_step: "authentication_required",
            auth_required: true,
            auth_data_type: "refunds"
          };

        } catch (error) {
          console.error("Error generating auth URL:", error);
          const errorResponse = {
            id: uuidv4(),
            type: "ai" as const,
            content: "I'm sorry, I encountered an issue with authentication. Please try again or contact support.",
          };
          return { messages: [errorResponse] };
        }
      }
    }

    // Get real customer insights for refund risk assessment
    let customerInsights = [];
    const userId = state.customer_context?.customer_id;
    
    if (userId) {
      customerInsights = await backendClient.getRealCustomerInsights(
        parseInt(userId),
        parseInt(userId)
      );
      
      // Track refund request behavior
      await backendClient.trackCustomerBehavior(
        parseInt(userId),
        state.conversation_id || uuidv4(),
        "refund_request",
        undefined,
        undefined,
        { request_content: lastMessage.content }
      );
    }

    // Analyze refund request using LLM with customer insights
    const refundAnalysis = await llm
      .withStructuredOutput(RefundAnalysisSchema)
      .invoke([
        {
          role: "system",
          content: `Analyze refund requests and extract key information.
          
          Customer insights: ${JSON.stringify(customerInsights)}
          
          Auto-approve criteria:
          - Amount under $100
          - Reason: damaged_item, wrong_item, defective
          - Order less than 30 days old
          - Customer has good trust score (>0.7)
          - Low refund frequency
          
          Extract:
          - order_id: if mentioned
          - amount: if specified
          - reason: categorize the refund reason
          - can_auto_approve: based on criteria above and customer insights
          - confidence: how certain you are about the analysis
          - reasoning: explanation of decision including customer history`
        },
        {
          role: "user",
          content: lastMessage.content
        }
      ]);

    if (refundAnalysis.confidence < 0.7) {
      const response = {
        id: uuidv4(),
        type: "ai" as const,
        content: "I need more information to process your refund request. Could you provide your order number and tell me what issue you're experiencing with your order?",
      };
      return { messages: [response] };
    }

    // If we have an order ID, fetch the order data
    let orderData: OrderData | null = null;
    if (refundAnalysis.order_id) {
      orderData = await backendClient.fetchOrderData(refundAnalysis.order_id);
    }

    // Create refund data
    const refundData: RefundData = {
      id: uuidv4(),
      order_id: refundAnalysis.order_id || "UNKNOWN",
      amount: refundAnalysis.amount || (orderData?.total || 0),
      reason: refundAnalysis.reason as any,
      status: refundAnalysis.can_auto_approve ? "approved" : "requested",
      can_auto_approve: refundAnalysis.can_auto_approve,
      refund_method: "original_payment",
      processing_time: refundAnalysis.can_auto_approve ? "3-5 business days" : "5-7 business days",
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString()
    };

    const response = {
      id: uuidv4(),
      type: "ai" as const,
      content: refundAnalysis.can_auto_approve 
        ? `Great! I can process this refund automatically. Here are the details:`
        : `I've received your refund request. Here are the details:`,
    };

    // Generate Refund Processor UI Component
    ui.push({
      name: "refundProcessor",
      props: {
        orderId: refundData.order_id,
        amount: refundData.amount,
        reason: refundData.reason,
        canAutoApprove: refundData.can_auto_approve,
        refundMethod: refundData.refund_method,
        processingTime: refundData.processing_time,
        status: refundData.status
      }
    }, { message: response });

    return {
      messages: [response],
      refund_data: refundData,
      current_step: "refund_analyzed",
      workflow_history: [...(state.workflow_history || []), "refund_processing"]
    };

  } catch (error) {
    console.error("Error in refund processing agent:", error);
    
    const errorResponse = {
      id: uuidv4(),
      type: "ai" as const,
      content: "I'm sorry, I encountered an error while processing your refund request. Please try again or contact our support team.",
    };

    return { 
      messages: [errorResponse],
      error_message: error instanceof Error ? error.message : "Unknown error",
      current_step: "error"
    };
  }
};

// ============================================================================
// PRODUCT SEARCH AGENT - Complete LangGraph StateGraph workflow
// ============================================================================
const productSearchAgent = async (
  state: typeof AgentState.State,
  config: LangGraphRunnableConfig
) => {
  const ui = typedUi(config);
  
  try {
    const lastMessage = state.messages[state.messages.length - 1];
    if (!lastMessage) {
      const response = {
        id: uuidv4(),
        type: "ai" as const,
        content: "I can help you find products! What are you looking for today?",
      };
      return { messages: [response] };
    }

    // Parse search query using LLM
    const searchQuery = await llm
      .withStructuredOutput(ProductSearchSchema)
      .invoke([
        {
          role: "system",
          content: `Parse product search queries and extract search parameters.
          
          Extract:
          - keywords: main search terms
          - category: product category if mentioned
          - price_range: min/max price if specified
          - search_intent: what the user is trying to accomplish
          - confidence: how well you understood the query`
        },
        {
          role: "user",
          content: lastMessage.content
        }
      ]);

    if (searchQuery.confidence < 0.6) {
      const response = {
        id: uuidv4(),
        type: "ai" as const,
        content: "I'd be happy to help you find products! Could you tell me more specifically what you're looking for? For example, the product name, category, or any specific features you need.",
      };
      return { messages: [response] };
    }

    // Search real products from WooCommerce
    let products = [];
    const userId = state.customer_context?.customer_id;
    
    try {
      const response = await axios.get(`${PYTHON_API_BASE}/api/real-woocommerce/products/search`, {
        params: {
          q: searchQuery.keywords.join(" "),
          limit: 5
        },
        headers: {
          'X-User-ID': userId ? userId.toString() : '0'
        }
      });
      
      if (response.status === 200) {
        products = response.data;
      }
    } catch (error) {
      console.error("Error searching real products:", error);
    }
    
    // Track search behavior if user is authenticated
    if (userId) {
      await backendClient.trackCustomerBehavior(
        parseInt(userId),
        state.conversation_id || uuidv4(),
        "search",
        undefined,
        searchQuery.keywords.join(" "),
        { search_intent: searchQuery.search_intent, confidence: searchQuery.confidence }
      );
    }
    
    // Fallback to mock data if no real recommendations or user not authenticated
    if (products.length === 0) {
      products = [
        {
          id: "PROD001",
          name: "Wireless Bluetooth Headphones",
          description: "High-quality wireless headphones with noise cancellation",
          price: 99.99,
          compare_at_price: 129.99,
          sku: "WBH-001",
          inventory: 25,
          images: ["https://example.com/headphones.jpg"],
          variants: [
            {
              id: "VAR001",
              name: "Black",
              price: 99.99,
              sku: "WBH-001-BLK",
              inventory: 15,
              attributes: { color: "Black" }
            },
            {
              id: "VAR002", 
              name: "White",
              price: 99.99,
              sku: "WBH-001-WHT",
              inventory: 10,
              attributes: { color: "White" }
            }
          ],
          categories: ["Electronics", "Audio"],
          tags: ["wireless", "bluetooth", "headphones"],
          reviews: {
            average_rating: 4.5,
            total_reviews: 128,
            rating_distribution: {}
          },
          in_stock: true,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString()
        }
      ];
    }

    const response = {
      id: uuidv4(),
      type: "ai" as const,
      content: `I found some great products matching your search for "${searchQuery.keywords.join(' ')}":`,
    };

    // Generate Product Info UI Components for each product
    products.forEach(product => {
      ui.push({
        name: "productInfo",
        props: {
          productId: product.id,
          name: product.name,
          price: product.price,
          compareAtPrice: product.compare_at_price,
          inStock: product.in_stock,
          images: product.images,
          variants: product.variants,
          reviews: product.reviews
        }
      }, { message: response });
    });

    return {
      messages: [response],
      search_query: searchQuery,
      product_data: products[0], // Store first product as primary
      current_step: "products_found",
      workflow_history: [...(state.workflow_history || []), "product_search"]
    };

  } catch (error) {
    console.error("Error in product search agent:", error);
    
    const errorResponse = {
      id: uuidv4(),
      type: "ai" as const,
      content: "I'm sorry, I encountered an error while searching for products. Please try again with different search terms.",
    };

    return { 
      messages: [errorResponse],
      error_message: error instanceof Error ? error.message : "Unknown error",
      current_step: "error"
    };
  }
};

// ============================================================================
// SUPPORT ANALYTICS AGENT - Complete LangGraph StateGraph workflow
// ============================================================================
const supportAnalyticsAgent = async (
  state: typeof AgentState.State,
  config: LangGraphRunnableConfig
) => {
  const ui = typedUi(config);
  
  try {
    // Check if user has analytics permissions (enterprise tier)
    if (!state.customer_context || state.customer_context.support_tier !== "enterprise") {
      const response = {
        id: uuidv4(),
        type: "ai" as const,
        content: "I'm sorry, but analytics access is restricted to enterprise customers. Please contact your account manager for access.",
      };
      return { 
        messages: [response],
        escalation_required: true,
        escalation_reason: "Analytics access denied - insufficient permissions"
      };
    }

    // Mock analytics data (in real implementation, this would fetch from analytics APIs)
    const analyticsData = {
      ticketCount: 47,
      avgResponseTime: "2.3 min",
      satisfactionScore: 94,
      resolutionRate: 87,
      topIssues: [
        { issue: "Order Status Inquiries", count: 18, trend: "stable" as const },
        { issue: "Refund Requests", count: 12, trend: "down" as const },
        { issue: "Product Questions", count: 8, trend: "up" as const },
        { issue: "Shipping Issues", count: 6, trend: "stable" as const },
        { issue: "Account Problems", count: 3, trend: "down" as const }
      ],
      agentPerformance: {
        totalResolved: 156,
        avgResolutionTime: "4.7 min",
        customerRating: 4.6
      }
    };

    const response = {
      id: uuidv4(),
      type: "ai" as const,
      content: "Here's your current support analytics dashboard:",
    };

    // Generate Support Analytics UI Component
    ui.push({
      name: "supportAnalytics",
      props: analyticsData
    }, { message: response });

    return {
      messages: [response],
      current_step: "analytics_displayed",
      workflow_history: [...(state.workflow_history || []), "support_analytics"]
    };

  } catch (error) {
    console.error("Error in support analytics agent:", error);
    
    const errorResponse = {
      id: uuidv4(),
      type: "ai" as const,
      content: "I'm sorry, I encountered an error while retrieving analytics data. Please try again later.",
    };

    return { 
      messages: [errorResponse],
      error_message: error instanceof Error ? error.message : "Unknown error",
      current_step: "error"
    };
  }
};

// ============================================================================
// ESCALATION HANDLER - Determines when to escalate to human agents
// ============================================================================
const escalationHandler = async (
  state: typeof AgentState.State,
  config: LangGraphRunnableConfig
) => {
  const ui = typedUi(config);
  
  try {
    // Analyze escalation criteria
    const shouldEscalate = 
      state.escalation_required ||
      (state.retry_count || 0) >= 3 ||
      (state.confidence_scores?.intent_classification || 1) < 0.4 ||
      (state.error_message && (state.retry_count || 0) >= 2);

    if (shouldEscalate) {
      const response = {
        id: uuidv4(),
        type: "ai" as const,
        content: "I'm connecting you with a human support agent who can better assist you with this request. Please hold on for a moment.",
      };

      return {
        messages: [response],
        current_step: "escalated_to_human",
        escalation_required: true,
        escalation_reason: state.escalation_reason || "Multiple failed attempts or low confidence",
        workflow_history: [...(state.workflow_history || []), "escalation"]
      };
    }

    // If no escalation needed, continue with normal flow
    return {
      current_step: "continue_processing",
      workflow_history: [...(state.workflow_history || []), "escalation_check"]
    };

  } catch (error) {
    console.error("Error in escalation handler:", error);
    
    const errorResponse = {
      id: uuidv4(),
      type: "ai" as const,
      content: "I'm experiencing technical difficulties. Let me connect you with a human agent for assistance.",
    };

    return { 
      messages: [errorResponse],
      escalation_required: true,
      escalation_reason: "Technical error in escalation handler",
      current_step: "escalated_to_human"
    };
  }
};

// ============================================================================
// ROUTING LOGIC - Advanced conditional routing based on intent and state
// ============================================================================
const routeToSpecialistAgent = (state: typeof AgentState.State) => {
  // If we need to classify intent first
  if (!state.intent_classification) {
    return "intent_classification";
  }

  // Check for escalation conditions
  if (state.escalation_required || (state.retry_count || 0) >= 3) {
    return "escalation_handler";
  }

  // Route based on classified intent
  const intent = state.intent_classification.intent;
  
  switch (intent) {
    case "order_status":
      // Check if it's a tracking update request
      const lastMessage = state.messages[state.messages.length - 1];
      if (lastMessage && (
        lastMessage.content.toLowerCase().includes("track") ||
        lastMessage.content.toLowerCase().includes("tracking") ||
        lastMessage.content.toLowerCase().includes("updates")
      )) {
        return "tracking_agent";
      }
      return "order_status_agent";
      
    case "refund_processing":
      return "refund_processing_agent";
      
    case "product_search":
      return "product_search_agent";
      
    case "support_analytics":
      return "support_analytics_agent";
      
    case "general_support":
    default:
      // For general support, try to infer the best agent based on context
      if (state.order_data) {
        return "order_status_agent";
      } else if (state.product_data) {
        return "product_search_agent";
      } else {
        return "order_status_agent"; // Default fallback
      }
  }
};

// Conditional routing for post-processing
const routeAfterProcessing = (state: typeof AgentState.State) => {
  // Check if escalation is needed
  if (state.escalation_required) {
    return "escalation_handler";
  }

  // If processing was successful, end the workflow
  if (state.current_step && !state.current_step.includes("error")) {
    return END;
  }

  // If there was an error, try escalation
  return "escalation_handler";
};

// ============================================================================
// MAIN GRAPH CONSTRUCTION - Complete Multi-Agent Orchestration
// ============================================================================
export const graph = new StateGraph(AgentState)
  // Core agents
  .addNode("intent_classification", intentClassificationAgent)
  .addNode("order_status_agent", orderStatusAgent)
  .addNode("tracking_agent", trackingUpdateAgent)
  .addNode("refund_processing_agent", refundProcessingAgent)
  .addNode("product_search_agent", productSearchAgent)
  .addNode("support_analytics_agent", supportAnalyticsAgent)
  .addNode("escalation_handler", escalationHandler)
  
  // Entry point routing
  .addConditionalEdges(
    START,
    routeToSpecialistAgent,
    {
      "intent_classification": "intent_classification",
      "order_status_agent": "order_status_agent",
      "tracking_agent": "tracking_agent",
      "refund_processing_agent": "refund_processing_agent",
      "product_search_agent": "product_search_agent",
      "support_analytics_agent": "support_analytics_agent",
      "escalation_handler": "escalation_handler"
    }
  )
  
  // Intent classification routing
  .addConditionalEdges(
    "intent_classification",
    routeToSpecialistAgent,
    {
      "order_status_agent": "order_status_agent",
      "tracking_agent": "tracking_agent",
      "refund_processing_agent": "refund_processing_agent",
      "product_search_agent": "product_search_agent",
      "support_analytics_agent": "support_analytics_agent",
      "escalation_handler": "escalation_handler"
    }
  )
  
  // Post-processing routing for all specialist agents
  .addConditionalEdges(
    "order_status_agent",
    routeAfterProcessing,
    {
      "escalation_handler": "escalation_handler",
      [END]: END
    }
  )
  
  .addConditionalEdges(
    "tracking_agent",
    routeAfterProcessing,
    {
      "escalation_handler": "escalation_handler",
      [END]: END
    }
  )
  
  .addConditionalEdges(
    "refund_processing_agent",
    routeAfterProcessing,
    {
      "escalation_handler": "escalation_handler",
      [END]: END
    }
  )
  
  .addConditionalEdges(
    "product_search_agent",
    routeAfterProcessing,
    {
      "escalation_handler": "escalation_handler",
      [END]: END
    }
  )
  
  .addConditionalEdges(
    "support_analytics_agent",
    routeAfterProcessing,
    {
      "escalation_handler": "escalation_handler",
      [END]: END
    }
  )
  
  // Escalation handler always ends the workflow
  .addEdge("escalation_handler", END)
  
  .compile();