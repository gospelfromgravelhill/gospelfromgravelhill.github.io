---
layout: default
title: Contact Us
permalink: /contact/
description: "Send a question or a message to The Gospel from Gravel Hill."
---

<div id="contact">
  <h1 class="pageTitle">Contact Us</h1>

  <div class="contactContent">
    <p>Questions, requests for tracts, or a word of encouragement are always welcome. Fill in the form below or <a href="mailto:gospel@fromgravelhill.ca">email gospel@fromgravelhill.ca</a>.</p>
  </div>

  <form id="contact-form" class="contact-form" action="https://formspree.io/f/myzpygye" method="POST">
    <label for="name">Name</label>
    <input type="text" id="name" name="name" class="full-width" autocomplete="name" required>

    <label for="email">Email Address</label>
    <input type="email" id="email" name="email" class="full-width" autocomplete="email" required>

    <label for="message">Message</label>
    <textarea name="message" id="message" rows="8" class="full-width" required></textarea>

    <!-- Spam trap: people never see or fill this field -->
    <div class="contact-form__trap" aria-hidden="true">
      <label for="_gotcha">Leave this empty</label>
      <input type="text" id="_gotcha" name="_gotcha" tabindex="-1" autocomplete="off">
    </div>

    <input type="hidden" name="_subject" value="Message from gospel.fromgravelhill.ca">

    <button type="submit" class="button">Send</button>
    <p class="contact-form__status" role="status" aria-live="polite"></p>
  </form>

  <div id="contact-thanks" class="contact-thanks" hidden tabindex="-1">
    <h2>Thank you!</h2>
    <p>Your message has been sent. We'll reply to the email address you gave as soon as we can.</p>
    <p><a href="{{ '/' | relative_url }}">Return to the homepage</a></p>
  </div>

  <p class="contact-form__note">Messages are delivered by <a href="https://formspree.io/" rel="noopener">Formspree</a>.</p>
</div>

<script>
(function () {
  'use strict';

  var form = document.getElementById('contact-form');
  var thanks = document.getElementById('contact-thanks');
  if (!form || !window.fetch || !window.FormData) return; // without JavaScript the form still posts normally

  var status = form.querySelector('.contact-form__status');
  var button = form.querySelector('button[type="submit"]');

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    status.textContent = 'Sending…';
    button.disabled = true;

    fetch(form.action, {
      method: 'POST',
      body: new FormData(form),
      headers: { 'Accept': 'application/json' }
    })
      .then(function (response) {
        if (response.ok) {
          form.hidden = true;
          thanks.hidden = false;
          thanks.focus();
          return;
        }
        return response.json().then(function (data) {
          var msg = data && data.errors
            ? data.errors.map(function (e) { return e.message; }).join(' ')
            : 'Sorry, the message could not be sent.';
          throw new Error(msg);
        });
      })
      .catch(function (error) {
        status.textContent = (error && error.message ? error.message : 'Sorry, the message could not be sent.') +
          ' Please try again, or email gospel@fromgravelhill.ca.';
        button.disabled = false;
      });
  });
})();
</script>
