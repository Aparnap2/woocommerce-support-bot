/**
 * Generative UI Components for E-commerce Support Agent
 * Enhanced for full LangGraph multi-agent orchestration
 */

import React from 'react';
import { useStreamContext } from "@langchain/langgraph-sdk/react-ui";

// Order Status Component with Real-time Updates
const OrderStatusComponent = (props: { 
  orderId: string;
  status: string;
  tracking?: string;
  estimatedDelivery?: string;
  items: Array<{
    productId: string;
    name: string;
    sku: string;
    quantity: number;
    price: number;
    variant?: Record<string, string>;
    image?: string;
  }>;
  shippingAddress: {
    street: string;
    city: string;
    state: string;
    postalCode: string;
    country: string;
  };
  orderTotal: number;
  orderDate: string;
  lastUpdate: string;
  deliveryEstimate?: {
    date?: string;
    confidence: string;
    factors: string[];
    businessDays?: number;
  };
  timeline?: Array<{
    event: string;
    date: string;
    status: string;
    description: string;
  }>;
}) => {
  const { submit } = useStreamContext();
  
  const getStatusColor = (status: string) => {
    switch (status.toLowerCase()) {
      case 'delivered': return 'bg-green-100 text-green-800';
      case 'shipped': return 'bg-blue-100 text-blue-800';
      case 'processing': return 'bg-yellow-100 text-yellow-800';
      case 'pending': return 'bg-gray-100 text-gray-800';
      case 'cancelled': return 'bg-red-100 text-red-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  const formatDate = (dateString: string) => {
    try {
      return new Date(dateString).toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'long',
        day: 'numeric'
      });
    } catch {
      return dateString;
    }
  };

  return (
    <div className="bg-white border border-gray-200 rounded-lg shadow-sm p-6 max-w-2xl">
      {/* Header */}
      <div className="flex justify-between items-start mb-4">
        <div>
          <h3 className="text-lg font-semibold text-gray-900">
            Order #{props.orderId}
          </h3>
          <p className="text-sm text-gray-500">
            Placed on {formatDate(props.orderDate)}
          </p>
        </div>
        <span className={`px-3 py-1 rounded-full text-sm font-medium ${getStatusColor(props.status)}`}>
          {props.status.toUpperCase()}
        </span>
      </div>

      {/* Order Items */}
      <div className="mb-4">
        <h4 className="font-medium text-gray-900 mb-2">Items Ordered</h4>
        <div className="space-y-3">
          {props.items.map((item, idx) => (
            <div key={idx} className="flex items-center space-x-3 p-3 bg-gray-50 rounded-lg">
              {item.image && (
                <img 
                  src={item.image} 
                  alt={item.name}
                  className="w-12 h-12 object-cover rounded"
                />
              )}
              <div className="flex-1">
                <p className="font-medium text-gray-900">{item.name}</p>
                <p className="text-sm text-gray-500">
                  SKU: {item.sku} • Qty: {item.quantity}
                </p>
                {item.variant && Object.keys(item.variant).length > 0 && (
                  <p className="text-sm text-gray-500">
                    {Object.entries(item.variant).map(([key, value]) => 
                      `${key}: ${value}`
                    ).join(', ')}
                  </p>
                )}
              </div>
              <div className="text-right">
                <p className="font-medium text-gray-900">${item.price.toFixed(2)}</p>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Tracking Information */}
      {props.tracking && (
        <div className="mb-4 p-4 bg-blue-50 rounded-lg">
          <h4 className="font-medium text-blue-900 mb-2">📦 Tracking Information</h4>
          <p className="text-blue-800 font-mono text-sm">{props.tracking}</p>
          {props.estimatedDelivery && (
            <p className="text-blue-700 text-sm mt-1">
              Expected delivery: {formatDate(props.estimatedDelivery)}
            </p>
          )}
        </div>
      )}

      {/* Delivery Estimate */}
      {props.deliveryEstimate && (
        <div className="mb-4 p-4 bg-green-50 rounded-lg">
          <h4 className="font-medium text-green-900 mb-2">🚚 Delivery Estimate</h4>
          {props.deliveryEstimate.date ? (
            <p className="text-green-800">
              Expected: {formatDate(props.deliveryEstimate.date)}
              <span className="text-sm text-green-600 ml-2">
                ({props.deliveryEstimate.confidence} confidence)
              </span>
            </p>
          ) : (
            <p className="text-green-800">Calculating delivery estimate...</p>
          )}
          {props.deliveryEstimate.businessDays && (
            <p className="text-sm text-green-600">
              {props.deliveryEstimate.businessDays} business days
            </p>
          )}
        </div>
      )}

      {/* Order Timeline */}
      {props.timeline && props.timeline.length > 0 && (
        <div className="mb-4">
          <h4 className="font-medium text-gray-900 mb-3">Order Timeline</h4>
          <div className="space-y-3">
            {props.timeline.map((event, idx) => (
              <div key={idx} className="flex items-start space-x-3">
                <div className={`w-3 h-3 rounded-full mt-1 ${
                  event.status === 'completed' ? 'bg-green-500' :
                  event.status === 'pending' ? 'bg-yellow-500' : 'bg-gray-300'
                }`} />
                <div className="flex-1">
                  <p className="font-medium text-gray-900">{event.event}</p>
                  <p className="text-sm text-gray-500">{event.description}</p>
                  <p className="text-xs text-gray-400">{formatDate(event.date)}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Shipping Address */}
      <div className="mb-4 p-3 bg-gray-50 rounded-lg">
        <h4 className="font-medium text-gray-900 mb-2">Shipping Address</h4>
        <p className="text-sm text-gray-700">
          {props.shippingAddress.street}<br />
          {props.shippingAddress.city}, {props.shippingAddress.state} {props.shippingAddress.postalCode}<br />
          {props.shippingAddress.country}
        </p>
      </div>

      {/* Order Total */}
      <div className="border-t pt-3 mb-4">
        <div className="flex justify-between items-center">
          <span className="font-medium text-gray-900">Order Total</span>
          <span className="font-bold text-lg text-gray-900">${props.orderTotal.toFixed(2)}</span>
        </div>
      </div>

      {/* Action Buttons */}
      <div className="flex space-x-3">
        {props.tracking && (
          <button
            onClick={() => submit({ 
              messages: [{ type: "human", content: `Track order ${props.orderId} with tracking ${props.tracking}` }] 
            })}
            className="flex-1 bg-blue-500 text-white px-4 py-2 rounded-lg hover:bg-blue-600 transition-colors"
          >
            Track Package
          </button>
        )}
        
        <button
          onClick={() => submit({ 
            messages: [{ type: "human", content: `Get updates for order ${props.orderId}` }] 
          })}
          className="flex-1 bg-gray-500 text-white px-4 py-2 rounded-lg hover:bg-gray-600 transition-colors"
        >
          Get Updates
        </button>

        {props.status.toLowerCase() === 'delivered' && (
          <button
            onClick={() => submit({ 
              messages: [{ type: "human", content: `I need help with delivered order ${props.orderId}` }] 
            })}
            className="flex-1 bg-green-500 text-white px-4 py-2 rounded-lg hover:bg-green-600 transition-colors"
          >
            Need Help?
          </button>
        )}
      </div>

      {/* Last Updated */}
      <p className="text-xs text-gray-400 mt-3 text-center">
        Last updated: {formatDate(props.lastUpdate)}
      </p>
    </div>
  );
};

// Shipping Tracker Component
const ShippingTrackerComponent = (props: {
  trackingNumber: string;
  carrier: string;
  status: string;
  location?: string;
  estimatedDelivery?: string;
  trackingEvents: Array<{
    date: string;
    location: string;
    status: string;
    description: string;
  }>;
}) => {
  const { submit } = useStreamContext();

  return (
    <div className="bg-white border border-gray-200 rounded-lg shadow-sm p-6 max-w-xl">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-gray-900">Package Tracking</h3>
        <span className="text-sm text-gray-500">{props.carrier}</span>
      </div>

      <div className="mb-4">
        <p className="text-sm text-gray-600">Tracking Number</p>
        <p className="font-mono text-lg text-gray-900">{props.trackingNumber}</p>
      </div>

      <div className="mb-4 p-3 bg-blue-50 rounded-lg">
        <p className="font-medium text-blue-900">{props.status}</p>
        {props.location && (
          <p className="text-sm text-blue-700">Current location: {props.location}</p>
        )}
        {props.estimatedDelivery && (
          <p className="text-sm text-blue-700">
            Expected delivery: {new Date(props.estimatedDelivery).toLocaleDateString()}
          </p>
        )}
      </div>

      <div className="space-y-3">
        <h4 className="font-medium text-gray-900">Tracking History</h4>
        {props.trackingEvents.map((event, idx) => (
          <div key={idx} className="flex items-start space-x-3 pb-3 border-b border-gray-100 last:border-b-0">
            <div className="w-2 h-2 bg-blue-500 rounded-full mt-2" />
            <div className="flex-1">
              <p className="font-medium text-gray-900">{event.status}</p>
              <p className="text-sm text-gray-600">{event.description}</p>
              <p className="text-xs text-gray-500">
                {event.location} • {new Date(event.date).toLocaleString()}
              </p>
            </div>
          </div>
        ))}
      </div>

      <button
        onClick={() => submit({ 
          messages: [{ type: "human", content: `Refresh tracking for ${props.trackingNumber}` }] 
        })}
        className="w-full mt-4 bg-blue-500 text-white px-4 py-2 rounded-lg hover:bg-blue-600 transition-colors"
      >
        Refresh Tracking
      </button>
    </div>
  );
};

// Refund Processor Component with LangGraph Integration
const RefundProcessorComponent = (props: {
  orderId: string;
  amount: number;
  reason: string;
  canAutoApprove: boolean;
  refundMethod: string;
  processingTime: string;
  status: string;
}) => {
  const { submit } = useStreamContext();

  const getStatusColor = (status: string) => {
    switch (status.toLowerCase()) {
      case 'approved': return 'bg-green-100 text-green-800';
      case 'processing': return 'bg-blue-100 text-blue-800';
      case 'requested': return 'bg-yellow-100 text-yellow-800';
      case 'rejected': return 'bg-red-100 text-red-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  return (
    <div className="bg-white border border-gray-200 rounded-lg shadow-sm p-6 max-w-xl">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-gray-900">Refund Request</h3>
        <span className={`px-3 py-1 rounded-full text-sm font-medium ${getStatusColor(props.status)}`}>
          {props.status.toUpperCase()}
        </span>
      </div>

      <div className="space-y-4">
        <div>
          <p className="text-sm text-gray-600">Order Number</p>
          <p className="font-medium text-gray-900">{props.orderId}</p>
        </div>

        <div>
          <p className="text-sm text-gray-600">Refund Amount</p>
          <p className="text-2xl font-bold text-gray-900">${props.amount.toFixed(2)}</p>
        </div>

        <div>
          <p className="text-sm text-gray-600">Reason</p>
          <p className="text-gray-900">{props.reason}</p>
        </div>

        <div>
          <p className="text-sm text-gray-600">Refund Method</p>
          <p className="text-gray-900">{props.refundMethod.replace('_', ' ').toUpperCase()}</p>
        </div>

        <div>
          <p className="text-sm text-gray-600">Processing Time</p>
          <p className="text-gray-900">{props.processingTime}</p>
        </div>
      </div>

      <div className="mt-6 space-y-3">
        {props.canAutoApprove && props.status === 'requested' && (
          <button
            onClick={() => submit({
              messages: [{ type: "human", content: `Approve refund for order ${props.orderId}` }]
            })}
            className="w-full bg-green-500 text-white px-4 py-2 rounded-lg hover:bg-green-600 transition-colors"
          >
            Approve Refund
          </button>
        )}

        {!props.canAutoApprove && props.status === 'requested' && (
          <div className="p-3 bg-yellow-50 rounded-lg">
            <p className="text-sm text-yellow-800">
              This refund requires manual review due to the amount or policy restrictions.
            </p>
          </div>
        )}

        <button
          onClick={() => submit({
            messages: [{ type: "human", content: `Check refund status for order ${props.orderId}` }]
          })}
          className="w-full bg-gray-500 text-white px-4 py-2 rounded-lg hover:bg-gray-600 transition-colors"
        >
          Check Status
        </button>
      </div>
    </div>
  );
};

// Product Information Component with LangGraph Integration
const ProductInfoComponent = (props: {
  productId: string;
  name: string;
  price: number;
  compareAtPrice?: number;
  inStock: boolean;
  images: string[];
  variants?: Array<{
    id: string;
    name: string;
    price: number;
    inventory: number;
    attributes: Record<string, string>;
  }>;
  reviews?: {
    averageRating: number;
    totalReviews: number;
  };
}) => {
  const { submit } = useStreamContext();

  return (
    <div className="bg-white border border-gray-200 rounded-lg shadow-sm p-6 max-w-md">
      <div className="mb-4">
        {props.images[0] && (
          <img
            src={props.images[0]}
            alt={props.name}
            className="w-full h-48 object-cover rounded-lg"
          />
        )}
      </div>

      <div className="space-y-3">
        <h3 className="text-lg font-semibold text-gray-900">{props.name}</h3>

        <div className="flex items-center space-x-2">
          <span className="text-2xl font-bold text-gray-900">${props.price.toFixed(2)}</span>
          {props.compareAtPrice && props.compareAtPrice > props.price && (
            <span className="text-lg text-gray-500 line-through">
              ${props.compareAtPrice.toFixed(2)}
            </span>
          )}
        </div>

        <div className="flex items-center space-x-2">
          <span className={`px-2 py-1 rounded-full text-xs font-medium ${
            props.inStock ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
          }`}>
            {props.inStock ? 'In Stock' : 'Out of Stock'}
          </span>
          
          {props.reviews && (
            <div className="flex items-center space-x-1">
              <span className="text-yellow-400">★</span>
              <span className="text-sm text-gray-600">
                {props.reviews.averageRating.toFixed(1)} ({props.reviews.totalReviews})
              </span>
            </div>
          )}
        </div>

        {props.variants && props.variants.length > 0 && (
          <div>
            <p className="text-sm font-medium text-gray-900 mb-2">Available Options:</p>
            <div className="space-y-1">
              {props.variants.slice(0, 3).map((variant, idx) => (
                <div key={idx} className="text-sm text-gray-600">
                  {variant.name} - ${variant.price.toFixed(2)}
                  {variant.inventory > 0 ? (
                    <span className="text-green-600 ml-2">({variant.inventory} available)</span>
                  ) : (
                    <span className="text-red-600 ml-2">(Out of stock)</span>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="mt-6 space-y-2">
        <button
          onClick={() => submit({
            messages: [{ type: "human", content: `Add ${props.name} to cart` }]
          })}
          className="w-full bg-blue-500 text-white px-4 py-2 rounded-lg hover:bg-blue-600 transition-colors"
          disabled={!props.inStock}
        >
          {props.inStock ? 'Add to Cart' : 'Notify When Available'}
        </button>

        <button
          onClick={() => submit({
            messages: [{ type: "human", content: `Tell me more about ${props.name}` }]
          })}
          className="w-full bg-gray-500 text-white px-4 py-2 rounded-lg hover:bg-gray-600 transition-colors"
        >
          More Details
        </button>
      </div>
    </div>
  );
};

// Support Analytics Component for Business Intelligence
const SupportAnalyticsComponent = (props: {
  ticketCount: number;
  avgResponseTime: string;
  satisfactionScore: number;
  topIssues: Array<{
    issue: string;
    count: number;
    trend: 'up' | 'down' | 'stable';
  }>;
  resolutionRate: number;
  agentPerformance: {
    totalResolved: number;
    avgResolutionTime: string;
    customerRating: number;
  };
}) => {
  const { submit } = useStreamContext();

  return (
    <div className="bg-white border border-gray-200 rounded-lg shadow-sm p-6 max-w-4xl">
      <h3 className="text-lg font-semibold text-gray-900 mb-6">Support Analytics Dashboard</h3>

      {/* Key Metrics */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <div className="p-4 bg-blue-50 rounded-lg">
          <p className="text-sm text-blue-600 font-medium">Tickets Today</p>
          <p className="text-2xl font-bold text-blue-900">{props.ticketCount}</p>
        </div>

        <div className="p-4 bg-green-50 rounded-lg">
          <p className="text-sm text-green-600 font-medium">Avg Response</p>
          <p className="text-2xl font-bold text-green-900">{props.avgResponseTime}</p>
        </div>

        <div className="p-4 bg-purple-50 rounded-lg">
          <p className="text-sm text-purple-600 font-medium">Satisfaction</p>
          <p className="text-2xl font-bold text-purple-900">{props.satisfactionScore}%</p>
        </div>

        <div className="p-4 bg-orange-50 rounded-lg">
          <p className="text-sm text-orange-600 font-medium">Resolution Rate</p>
          <p className="text-2xl font-bold text-orange-900">{props.resolutionRate}%</p>
        </div>
      </div>

      {/* Top Issues */}
      <div className="mb-6">
        <h4 className="font-medium text-gray-900 mb-3">Top Issues Today</h4>
        <div className="space-y-2">
          {props.topIssues.map((issue, idx) => (
            <div key={idx} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
              <div className="flex items-center space-x-3">
                <span className="text-sm font-medium text-gray-900">{issue.issue}</span>
                <span className={`text-xs px-2 py-1 rounded-full ${
                  issue.trend === 'up' ? 'bg-red-100 text-red-800' :
                  issue.trend === 'down' ? 'bg-green-100 text-green-800' :
                  'bg-gray-100 text-gray-800'
                }`}>
                  {issue.trend === 'up' ? '↗' : issue.trend === 'down' ? '↘' : '→'} {issue.trend}
                </span>
              </div>
              <span className="text-sm font-bold text-gray-900">{issue.count}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Agent Performance */}
      <div className="mb-6">
        <h4 className="font-medium text-gray-900 mb-3">Agent Performance</h4>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="p-3 bg-gray-50 rounded-lg">
            <p className="text-sm text-gray-600">Total Resolved</p>
            <p className="text-lg font-bold text-gray-900">{props.agentPerformance.totalResolved}</p>
          </div>
          <div className="p-3 bg-gray-50 rounded-lg">
            <p className="text-sm text-gray-600">Avg Resolution Time</p>
            <p className="text-lg font-bold text-gray-900">{props.agentPerformance.avgResolutionTime}</p>
          </div>
          <div className="p-3 bg-gray-50 rounded-lg">
            <p className="text-sm text-gray-600">Customer Rating</p>
            <p className="text-lg font-bold text-gray-900">{props.agentPerformance.customerRating}/5.0</p>
          </div>
        </div>
      </div>

      {/* Action Buttons */}
      <div className="flex space-x-3">
        <button
          onClick={() => submit({
            messages: [{ type: "human", content: "Generate detailed analytics report" }]
          })}
          className="flex-1 bg-blue-500 text-white px-4 py-2 rounded-lg hover:bg-blue-600 transition-colors"
        >
          Detailed Report
        </button>

        <button
          onClick={() => submit({
            messages: [{ type: "human", content: "Show performance trends" }]
          })}
          className="flex-1 bg-green-500 text-white px-4 py-2 rounded-lg hover:bg-green-600 transition-colors"
        >
          View Trends
        </button>

        <button
          onClick={() => submit({
            messages: [{ type: "human", content: "Export analytics data" }]
          })}
          className="flex-1 bg-gray-500 text-white px-4 py-2 rounded-lg hover:bg-gray-600 transition-colors"
        >
          Export Data
        </button>
      </div>
    </div>
  );
};

// Authentication Required Component
const AuthenticationRequiredComponent = (props: {
  authUrl: string;
  dataType: string;
  conversationId: string;
  message: string;
  userFriendlyDataType?: string;
}) => {
  const { submit } = useStreamContext();

  const getDataTypeDisplay = (dataType: string) => {
    const displayNames = {
      orders: "order information",
      payments: "payment details",
      profile: "profile information",
      refunds: "refund history",
      addresses: "address information"
    };
    return props.userFriendlyDataType || displayNames[dataType] || dataType;
  };

  const handleAuthenticate = () => {
    // Open authentication URL in a new window
    const authWindow = window.open(
      props.authUrl,
      'wordpress_auth',
      'width=600,height=700,scrollbars=yes,resizable=yes'
    );

    // Listen for authentication completion
    const checkClosed = setInterval(() => {
      if (authWindow?.closed) {
        clearInterval(checkClosed);
        // Refresh the conversation to check auth status
        submit({
          messages: [{ 
            type: "human", 
            content: "Authentication completed, please continue with my request" 
          }]
        });
      }
    }, 1000);
  };

  const handleSkip = () => {
    submit({
      messages: [{ 
        type: "human", 
        content: "I'd prefer not to authenticate right now. What else can you help me with?" 
      }]
    });
  };

  return (
    <div className="bg-blue-50 border border-blue-200 rounded-lg shadow-sm p-6 max-w-lg">
      <div className="flex items-start space-x-3">
        <div className="flex-shrink-0">
          <svg className="w-6 h-6 text-blue-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
          </svg>
        </div>
        
        <div className="flex-1">
          <h3 className="text-lg font-semibold text-blue-900 mb-2">
            Authentication Required
          </h3>
          
          <p className="text-blue-800 mb-4">
            To access your {getDataTypeDisplay(props.dataType)}, I need you to sign in to your WordPress account. 
            This ensures your personal information stays secure.
          </p>
          
          <div className="bg-blue-100 rounded-lg p-3 mb-4">
            <p className="text-sm text-blue-700">
              <strong>Your request:</strong> "{props.message}"
            </p>
          </div>
          
          <div className="space-y-3">
            <button
              onClick={handleAuthenticate}
              className="w-full bg-blue-500 text-white px-4 py-2 rounded-lg hover:bg-blue-600 transition-colors font-medium"
            >
              Sign In to WordPress
            </button>
            
            <button
              onClick={handleSkip}
              className="w-full bg-gray-200 text-gray-700 px-4 py-2 rounded-lg hover:bg-gray-300 transition-colors"
            >
              Skip for Now
            </button>
          </div>
          
          <div className="mt-4 text-xs text-blue-600">
            <p>🔒 Your authentication is secure and encrypted</p>
            <p>🕒 Session expires automatically for your security</p>
          </div>
        </div>
      </div>
    </div>
  );
};

// User Context Display Component
const UserContextComponent = (props: {
  user: {
    id: number;
    username: string;
    email: string;
    displayName: string;
    avatarUrl?: string;
  };
  permissions: Record<string, boolean>;
  conversationId: string;
}) => {
  const { submit } = useStreamContext();

  const handleLogout = () => {
    submit({
      messages: [{ 
        type: "human", 
        content: `Please log me out from user ID ${props.user.id}` 
      }]
    });
  };

  const getPermissionDisplay = (permission: string, hasAccess: boolean) => {
    const permissionNames = {
      orders: "Order History",
      payments: "Payment Info",
      profile: "Profile Data",
      refunds: "Refund History",
      addresses: "Addresses"
    };
    
    return (
      <div key={permission} className="flex items-center justify-between">
        <span className="text-sm text-gray-700">
          {permissionNames[permission] || permission}
        </span>
        <span className={`text-xs px-2 py-1 rounded-full ${
          hasAccess ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
        }`}>
          {hasAccess ? 'Allowed' : 'Denied'}
        </span>
      </div>
    );
  };

  return (
    <div className="bg-green-50 border border-green-200 rounded-lg shadow-sm p-4 max-w-md">
      <div className="flex items-start space-x-3">
        <div className="flex-shrink-0">
          {props.user.avatarUrl ? (
            <img 
              src={props.user.avatarUrl} 
              alt={props.user.displayName}
              className="w-10 h-10 rounded-full"
            />
          ) : (
            <div className="w-10 h-10 bg-green-500 rounded-full flex items-center justify-center">
              <span className="text-white font-medium">
                {props.user.displayName.charAt(0).toUpperCase()}
              </span>
            </div>
          )}
        </div>
        
        <div className="flex-1">
          <h4 className="font-medium text-green-900">
            Welcome, {props.user.displayName}!
          </h4>
          <p className="text-sm text-green-700 mb-3">
            Signed in as {props.user.email}
          </p>
          
          <div className="space-y-2 mb-3">
            <p className="text-xs font-medium text-green-800">Data Access:</p>
            {Object.entries(props.permissions).map(([permission, hasAccess]) =>
              getPermissionDisplay(permission, hasAccess)
            )}
          </div>
          
          <button
            onClick={handleLogout}
            className="text-xs text-green-600 hover:text-green-800 underline"
          >
            Sign Out
          </button>
        </div>
      </div>
    </div>
  );
};

// Export component map for LangGraph
export default {
  orderStatus: OrderStatusComponent,
  shippingTracker: ShippingTrackerComponent,
  refundProcessor: RefundProcessorComponent,
  productInfo: ProductInfoComponent,
  supportAnalytics: SupportAnalyticsComponent,
  authenticationRequired: AuthenticationRequiredComponent,
  userContext: UserContextComponent,
};