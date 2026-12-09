---
layout: default
title: Audio
permalink: /audio/
description: "Gospel and ministry messages, listed by speaker and by conference year."
---

<header class="post-header">
  <h1 class="post-title">Audio</h1>
</header>

<p class="section-intro">Gospel and ministry messages, listed by speaker and by conference year.</p>

{%- comment -%}
  Every post with "category: audio" is listed here on one page.
  Posts whose title contains "Conference Audio" go under Conferences (newest year first);
  all others go under Speakers (A to Z).
{%- endcomment -%}
{%- assign audio_posts = site.categories.audio | sort: "title" -%}

<nav class="audio-jump" aria-label="Jump to">
  <a href="#speakers">Speakers</a> · <a href="#conferences">Conferences</a>
</nav>

<div class="audio-columns">

<section class="audio-group" id="speakers" aria-labelledby="speakers-title">
  <h2 id="speakers-title">Speakers</h2>
  <ul class="post-list audio-list">
    {%- for item in audio_posts -%}
      {%- unless item.title contains "Conference Audio" %}
    <li><a href="{{ item.url | relative_url }}">{{ item.title }}</a></li>
      {%- endunless -%}
    {%- endfor %}
  </ul>
</section>

<section class="audio-group" id="conferences" aria-labelledby="conferences-title">
  <h2 id="conferences-title">Conferences</h2>
  <ul class="post-list audio-list">
    {%- assign newest_first = audio_posts | reverse -%}
    {%- for item in newest_first -%}
      {%- if item.title contains "Conference Audio" %}
    <li><a href="{{ item.url | relative_url }}">{{ item.title }}</a></li>
      {%- endif -%}
    {%- endfor %}
  </ul>
</section>

</div>
