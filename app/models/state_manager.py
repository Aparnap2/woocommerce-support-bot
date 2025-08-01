"""State manager for agent state operations and persistence."""

import json
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from uuid import uuid4

from app.redis_client import redis_client
from .agent_state import EcommerceAgentState, Message, UIMessage, MessageRole, CustomerContext
from .state_reducers import StateReducers


class AgentStateManager:
    """Manager for agent state operations and Redis persistence."""
    
    def __init__(self, redis_ttl: int = 3600):  # 1 hour default TTL
        self.redis_ttl = redis_ttl
        self.reducers = StateReducers()

    async def create_new_state(self, session_id: Optional[str] = None) -> EcommerceAgentState:
        """Create a new agent state."""
        if not session_id:
            session_id = str(uuid4())
        
        state = EcommerceAgentState()
        state.session_metadata.session_id = session_id
        state.session_metadata.expires_at = datetime.utcnow() + timedelta(seconds=self.redis_ttl)
        
        await self.save_state(state)
        return state

    async def get_state(self, conversation_id: str) -> Optional[EcommerceAgentState]:
        """Retrieve agent state from Redis."""
        try:
            state_data = await redis_client.get(f"agent_state:{conversation_id}")
            if state_data:
                state_dict = json.loads(state_data)
                return EcommerceAgentState(**state_dict)
            return None
        except Exception as e:
            print(f"Error retrieving state: {e}")
            return None

    async def save_state(self, state: EcommerceAgentState) -> bool:
        """Save agent state to Redis."""
        try:
            state_json = state.json()
            await redis_client.setex(
                f"agent_state:{state.conversation_id}",
                self.redis_ttl,
                state_json
            )
            return True
        except Exception as e:
            print(f"Error saving state: {e}")
            return False

    async def delete_state(self, conversation_id: str) -> bool:
        """Delete agent state from Redis."""
        try:
            await redis_client.delete(f"agent_state:{conversation_id}")
            return True
        except Exception as e:
            print(f"Error deleting state: {e}")
            return False

    async def extend_session(self, conversation_id: str, additional_seconds: int = 3600) -> bool:
        """Extend the TTL of a conversation session."""
        try:
            await redis_client.expire(f"agent_state:{conversation_id}", additional_seconds)
            return True
        except Exception as e:
            print(f"Error extending session: {e}")
            return False

    async def add_user_message(self, conversation_id: str, content: str, metadata: Optional[Dict[str, Any]] = None) -> Optional[EcommerceAgentState]:
        """Add a user message to the conversation."""
        state = await self.get_state(conversation_id)
        if not state:
            return None

        message = Message(
            role=MessageRole.USER,
            content=content,
            metadata=metadata or {}
        )

        updated_state = self.reducers.add_message(state, message)
        updated_state = self.reducers.update_session_activity(updated_state)
        
        await self.save_state(updated_state)
        return updated_state

    async def add_assistant_message(self, conversation_id: str, content: str, metadata: Optional[Dict[str, Any]] = None) -> Optional[EcommerceAgentState]:
        """Add an assistant message to the conversation."""
        state = await self.get_state(conversation_id)
        if not state:
            return None

        message = Message(
            role=MessageRole.ASSISTANT,
            content=content,
            metadata=metadata or {}
        )

        updated_state = self.reducers.add_message(state, message)
        updated_state = self.reducers.update_session_activity(updated_state)
        
        await self.save_state(updated_state)
        return updated_state

    async def add_ui_component(self, conversation_id: str, ui_message: UIMessage) -> Optional[EcommerceAgentState]:
        """Add a UI component to the conversation."""
        state = await self.get_state(conversation_id)
        if not state:
            return None

        updated_state = self.reducers.add_ui_component(state, ui_message)
        updated_state = self.reducers.update_session_activity(updated_state)
        
        await self.save_state(updated_state)
        return updated_state

    async def update_customer_context(self, conversation_id: str, customer_context: CustomerContext) -> Optional[EcommerceAgentState]:
        """Update customer context in the conversation."""
        state = await self.get_state(conversation_id)
        if not state:
            return None

        updated_state = self.reducers.update_customer_context(state, customer_context)
        updated_state = self.reducers.update_session_activity(updated_state)
        
        await self.save_state(updated_state)
        return updated_state

    async def get_conversation_history(self, conversation_id: str, limit: Optional[int] = None) -> Optional[list]:
        """Get conversation message history."""
        state = await self.get_state(conversation_id)
        if not state:
            return None

        messages = state.messages
        if limit:
            messages = messages[-limit:]
        
        return [
            {
                "id": msg.id,
                "role": msg.role,
                "content": msg.content,
                "timestamp": msg.timestamp,
                "metadata": msg.metadata
            }
            for msg in messages
        ]

    async def get_ui_components(self, conversation_id: str) -> Optional[list]:
        """Get current UI components."""
        state = await self.get_state(conversation_id)
        if not state:
            return None

        return [
            {
                "id": ui.id,
                "name": ui.name,
                "props": ui.props,
                "timestamp": ui.timestamp,
                "metadata": ui.metadata
            }
            for ui in state.ui
        ]

    async def clear_conversation(self, conversation_id: str, keep_customer_context: bool = True) -> Optional[EcommerceAgentState]:
        """Clear conversation messages and UI components."""
        state = await self.get_state(conversation_id)
        if not state:
            return None

        updated_state = self.reducers.reset_conversation(state, keep_customer_context)
        await self.save_state(updated_state)
        return updated_state

    async def get_active_conversations(self) -> list:
        """Get list of active conversation IDs."""
        try:
            keys = await redis_client.keys("agent_state:*")
            return [key.decode().replace("agent_state:", "") for key in keys]
        except Exception as e:
            print(f"Error getting active conversations: {e}")
            return []

    async def cleanup_expired_sessions(self) -> int:
        """Clean up expired sessions (Redis handles TTL automatically, but this provides manual cleanup)."""
        try:
            active_conversations = await self.get_active_conversations()
            cleaned_count = 0
            
            for conversation_id in active_conversations:
                state = await self.get_state(conversation_id)
                if state and state.session_metadata.expires_at:
                    if datetime.utcnow() > state.session_metadata.expires_at:
                        await self.delete_state(conversation_id)
                        cleaned_count += 1
            
            return cleaned_count
        except Exception as e:
            print(f"Error cleaning up expired sessions: {e}")
            return 0


# Global state manager instance
state_manager = AgentStateManager()