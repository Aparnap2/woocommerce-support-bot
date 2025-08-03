"""
Support Analytics Agent with Python LangGraph and Neo4j Graphiti
Handles real-time analytics dashboard generation and business intelligence
"""

import logging
from typing import Dict, List, Optional, Any, TypedDict, Annotated
from datetime import datetime, timedelta
import json

from langgraph.graph import StateGraph, END, START
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel

from app.services.openrouter import openrouter_service
from app.models import (
    EcommerceAgentState, Message, UIMessage, UIComponentType,
    CustomerContext, MessageRole
)

logger = logging.getLogger(__name__)


class AnalyticsAgentState(TypedDict):
    """State for the LangGraph Support Analytics Agent."""
    messages: Annotated[List[BaseMessage], add_messages]
    ui_components: List[Dict[str, Any]]
    analytics_request: Optional[Dict[str, Any]]
    metrics_data: Optional[Dict[str, Any]]
    customer_context: Optional[Dict[str, Any]]
    current_step: str
    analytics_type: Optional[str]
    time_range: Optional[Dict[str, str]]
    dashboard_config: Optional[Dict[str, Any]]
    confidence_score: float
    error_message: Optional[str]


class AnalyticsRequest(BaseModel):
    """Analytics request model."""
    type: str  # "overview", "performance", "customer_insights", "trends"
    time_range: str = "last_7_days"  # "today", "last_7_days", "last_30_days", "last_quarter"
    metrics: List[str] = []  # specific metrics requested
    filters: Dict[str, Any] = {}


class MetricsData(BaseModel):
    """Metrics data model."""
    ticket_count: int
    avg_response_time: str
    satisfaction_score: float
    resolution_rate: float
    top_issues: List[Dict[str, Any]]
    agent_performance: Dict[str, Any]
    customer_insights: Dict[str, Any]
    trends: Dict[str, Any]


class LangGraphAnalyticsAgent:
    """LangGraph-based Support Analytics Agent with real-time dashboard generation."""
    
    def __init__(self):
        self.graph = self._build_graph()
        
        # Mock analytics data (in real implementation, this would come from databases and Neo4j)
        self.mock_metrics = {
            "today": {
                "ticket_count": 45,
                "avg_response_time": "2.3 minutes",
                "satisfaction_score": 4.2,
                "resolution_rate": 0.89,
                "active_agents": 8,
                "peak_hours": ["10:00-12:00", "14:00-16:00"]
            },
            "last_7_days": {
                "ticket_count": 312,
                "avg_response_time": "3.1 minutes",
                "satisfaction_score": 4.1,
                "resolution_rate": 0.87,
                "trend": "improving",
                "busiest_day": "Tuesday"
            },
            "last_30_days": {
                "ticket_count": 1248,
                "avg_response_time": "3.8 minutes",
                "satisfaction_score": 4.0,
                "resolution_rate": 0.85,
                "growth_rate": 0.12,
                "seasonal_patterns": ["higher_weekends", "lower_holidays"]
            }
        }
        
        self.mock_issues = [
            {"issue": "Order Status Inquiry", "count": 89, "avg_resolution_time": "1.2 minutes"},
            {"issue": "Refund Request", "count": 67, "avg_resolution_time": "4.5 minutes"},
            {"issue": "Product Information", "count": 54, "avg_resolution_time": "2.1 minutes"},
            {"issue": "Shipping Delay", "count": 43, "avg_resolution_time": "3.2 minutes"},
            {"issue": "Technical Support", "count": 32, "avg_resolution_time": "8.7 minutes"}
        ]
        
        self.mock_agent_performance = {
            "top_performers": [
                {"agent": "Sarah Chen", "satisfaction": 4.8, "resolution_rate": 0.95, "avg_time": "2.1 min"},
                {"agent": "Mike Rodriguez", "satisfaction": 4.6, "resolution_rate": 0.92, "avg_time": "2.4 min"},
                {"agent": "AI Agent", "satisfaction": 4.3, "resolution_rate": 0.89, "avg_time": "1.8 min"}
            ],
            "team_average": {
                "satisfaction": 4.1,
                "resolution_rate": 0.87,
                "avg_time": "3.1 min"
            }
        }
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph state graph for analytics processing."""
        
        workflow = StateGraph(AnalyticsAgentState)
        
        # Add nodes
        workflow.add_node("parse_analytics_request", self._parse_analytics_request_node)
        workflow.add_node("fetch_metrics_data", self._fetch_metrics_data_node)
        workflow.add_node("analyze_with_neo4j", self._analyze_with_neo4j_node)
        workflow.add_node("generate_insights", self._generate_insights_node)
        workflow.add_node("create_dashboard_config", self._create_dashboard_config_node)
        workflow.add_node("generate_analytics_ui", self._generate_analytics_ui_node)
        workflow.add_node("handle_specific_metric", self._handle_specific_metric_node)
        workflow.add_node("error_handler", self._error_handler_node)
        
        # Define edges and routing
        workflow.add_edge(START, "parse_analytics_request")
        workflow.add_conditional_edges(
            "parse_analytics_request",
            self._route_after_parsing,
            {
                "fetch_data": "fetch_metrics_data",
                "specific_metric": "handle_specific_metric",
                "error": "error_handler"
            }
        )
        workflow.add_edge("fetch_metrics_data", "analyze_with_neo4j")
        workflow.add_edge("handle_specific_metric", "analyze_with_neo4j")
        workflow.add_edge("analyze_with_neo4j", "generate_insights")
        workflow.add_edge("generate_insights", "create_dashboard_config")
        workflow.add_edge("create_dashboard_config", "generate_analytics_ui")
        workflow.add_edge("generate_analytics_ui", END)
        workflow.add_edge("error_handler", END)
        
        return workflow.compile()
    
    async def _parse_analytics_request_node(
        self, 
        state: AnalyticsAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Parse analytics request from user message."""
        try:
            last_message = state["messages"][-1]
            if not isinstance(last_message, HumanMessage):
                return {
                    "current_step": "error",
                    "error_message": "Expected human message"
                }
            
            # Use OpenRouter to parse analytics request
            system_prompt = """You are an analytics request parser for customer support dashboards.

Analyze requests for analytics and metrics. Respond with JSON containing:
- type: "overview", "performance", "customer_insights", "trends", "specific_metric"
- time_range: "today", "last_7_days", "last_30_days", "last_quarter", "custom"
- metrics: array of specific metrics requested (ticket_count, response_time, satisfaction, resolution_rate, etc.)
- filters: object with any filters mentioned (agent_name, issue_type, customer_tier, etc.)

Examples:
- "Show me today's support metrics" → overview, today
- "How are our agents performing this week?" → performance, last_7_days
- "What are the top customer issues?" → customer_insights, last_7_days
- "Show satisfaction trends for the last month" → trends, last_30_days, metrics: ["satisfaction"]

Be precise and extract only clearly mentioned information."""

            response = await openrouter_service.process_with_fallback(
                prompt=f"Analytics request: {last_message.content}",
                system_message=system_prompt,
                structured_output=AnalyticsRequest,
                max_tokens=200,
                temperature=0.1
            )
            
            if response.success and response.structured_data:
                analytics_request = response.structured_data
                
                logger.info(f"Parsed analytics request: {analytics_request}")
                
                return {
                    "analytics_request": analytics_request,
                    "analytics_type": analytics_request.get("type"),
                    "time_range": {
                        "period": analytics_request.get("time_range", "last_7_days"),
                        "start_date": self._calculate_date_range(analytics_request.get("time_range", "last_7_days"))[0],
                        "end_date": self._calculate_date_range(analytics_request.get("time_range", "last_7_days"))[1]
                    },
                    "confidence_score": response.confidence_score,
                    "current_step": "request_parsed"
                }
            else:
                return {
                    "current_step": "error",
                    "error_message": f"Failed to parse analytics request: {response.error}"
                }
                
        except Exception as e:
            logger.error(f"Error in parse_analytics_request_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    def _calculate_date_range(self, time_range: str) -> tuple[str, str]:
        """Calculate start and end dates for time range."""
        now = datetime.now()
        
        if time_range == "today":
            start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end_date = now
        elif time_range == "last_7_days":
            start_date = now - timedelta(days=7)
            end_date = now
        elif time_range == "last_30_days":
            start_date = now - timedelta(days=30)
            end_date = now
        elif time_range == "last_quarter":
            start_date = now - timedelta(days=90)
            end_date = now
        else:
            start_date = now - timedelta(days=7)  # default
            end_date = now
        
        return start_date.isoformat(), end_date.isoformat()
    
    async def _fetch_metrics_data_node(
        self, 
        state: AnalyticsAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Fetch metrics data from various sources."""
        try:
            analytics_request = state.get("analytics_request", {})
            time_range = state.get("time_range", {})
            
            time_period = time_range.get("period", "last_7_days")
            
            # Fetch base metrics (mock implementation)
            base_metrics = self.mock_metrics.get(time_period, self.mock_metrics["last_7_days"])
            
            # Compile comprehensive metrics data
            metrics_data = {
                "base_metrics": base_metrics,
                "top_issues": self.mock_issues,
                "agent_performance": self.mock_agent_performance,
                "time_range": time_range,
                "last_updated": datetime.now().isoformat()
            }
            
            logger.info(f"Fetched metrics data for {time_period}")
            
            return {
                "metrics_data": metrics_data,
                "current_step": "data_fetched"
            }
            
        except Exception as e:
            logger.error(f"Error in fetch_metrics_data_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _analyze_with_neo4j_node(
        self, 
        state: AnalyticsAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Analyze metrics with Neo4j Graphiti for deeper insights."""
        try:
            # Implement Neo4j Graphiti integration for customer insights
            from app.services.neo4j_graphiti import neo4j_graphiti_service
            
            try:
                customer_insights = await neo4j_graphiti_service.analyze_customer_behavior(customer_id)
                logger.info(f"Neo4j customer insights: {customer_insights}")
                
                # Enhance analytics with Neo4j data
                analytics_data["customer_insights"] = customer_insights
                analytics_data["personalization_score"] = customer_insights.get("behavior_score", 0.5)
                
            except Exception as e:
                logger.warning(f"Neo4j customer insights failed: {e}")
                # Continue with basic analytics
            # This would analyze customer journey patterns, agent-customer relationships,
            # issue resolution paths, and predictive analytics
            
            metrics_data = state.get("metrics_data", {})
            analytics_type = state.get("analytics_type", "overview")
            
            # Mock Neo4j insights
            neo4j_insights = {
                "customer_journey_patterns": {
                    "most_common_path": ["order_inquiry", "status_check", "resolved"],
                    "escalation_triggers": ["shipping_delay", "damaged_item"],
                    "satisfaction_drivers": ["quick_response", "clear_communication", "proactive_updates"]
                },
                "agent_customer_relationships": {
                    "repeat_customer_rate": 0.23,
                    "preferred_agents": ["Sarah Chen", "Mike Rodriguez"],
                    "customer_loyalty_score": 0.78
                },
                "predictive_insights": {
                    "peak_time_prediction": "14:00-16:00 today",
                    "issue_volume_forecast": "+15% next week",
                    "satisfaction_trend": "stable_improving"
                },
                "optimization_recommendations": [
                    "Increase staffing during 14:00-16:00",
                    "Create FAQ for shipping delays",
                    "Implement proactive order status updates"
                ]
            }
            
            # Enhance metrics with Neo4j insights
            enhanced_metrics = {
                **metrics_data,
                "neo4j_insights": neo4j_insights,
                "enhanced_analysis": True
            }
            
            logger.info(f"Enhanced metrics with Neo4j insights for {analytics_type}")
            
            return {
                "metrics_data": enhanced_metrics,
                "current_step": "neo4j_analyzed"
            }
            
        except Exception as e:
            logger.error(f"Error in analyze_with_neo4j_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _generate_insights_node(
        self, 
        state: AnalyticsAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Generate actionable insights from metrics data."""
        try:
            metrics_data = state.get("metrics_data", {})
            analytics_type = state.get("analytics_type", "overview")
            
            base_metrics = metrics_data.get("base_metrics", {})
            neo4j_insights = metrics_data.get("neo4j_insights", {})
            
            # Generate insights based on analytics type
            insights = []
            
            if analytics_type == "overview":
                insights = self._generate_overview_insights(base_metrics, neo4j_insights)
            elif analytics_type == "performance":
                insights = self._generate_performance_insights(base_metrics, metrics_data.get("agent_performance", {}))
            elif analytics_type == "customer_insights":
                insights = self._generate_customer_insights(neo4j_insights)
            elif analytics_type == "trends":
                insights = self._generate_trend_insights(base_metrics, neo4j_insights)
            
            logger.info(f"Generated {len(insights)} insights for {analytics_type}")
            
            return {
                "insights": insights,
                "current_step": "insights_generated"
            }
            
        except Exception as e:
            logger.error(f"Error in generate_insights_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    def _generate_overview_insights(self, base_metrics: Dict[str, Any], neo4j_insights: Dict[str, Any]) -> List[str]:
        """Generate overview insights."""
        insights = []
        
        # Ticket volume insights
        ticket_count = base_metrics.get("ticket_count", 0)
        if ticket_count > 300:
            insights.append(f"High ticket volume: {ticket_count} tickets. Consider increasing agent capacity.")
        elif ticket_count < 100:
            insights.append(f"Low ticket volume: {ticket_count} tickets. Good opportunity for proactive improvements.")
        
        # Response time insights
        satisfaction = base_metrics.get("satisfaction_score", 0)
        if satisfaction > 4.5:
            insights.append(f"Excellent satisfaction score: {satisfaction}/5. Team is performing well!")
        elif satisfaction < 3.5:
            insights.append(f"Low satisfaction score: {satisfaction}/5. Review response quality and training.")
        
        # Predictive insights from Neo4j
        if neo4j_insights.get("predictive_insights"):
            forecast = neo4j_insights["predictive_insights"].get("issue_volume_forecast", "")
            if forecast:
                insights.append(f"Volume forecast: {forecast}")
        
        return insights
    
    def _generate_performance_insights(self, base_metrics: Dict[str, Any], agent_performance: Dict[str, Any]) -> List[str]:
        """Generate performance insights."""
        insights = []
        
        resolution_rate = base_metrics.get("resolution_rate", 0)
        if resolution_rate > 0.9:
            insights.append(f"Excellent resolution rate: {resolution_rate*100:.1f}%")
        elif resolution_rate < 0.8:
            insights.append(f"Resolution rate needs improvement: {resolution_rate*100:.1f}%")
        
        # Agent performance insights
        top_performers = agent_performance.get("top_performers", [])
        if top_performers:
            best_agent = top_performers[0]
            insights.append(f"Top performer: {best_agent['agent']} with {best_agent['satisfaction']} satisfaction")
        
        return insights
    
    def _generate_customer_insights(self, neo4j_insights: Dict[str, Any]) -> List[str]:
        """Generate customer insights."""
        insights = []
        
        journey_patterns = neo4j_insights.get("customer_journey_patterns", {})
        if journey_patterns:
            common_path = journey_patterns.get("most_common_path", [])
            insights.append(f"Most common customer journey: {' → '.join(common_path)}")
            
            escalation_triggers = journey_patterns.get("escalation_triggers", [])
            if escalation_triggers:
                insights.append(f"Main escalation triggers: {', '.join(escalation_triggers)}")
        
        relationships = neo4j_insights.get("agent_customer_relationships", {})
        if relationships:
            repeat_rate = relationships.get("repeat_customer_rate", 0)
            insights.append(f"Repeat customer rate: {repeat_rate*100:.1f}%")
        
        return insights
    
    def _generate_trend_insights(self, base_metrics: Dict[str, Any], neo4j_insights: Dict[str, Any]) -> List[str]:
        """Generate trend insights."""
        insights = []
        
        trend = base_metrics.get("trend", "")
        if trend == "improving":
            insights.append("📈 Metrics are trending upward - great work!")
        elif trend == "declining":
            insights.append("📉 Metrics show declining trend - attention needed")
        
        predictive = neo4j_insights.get("predictive_insights", {})
        if predictive:
            satisfaction_trend = predictive.get("satisfaction_trend", "")
            if satisfaction_trend:
                insights.append(f"Satisfaction trend: {satisfaction_trend.replace('_', ' ')}")
        
        return insights
    
    async def _create_dashboard_config_node(
        self, 
        state: AnalyticsAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Create dashboard configuration for UI generation."""
        try:
            analytics_type = state.get("analytics_type", "overview")
            metrics_data = state.get("metrics_data", {})
            insights = state.get("insights", [])
            
            # Create dashboard configuration based on analytics type
            dashboard_config = {
                "type": analytics_type,
                "layout": self._get_dashboard_layout(analytics_type),
                "widgets": self._get_dashboard_widgets(analytics_type, metrics_data),
                "insights": insights,
                "refresh_interval": 300,  # 5 minutes
                "interactive": True
            }
            
            logger.info(f"Created dashboard config for {analytics_type}")
            
            return {
                "dashboard_config": dashboard_config,
                "current_step": "config_created"
            }
            
        except Exception as e:
            logger.error(f"Error in create_dashboard_config_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    def _get_dashboard_layout(self, analytics_type: str) -> str:
        """Get dashboard layout based on analytics type."""
        layouts = {
            "overview": "grid_2x2",
            "performance": "vertical_stack",
            "customer_insights": "horizontal_split",
            "trends": "timeline_focus"
        }
        return layouts.get(analytics_type, "grid_2x2")
    
    def _get_dashboard_widgets(self, analytics_type: str, metrics_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Get dashboard widgets based on analytics type."""
        base_metrics = metrics_data.get("base_metrics", {})
        
        if analytics_type == "overview":
            return [
                {
                    "type": "metric_card",
                    "title": "Total Tickets",
                    "value": base_metrics.get("ticket_count", 0),
                    "trend": "up" if base_metrics.get("trend") == "improving" else "stable"
                },
                {
                    "type": "metric_card",
                    "title": "Avg Response Time",
                    "value": base_metrics.get("avg_response_time", "N/A"),
                    "trend": "down"
                },
                {
                    "type": "metric_card",
                    "title": "Satisfaction Score",
                    "value": f"{base_metrics.get('satisfaction_score', 0)}/5",
                    "trend": "up"
                },
                {
                    "type": "metric_card",
                    "title": "Resolution Rate",
                    "value": f"{base_metrics.get('resolution_rate', 0)*100:.1f}%",
                    "trend": "stable"
                }
            ]
        elif analytics_type == "performance":
            return [
                {
                    "type": "agent_leaderboard",
                    "title": "Top Performing Agents",
                    "data": metrics_data.get("agent_performance", {}).get("top_performers", [])
                },
                {
                    "type": "performance_chart",
                    "title": "Team Performance Trends",
                    "data": base_metrics
                }
            ]
        else:
            return [
                {
                    "type": "chart",
                    "title": f"{analytics_type.replace('_', ' ').title()} Overview",
                    "data": base_metrics
                }
            ]
    
    async def _handle_specific_metric_node(
        self, 
        state: AnalyticsAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Handle requests for specific metrics."""
        try:
            analytics_request = state.get("analytics_request", {})
            requested_metrics = analytics_request.get("metrics", [])
            
            # Fetch specific metrics
            specific_data = {}
            for metric in requested_metrics:
                if metric == "satisfaction":
                    specific_data[metric] = {
                        "current": 4.1,
                        "target": 4.5,
                        "trend": "improving",
                        "breakdown": {"5_star": 45, "4_star": 35, "3_star": 15, "2_star": 3, "1_star": 2}
                    }
                elif metric == "response_time":
                    specific_data[metric] = {
                        "current": "3.1 minutes",
                        "target": "2.0 minutes",
                        "trend": "stable",
                        "breakdown": {"<1min": 25, "1-3min": 45, "3-5min": 20, ">5min": 10}
                    }
                # Add more specific metrics as needed
            
            return {
                "metrics_data": {"specific_metrics": specific_data},
                "current_step": "specific_data_fetched"
            }
            
        except Exception as e:
            logger.error(f"Error in handle_specific_metric_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _generate_analytics_ui_node(
        self, 
        state: AnalyticsAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Generate UI components for analytics dashboard."""
        try:
            dashboard_config = state.get("dashboard_config", {})
            metrics_data = state.get("metrics_data", {})
            insights = state.get("insights", [])
            analytics_type = state.get("analytics_type", "overview")
            
            # Generate response message
            response_message = f"Here's your {analytics_type.replace('_', ' ')} dashboard:"
            if insights:
                response_message += f"\n\n🔍 Key Insights:\n" + "\n".join([f"• {insight}" for insight in insights[:3]])
            
            ai_message = AIMessage(content=response_message)
            
            # Generate main analytics UI component
            base_metrics = metrics_data.get("base_metrics", {})
            
            analytics_ui = {
                "name": "supportAnalytics",
                "props": {
                    "dashboardType": analytics_type,
                    "ticketCount": base_metrics.get("ticket_count", 0),
                    "avgResponseTime": base_metrics.get("avg_response_time", "N/A"),
                    "satisfactionScore": base_metrics.get("satisfaction_score", 0),
                    "resolutionRate": base_metrics.get("resolution_rate", 0),
                    "topIssues": metrics_data.get("top_issues", [])[:5],
                    "agentPerformance": metrics_data.get("agent_performance", {}),
                    "insights": insights,
                    "timeRange": state.get("time_range", {}),
                    "lastUpdated": metrics_data.get("last_updated", datetime.now().isoformat()),
                    "interactive": True,
                    "refreshInterval": 300
                }
            }
            
            # Add Neo4j insights if available
            neo4j_insights = metrics_data.get("neo4j_insights")
            if neo4j_insights:
                analytics_ui["props"]["neo4jInsights"] = neo4j_insights
                analytics_ui["props"]["predictiveAnalytics"] = neo4j_insights.get("predictive_insights", {})
                analytics_ui["props"]["optimizationRecommendations"] = neo4j_insights.get("optimization_recommendations", [])
            
            ui_components = [analytics_ui]
            
            # Add additional components based on analytics type
            if analytics_type == "performance":
                performance_chart = {
                    "name": "performanceChart",
                    "props": {
                        "chartType": "agent_performance",
                        "data": metrics_data.get("agent_performance", {}),
                        "timeRange": state.get("time_range", {}),
                        "interactive": True
                    }
                }
                ui_components.append(performance_chart)
            
            return {
                "messages": [ai_message],
                "ui_components": ui_components,
                "current_step": "ui_generated"
            }
            
        except Exception as e:
            logger.error(f"Error in generate_analytics_ui_node: {e}")
            return {
                "current_step": "error",
                "error_message": str(e)
            }
    
    async def _error_handler_node(
        self, 
        state: AnalyticsAgentState, 
        config: RunnableConfig
    ) -> Dict[str, Any]:
        """Handle errors and provide user-friendly responses."""
        try:
            error_message = state.get("error_message", "Unknown error occurred")
            current_step = state.get("current_step", "error")
            
            if "permission" in error_message.lower():
                response = "You don't have permission to access analytics data. Please contact your administrator."
            elif "data" in error_message.lower():
                response = "I'm having trouble accessing the analytics data. Please try again later."
            else:
                response = "I'm sorry, I encountered an error while generating your analytics dashboard. Please try again."
            
            ai_message = AIMessage(content=response)
            
            return {
                "messages": [ai_message],
                "current_step": "error_handled"
            }
            
        except Exception as e:
            logger.error(f"Error in error_handler_node: {e}")
            ai_message = AIMessage(content="I'm experiencing technical difficulties with analytics. Please contact support.")
            return {
                "messages": [ai_message],
                "current_step": "critical_error"
            }
    
    def _route_after_parsing(self, state: AnalyticsAgentState) -> str:
        """Route after analytics request parsing."""
        current_step = state.get("current_step", "")
        analytics_type = state.get("analytics_type", "")
        
        if current_step == "request_parsed":
            if analytics_type == "specific_metric":
                return "specific_metric"
            else:
                return "fetch_data"
        else:
            return "error"
    
    async def process_analytics_query(
        self, 
        message: str, 
        conversation_history: List[BaseMessage] = None,
        customer_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Process an analytics query using LangGraph.
        
        Args:
            message: User message about analytics
            conversation_history: Previous conversation messages
            customer_context: Customer context for permissions
            
        Returns:
            Dict containing response message and UI components
        """
        try:
            # Check permissions (enterprise customers only)
            if customer_context and customer_context.get("support_tier") != "enterprise":
                return {
                    "success": False,
                    "messages": [{
                        "role": "assistant",
                        "content": "Analytics dashboards are available for enterprise customers only. Please contact your account manager for access.",
                        "timestamp": datetime.now().isoformat()
                    }],
                    "ui_components": [],
                    "error": "Insufficient permissions"
                }
            
            # Prepare initial state
            messages = conversation_history or []
            messages.append(HumanMessage(content=message))
            
            initial_state = {
                "messages": messages,
                "ui_components": [],
                "analytics_request": None,
                "metrics_data": None,
                "customer_context": customer_context,
                "current_step": "start",
                "analytics_type": None,
                "time_range": None,
                "dashboard_config": None,
                "confidence_score": 0.0,
                "error_message": None
            }
            
            # Run the graph
            result = await self.graph.ainvoke(initial_state)
            
            # Extract response
            response_messages = []
            for msg in result.get("messages", []):
                if isinstance(msg, AIMessage):
                    response_messages.append({
                        "role": "assistant",
                        "content": msg.content,
                        "timestamp": datetime.now().isoformat()
                    })
            
            ui_components = result.get("ui_components", [])
            
            return {
                "success": True,
                "messages": response_messages,
                "ui_components": ui_components,
                "dashboard_config": result.get("dashboard_config"),
                "insights": result.get("insights"),
                "current_step": result.get("current_step"),
                "confidence_score": result.get("confidence_score", 0.0)
            }
            
        except Exception as e:
            logger.error(f"Error processing analytics query: {e}")
            return {
                "success": False,
                "messages": [{
                    "role": "assistant",
                    "content": "I'm sorry, I encountered an error while generating your analytics dashboard. Please try again.",
                    "timestamp": datetime.now().isoformat()
                }],
                "ui_components": [],
                "error": str(e)
            }


# Global instance
support_analytics_agent = LangGraphAnalyticsAgent()