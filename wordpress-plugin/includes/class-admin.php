<?php
/**
 * Admin functionality for SupportBot Pro
 */

if (!defined('ABSPATH')) {
    exit;
}

class SupportBotPro_Admin {
    
    public function __construct() {
        add_action('admin_enqueue_scripts', array($this, 'enqueue_admin_scripts'));
        add_action('wp_ajax_supportbot_test_connection', array($this, 'test_api_connection'));
    }
    
    public function enqueue_admin_scripts($hook) {
        if (strpos($hook, 'supportbot-pro') === false) {
            return;
        }
        
        wp_enqueue_script(
            'supportbot-admin',
            SUPPORTBOT_PRO_PLUGIN_URL . 'assets/js/admin.js',
            array('jquery'),
            SUPPORTBOT_PRO_VERSION,
            true
        );
        
        wp_localize_script('supportbot-admin', 'supportbotAdmin', array(
            'ajaxUrl' => admin_url('admin-ajax.php'),
            'nonce' => wp_create_nonce('supportbot_admin_nonce')
        ));
    }
    
    public function test_api_connection() {
        check_ajax_referer('supportbot_admin_nonce', 'nonce');
        
        if (!current_user_can('manage_options')) {
            wp_die('Insufficient permissions');
        }
        
        $api_url = get_option('supportbot_pro_api_url', 'http://localhost:8000');
        $response = wp_remote_get($api_url . '/health', array('timeout' => 10));
        
        if (is_wp_error($response)) {
            wp_send_json_error('Connection failed: ' . $response->get_error_message());
        }
        
        $status_code = wp_remote_retrieve_response_code($response);
        if ($status_code === 200) {
            wp_send_json_success('API connection successful');
        } else {
            wp_send_json_error('API returned status: ' . $status_code);
        }
    }
}