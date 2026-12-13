<?php
class Test_Enqueue extends WP_UnitTestCase {
	public function test_nothing_without_table() {
		$this->assertFalse( wp_script_is( 'table-tidy' ) );
	}
}
