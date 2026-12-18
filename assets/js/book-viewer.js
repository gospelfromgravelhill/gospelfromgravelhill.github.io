/* Book page viewer for The Gospel from Gravel Hill.
   Replaces the old jQuery Lightbox. Works with the same markup already in the book posts:

     <a href="page001.jpg" data-lightbox="book" data-title="Page 1"><img ...></a>
     <a href="page002.jpg" data-lightbox="book" data-title="Page 2"></a>
     ...

   Click the cover (or a button with data-book-open="book") to open. Use the arrows, the keyboard (left/right, Esc) or swipe on a phone.
   Built and maintained by From Gravel Hill Enterprises - https://fromgravelhill.ca/
*/
(function () {
	'use strict';

	var links = Array.prototype.slice.call(document.querySelectorAll('a[data-lightbox]'));
	if (!links.length) return;

	// Group links by their data-lightbox name ("book")
	var groups = {};
	links.forEach(function (a) {
		var name = a.getAttribute('data-lightbox') || 'default';
		(groups[name] = groups[name] || []).push(a);
	});

	var viewer = null, img, caption, prevBtn, nextBtn, closeBtn, spinner;
	var current = [], index = 0, lastFocus = null, touchX = null;

	function build() {
		viewer = document.createElement('div');
		viewer.className = 'book-viewer';
		viewer.setAttribute('role', 'dialog');
		viewer.setAttribute('aria-modal', 'true');
		viewer.setAttribute('aria-label', 'Book pages');
		viewer.hidden = true;
		viewer.innerHTML =
			'<button type="button" class="book-viewer__close" aria-label="Close">&times;</button>' +
			'<button type="button" class="book-viewer__nav book-viewer__prev" aria-label="Previous page">&#8249;</button>' +
			'<figure class="book-viewer__figure">' +
				'<div class="book-viewer__spinner" aria-hidden="true"></div>' +
				'<img class="book-viewer__img" alt="">' +
				'<figcaption class="book-viewer__caption" aria-live="polite"></figcaption>' +
			'</figure>' +
			'<button type="button" class="book-viewer__nav book-viewer__next" aria-label="Next page">&#8250;</button>';
		document.body.appendChild(viewer);

		img = viewer.querySelector('.book-viewer__img');
		caption = viewer.querySelector('.book-viewer__caption');
		prevBtn = viewer.querySelector('.book-viewer__prev');
		nextBtn = viewer.querySelector('.book-viewer__next');
		closeBtn = viewer.querySelector('.book-viewer__close');
		spinner = viewer.querySelector('.book-viewer__spinner');

		prevBtn.addEventListener('click', function () { show(index - 1); });
		nextBtn.addEventListener('click', function () { show(index + 1); });
		closeBtn.addEventListener('click', close);

		// Click on the dark background closes
		viewer.addEventListener('click', function (e) {
			if (e.target === viewer) close();
		});

		img.addEventListener('load', function () { viewer.classList.remove('is-loading'); });
		img.addEventListener('error', function () {
			viewer.classList.remove('is-loading');
			caption.textContent = 'This page could not be loaded. Please try again.';
		});

		// Swipe left/right on phones
		viewer.addEventListener('touchstart', function (e) {
			touchX = e.changedTouches[0].clientX;
		}, { passive: true });
		viewer.addEventListener('touchend', function (e) {
			if (touchX === null) return;
			var dx = e.changedTouches[0].clientX - touchX;
			touchX = null;
			if (Math.abs(dx) > 50) show(dx < 0 ? index + 1 : index - 1);
		});

		document.addEventListener('keydown', function (e) {
			if (viewer.hidden) return;
			if (e.key === 'Escape') close();
			else if (e.key === 'ArrowLeft') show(index - 1);
			else if (e.key === 'ArrowRight') show(index + 1);
			else if (e.key === 'Tab') keepFocus(e);
		});
	}

	function keepFocus(e) {
		var items = [closeBtn, prevBtn, nextBtn].filter(function (b) { return !b.disabled; });
		var first = items[0], last = items[items.length - 1];
		if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
		else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
	}

	function show(i) {
		if (i < 0 || i >= current.length) return;
		index = i;
		var a = current[i];
		var title = a.getAttribute('data-title') || ('Page ' + (i + 1));

		viewer.classList.add('is-loading');
		img.src = a.getAttribute('href');
		img.alt = title;
		caption.textContent = title + ' of ' + current.length;
		prevBtn.disabled = i === 0;
		nextBtn.disabled = i === current.length - 1;

		// Load the next page in the background so turning pages feels quick
		if (i + 1 < current.length) {
			var next = new Image();
			next.src = current[i + 1].getAttribute('href');
		}
	}

	function open(group, i) {
		if (!viewer) build();
		current = group;
		lastFocus = document.activeElement;
		viewer.hidden = false;
		document.documentElement.classList.add('book-viewer-open');
		show(i);
		closeBtn.focus();
	}

	function close() {
		viewer.hidden = true;
		img.removeAttribute('src');
		document.documentElement.classList.remove('book-viewer-open');
		if (lastFocus && lastFocus.focus) lastFocus.focus();
	}

	Object.keys(groups).forEach(function (name) {
		var group = groups[name];
		group.forEach(function (a, i) {
			a.addEventListener('click', function (e) {
				e.preventDefault();
				open(group, i);
			});
		});
	});

	// "Read online" buttons (data-book-open="book") open that book at page 1.
	// They stay hidden until this script runs, so they never show without it.
	Array.prototype.forEach.call(document.querySelectorAll('[data-book-open]'), function (btn) {
		var group = groups[btn.getAttribute('data-book-open')];
		if (!group) return;
		btn.hidden = false;
		btn.addEventListener('click', function () { open(group, 0); });
	});
})();
