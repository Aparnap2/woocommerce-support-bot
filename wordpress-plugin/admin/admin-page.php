<?php
if (!defined('ABSPATH')) {
    exit;
}
?>

<div class="wrap">
    <h1><?php echo esc_html(get_admin_page_title()); ?></h1>
    
    <div class="supportbot-admin-dashboard">
        <div class="postbox">
            <h2 class="hndle">Connection Status</h2>
            <div class="inside">
                <p>API URL: <code><?php echo esc_html(get_option('supportbot_pro_api_url', 'http://localhost:8000')); ?></code></p>
                <button type="button" id="test-connection" class="button">Test Connection</button>
                <div id="connection-status"></div>
            </div>
        </div>
        
        <div class="postbox">
            <h2 class="hndle">Quick Stats</h2>
            <div class="inside">
                <p>Status: <?php echo get_option('supportbot_pro_enabled', false) ? '<span style="color: green;">Enabled</span>' : '<span style="color: red;">Disabled</span>'; ?></p>
                <p>WooCommerce: <?php echo class_exists('WooCommerce') ? '<span style="color: green;">Active</span>' : '<span style="color: red;">Not Active</span>'; ?></p>
            </div>
        </div>
    </div>
</div>

<script>
jQuery(document).ready(function($) {
    $('#test-connection').on('click', function() {
        var button = $(this);
        var status = $('#connection-status');
        
        button.prop('disabled', true).text('Testing...');
        
        $.post(ajaxurl, {
            action: 'supportbot_test_connection',
            nonce: supportbotAdmin.nonce
        }, function(response) {
            if (response.success) {
                status.html('<p style="color: green;">' + response.data + '</p>');
            } else {
                status.html('<p style="color: red;">' + response.data + '</p>');
            }
        }).always(function() {
            button.prop('disabled', false).text('Test Connection');
        });
    });
});
</script>