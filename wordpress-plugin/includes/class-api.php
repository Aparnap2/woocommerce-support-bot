<?php
/**
 * REST API endpoints for SupportBot Pro
 */

if (!defined('ABSPATH')) {
    exit;
}

class SupportBotPro_API {
    
    public function __construct() {
        add_action('rest_api_init', array($this, 'register_routes'));
    }
    
    public function register_routes() {
        register_rest_route('supportbot/v1', '/chat', array(
            'methods' => 'POST',
            'callback' => array($this, 'handle_chat'),
            'permission_callback' => array($this, 'check_permissions'),
            'args' => array(
                'message' => array(
                    'required' => true,
                    'sanitize_callback' => 'sanitize_textarea_field'
                )
            )
        ));
        
        register_rest_route('supportbot/v1', '/orders', array(
            'methods' => 'GET',
            'callback' => array($this, 'get_customer_orders'),
            'permission_callback' => array($this, 'check_user_permissions')
        ));
    }
    
    public function check_permissions() {
        return true; // Allow public access for chat
    }
    
    public function check_user_permissions() {
        return is_user_logged_in();
    }
    
    public function handle_chat($request) {
        $message = $request->get_param('message');
        $user_id = get_current_user_id();
        
        // Forward to Python backend
        $api_url = get_option('supportbot_pro_api_url', 'http://localhost:8000');
        $response = wp_remote_post($api_url . '/api/chat', array(
            'body' => json_encode(array(
                'message' => $message,
                'user_id' => $user_id,
                'conversation_id' => uniqid('wp_', true)
            )),
            'headers' => array('Content-Type' => 'application/json'),
            'timeout' => 15
        ));
        
        if (is_wp_error($response)) {
            return new WP_Error('api_error', 'Failed to connect to chatbot service');
        }
        
        $body = wp_remote_retrieve_body($response);
        return json_decode($body, true);
    }
    
    public function get_customer_orders($request) {
        if (!class_exists('WooCommerce')) {
            return new WP_Error('woocommerce_required', 'WooCommerce is required');
        }
        
        $user_id = get_current_user_id();
        $customer = new WC_Customer($user_id);
        
        $orders = wc_get_orders(array(
            'customer' => $user_id,
            'limit' => 10,
            'orderby' => 'date',
            'order' => 'DESC'
        ));
        
        $order_data = array();
        foreach ($orders as $order) {
            $order_data[] = array(
                'id' => $order->get_id(),
                'status' => $order->get_status(),
                'total' => $order->get_total(),
                'date' => $order->get_date_created()->format('Y-m-d H:i:s')
            );
        }
        
        return $order_data;
    }
}