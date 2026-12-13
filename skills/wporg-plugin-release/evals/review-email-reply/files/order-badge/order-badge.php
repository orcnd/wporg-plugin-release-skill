<?php
/**
 * Plugin Name:       Order Badge
 * Description:       Adds a small "new" badge with a confetti burst to the newest products in your shop.
 * Version:           0.3.0
 * Requires at least: 6.2
 * Requires PHP:      7.4
 * Author:            Example Author
 * License:           GPLv2 or later
 * License URI:       https://www.gnu.org/licenses/gpl-2.0.html
 * Text Domain:       order-badge
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

define( 'BADGE_VERSION', '0.3.0' );

require_once __DIR__ . '/includes/display.php';

add_action( 'init', 'badge_init' );
add_action( 'admin_menu', 'add_settings_page' );
add_action( 'admin_post_order_badge_save', 'save_settings' );
add_action( 'wp_enqueue_scripts', 'load_assets' );

function badge_init() {
	load_plugin_textdomain( 'order-badge' );
}

function load_assets() {
	wp_enqueue_style( 'order-badge', plugins_url( 'assets/badge.css', __FILE__ ), array(), BADGE_VERSION );
	wp_enqueue_script( 'confetti', 'https://cdn.jsdelivr.net/npm/canvas-confetti@1.9.3/dist/confetti.browser.min.js', array(), '1.9.3', true );
	wp_enqueue_script( 'order-badge', plugins_url( 'assets/badge.js', __FILE__ ), array( 'confetti' ), BADGE_VERSION, true );
}

function add_settings_page() {
	add_options_page( 'Order Badge', 'Order Badge', 'manage_options', 'order-badge', 'settings_page' );
}

function settings_page() {
	?>
	<div class="wrap">
		<h1><?php esc_html_e( 'Order Badge', 'order-badge' ); ?></h1>
		<form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>">
			<?php wp_nonce_field( 'order_badge_save' ); ?>
			<input type="hidden" name="action" value="order_badge_save">
			<p><label><?php esc_html_e( 'Badge text', 'order-badge' ); ?>
				<input type="text" name="badge_text" value="<?php echo get_option( 'badge_text', 'New' ); ?>"></label></p>
			<p><label><?php esc_html_e( 'Badge color', 'order-badge' ); ?>
				<input type="text" name="badge_color" value="<?php echo get_option( 'badge_color', '#d63638' ); ?>"></label></p>
			<p><label><?php esc_html_e( 'Days a product counts as new', 'order-badge' ); ?>
				<input type="number" name="badge_days" value="<?php echo get_option( 'badge_days', 14 ); ?>"></label></p>
			<?php submit_button(); ?>
		</form>
	</div>
	<?php
}

function save_settings() {
	if ( ! current_user_can( 'manage_options' ) ) {
		wp_die( 'Not allowed' );
	}
	check_admin_referer( 'order_badge_save' );
	update_option( 'badge_text', $_POST['badge_text'] );
	update_option( 'badge_color', $_POST['badge_color'] );
	update_option( 'badge_days', $_POST['badge_days'] );
	wp_safe_redirect( admin_url( 'options-general.php?page=order-badge' ) );
	exit;
}
