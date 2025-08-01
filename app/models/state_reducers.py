"""State reducers for messages and UI components."""

from datetime import datetime
from typing import List, Optional

from .agent_state import EcommerceAgentState, Message, UIMessage, CustomerContext


class StateReducers:
    """State reducers for managing agent state updates."""

    @staticmethod
    def add_message(state: EcommerceAgentState, message: Message) -> EcommerceAgentState:
        """Add a new message to the conversation state."""
        updated_messages = state.messages.copy()
        updated_messages.append(message)
        
        return state.copy(
            update={
                "messages": updated_messages,
                "updated_at": datetime.utcnow()
            }
        )

    @staticmethod
    def add_messages(state: EcommerceAgentState, messages: List[Message]) -> EcommerceAgentState:
        """Add multiple messages to the conversation state."""
        updated_messages = state.messages.copy()
        updated_messages.extend(messages)
        
        return state.copy(
            update={
                "messages": updated_messages,
                "updated_at": datetime.utcnow()
            }
        )

    @staticmethod
    def update_last_message(state: EcommerceAgentState, content: str, metadata: Optional[dict] = None) -> EcommerceAgentState:
        """Update the content of the last message in the conversation."""
        if not state.messages:
            raise ValueError("No messages to update")
        
        updated_messages = state.messages.copy()
        last_message = updated_messages[-1].copy()
        
        update_data = {"content": content}
        if metadata:
            update_data["metadata"] = {**last_message.metadata, **metadata}
        
        updated_messages[-1] = last_message.copy(update=update_data)
        
        return state.copy(
            update={
                "messages": updated_messages,
                "updated_at": datetime.utcnow()
            }
        )

    @staticmethod
    def add_ui_component(state: EcommerceAgentState, ui_message: UIMessage) -> EcommerceAgentState:
        """Add a new UI component to the state."""
        updated_ui = state.ui.copy()
        updated_ui.append(ui_message)
        
        return state.copy(
            update={
                "ui": updated_ui,
                "updated_at": datetime.utcnow()
            }
        )

    @staticmethod
    def add_ui_components(state: EcommerceAgentState, ui_messages: List[UIMessage]) -> EcommerceAgentState:
        """Add multiple UI components to the state."""
        updated_ui = state.ui.copy()
        updated_ui.extend(ui_messages)
        
        return state.copy(
            update={
                "ui": updated_ui,
                "updated_at": datetime.utcnow()
            }
        )

    @staticmethod
    def update_ui_component(state: EcommerceAgentState, component_id: str, props: dict) -> EcommerceAgentState:
        """Update props of an existing UI component."""
        updated_ui = state.ui.copy()
        
        for i, ui_message in enumerate(updated_ui):
            if ui_message.id == component_id:
                updated_ui[i] = ui_message.copy(
                    update={
                        "props": {**ui_message.props, **props},
                        "metadata": {**ui_message.metadata, "updated_at": datetime.utcnow()}
                    }
                )
                break
        else:
            raise ValueError(f"UI component with id {component_id} not found")
        
        return state.copy(
            update={
                "ui": updated_ui,
                "updated_at": datetime.utcnow()
            }
        )

    @staticmethod
    def remove_ui_component(state: EcommerceAgentState, component_id: str) -> EcommerceAgentState:
        """Remove a UI component from the state."""
        updated_ui = [ui for ui in state.ui if ui.id != component_id]
        
        return state.copy(
            update={
                "ui": updated_ui,
                "updated_at": datetime.utcnow()
            }
        )

    @staticmethod
    def clear_ui_components(state: EcommerceAgentState) -> EcommerceAgentState:
        """Clear all UI components from the state."""
        return state.copy(
            update={
                "ui": [],
                "updated_at": datetime.utcnow()
            }
        )

    @staticmethod
    def update_customer_context(state: EcommerceAgentState, customer_context: CustomerContext) -> EcommerceAgentState:
        """Update the customer context in the state."""
        return state.copy(
            update={
                "customer_context": customer_context,
                "updated_at": datetime.utcnow()
            }
        )

    @staticmethod
    def update_session_activity(state: EcommerceAgentState) -> EcommerceAgentState:
        """Update the last activity timestamp in session metadata."""
        updated_session = state.session_metadata.copy(
            update={"last_activity": datetime.utcnow()}
        )
        
        return state.copy(
            update={
                "session_metadata": updated_session,
                "updated_at": datetime.utcnow()
            }
        )

    @staticmethod
    def set_order_data(state: EcommerceAgentState, order_data) -> EcommerceAgentState:
        """Set order data in the state."""
        return state.copy(
            update={
                "order_data": order_data,
                "updated_at": datetime.utcnow()
            }
        )

    @staticmethod
    def set_product_data(state: EcommerceAgentState, product_data) -> EcommerceAgentState:
        """Set product data in the state."""
        return state.copy(
            update={
                "product_data": product_data,
                "updated_at": datetime.utcnow()
            }
        )

    @staticmethod
    def set_support_metrics(state: EcommerceAgentState, support_metrics) -> EcommerceAgentState:
        """Set support metrics in the state."""
        return state.copy(
            update={
                "support_metrics": support_metrics,
                "updated_at": datetime.utcnow()
            }
        )

    @staticmethod
    def reset_conversation(state: EcommerceAgentState, keep_customer_context: bool = True) -> EcommerceAgentState:
        """Reset the conversation while optionally keeping customer context."""
        update_data = {
            "messages": [],
            "ui": [],
            "order_data": None,
            "product_data": None,
            "support_metrics": None,
            "updated_at": datetime.utcnow()
        }
        
        if not keep_customer_context:
            update_data["customer_context"] = None
        
        return state.copy(update=update_data)

    @staticmethod
    def get_conversation_summary(state: EcommerceAgentState) -> dict:
        """Get a summary of the current conversation state."""
        return {
            "conversation_id": state.conversation_id,
            "message_count": len(state.messages),
            "ui_component_count": len(state.ui),
            "has_customer_context": state.customer_context is not None,
            "has_order_data": state.order_data is not None,
            "has_product_data": state.product_data is not None,
            "has_support_metrics": state.support_metrics is not None,
            "session_id": state.session_metadata.session_id,
            "created_at": state.created_at,
            "updated_at": state.updated_at,
            "last_activity": state.session_metadata.last_activity
        }