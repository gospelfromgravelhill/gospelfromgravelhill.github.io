---
layout: post
title: "John Bunyan - The Pilgrim’s Progress"
date: 2025-08-21 09:00:00
category: books
author: John Bunyan
book_pdf: books/John-Bunyan-Pilgrims-Progress-with-illustrations.pdf
book_pdf_label: Part 1 with illustrations (PDF)
book_files:
  - label: Part 2 (PDF)
    file: books/John-Bunyan-Pilgrims-Progress-Part-2.pdf
book_audio: true
---
{% include book.html %}

<section class="book-audio" aria-labelledby="book-audio-title">
<h2 id="book-audio-title">Audiobook</h2>

<p>Read by Joy Chan. Choose a chapter, then press play.</p>

<label for="trackList" class="book-audio__label">Chapter</label>
<select id="trackList">
  <optgroup label="Part One">
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-01.mp3">Author’s Apology for his Book - 00:11:27</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-02.mp3">The First Stage - 00:34:09</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-03.mp3">The Second Stage - 00:29:19</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-04.mp3">The Third Stage - 00:45:50</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-05.mp3">The Fourth Stage - 00:24:17</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-06.mp3">The Fifth Stage - 00:45:25</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-07.mp3">The Sixth Stage - 00:27:53</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-08.mp3">The Seventh Stage - 00:46:31</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-09.mp3">The Eighth Stage - 00:09:53</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-10.mp3">The Ninth Stage - 01:03:50</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-11.mp3">The Tenth Stage - 00:33:13</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-12.mp3">Conclusion of Part First - 00:01:52</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-13.mp3">The Author’s Way - 00:14:38</option>
  </optgroup>
  <optgroup label="Part Two">
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-14.mp3">Pilgrimage of Christiana and Her Children - 00:28:57</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-15.mp3">The First Stage - 00:19:30</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-16.mp3">The Second Stage - 00:36:36</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-17.mp3">The Third Stage - 00:22:40</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-18.mp3">The Fourth Stage - 00:43:14</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-19.mp3">The Fifth Stage - 00:25:40</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-20.mp3">The Sixth Stage (part 1) - 00:40:20</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-21.mp3">The Sixth Stage (part 2) - 00:43:37</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-22.mp3">The Seventh Stage - 00:25:09</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-23.mp3">The Eighth Stage - 00:56:56</option>
    <option value="{{ site.archive_url }}/books/Pilgrims-Progress/21171-24.mp3">Author’s Farewell - 00:00:57</option>
  </optgroup>
</select>

<audio id="audioPlayer" controls preload="none">
  <source id="audioSource" src="{{ site.archive_url }}/books/Pilgrims-Progress/21171-01.mp3" type="audio/mpeg">
  Your browser does not support the audio player. <a href="{{ site.archive_url }}/books/Pilgrims-Progress/21171-01.mp3">Open the first chapter</a>.
</audio>
</section>

<script>
  document.getElementById("trackList").addEventListener("change", function () {
    var player = document.getElementById("audioPlayer");
    document.getElementById("audioSource").src = this.value;
    player.load();
    player.play();
  });
</script>
