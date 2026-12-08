"use strict";

// PatentRadar front-end behaviour (progressive enhancement: the pages work without this file).
document.addEventListener("DOMContentLoaded", () => {
  // 1. Abstracts: collapse long ones to a preview and reveal their toggle buttons.
  for (const button of document.querySelectorAll(".abstract-toggle")) {
    const text = document.getElementById(button.getAttribute("aria-controls"));
    if (!text) continue;
    text.classList.add("is-clamped");
    button.hidden = false;
  }

  // One listener handles every card's button; each card keeps its own state in aria-expanded.
  document.addEventListener("click", (event) => {
    const button = event.target.closest(".abstract-toggle");
    if (!button) return;
    const text = document.getElementById(button.getAttribute("aria-controls"));
    const expanded = button.getAttribute("aria-expanded") === "true";
    text.classList.toggle("is-clamped", expanded);
    button.setAttribute("aria-expanded", String(!expanded));
    button.querySelector(".label").textContent = expanded ? "Show full abstract" : "Hide abstract";
  });

  // 2. Search form: leave fields that still have their default value out of the URL.
  const form = document.querySelector("form.search");
  if (!form) return;
  // Once the user edits a field the server rejected, drop its red highlight.
  form.addEventListener("input", (event) => {
    event.target.removeAttribute("aria-invalid");
    event.target.closest(".field--invalid")?.classList.remove("field--invalid");
    event.target.closest(".search-field--invalid")?.classList.remove("search-field--invalid");
  });

  const defaults = form.querySelectorAll("[data-default]");
  form.addEventListener("submit", () => {
    for (const field of defaults) {
      if (field.value.trim() === field.dataset.default) field.disabled = true;
    }
  });
  // Coming back with the browser's back button can restore the disabled fields; re-enable them.
  window.addEventListener("pageshow", () => {
    for (const field of defaults) field.disabled = false;
  });
});
