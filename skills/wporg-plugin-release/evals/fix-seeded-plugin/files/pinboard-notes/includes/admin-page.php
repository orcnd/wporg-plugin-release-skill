<?php
/**
 * Settings page under Settings > Pinboard Notes.
 */

add_action( 'admin_menu', 'pinboard_notes_menu' );
add_action( 'admin_post_pinboard_notes_save', 'pinboard_notes_save' );

function pinboard_notes_menu() {
	add_options_page( 'Pinboard Notes', 'Pinboard Notes', 'manage_options', 'pinboard-notes', 'pinboard_notes_page' );
}

function pinboard_notes_page() {
	$message = get_option( 'pinboard_notes_message', '' );
	$color   = get_option( 'pinboard_notes_color', '#ffcc00' );
	?>
	<div class="wrap">
		<h1>Pinboard Notes</h1>
		<?php if ( isset( $_GET['saved'] ) ) : ?>
			<div class="notice notice-success"><p>Saved.</p></div>
		<?php endif; ?>
		<form method="post" action="<?php echo admin_url( 'admin-post.php' ); ?>">
			<input type="hidden" name="action" value="pinboard_notes_save">
			<p><label>Message <input type="text" name="message" class="regular-text" value="<?php echo $message; ?>"></label></p>
			<p><label>Color <input type="text" name="color" value="<?php echo $color; ?>"></label></p>
			<p><button class="button button-primary">Save</button></p>
		</form>
	</div>
	<?php
}

function pinboard_notes_save() {
	update_option( 'pinboard_notes_message', $_POST['message'] );
	update_option( 'pinboard_notes_color', $_POST['color'] );
	wp_redirect( admin_url( 'options-general.php?page=pinboard-notes&saved=1' ) );
	exit;
}
