<?php
/**
 * WooCommerce integration for SupportBot Pro
 */

if (!defined('ABSPATH')) {
    exit;
}

class SupportBotPro_WooCommerce_Integration {
    
    public function __construct() {
        add_action('woocommerce_order_status_changed', array($this, 'notify_order_status_change'), 10, 3);
        add_action('woocommerce_new_order', array($this, 'notify_new_order'));
    }
    
    public function notify_order_status_change($order_id, $old_status, $new_status) {
        $api_url = get_option('supportbot_pro_api_url', 'http://localhost:8000');
        
        wp_remote_post($api_url . '/api/webhooks/order-status-changed', array(
            'body' => json_encode(array(
                'order_id' => $order_id,
                'old_status' => $old_status,
                'new_status' => $new_status,
                'timestamp' => current_time('mysql')
            )),
            'headers' => array('Content-Type' => 'application/json'),
            'timeout' => 10,
            'blocking' => false
        ));
    }
    
    public function notify_new_order($order_id) {
        $api_url = get_option('supportbot_pro_api_url', 'http://localhost:8000');
        
        wp_remote_post($api_url . '/api/webhooks/new-order', array(
            'body' => json_encode(array(
                'order_id' => $order_id,
                'timestamp' => current_time('mysql')
            )),
            'headers' => array('Content-Type' => 'application/json'),
            'timeout' => 10,
            'blocking' => false
        ));
    }
}