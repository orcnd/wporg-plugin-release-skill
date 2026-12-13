<?php
/**
 * Prints the badge next to product titles.
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

add_action( 'woocommerce_before_shop_loop_item_title', 'render_badge' );

function render_badge() {
	$days = (int) get_option( 'badge_days', 14 );
	if ( get_post_time( 'U', true ) < time() - $days * DAY_IN_SECONDS ) {
		return;
	}
	$text  = get_option( 'badge_text', 'New' );
	$color = get_option( 'badge_color', '#d63638' );
	echo '<span class="order-badge" style="background:' . $color . '">' . $text . '</span>';
}
