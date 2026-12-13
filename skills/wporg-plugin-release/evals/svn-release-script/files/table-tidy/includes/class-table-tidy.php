<?php
/**
 * Enqueues the front-end script on pages with a table.
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

class Table_Tidy {
	public static function init() {
		add_action( 'wp_enqueue_scripts', array( __CLASS__, 'enqueue' ) );
	}

	public static function enqueue() {
		if ( ! has_block( 'core/table' ) ) {
			return;
		}
		wp_enqueue_script( 'table-tidy', plugins_url( 'assets/table-tidy.js', dirname( __FILE__ ) ), array(), TABLE_TIDY_VERSION, true );
		wp_enqueue_style( 'table-tidy', plugins_url( 'assets/table-tidy.css', dirname( __FILE__ ) ), array(), TABLE_TIDY_VERSION );
	}
}
