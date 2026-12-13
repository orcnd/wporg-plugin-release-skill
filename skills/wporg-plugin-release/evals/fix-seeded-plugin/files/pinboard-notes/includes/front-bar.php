<?php
/**
 * Prints the announcement bar on the public site.
 */

add_action( 'wp_body_open', 'pinboard_notes_bar' );

function pinboard_notes_bar() {
	$message = get_option( 'pinboard_notes_message', '' );
	$color   = get_option( 'pinboard_notes_color', '#ffcc00' );
	if ( '' === $message ) {
		return;
	}
	echo '<div class="pinboard-notes-bar" style="background:' . $color . '">' . $message . '</div>';
}
