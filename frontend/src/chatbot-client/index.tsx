/**
 * WordPress Chatbot Client
 * React-based chatbot interface for WordPress integration
 */

import React, { useState, useEffect, useRef } from 'react';
import { createRoot } from 'react-dom/client';
import { v4 as uuidv4 } from 'uuid';

// Import UI components from the LangGraph implementation
import UIComponents from '../agent/ui';

// Types
interface Message {
  id: string;
  type: 'user' | 'bot';
  content: string;
  timestamp: string;
  ui_component?: {
    name: string;
    props: any;
  };
}

interface ChatbotState {
  isOpen: boolean;
  isMinimized: boolean;
  messages: Message[];
  isTyping: boolean;
  conversationId: string;
}

interface WordPressChatbotProps {
  config: {
    ajaxUrl: string;
    nonce: string;
    apiUrl: string;
    userId: number;
    isLoggedIn: boolean;
    customerData: any;
    settings: any;
  };
}

// Main Chatbot Component
const WordPressChatbot: React.FC<WordPressChatbotProps> = ({ config }) => {
  const [state, setState] = useState<ChatbotState>({
    isOpen: false,
    isMinimized: false,
    messages: [
      {
        id: uuidv4(),
        type: 'bot',
        content: config.settings.welcome_message || 'Hello! How can I help you today?',
        timestamp: new Date().toISOString()
      }
    ],
    isTyping: false,
    conversationId: uuidv4()
  });

  const [inputValue, setInputValue] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [state.messages]);

  // Auto-open chatbot if configured
  useEffect(() => {
    if (config.settings.auto_open && !state.isOpen) {
      const timer = setTimeout(() => {
        setState(prev => ({ ...prev, isOpen: true }));
      }, config.settings.auto_open_delay || 5000);

      return () => clearTimeout(timer);
    }
  }, [config.settings.auto_open, config.settings.auto_open_delay, state.isOpen]);

  // Handle input changes and auto-resize
  const handleInputChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInputValue(e.target.value);
    
    // Auto-resize textarea
    const textarea = e.target;
    textarea.style.height = 'auto';
    textarea.style.height = Math.min(textarea.scrollHeight, 100) + 'px';
  };

  // Handle key press for sending messages
  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  // Send message to backend
  const sendMessage = async () => {
    if (!inputValue.trim() || state.isTyping) return;

    const userMessage: Message = {
      id: uuidv4(),
      type: 'user',
      content: inputValue.trim(),
      timestamp: new Date().toISOString()
    };

    // Add user message and show typing
    setState(prev => ({
      ...prev,
      messages: [...prev.messages, userMessage],
      isTyping: true
    }));

    setInputValue('');
    if (inputRef.current) {
      inputRef.current.style.height = 'auto';
    }

    try {
      // Send to WordPress AJAX endpoint
      const formData = new FormData();
      formData.append('action', 'supportbot_chat');
      formData.append('nonce', config.nonce);
      formData.append('message', userMessage.content);
      formData.append('conversation_id', state.conversationId);
      formData.append('page_url', window.location.href);

      const response = await fetch(config.ajaxUrl, {
        method: 'POST',
        body: formData
      });

      const result = await response.json();

      if (result.success && result.data) {
        const botMessage: Message = {
          id: uuidv4(),
          type: 'bot',
          content: result.data.message || 'I received your message.',
          timestamp: new Date().toISOString(),
          ui_component: result.data.ui_component
        };

        setState(prev => ({
          ...prev,
          messages: [...prev.messages, botMessage],
          isTyping: false
        }));
      } else {
        throw new Error(result.data || 'Failed to send message');
      }
    } catch (error) {
      console.error('Chat error:', error);
      
      const errorMessage: Message = {
        id: uuidv4(),
        type: 'bot',
        content: 'Sorry, I encountered an error. Please try again.',
        timestamp: new Date().toISOString()
      };

      setState(prev => ({
        ...prev,
        messages: [...prev.messages, errorMessage],
        isTyping: false
      }));
    }
  };

  // Toggle chatbot open/closed
  const toggleChatbot = () => {
    setState(prev => ({
      ...prev,
      isOpen: !prev.isOpen,
      isMinimized: false
    }));
  };

  // Minimize chatbot
  const minimizeChatbot = () => {
    setState(prev => ({
      ...prev,
      isMinimized: true
    }));
  };

  // Render UI component if present
  const renderUIComponent = (message: Message) => {
    if (!message.ui_component) return null;

    const Component = UIComponents[message.ui_component.name as keyof typeof UIComponents];
    if (!Component) return null;

    // Create a mock submit function for the component
    const mockSubmit = ({ messages }: { messages: Array<{ type: string; content: string }> }) => {
      if (messages && messages.length > 0) {
        const newMessage = messages[0];
        setInputValue(newMessage.content);
        // Auto-send the message
        setTimeout(() => sendMessage(), 100);
      }
    };

    // Mock useStreamContext hook
    const mockContext = {
      submit: mockSubmit
    };

    // Wrap component with context provider mock
    return (
      <div className="supportbot-ui-component">
        <Component {...message.ui_component.props} />
      </div>
    );
  };

  // Format timestamp
  const formatTime = (timestamp: string) => {
    return new Date(timestamp).toLocaleTimeString('en-US', {
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  if (!state.isOpen) {
    return (
      <div className="supportbot-toggle" onClick={toggleChatbot}>
        <div className="supportbot-toggle-icon">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M20 2H4C2.9 2 2 2.9 2 4V22L6 18H20C21.1 18 22 17.1 22 16V4C22 2.9 21.1 2 20 2ZM20 16H5.17L4 17.17V4H20V16Z" fill="currentColor"/>
            <path d="M7 9H17V11H7V9ZM7 12H14V14H7V12Z" fill="currentColor"/>
          </svg>
        </div>
      </div>
    );
  }

  if (state.isMinimized) {
    return (
      <div className="supportbot-toggle" onClick={() => setState(prev => ({ ...prev, isMinimized: false }))}>
        <div className="supportbot-toggle-icon">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M20 2H4C2.9 2 2 2.9 2 4V22L6 18H20C21.1 18 22 17.1 22 16V4C22 2.9 21.1 2 20 2ZM20 16H5.17L4 17.17V4H20V16Z" fill="currentColor"/>
            <path d="M7 9H17V11H7V9ZM7 12H14V14H7V12Z" fill="currentColor"/>
          </svg>
        </div>
        <div className="supportbot-notification">
          <span className="supportbot-notification-count">!</span>
        </div>
      </div>
    );
  }

  return (
    <div className="supportbot-window">
      <div className="supportbot-header">
        <div className="supportbot-header-info">
          <div className="supportbot-avatar">
            <svg width="32" height="32" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg">
              <circle cx="16" cy="16" r="16" fill="#4F46E5"/>
              <path d="M16 8C12.69 8 10 10.69 10 14C10 17.31 12.69 20 16 20C19.31 20 22 17.31 22 14C22 10.69 19.31 8 16 8ZM16 18C13.79 18 12 16.21 12 14C12 11.79 13.79 10 16 10C18.21 10 20 11.79 20 14C20 16.21 18.21 18 16 18Z" fill="white"/>
              <path d="M16 12C15.45 12 15 12.45 15 13V15C15 15.55 15.45 16 16 16C16.55 16 17 15.55 17 15V13C17 12.45 16.55 12 16 12Z" fill="white"/>
              <circle cx="16" cy="18" r="1" fill="white"/>
            </svg>
          </div>
          <div className="supportbot-title">
            <h4>{config.settings.bot_name || 'SupportBot Pro'}</h4>
            <span className="supportbot-status">Online</span>
          </div>
        </div>
        <div className="supportbot-header-actions">
          <button className="supportbot-minimize" onClick={minimizeChatbot}>
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M4 8H12" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/>
            </svg>
          </button>
          <button className="supportbot-close" onClick={toggleChatbot}>
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M12 4L4 12M4 4L12 12" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/>
            </svg>
          </button>
        </div>
      </div>

      <div className="supportbot-messages">
        {state.messages.map((message) => (
          <div key={message.id} className={`supportbot-message supportbot-message-${message.type}`}>
            <div className="supportbot-message-content">
              {message.content}
            </div>
            {renderUIComponent(message)}
            <div className="supportbot-message-time">
              {formatTime(message.timestamp)}
            </div>
          </div>
        ))}
        
        {state.isTyping && (
          <div className="supportbot-typing">
            <div className="supportbot-typing-indicator">
              <span></span>
              <span></span>
              <span></span>
            </div>
            <span className="supportbot-typing-text">SupportBot is typing...</span>
          </div>
        )}
        
        <div ref={messagesEndRef} />
      </div>

      <div className="supportbot-input-area">
        <div className="supportbot-input-container">
          <textarea
            ref={inputRef}
            className="supportbot-input"
            placeholder="Type your message..."
            value={inputValue}
            onChange={handleInputChange}
            onKeyPress={handleKeyPress}
            rows={1}
            maxLength={1000}
          />
          <button
            className="supportbot-send-btn"
            onClick={sendMessage}
            disabled={!inputValue.trim() || state.isTyping}
          >
            <svg width="20" height="20" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M2 10L18 2L11 10L18 18L2 10Z" stroke="currentColor" strokeWidth="2" strokeLinejoin="round"/>
            </svg>
          </button>
        </div>
        <div className="supportbot-powered-by">
          Powered by <strong>SupportBot Pro</strong>
        </div>
      </div>
    </div>
  );
};

// Global chatbot interface
class SupportBotProClient {
  private root: any = null;
  private container: HTMLElement | null = null;
  private config: any = null;

  init() {
    // Get WordPress configuration
    this.config = (window as any).supportbotPro;
    
    if (!this.config) {
      console.error('SupportBot Pro: Configuration not found');
      return;
    }

    // Find or create container
    this.container = document.getElementById('supportbot-pro-chatbot-container');
    if (!this.container) {
      console.error('SupportBot Pro: Container not found');
      return;
    }

    // Create React root and render
    this.root = createRoot(this.container);
    this.root.render(<WordPressChatbot config={this.config} />);
  }

  openChat(context?: string, data?: any) {
    // This would trigger opening the chat with specific context
    console.log('Opening chat with context:', context, data);
  }

  minimize() {
    // This would minimize the chat
    console.log('Minimizing chat');
  }
}

// Export global instance
const supportbotProClient = new SupportBotProClient();

// Auto-initialize when DOM is ready
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => {
    supportbotProClient.init();
  });
} else {
  supportbotProClient.init();
}

// Export for global access
(window as any).supportbotPro = supportbotProClient;

export default supportbotProClient;