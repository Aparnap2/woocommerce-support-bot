<?php
if (!defined('ABSPATH')) {
    exit;
}

global $wpdb;

// Get conversation stats with prepared statement
$conversations_table = $wpdb->prefix . 'supportbot_conversations';
$messages_table = $wpdb->prefix . 'supportbot_messages';

$total_conversations = $wpdb->get_var($wpdb->prepare("SELECT COUNT(*) FROM {$conversations_table} WHERE started_at >= %s", date('Y-m-d', strtotime('-30 days'))));
$active_conversations = $wpdb->get_var($wpdb->prepare("SELECT COUNT(*) FROM {$conversations_table} WHERE status = %s", 'active'));
?>

<div class="wrap">
    <h1><?php echo esc_html(get_admin_page_title()); ?></h1>
    
    <div class="supportbot-analytics">
        <div class="postbox">
            <h2 class="hndle">30-Day Overview</h2>
            <div class="inside">
                <div class="analytics-grid">
                    <div class="stat-box">
                        <h3><?php echo esc_html($total_conversations); ?></h3>
                        <p>Total Conversations</p>
                    </div>
                    <div class="stat-box">
                        <h3><?php echo esc_html($active_conversations); ?></h3>
                        <p>Active Conversations</p>
                    </div>
                </div>
            </div>
        </div>
    </div>
</div>

<style>
.analytics-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 20px;
}
.stat-box {
    text-align: center;
    padding: 20px;
    background: #f9f9f9;
    border-radius: 5px;
}
.stat-box h3 {
    font-size: 2em;
    margin: 0;
    color: #0073aa;
}
</style>