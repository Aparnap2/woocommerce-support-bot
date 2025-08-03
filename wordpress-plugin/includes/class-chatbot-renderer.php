<?php
/**
 * Chatbot renderer for SupportBot Pro
 */

if (!defined('ABSPATH')) {
    exit;
}

class SupportBotPro_Chatbot_Renderer {
    
    public function __construct() {
        add_action('wp_footer', array($this, 'render_chatbot_container'));
    }
    
    public function render_chatbot_container() {
        if (is_admin() || !get_option('supportbot_pro_enabled', false)) {
            return;
        }
        
        echo '<div id="supportbot-pro-chatbot-root"></div>';
        
        // Initialize chatbot
        echo '<script>
        document.addEventListener("DOMContentLoaded", function() {
            if (typeof SupportBotChatbot !== "undefined" && SupportBotChatbot.init) {
                SupportBotChatbot.init();
            }
        });
        </script>';
    }
}