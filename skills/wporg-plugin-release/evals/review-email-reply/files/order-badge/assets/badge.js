/* Fires one confetti burst the first time a badge scrolls into view. */
( function () {
	var badges = document.querySelectorAll( '.order-badge' );
	if ( ! badges.length || typeof window.confetti !== 'function' ) {
		return;
	}
	var observer = new IntersectionObserver( function ( entries ) {
		entries.forEach( function ( entry ) {
			if ( entry.isIntersecting ) {
				var r = entry.target.getBoundingClientRect();
				window.confetti( { particleCount: 40, spread: 50, origin: { x: ( r.left + r.width / 2 ) / window.innerWidth, y: r.top / window.innerHeight } } );
				observer.unobserve( entry.target );
			}
		} );
	} );
	badges.forEach( function ( b ) { observer.observe( b ); } );
} )();
