/**
 * Admin JavaScript for SupportBot Pro
 */

jQuery(document).ready(function($) {
    'use strict';
    
    // Test API connection
    $('#test-connection').on('click', function() {
        var $button = $(this);
        var $status = $('#connection-status');
        
        $button.prop('disabled', true).text('Testing...');
        $status.empty();
        
        $.post(supportbotAdmin.ajaxUrl, {
            action: 'supportbot_test_connection',
            nonce: supportbotAdmin.nonce
        })
        .done(function(response) {
            if (response.success) {
                $status.html('<div class="notice notice-success inline"><p>' + $('<div>').text(response.data).html() + '</p></div>');
            } else {
                $status.html('<div class="notice notice-error inline"><p>' + $('<div>').text(response.data).html() + '</p></div>');
            }
        })
        .fail(function() {
            $status.html('<div class="notice notice-error inline"><p>Connection test failed</p></div>');
        })
        .always(function() {
            $button.prop('disabled', false).text('Test Connection');
        });
    });
    
    // Form validation
    $('form').on('submit', function() {
        var apiUrl = $('input[name="supportbot_pro_api_url"]').val();
        if (apiUrl && !isValidUrl(apiUrl)) {
            alert('Please enter a valid API URL');
            return false;
        }
        return true;
    });
    
    function isValidUrl(string) {
        try {
            new URL(string);
            return true;
        } catch (_) {
            return false;
        }
    }
});