/* Library pages (Tracts, Articles, Charts): search, menus and sorting.
   Works on the cards already on the page. Without this script the full list still shows.

   Set up in the page's HTML:
     <form class="tract-tools" data-library="grid-id" data-noun="tracts" data-default-sort="az" hidden>
       <input type="search" name="q">
       <select name="lang" data-filter>    matches each card's data-lang
       <select name="sort">                az, za, new, old, part (series order)
     <ul id="grid-id"> <li data-title data-date data-search data-lang ...> ... </ul>
     <p class="tract-count">   <p class="tract-empty" hidden> ... <button class="tract-empty__clear">

   A menu with data-filter is filled from the cards, most common first
   (data-order="az" for A to Z). A card can have several values for one
   menu, separated by |, as data-topic="How to Be Saved|Sports" does.
   Choosing a series (a menu named "series") switches the sort to series order.
   The choices are kept in the address, so a filtered view can be shared.

   Built and maintained by From Gravel Hill Enterprises - https://fromgravelhill.ca/
*/
(function () {
	'use strict';

	Array.prototype.forEach.call(document.querySelectorAll('form[data-library]'), setUp);

	function setUp(form) {
		var grid = document.getElementById(form.getAttribute('data-library'));
		if (!grid) return;

		var noun = form.getAttribute('data-noun') || 'items';
		var defaultSort = form.getAttribute('data-default-sort') || 'az';
		var cards = Array.prototype.slice.call(grid.children);
		var total = cards.length;
		var q = form.querySelector('input[name="q"]');
		var sort = form.querySelector('select[name="sort"]');
		var filters = Array.prototype.slice.call(form.querySelectorAll('select[data-filter]'));
		var series = form.querySelector('select[name="series"]');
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

		var items = cards.map(function (card) {
			var values = {};
			filters.forEach(function (f) {
				values[f.name] = (card.getAttribute('data-' + f.name) || '').split('|').filter(Boolean);
			});
			return {
				el: card,
				text: normalize(card.getAttribute('data-search')),
				values: values,
				key: normalize(card.getAttribute('data-title')),
				date: card.getAttribute('data-date') || '',
				series: normalize(card.getAttribute('data-series')),
				part: parseFloat(card.getAttribute('data-part')) || 0
			};
		});

		// Fill each menu from the cards, most common first (blank values left out)
		filters.forEach(function (select) {
			var counts = {};
			items.forEach(function (it) {
				it.values[select.name].forEach(function (v) { counts[v] = (counts[v] || 0) + 1; });
			});
			var order = select.getAttribute('data-order') === 'az'
				? function (a, b) { return a.localeCompare(b); }
				: function (a, b) { return counts[b] - counts[a] || a.localeCompare(b); };
			Object.keys(counts).sort(order).forEach(function (value) {
				var opt = document.createElement('option');
				opt.value = value;
				opt.textContent = value + ' (' + counts[value] + ')';
				select.appendChild(opt);
			});
			// A menu with nothing to choose between isn't shown
			var field = select.closest('.tract-tools__field');
			if (field) field.hidden = Object.keys(counts).length < 2;
		});

		// Restore choices from the address
		var params = new URLSearchParams(window.location.search);
		function setSelect(select, value) {
			if (!select || !value) return;
			for (var i = 0; i < select.options.length; i++) {
				if (select.options[i].value === value) { select.value = value; return; }
			}
		}
		if (q) q.value = params.get('q') || '';
		filters.forEach(function (f) { setSelect(f, params.get(f.name)); });
		sort.value = defaultSort;
		setSelect(sort, params.get('sort'));

		function byTitle(a, b) { return a.key.localeCompare(b.key, undefined, { numeric: true }); }
		function compare(a, b) {
			switch (sort.value) {
				case 'za': return -byTitle(a, b);
				case 'new': return b.date.localeCompare(a.date) || byTitle(a, b);
				case 'old': return a.date.localeCompare(b.date) || byTitle(a, b);
				case 'part':
					return a.series.localeCompare(b.series) || a.part - b.part || a.date.localeCompare(b.date);
				default: return byTitle(a, b);
			}
		}

		var lastSort = null;

		function update() {
			var terms = normalize(q ? q.value : '').split(/\s+/).filter(Boolean);
			var shown = 0;

			items.forEach(function (it) {
				var ok = filters.every(function (f) { return !f.value || it.values[f.name].indexOf(f.value) !== -1; }) &&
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

			if (count) {
				count.textContent = shown === total
					? total + ' ' + noun
					: 'Showing ' + shown + ' of ' + total + ' ' + noun;
			}
			if (empty) empty.hidden = shown !== 0;

			// Keep the choices in the address so the view can be shared
			var p = new URLSearchParams();
			if (q && q.value.trim()) p.set('q', q.value.trim());
			filters.forEach(function (f) { if (f.value) p.set(f.name, f.value); });
			if (sort.value !== defaultSort) p.set('sort', sort.value);
			var qs = p.toString();
			history.replaceState(null, '', window.location.pathname + (qs ? '?' + qs : ''));
		}

		var timer = null;
		if (q) {
			q.addEventListener('input', function () {
				clearTimeout(timer);
				timer = setTimeout(update, 120);
			});
		}
		filters.forEach(function (f) { f.addEventListener('change', update); });
		sort.addEventListener('change', update);

		// Picking a series shows it in order; clearing it goes back to the usual order
		var hasPartSort = !!sort.querySelector('option[value="part"]');
		if (series && hasPartSort) {
			series.addEventListener('change', function () {
				if (series.value) sort.value = 'part';
				else if (sort.value === 'part') sort.value = defaultSort;
				update();
			});
		}

		form.addEventListener('submit', function (e) { e.preventDefault(); update(); });
		form.addEventListener('reset', function () {
			// Let the browser clear the fields first, then put the usual sort back
			setTimeout(function () { sort.value = defaultSort; update(); }, 0);
		});
		if (empty) {
			var clear = empty.querySelector('.tract-empty__clear');
			if (clear) {
				clear.addEventListener('click', function () {
					form.reset();
					if (q) q.focus();
				});
			}
		}

		form.hidden = false;
		update();
	}
})();
