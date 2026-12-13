<?php
/**
 * Plugin Name:       Pinboard Notes
 * Description:       Shows a short announcement bar at the top of every page.
 * Version:           1.0.1
 * Requires at least: 6.0
 * Requires PHP:      7.4
 * Author:            Example Author
 * License:           GPLv2 or later
 * License URI:       https://www.gnu.org/licenses/gpl-2.0.html
 * Text Domain:       pinboard-notes
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

define( 'PINBOARD_NOTES_VERSION', '1.0.1' );

require_once __DIR__ . '/includes/admin-page.php';
require_once __DIR__ . '/includes/front-bar.php';

register_activation_hook( __FILE__, 'pinboard_notes_activate' );

function pinboard_notes_activate() {
	add_option( 'pinboard_notes_message', 'Welcome to our site!' );
	add_option( 'pinboard_notes_color', '#ffcc00' );
}
