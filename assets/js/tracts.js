/* Gospel Tract Library: search, language and format menus, sorting.
   Works on the cards already on the page (_layouts/tract-library.html).
   Without this script the full list still shows, A to Z.
   Built and maintained by From Gravel Hill Enterprises - https://fromgravelhill.ca/
*/
(function () {
	'use strict';

	var grid = document.getElementById('tract-grid');
	var form = document.querySelector('.tract-tools');
	if (!grid || !form) return;

	var cards = Array.prototype.slice.call(grid.querySelectorAll('.tract-card'));
	var total = cards.length;
	var q = document.getElementById('tract-q');
	var lang = document.getElementById('tract-lang');
	var format = document.getElementById('tract-format');
	var sort = document.getElementById('tract-sort');
	var count = document.querySelector('.tract-count');
	var empty = document.querySelector('.tract-empty');

	// For searching: lower case, no accents, no apostrophes, other punctuation as spaces.
	// So "terremoto" finds "¡Terremoto!", "lanse" finds "L’Anse Amour", "john 3:16" finds "John 3:16".
	function normalize(text) {
		return (text || '')
			.toLowerCase()
			.normalize('NFD').replace(/[\u0300-\u036f]/g, '')
			.replace(/['\u2018\u2019\u02bc]/g, '')
			.replace(/[^\p{L}\p{N}]+/gu, ' ')
			.trim();
	}

	// For sorting: the same, so leading ¿ ¡ and quotes are ignored
	function sortKey(text) {
		return normalize(text);
	}

	var items = cards.map(function (card) {
		return {
			el: card,
			text: normalize(card.getAttribute('data-search')),
			lang: card.getAttribute('data-lang'),
			format: card.getAttribute('data-format'),
			key: sortKey(card.getAttribute('data-title')),
			date: card.getAttribute('data-date') || ''
		};
	});

	// Fill the menus from the tracts themselves, most common first
	function fillMenu(select, field) {
		var counts = {};
		items.forEach(function (it) { counts[it[field]] = (counts[it[field]] || 0) + 1; });
		Object.keys(counts)
			.sort(function (a, b) { return counts[b] - counts[a] || a.localeCompare(b); })
			.forEach(function (value) {
				var opt = document.createElement('option');
				opt.value = value;
				opt.textContent = value + ' (' + counts[value] + ')';
				select.appendChild(opt);
			});
	}
	fillMenu(lang, 'lang');
	fillMenu(format, 'format');

	// Restore choices from the address (?q=...&lang=...&format=...&sort=...)
	var params = new URLSearchParams(window.location.search);
	q.value = params.get('q') || '';
	function setSelect(select, value) {
		if (!value) return;
		for (var i = 0; i < select.options.length; i++) {
			if (select.options[i].value === value) { select.value = value; return; }
		}
	}
	setSelect(lang, params.get('lang'));
	setSelect(format, params.get('format'));
	setSelect(sort, params.get('sort'));

	function compare(a, b) {
		if (sort.value === 'new') return b.date.localeCompare(a.date) || a.key.localeCompare(b.key);
		var r = a.key.localeCompare(b.key);
		return sort.value === 'za' ? -r : r;
	}

	var lastSort = null;

	function update() {
		var terms = normalize(q.value).split(/\s+/).filter(Boolean);
		var shown = 0;

		items.forEach(function (it) {
			var ok = (!lang.value || it.lang === lang.value) &&
				(!format.value || it.format === format.value) &&
				terms.every(function (t) { return it.text.indexOf(t) !== -1; });
			it.el.hidden = !ok;
			if (ok) shown++;
		});

		if (sort.value !== lastSort) {
			var frag = document.createDocumentFragment();
			items.slice().sort(compare).forEach(function (it) { frag.appendChild(it.el); });
			grid.appendChild(frag);
			lastSort = sort.value;
		}

		count.textContent = shown === total
			? total + ' tracts'
			: 'Showing ' + shown + ' of ' + total + ' tracts';
		empty.hidden = shown !== 0;

		// Keep the choices in the address so the view can be shared
		var p = new URLSearchParams();
		if (q.value.trim()) p.set('q', q.value.trim());
		if (lang.value) p.set('lang', lang.value);
		if (format.value) p.set('format', format.value);
		if (sort.value !== 'az') p.set('sort', sort.value);
		var qs = p.toString();
		history.replaceState(null, '', window.location.pathname + (qs ? '?' + qs : ''));
	}

	var timer = null;
	q.addEventListener('input', function () {
		clearTimeout(timer);
		timer = setTimeout(update, 120);
	});
	lang.addEventListener('change', update);
	format.addEventListener('change', update);
	sort.addEventListener('change', update);

	form.addEventListener('submit', function (e) { e.preventDefault(); update(); });
	form.addEventListener('reset', function () {
		// Let the browser clear the fields first
		setTimeout(update, 0);
	});
	empty.querySelector('.tract-empty__clear').addEventListener('click', function () {
		form.reset();
		q.focus();
	});

	form.hidden = false;
	update();
})();
