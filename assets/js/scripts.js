/* The Gospel from Gravel Hill - site scripts (no jQuery needed).
   - Mobile menu button
   - Light/Dark switch in the footer
   Built and maintained by From Gravel Hill Enterprises - https://fromgravelhill.ca/
*/
(function () {
	'use strict';

	/* ---------- Mobile menu ---------- */
	var toggle = document.querySelector('.nav-toggle');
	var nav = document.getElementById('site-nav');

	function setMenu(open) {
		if (!toggle || !nav) return;
		nav.classList.toggle('opened', open);
		toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
		toggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
	}

	if (toggle && nav) {
		toggle.addEventListener('click', function () {
			setMenu(!nav.classList.contains('opened'));
		});

		// Close with Escape, or when tapping outside the menu
		document.addEventListener('keydown', function (e) {
			if (e.key === 'Escape' && nav.classList.contains('opened')) {
				setMenu(false);
				toggle.focus();
			}
		});
		document.addEventListener('click', function (e) {
			if (nav.classList.contains('opened') && !nav.contains(e.target) && !toggle.contains(e.target)) {
				setMenu(false);
			}
		});

		// Reset when the window grows to desktop width
		if (window.matchMedia) {
			var wide = window.matchMedia('(min-width: 800px)');
			var onChange = function () { if (wide.matches) setMenu(false); };
			if (wide.addEventListener) wide.addEventListener('change', onChange);
			else if (wide.addListener) wide.addListener(onChange);
		}
	}

	/* ---------- Light / Dark switch ---------- */
	// The starting theme is set in <head> (see _includes/head.html) so the page never flashes.
	var KEY = 'site-theme';
	var html = document.documentElement;
	var sw = document.getElementById('modeSwitch');

	if (sw) {
		sw.checked = html.getAttribute('data-theme') === 'dark';
		sw.addEventListener('change', function () {
			var theme = sw.checked ? 'dark' : 'light';
			html.setAttribute('data-theme', theme);
			try { localStorage.setItem(KEY, theme); } catch (e) {}
		});
	}
})();
