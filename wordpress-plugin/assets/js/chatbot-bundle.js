/**
 * SupportBot Pro Chatbot Bundle - Minimal Implementation
 */
(function(global) {
    'use strict';
    
    var SupportBotChatbot = {
        init: function() {
            if (!window.supportbotPro || !window.supportbotPro.enabled) {
                return;
            }
            
            this.createChatbot();
        },
        
        createChatbot: function() {
            var container = document.getElementById('supportbot-pro-chatbot-container');
            if (!container) return;
            
            var isOpen = false;
            var messages = [];
            
            function createToggleButton() {
                var button = document.createElement('button');
                button.className = 'supportbot-toggle';
                button.innerHTML = '💬';
                button.onclick = function() {
                    isOpen = !isOpen;
                    render();
                };
                return button;
            }
            
            function createChatWindow() {
                var chatbot = document.createElement('div');
                chatbot.className = 'supportbot-chatbot';
                
                var header = document.createElement('div');
                header.className = 'supportbot-header';
                header.innerHTML = '<span>Support Chat</span><button onclick="SupportBotChatbot.close()">×</button>';
                
                var messagesDiv = document.createElement('div');
                messagesDiv.className = 'supportbot-messages';
                messagesDiv.id = 'supportbot-messages';
                
                var inputDiv = document.createElement('div');
                inputDiv.className = 'supportbot-input';
                inputDiv.innerHTML = '<input type="text" id="supportbot-input" placeholder="Type your message..." maxlength="500"><button onclick="SupportBotChatbot.sendMessage()">→</button>';
                
                chatbot.appendChild(header);
                chatbot.appendChild(messagesDiv);
                chatbot.appendChild(inputDiv);
                
                return chatbot;
            }
            
            function render() {
                container.innerHTML = '';
                if (isOpen) {
                    container.appendChild(createChatWindow());
                    renderMessages();
                } else {
                    container.appendChild(createToggleButton());
                }
            }
            
            function renderMessages() {
                var messagesDiv = document.getElementById('supportbot-messages');
                if (!messagesDiv) return;
                
                messagesDiv.innerHTML = '';
                messages.forEach(function(msg) {
                    var msgDiv = document.createElement('div');
                    msgDiv.className = 'supportbot-message ' + msg.type;
                    msgDiv.textContent = msg.content;
                    messagesDiv.appendChild(msgDiv);
                });
                messagesDiv.scrollTop = messagesDiv.scrollHeight;
            }
            
            this.close = function() {
                isOpen = false;
                render();
            };
            
            this.sendMessage = function() {
                var input = document.getElementById('supportbot-input');
                if (!input || !input.value.trim()) return;
                
                var message = input.value.trim();
                messages.push({type: 'user', content: message});
                input.value = '';
                renderMessages();
                
                // Send to backend
                fetch(window.supportbotPro.ajaxUrl, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/x-www-form-urlencoded'},
                    body: new URLSearchParams({
                        action: 'supportbot_chat',
                        nonce: window.supportbotPro.nonce,
                        csrf_token: window.supportbotPro.csrfToken,
                        message: message,
                        conversation_id: 'web_' + Date.now(),
                        page_url: window.location.href
                    })
                })
                .then(function(response) { return response.json(); })
                .then(function(data) {
                    if (data.success && data.data.message) {
                        messages.push({type: 'bot', content: data.data.message});
                    } else {
                        messages.push({type: 'bot', content: 'Sorry, I encountered an error. Please try again.'});
                    }
                    renderMessages();
                })
                .catch(function() {
                    messages.push({type: 'bot', content: 'Connection error. Please try again.'});
                    renderMessages();
                });
            };
            
            // Initial render
            render();
            
            // Add welcome message
            if (window.supportbotPro.settings && window.supportbotPro.settings.welcome_message) {
                messages.push({type: 'bot', content: window.supportbotPro.settings.welcome_message});
            }
        }
    };
    
    // Export to global
    global.SupportBotChatbot = SupportBotChatbot;
    
})(window);