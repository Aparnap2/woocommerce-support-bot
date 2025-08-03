<?php
if (!defined('ABSPATH')) {
    exit;
}

if (isset($_POST['submit'])) {
    check_admin_referer('supportbot_pro_settings');
    
    update_option('supportbot_pro_enabled', isset($_POST['supportbot_pro_enabled']));
    update_option('supportbot_pro_api_url', sanitize_url($_POST['supportbot_pro_api_url']));
    update_option('supportbot_pro_position', sanitize_text_field($_POST['supportbot_pro_position']));
    update_option('supportbot_pro_theme', sanitize_text_field($_POST['supportbot_pro_theme']));
    update_option('supportbot_pro_welcome_message', sanitize_textarea_field($_POST['supportbot_pro_welcome_message']));
    
    echo '<div class="notice notice-success"><p>Settings saved!</p></div>';
}
?>

<div class="wrap">
    <h1><?php echo esc_html(get_admin_page_title()); ?></h1>
    
    <form method="post" action="">
        <?php wp_nonce_field('supportbot_pro_settings'); ?>
        
        <table class="form-table">
            <tr>
                <th scope="row">Enable Chatbot</th>
                <td>
                    <input type="checkbox" name="supportbot_pro_enabled" value="1" <?php checked(get_option('supportbot_pro_enabled', false)); ?> />
                    <p class="description">Enable the SupportBot Pro chatbot on your site.</p>
                </td>
            </tr>
            
            <tr>
                <th scope="row">API URL</th>
                <td>
                    <input type="url" name="supportbot_pro_api_url" value="<?php echo esc_attr(get_option('supportbot_pro_api_url', 'http://localhost:8000')); ?>" class="regular-text" />
                    <p class="description">URL of the SupportBot Pro API server.</p>
                </td>
            </tr>
            
            <tr>
                <th scope="row">Position</th>
                <td>
                    <select name="supportbot_pro_position">
                        <option value="bottom-right" <?php selected(get_option('supportbot_pro_position', 'bottom-right'), 'bottom-right'); ?>>Bottom Right</option>
                        <option value="bottom-left" <?php selected(get_option('supportbot_pro_position', 'bottom-right'), 'bottom-left'); ?>>Bottom Left</option>
                    </select>
                </td>
            </tr>
            
            <tr>
                <th scope="row">Theme</th>
                <td>
                    <select name="supportbot_pro_theme">
                        <option value="light" <?php selected(get_option('supportbot_pro_theme', 'light'), 'light'); ?>>Light</option>
                        <option value="dark" <?php selected(get_option('supportbot_pro_theme', 'light'), 'dark'); ?>>Dark</option>
                    </select>
                </td>
            </tr>
            
            <tr>
                <th scope="row">Welcome Message</th>
                <td>
                    <textarea name="supportbot_pro_welcome_message" rows="3" cols="50"><?php echo esc_textarea(get_option('supportbot_pro_welcome_message', 'Hello! How can I help you today?')); ?></textarea>
                </td>
            </tr>
        </table>
        
        <?php submit_button(); ?>
    </form>
</div>