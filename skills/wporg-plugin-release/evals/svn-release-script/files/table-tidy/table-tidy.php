<?php
/**
 * Plugin Name:       Table Tidy
 * Description:       Zebra stripes and a sticky header for core Table blocks.
 * Version:           1.1.0
 * Requires at least: 6.3
 * Requires PHP:      7.4
 * Author:            Example Author
 * License:           GPLv2 or later
 * License URI:       https://www.gnu.org/licenses/gpl-2.0.html
 * Text Domain:       table-tidy
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

define( 'TABLE_TIDY_VERSION', '1.1.0' );

require_once __DIR__ . '/includes/class-table-tidy.php';

Table_Tidy::init();
