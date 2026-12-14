/**
 * Price History Tracker - Global UI interactions
 * Handles dark mode persistence, mobile menu, flash dismissal, and demo login helper.
 */

(function () {
  "use strict";

  // 1. Dark Mode Toggle
  var themeToggle = document.getElementById("themeToggle");
  if (themeToggle) {
    themeToggle.addEventListener("click", function () {
      var root = document.documentElement;
      var current = root.getAttribute("data-theme") === "dark" ? "dark" : "light";
      var next = current === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try {
        localStorage.setItem("pht-theme", next);
      } catch (e) {}
      window.dispatchEvent(new CustomEvent("pht:themechange", { detail: { theme: next } }));
    });
  }

  // 2. Mobile Navigation Toggle
  var navToggle = document.getElementById("navToggle");
  var mainNav = document.getElementById("mainNav");
  if (navToggle && mainNav) {
    navToggle.addEventListener("click", function () {
      var isOpen = mainNav.classList.toggle("open");
      navToggle.setAttribute("aria-expanded", String(isOpen));
    });
  }

  // 3. Dismiss Flash Messages
  var closeBtns = document.querySelectorAll(".flash-close");
  closeBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var alertEl = btn.closest(".flash-alert");
      if (alertEl) {
        alertEl.remove();
      }
    });
  });

  // 4. Demo Login Quick-Fill Helper
  var fillDemoBtn = document.getElementById("fillDemoBtn");
  if (fillDemoBtn) {
    fillDemoBtn.addEventListener("click", function () {
      var emailInput = document.getElementById("email");
      var passInput = document.getElementById("password");
      if (emailInput && passInput) {
        emailInput.value = "demo@pricetracker.in";
        passInput.value = "Demo@123";
      }
    });
  }
})();
