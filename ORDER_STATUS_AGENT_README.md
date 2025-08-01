# Order Status Agent with LangGraph and Generative UI

This implementation provides a complete Order Status Agent that combines TypeScript LangGraph orchestration with Python backend services and generative UI components.

## 🏗️ Architecture Overview

### Hybrid Architecture Benefits
- **TypeScript LangGraph Layer**: Provides true generative UI capabilities with real-time component streaming
- **Python Backend Services**: Leverages existing robust FastAPI application with proven OpenRouter integration
- **Seamless Integration**: API bridge between TypeScript agents and Python services

### Components

#### 1. TypeScript LangGraph Agent (`src/agent/index.ts`)
- **Order Status Agent**: Extracts order IDs, fetches order data, generates UI components
- **Tracking Update Agent**: Handles tracking requests and package updates
- **Intelligent Routing**: Routes queries to appropriate specialist agents
- **Error Handling**: Graceful fallbacks and error recovery

#### 2. Generative UI Components (`src/agent/ui.tsx`)
- **OrderStatusComponent**: Interactive order status display with timeline
- **ShippingTrackerComponent**: Real-time package tracking interface
- **Responsive Design**: Mobile-optimized with TailwindCSS
- **Interactive Elements**: Buttons for tracking, updates, and support

#### 3. Python API Integration (`app/api/order_status_endpoints.py`)
- **Order ID Extraction**: `/api/agents/order-status/extract-ids`
- **Order Data Fetching**: `/api/agents/order-status/order/{order_id}`
- **Delivery Estimation**: `/api/agents/order-status/delivery-estimate`
- **Timeline Generation**: `/api/agents/order-status/timeline`

#### 4. Backend Services (Existing)
- **OpenRouter Integration**: Multi-model LLM with automatic fallback
- **State Management**: Redis-based session storage
- **Order Processing**: E-commerce platform API integration
- **Data Models**: Typed Pydantic models for data validation

## 🚀 Getting Started

### Prerequisites
- Node.js 20+
- Python 3.9+
- Redis server
- PostgreSQL database

### Installation

1. **Install Python Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Install Node.js Dependencies**
   ```bash
   npm install
   ```

3. **Environment Configuration**
   ```bash
   cp .env.example .env
   # Configure your environment variables
   ```

### Running the Application

1. **Start Python Backend**
   ```bash
   python -m uvicorn app.main:app --reload --port 8000
   ```

2. **Start LangGraph Agent**
   ```bash
   langgraph dev
   ```

3. **Access LangGraph Studio**
   ```
   http://localhost:2024
   ```

## 🧪 Testing

### Run Integration Tests
```bash
python test_order_status_integration.py
```

### Manual Testing
1. Open LangGraph Studio UI
2. Send message: "What's the status of order ORD123456?"
3. Observe generated UI components
4. Test interactive buttons and tracking features

## 📊 Features Implemented

### ✅ Core Functionality
- [x] Natural language order ID extraction
- [x] Real-time order status checking
- [x] Dynamic delivery estimation
- [x] Interactive order timeline
- [x] Package tracking integration
- [x] Error handling and fallbacks

### ✅ Generative UI Components
- [x] OrderStatusComponent with order details
- [x] ShippingTrackerComponent with tracking info
- [x] Interactive buttons and forms
- [x] Responsive mobile design
- [x] Real-time UI updates

### ✅ Backend Integration
- [x] Python API endpoints
- [x] Existing service integration
- [x] OpenRouter LLM integration
- [x] Redis state management
- [x] Data validation and typing

## 🔄 Data Flow

```
User Message
    ↓
LangGraph TypeScript Agent
    ↓
Python Backend API
    ↓
Existing Backend Services
    ↓
API Response
    ↓
UI Component Generation
    ↓
User Interface Update
```

## 🎯 Usage Examples

### Basic Order Status Query
```typescript
// User: "Check my order ORD123456"
// Agent generates OrderStatusComponent with:
{
  orderId: "ORD123456",
  status: "shipped",
  tracking: "1Z999AA1234567890",
  estimatedDelivery: "2024-02-15",
  items: [...],
  timeline: [...]
}
```

### Package Tracking Request
```typescript
// User: "Track my package"
// Agent generates ShippingTrackerComponent with:
{
  trackingNumber: "1Z999AA1234567890",
  carrier: "UPS",
  status: "Out for delivery",
  trackingEvents: [...]
}
```

## 🛠️ Configuration

### Environment Variables
```bash
# OpenRouter Configuration
OPENROUTER_API_KEY=your_api_key
OPENROUTER_PRIMARY_MODEL=anthropic/claude-3-haiku
HTTP_REFERER=https://your-domain.com
X_TITLE=SupportBot Pro

# Backend Configuration
PYTHON_API_BASE=http://localhost:8000
DATABASE_URL=postgresql://user:pass@localhost/db
REDIS_URL=redis://localhost:6379
```

### LangGraph Configuration (`langgraph.json`)
```json
{
  "node_version": "20",
  "graphs": {
    "ecommerce-support": "./src/agent/index.ts:graph"
  },
  "ui": {
    "ecommerce-support": "./src/agent/ui.tsx"
  },
  "env": ".env"
}
```

## 🔧 Customization

### Adding New UI Components
1. Define component in `src/agent/ui.tsx`
2. Add component to export map
3. Generate component in agent logic
4. Test with LangGraph Studio

### Extending Backend APIs
1. Add endpoint to `app/api/order_status_endpoints.py`
2. Update TypeScript client in `src/agent/index.ts`
3. Add error handling and validation
4. Update tests

### Integrating E-commerce Platforms
1. Implement platform-specific API clients
2. Update order data fetching logic
3. Add platform-specific order ID patterns
4. Test with real order data

## 🐛 Troubleshooting

### Common Issues

1. **LangGraph Agent Not Starting**
   - Check Node.js version (requires 20+)
   - Verify dependencies installed: `npm install`
   - Check environment variables in `.env`

2. **Python Backend Connection Failed**
   - Ensure backend is running on port 8000
   - Check PYTHON_API_BASE environment variable
   - Verify API endpoints are accessible

3. **UI Components Not Rendering**
   - Check component export map in `ui.tsx`
   - Verify component props match interface
   - Check browser console for errors

4. **Order Data Not Found**
   - Verify order ID format and patterns
   - Check mock data in `order_status_agent.py`
   - Test with known order IDs: ORD123456, WC987654321

### Debug Mode
```bash
# Enable debug logging
export DEBUG=true
python -m uvicorn app.main:app --reload --log-level debug
```

## 📈 Performance Considerations

- **Caching**: Order data cached in Redis for 1 hour
- **Fallbacks**: Multiple LLM models for reliability
- **Error Recovery**: Graceful degradation on API failures
- **Rate Limiting**: Implemented in OpenRouter service
- **Connection Pooling**: Async HTTP clients for efficiency

## 🔒 Security Features

- **Input Validation**: All inputs validated with Pydantic schemas
- **Error Sanitization**: Sensitive data removed from error messages
- **CORS Configuration**: Properly configured for production
- **API Authentication**: Ready for JWT token integration
- **Audit Logging**: All order access logged for compliance

## 🚀 Deployment

### Production Checklist
- [ ] Configure production environment variables
- [ ] Set up proper CORS origins
- [ ] Enable API authentication
- [ ] Configure monitoring and logging
- [ ] Set up health checks
- [ ] Deploy to container orchestration platform

### Docker Deployment
```dockerfile
# Python Backend
FROM python:3.9-slim
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY app/ app/
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

# LangGraph Agent
FROM node:20-slim
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ src/
COPY langgraph.json tsconfig.json ./
CMD ["langgraph", "dev", "--host", "0.0.0.0", "--port", "2024"]
```

## 📚 Additional Resources

- [LangGraph Documentation](https://langchain-ai.github.io/langgraph/)
- [LangGraph Generative UI Guide](https://langchain-ai.github.io/langgraph/concepts/streaming/#generative-ui)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [OpenRouter API Reference](https://openrouter.ai/docs)

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Implement changes with tests
4. Submit a pull request
5. Ensure all tests pass

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.