<?php
/**
 * Plugin Name: SupportBot Pro Chatbot
 * Plugin URI: https://supportbot-pro.com
 * Description: AI-powered e-commerce customer support chatbot with generative UI components for WooCommerce integration.
 * Version: 1.0.0
 * Author: SupportBot Pro
 * Author URI: https://supportbot-pro.com
 * License: GPL v2 or later
 * License URI: https://www.gnu.org/licenses/gpl-2.0.html
 * Text Domain: supportbot-pro
 * Domain Path: /languages
 * Requires at least: 5.0
 * Tested up to: 6.4
 * Requires PHP: 7.4
 * WC requires at least: 5.0
 * WC tested up to: 8.0
 */

// Prevent direct access
if (!defined('ABSPATH')) {
    exit;
}

// Define plugin constants
define('SUPPORTBOT_PRO_VERSION', '1.0.0');
define('SUPPORTBOT_PRO_PLUGIN_FILE', __FILE__);
define('SUPPORTBOT_PRO_PLUGIN_DIR', plugin_dir_path(__FILE__));
define('SUPPORTBOT_PRO_PLUGIN_URL', plugin_dir_url(__FILE__));
define('SUPPORTBOT_PRO_PLUGIN_BASENAME', plugin_basename(__FILE__));

/**
 * Main SupportBot Pro Plugin Class
 */
class SupportBotProChatbot {
    
    /**
     * Plugin instance
     */
    private static $instance = null;
    
    /**
     * Get plugin instance
     */
    public static function get_instance() {
        if (null === self::$instance) {
            self::$instance = new self();
        }
        return self::$instance;
    }
    
    /**
     * Constructor
     */
    private function __construct() {
        $this->init_hooks();
    }
    
    /**
     * Initialize hooks
     */
    private function init_hooks() {
        add_action('init', array($this, 'init'));
        add_action('wp_enqueue_scripts', array($this, 'enqueue_scripts'));
        add_action('wp_footer', array($this, 'render_chatbot'));
        add_action('wp_ajax_supportbot_chat', array($this, 'handle_chat_request'));
        add_action('wp_ajax_nopriv_supportbot_chat', array($this, 'handle_chat_request'));
        add_action('admin_menu', array($this, 'add_admin_menu'));
        add_action('admin_init', array($this, 'admin_init'));
        
        // WooCommerce hooks
        add_action('woocommerce_init', array($this, 'woocommerce_init'));
        add_action('woocommerce_order_status_changed', array($this, 'order_status_changed'), 10, 3);
        
        // Plugin activation/deactivation
        register_activation_hook(__FILE__, array($this, 'activate'));
        register_deactivation_hook(__FILE__, array($this, 'deactivate'));
    }
    
    /**
     * Initialize plugin
     */
    public function init() {
        // Load text domain
        load_plugin_textdomain('supportbot-pro', false, dirname(plugin_basename(__FILE__)) . '/languages');
        
        // Check dependencies
        if (!$this->check_dependencies()) {
            return;
        }
        
        // Initialize components
        $this->init_components();
    }
    
    /**
     * Check plugin dependencies
     */
    private function check_dependencies() {
        // Check if WooCommerce is active
        if (!class_exists('WooCommerce')) {
            add_action('admin_notices', function() {
                echo '<div class="notice notice-error"><p>';
                echo __('SupportBot Pro Chatbot requires WooCommerce to be installed and activated.', 'supportbot-pro');
                echo '</p></div>';
            });
            return false;
        }
        
        return true;
    }
    
    /**
     * Initialize plugin components
     */
    private function init_components() {
        // Include required files
        require_once SUPPORTBOT_PRO_PLUGIN_DIR . 'includes/class-admin.php';
        require_once SUPPORTBOT_PRO_PLUGIN_DIR . 'includes/class-api.php';
        require_once SUPPORTBOT_PRO_PLUGIN_DIR . 'includes/class-woocommerce-integration.php';
        require_once SUPPORTBOT_PRO_PLUGIN_DIR . 'includes/class-chatbot-renderer.php';
        
        // Initialize components
        new SupportBotPro_Admin();
        new SupportBotPro_API();
        new SupportBotPro_WooCommerce_Integration();
        new SupportBotPro_Chatbot_Renderer();
    }
    
    /**
     * Enqueue scripts and styles
     */
    public function enqueue_scripts() {
        // Only load on frontend
        if (is_admin()) {
            return;
        }
        
        // Check if chatbot is enabled
        if (!get_option('supportbot_pro_enabled', false)) {
            return;
        }
        
        // Check if files exist before enqueuing
        $js_file = SUPPORTBOT_PRO_PLUGIN_DIR . 'assets/js/chatbot-bundle.js';
        $css_file = SUPPORTBOT_PRO_PLUGIN_DIR . 'assets/css/chatbot.css';
        
        if (file_exists($js_file)) {
            wp_enqueue_script(
                'supportbot-pro-chatbot',
                SUPPORTBOT_PRO_PLUGIN_URL . 'assets/js/chatbot-bundle.js',
                array(),
                SUPPORTBOT_PRO_VERSION,
                true
            );
        }
        
        if (file_exists($css_file)) {
            wp_enqueue_style(
                'supportbot-pro-chatbot',
                SUPPORTBOT_PRO_PLUGIN_URL . 'assets/css/chatbot.css',
                array(),
                SUPPORTBOT_PRO_VERSION
            );
        }
        
        // Localize script with configuration
        wp_localize_script('supportbot-pro-chatbot', 'supportbotPro', array(
            'ajaxUrl' => admin_url('admin-ajax.php'),
            'nonce' => wp_create_nonce('supportbot_pro_nonce'),
            'apiUrl' => get_option('supportbot_pro_api_url', 'http://localhost:8000'),
            'userId' => get_current_user_id(),
            'isLoggedIn' => is_user_logged_in(),
            'woocommerceActive' => class_exists('WooCommerce'),
            'customerData' => $this->get_customer_data(),
            'settings' => $this->get_chatbot_settings(),
            'csrfToken' => wp_create_nonce('supportbot_csrf_' . get_current_user_id())
        ));
    }
    
    /**
     * Get customer data for logged-in users
     */
    private function get_customer_data() {
        if (!is_user_logged_in()) {
            return null;
        }
        
        $user = wp_get_current_user();
        $customer_data = array(
            'id' => $user->ID,
            'email' => $user->user_email,
            'name' => $user->display_name,
            'first_name' => $user->first_name,
            'last_name' => $user->last_name
        );
        
        // Add WooCommerce customer data if available
        if (class_exists('WooCommerce')) {
            try {
                $customer = new WC_Customer($user->ID);
            $customer_data['woocommerce'] = array(
                'customer_id' => $customer->get_id(),
                'orders_count' => wc_get_customer_order_count($user->ID),
                'total_spent' => wc_get_customer_total_spent($user->ID),
                'billing_address' => array(
                    'first_name' => $customer->get_billing_first_name(),
                    'last_name' => $customer->get_billing_last_name(),
                    'address_1' => $customer->get_billing_address_1(),
                    'address_2' => $customer->get_billing_address_2(),
                    'city' => $customer->get_billing_city(),
                    'state' => $customer->get_billing_state(),
                    'postcode' => $customer->get_billing_postcode(),
                    'country' => $customer->get_billing_country(),
                    'phone' => $customer->get_billing_phone()
                )
            );
            } catch (Exception $e) {
                error_log('SupportBot Pro: Failed to load WooCommerce customer data: ' . $e->getMessage());
            }
        }
        
        return $customer_data;
    }
    
    /**
     * Get chatbot settings
     */
    private function get_chatbot_settings() {
        return array(
            'enabled' => get_option('supportbot_pro_enabled', false),
            'position' => get_option('supportbot_pro_position', 'bottom-right'),
            'theme' => get_option('supportbot_pro_theme', 'light'),
            'welcome_message' => get_option('supportbot_pro_welcome_message', 'Hello! How can I help you today?'),
            'offline_message' => get_option('supportbot_pro_offline_message', 'We are currently offline. Please leave a message.'),
            'show_on_pages' => get_option('supportbot_pro_show_on_pages', array('all')),
            'hide_on_pages' => get_option('supportbot_pro_hide_on_pages', array()),
            'auto_open' => get_option('supportbot_pro_auto_open', false),
            'auto_open_delay' => get_option('supportbot_pro_auto_open_delay', 5000)
        );
    }
    
    /**
     * Render chatbot HTML
     */
    public function render_chatbot() {
        // Only render on frontend
        if (is_admin()) {
            return;
        }
        
        // Check if chatbot is enabled
        if (!get_option('supportbot_pro_enabled', false)) {
            return;
        }
        
        // Check page restrictions
        if (!$this->should_show_chatbot()) {
            return;
        }
        
        echo '<div id="supportbot-pro-chatbot-container"></div>';
    }
    
    /**
     * Check if chatbot should be shown on current page
     */
    private function should_show_chatbot() {
        $show_on_pages = get_option('supportbot_pro_show_on_pages', array('all'));
        $hide_on_pages = get_option('supportbot_pro_hide_on_pages', array());
        
        // Check if explicitly hidden on this page
        if (in_array(get_the_ID(), $hide_on_pages)) {
            return false;
        }
        
        // Check if should show on all pages
        if (in_array('all', $show_on_pages)) {
            return true;
        }
        
        // Check specific page conditions
        if (is_shop() && in_array('shop', $show_on_pages)) {
            return true;
        }
        
        if (is_product() && in_array('product', $show_on_pages)) {
            return true;
        }
        
        if (is_cart() && in_array('cart', $show_on_pages)) {
            return true;
        }
        
        if (is_checkout() && in_array('checkout', $show_on_pages)) {
            return true;
        }
        
        if (is_account_page() && in_array('account', $show_on_pages)) {
            return true;
        }
        
        return false;
    }
    
    /**
     * Handle AJAX chat requests
     */
    public function handle_chat_request() {
        // Verify nonce
        if (!wp_verify_nonce($_POST['nonce'], 'supportbot_pro_nonce')) {
            wp_die('Security check failed');
        }
        
        // Verify CSRF token
        $csrf_token = sanitize_text_field($_POST['csrf_token']);
        $expected_csrf = wp_create_nonce('supportbot_csrf_' . get_current_user_id());
        if (!wp_verify_nonce($csrf_token, 'supportbot_csrf_' . get_current_user_id())) {
            wp_die('CSRF check failed');
        }
        
        // Get request data with proper sanitization
        $message = sanitize_textarea_field($_POST['message']);
        $conversation_id = sanitize_text_field($_POST['conversation_id']);
        $page_url = esc_url_raw($_POST['page_url']);
        $user_id = get_current_user_id();
        
        // Validate input
        if (empty($message) || strlen($message) > 1000) {
            wp_send_json_error('Invalid message');
        }
        
        // Forward request to Python backend
        $api_url = get_option('supportbot_pro_api_url', 'http://localhost:8000');
        $response = wp_remote_post($api_url . '/api/chat', array(
            'body' => json_encode(array(
                'message' => $message,
                'conversation_id' => $conversation_id,
                'user_id' => $user_id,
                'customer_data' => $this->get_customer_data(),
                'wordpress_context' => array(
                    'site_url' => get_site_url(),
                    'user_agent' => sanitize_text_field($_SERVER['HTTP_USER_AGENT']),
                    'page_url' => $page_url
                )
            )),
            'headers' => array(
                'Content-Type' => 'application/json',
                'X-CSRF-Token' => wp_create_nonce('supportbot_api_' . get_current_user_id())
            ),
            'timeout' => 15
        ));
        
        if (is_wp_error($response)) {
            wp_send_json_error('Failed to connect to chatbot service');
        }
        
        $body = wp_remote_retrieve_body($response);
        $data = json_decode($body, true);
        
        // Sanitize response data before sending
        if (isset($data['message'])) {
            $data['message'] = wp_kses_post($data['message']);
        }
        
        wp_send_json_success($data);
    }
    
    /**
     * Add admin menu
     */
    public function add_admin_menu() {
        add_menu_page(
            __('SupportBot Pro', 'supportbot-pro'),
            __('SupportBot Pro', 'supportbot-pro'),
            'manage_options',
            'supportbot-pro',
            array($this, 'admin_page'),
            'dashicons-format-chat',
            30
        );
        
        add_submenu_page(
            'supportbot-pro',
            __('Settings', 'supportbot-pro'),
            __('Settings', 'supportbot-pro'),
            'manage_options',
            'supportbot-pro-settings',
            array($this, 'settings_page')
        );
        
        add_submenu_page(
            'supportbot-pro',
            __('Analytics', 'supportbot-pro'),
            __('Analytics', 'supportbot-pro'),
            'manage_options',
            'supportbot-pro-analytics',
            array($this, 'analytics_page')
        );
    }
    
    /**
     * Initialize admin settings
     */
    public function admin_init() {
        register_setting('supportbot_pro_settings', 'supportbot_pro_enabled');
        register_setting('supportbot_pro_settings', 'supportbot_pro_api_url');
        register_setting('supportbot_pro_settings', 'supportbot_pro_position');
        register_setting('supportbot_pro_settings', 'supportbot_pro_theme');
        register_setting('supportbot_pro_settings', 'supportbot_pro_welcome_message');
        register_setting('supportbot_pro_settings', 'supportbot_pro_offline_message');
        register_setting('supportbot_pro_settings', 'supportbot_pro_show_on_pages');
        register_setting('supportbot_pro_settings', 'supportbot_pro_hide_on_pages');
        register_setting('supportbot_pro_settings', 'supportbot_pro_auto_open');
        register_setting('supportbot_pro_settings', 'supportbot_pro_auto_open_delay');
    }
    
    /**
     * Admin page callback
     */
    public function admin_page() {
        include SUPPORTBOT_PRO_PLUGIN_DIR . 'admin/admin-page.php';
    }
    
    /**
     * Settings page callback
     */
    public function settings_page() {
        include SUPPORTBOT_PRO_PLUGIN_DIR . 'admin/settings-page.php';
    }
    
    /**
     * Analytics page callback
     */
    public function analytics_page() {
        include SUPPORTBOT_PRO_PLUGIN_DIR . 'admin/analytics-page.php';
    }
    
    /**
     * WooCommerce initialization
     */
    public function woocommerce_init() {
        // Additional WooCommerce specific initialization
    }
    
    /**
     * Handle WooCommerce order status changes
     */
    public function order_status_changed($order_id, $old_status, $new_status) {
        // Notify Python backend about order status changes
        $api_url = get_option('supportbot_pro_api_url', 'http://localhost:8000');
        
        wp_remote_post($api_url . '/api/webhooks/order-status-changed', array(
            'body' => json_encode(array(
                'order_id' => $order_id,
                'old_status' => $old_status,
                'new_status' => $new_status,
                'timestamp' => current_time('mysql')
            )),
            'headers' => array(
                'Content-Type' => 'application/json',
                'X-CSRF-Token' => wp_create_nonce('supportbot_webhook')
            ),
            'timeout' => 10,
            'blocking' => false // Non-blocking request
        ));
    }
    
    /**
     * Plugin activation
     */
    public function activate() {
        // Set default options
        add_option('supportbot_pro_enabled', false);
        add_option('supportbot_pro_api_url', 'http://localhost:8000');
        add_option('supportbot_pro_position', 'bottom-right');
        add_option('supportbot_pro_theme', 'light');
        add_option('supportbot_pro_welcome_message', 'Hello! How can I help you today?');
        add_option('supportbot_pro_offline_message', 'We are currently offline. Please leave a message.');
        add_option('supportbot_pro_show_on_pages', array('all'));
        add_option('supportbot_pro_hide_on_pages', array());
        add_option('supportbot_pro_auto_open', false);
        add_option('supportbot_pro_auto_open_delay', 5000);
        
        // Create database tables if needed
        $this->create_tables();
        
        // Flush rewrite rules
        flush_rewrite_rules();
    }
    
    /**
     * Plugin deactivation
     */
    public function deactivate() {
        // Flush rewrite rules
        flush_rewrite_rules();
    }
    
    /**
     * Create database tables
     */
    private function create_tables() {
        global $wpdb;
        
        $charset_collate = $wpdb->get_charset_collate();
        
        // Conversations table
        $table_name = $wpdb->prefix . 'supportbot_conversations';
        $sql = "CREATE TABLE $table_name (
            id mediumint(9) NOT NULL AUTO_INCREMENT,
            conversation_id varchar(255) NOT NULL,
            user_id bigint(20) DEFAULT NULL,
            session_id varchar(255) DEFAULT NULL,
            started_at datetime DEFAULT CURRENT_TIMESTAMP,
            ended_at datetime DEFAULT NULL,
            status varchar(20) DEFAULT 'active',
            metadata longtext DEFAULT NULL,
            PRIMARY KEY (id),
            KEY conversation_id (conversation_id),
            KEY user_id (user_id)
        ) $charset_collate;";
        
        // Messages table
        $table_name_messages = $wpdb->prefix . 'supportbot_messages';
        $sql_messages = "CREATE TABLE $table_name_messages (
            id mediumint(9) NOT NULL AUTO_INCREMENT,
            conversation_id varchar(255) NOT NULL,
            message_type varchar(20) NOT NULL,
            content longtext NOT NULL,
            metadata longtext DEFAULT NULL,
            created_at datetime DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (id),
            KEY conversation_id (conversation_id)
        ) $charset_collate;";
        
        require_once(ABSPATH . 'wp-admin/includes/upgrade.php');
        $result1 = dbDelta($sql);
        $result2 = dbDelta($sql_messages);
        
        if (empty($result1) || empty($result2)) {
            error_log('SupportBot Pro: Database table creation may have failed');
        }
    }
}

// Initialize plugin
SupportBotProChatbot::get_instance();