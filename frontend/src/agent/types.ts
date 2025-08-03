/**
 * TypeScript interfaces for LangGraph Product Information Agent
 */

import { z } from "zod";

// Core state interfaces matching Python backend
export const MessageRoleSchema = z.enum(["user", "assistant", "system"]);
export type MessageRole = z.infer<typeof MessageRoleSchema>;

export const MessageSchema = z.object({
  id: z.string(),
  role: MessageRoleSchema,
  content: z.string(),
  timestamp: z.string(),
  metadata: z.record(z.any()).default({})
});
export type Message = z.infer<typeof MessageSchema>;

export const UIComponentTypeSchema = z.enum([
  "orderStatus",
  "refundProcessor", 
  "productInfo",
  "supportAnalytics",
  "shippingTracker",
  "deliveryEstimator",
  "returnLabelGenerator",
  "refundStatusTracker",
  "productCarousel",
  "recommendationGrid",
  "metricsDashboard",
  "performanceChart",
  "authenticationRequired",
  "userContext"
]);
export type UIComponentType = z.infer<typeof UIComponentTypeSchema>;

export const UIMessageSchema = z.object({
  id: z.string(),
  name: UIComponentTypeSchema,
  props: z.record(z.any()),
  timestamp: z.string(),
  metadata: z.record(z.any()).default({})
});
export type UIMessage = z.infer<typeof UIMessageSchema>;

export const CustomerTierSchema = z.enum(["standard", "premium", "enterprise"]);
export type CustomerTier = z.infer<typeof CustomerTierSchema>;

export const CustomerContextSchema = z.object({
  customer_id: z.string(),
  email: z.string(),
  name: z.string().optional(),
  phone: z.string().optional(),
  order_history: z.array(z.object({
    order_id: z.string(),
    total: z.number(),
    status: z.string(),
    created_at: z.string(),
    item_count: z.number()
  })).default([]),
  support_tier: CustomerTierSchema.default("standard"),
  preferences: z.object({
    communication_channel: z.string().default("chat"),
    language: z.string().default("en"),
    timezone: z.string().default("UTC"),
    ui_theme: z.string().default("auto")
  }).default({}),
  created_at: z.string(),
  last_active: z.string()
});
export type CustomerContext = z.infer<typeof CustomerContextSchema>;

// Product-specific interfaces
export const ProductVariantSchema = z.object({
  id: z.string(),
  name: z.string(),
  price: z.number(),
  sku: z.string(),
  inventory: z.number(),
  attributes: z.record(z.string()).default({})
});
export type ProductVariant = z.infer<typeof ProductVariantSchema>;

export const ProductReviewsSchema = z.object({
  average_rating: z.number(),
  total_reviews: z.number(),
  rating_distribution: z.record(z.number()).default({})
});
export type ProductReviews = z.infer<typeof ProductReviewsSchema>;

export const ProductDataSchema = z.object({
  id: z.string(),
  name: z.string(),
  description: z.string(),
  price: z.number(),
  compare_at_price: z.number().optional(),
  sku: z.string(),
  inventory: z.number(),
  images: z.array(z.string()).default([]),
  variants: z.array(ProductVariantSchema).default([]),
  categories: z.array(z.string()).default([]),
  tags: z.array(z.string()).default([]),
  reviews: ProductReviewsSchema.optional(),
  in_stock: z.boolean().default(true),
  created_at: z.string(),
  updated_at: z.string()
});
export type ProductData = z.infer<typeof ProductDataSchema>;

// Search and recommendation interfaces
export const SearchTypeSchema = z.enum([
  "keyword",
  "category", 
  "brand",
  "price_range",
  "features",
  "similar"
]);
export type SearchType = z.infer<typeof SearchTypeSchema>;

export const SortOptionSchema = z.enum([
  "relevance",
  "price_low_high",
  "price_high_low", 
  "rating",
  "popularity",
  "newest"
]);
export type SortOption = z.infer<typeof SortOptionSchema>;

export const ProductSearchQuerySchema = z.object({
  keywords: z.array(z.string()).default([]),
  category: z.string().optional(),
  brand: z.string().optional(),
  min_price: z.number().optional(),
  max_price: z.number().optional(),
  features: z.array(z.string()).default([]),
  sort_by: SortOptionSchema.default("relevance"),
  limit: z.number().default(10),
  search_type: SearchTypeSchema.default("keyword")
});
export type ProductSearchQuery = z.infer<typeof ProductSearchQuerySchema>;

export const ProductSearchResultSchema = z.object({
  products: z.array(ProductDataSchema),
  total_count: z.number(),
  search_query: ProductSearchQuerySchema,
  search_time_ms: z.number(),
  suggestions: z.array(z.string()).default([]),
  filters_applied: z.record(z.any()).default({})
});
export type ProductSearchResult = z.infer<typeof ProductSearchResultSchema>;

export const RecommendationContextSchema = z.object({
  customer_id: z.string().optional(),
  current_product_id: z.string().optional(),
  order_history: z.array(z.string()).default([]),
  browsing_history: z.array(z.string()).default([]),
  recommendation_type: z.string().default("general")
});
export type RecommendationContext = z.infer<typeof RecommendationContextSchema>;

export const ProductRecommendationResultSchema = z.object({
  products: z.array(ProductDataSchema),
  recommendation_type: z.string(),
  confidence: z.number(),
  reasoning: z.string(),
  context: RecommendationContextSchema
});
export type ProductRecommendationResult = z.infer<typeof ProductRecommendationResultSchema>;

// Order-specific interfaces
export const OrderStatusSchema = z.enum([
  "pending",
  "processing", 
  "shipped",
  "delivered",
  "cancelled",
  "refunded"
]);
export type OrderStatus = z.infer<typeof OrderStatusSchema>;

export const AddressSchema = z.object({
  street: z.string(),
  city: z.string(),
  state: z.string(),
  postal_code: z.string(),
  country: z.string(),
  is_default: z.boolean().default(false)
});
export type Address = z.infer<typeof AddressSchema>;

export const OrderItemSchema = z.object({
  product_id: z.string(),
  name: z.string(),
  sku: z.string(),
  quantity: z.number(),
  price: z.number(),
  variant: z.record(z.string()).optional(),
  image: z.string().optional()
});
export type OrderItem = z.infer<typeof OrderItemSchema>;

export const OrderDataSchema = z.object({
  id: z.string(),
  customer_id: z.string(),
  status: OrderStatusSchema,
  items: z.array(OrderItemSchema),
  subtotal: z.number(),
  tax: z.number(),
  shipping: z.number(),
  total: z.number(),
  shipping_address: AddressSchema,
  billing_address: AddressSchema,
  tracking_number: z.string().optional(),
  estimated_delivery: z.string().optional(),
  created_at: z.string(),
  updated_at: z.string()
});
export type OrderData = z.infer<typeof OrderDataSchema>;

export const DeliveryEstimateSchema = z.object({
  estimated_date: z.string().optional(),
  confidence: z.enum(["high", "medium", "low"]),
  factors: z.array(z.string()),
  business_days: z.number().optional()
});
export type DeliveryEstimate = z.infer<typeof DeliveryEstimateSchema>;

export const OrderTimelineEventSchema = z.object({
  event: z.string(),
  date: z.string(),
  status: z.enum(["completed", "pending", "cancelled"]),
  description: z.string()
});
export type OrderTimelineEvent = z.infer<typeof OrderTimelineEventSchema>;

// Refund-specific interfaces
export const RefundReasonSchema = z.enum([
  "damaged_item",
  "wrong_item", 
  "not_as_described",
  "changed_mind",
  "defective",
  "late_delivery",
  "other"
]);
export type RefundReason = z.infer<typeof RefundReasonSchema>;

export const RefundStatusSchema = z.enum([
  "requested",
  "approved",
  "processing",
  "completed",
  "rejected"
]);
export type RefundStatus = z.infer<typeof RefundStatusSchema>;

export const RefundDataSchema = z.object({
  id: z.string(),
  order_id: z.string(),
  amount: z.number(),
  reason: RefundReasonSchema,
  status: RefundStatusSchema,
  can_auto_approve: z.boolean(),
  refund_method: z.enum(["original_payment", "store_credit", "bank_transfer"]),
  processing_time: z.string(),
  created_at: z.string(),
  updated_at: z.string()
});
export type RefundData = z.infer<typeof RefundDataSchema>;

// Agent Intent Classification
export const AgentIntentSchema = z.enum([
  "order_status",
  "refund_processing", 
  "product_search",
  "support_analytics",
  "general_support",
  "logout"
]);
export type AgentIntent = z.infer<typeof AgentIntentSchema>;

export const IntentClassificationSchema = z.object({
  intent: AgentIntentSchema,
  confidence: z.number().min(0).max(1),
  entities: z.record(z.any()).default({}),
  reasoning: z.string()
});
export type IntentClassification = z.infer<typeof IntentClassificationSchema>;

// Agent Decision Making
export const AgentDecisionSchema = z.object({
  action: z.string(),
  confidence: z.number().min(0).max(1),
  reasoning: z.string(),
  next_step: z.string(),
  requires_human: z.boolean().default(false),
  metadata: z.record(z.any()).default({})
});
export type AgentDecision = z.infer<typeof AgentDecisionSchema>;

// Authentication interfaces
export const WordPressUserSchema = z.object({
  id: z.number(),
  username: z.string(),
  email: z.string(),
  first_name: z.string().default(""),
  last_name: z.string().default(""),
  display_name: z.string().default(""),
  avatar_url: z.string().default(""),
  roles: z.array(z.string()).default([]),
  capabilities: z.record(z.boolean()).default({}),
  woocommerce_customer_id: z.number().optional()
});
export type WordPressUser = z.infer<typeof WordPressUserSchema>;

export const AuthenticationContextSchema = z.object({
  authenticated: z.boolean().default(false),
  user_info: WordPressUserSchema.optional(),
  permissions: z.record(z.boolean()).default({}),
  auth_required: z.boolean().default(false),
  auth_data_type: z.string().optional(),
  auth_url: z.string().optional(),
  session_expires_at: z.string().optional()
});
export type AuthenticationContext = z.infer<typeof AuthenticationContextSchema>;

// Enhanced Customer Context with Authentication
export const EnhancedCustomerContextSchema = CustomerContextSchema.extend({
  authentication: AuthenticationContextSchema.default({})
});
export type EnhancedCustomerContext = z.infer<typeof EnhancedCustomerContextSchema>;

// LangGraph State Schema - Enhanced for multi-agent orchestration
export const EcommerceAgentStateSchema = z.object({
  // Core conversation state
  messages: z.array(MessageSchema).default([]),
  ui: z.array(UIMessageSchema).default([]),
  conversation_id: z.string(),
  
  // Customer and context
  customer_context: CustomerContextSchema.optional(),
  
  // Agent orchestration
  current_agent: AgentIntentSchema.optional(),
  intent_classification: IntentClassificationSchema.optional(),
  agent_decision: AgentDecisionSchema.optional(),
  
  // Domain-specific data
  order_data: OrderDataSchema.optional(),
  product_data: ProductDataSchema.optional(),
  refund_data: RefundDataSchema.optional(),
  
  // Search and recommendations
  search_query: ProductSearchQuerySchema.optional(),
  search_result: ProductSearchResultSchema.optional(),
  recommendations: ProductRecommendationResultSchema.optional(),
  
  // Workflow state
  current_step: z.string().default("intent_classification"),
  workflow_history: z.array(z.string()).default([]),
  
  // Error handling
  error_message: z.string().optional(),
  retry_count: z.number().default(0),
  
  // Performance tracking
  processing_start_time: z.string().optional(),
  confidence_scores: z.record(z.number()).default({}),
  
  // Human escalation
  escalation_required: z.boolean().default(false),
  escalation_reason: z.string().optional()
});
export type EcommerceAgentState = z.infer<typeof EcommerceAgentStateSchema>;

// API Response interfaces
export const ProductInfoResponseSchema = z.object({
  message: z.string(),
  products_found: z.boolean(),
  search_result: ProductSearchResultSchema.optional(),
  recommendations: ProductRecommendationResultSchema.optional(),
  ui_component: z.record(z.any()).optional(),
  suggested_actions: z.array(z.string()).default([])
});
export type ProductInfoResponse = z.infer<typeof ProductInfoResponseSchema>;