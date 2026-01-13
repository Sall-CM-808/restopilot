// sidenav transition-burger

function initSidenavBurger() {
  var sidenav = document.querySelector("aside");
  var sidenav_triggers = document.querySelectorAll("[sidenav-trigger]");
  var sidenav_close_button = document.querySelector("[sidenav-close]");

  if (!sidenav || !sidenav_triggers || sidenav_triggers.length === 0) {
    return;
  }

  function toggleSidenav(triggerEl) {
    if (sidenav_close_button) {
      sidenav_close_button.classList.toggle("hidden");
    }

    var isOpen = sidenav.classList.contains("translate-x-0");
    if (isOpen) {
      sidenav.classList.remove("translate-x-0");
      sidenav.classList.add("-translate-x-full");
      sidenav.classList.remove("shadow-soft-xl");
    } else {
      sidenav.classList.remove("-translate-x-full");
      sidenav.classList.add("translate-x-0");
      sidenav.classList.add("shadow-soft-xl");
    }

    var burger = triggerEl ? triggerEl.firstElementChild : null;
    if (burger) {
      var top_bread = burger.firstElementChild;
      var bottom_bread = burger.lastElementChild;
      if (top_bread) top_bread.classList.toggle("translate-x-[5px]");
      if (bottom_bread) bottom_bread.classList.toggle("translate-x-[5px]");
    }
  }

  sidenav_triggers.forEach(function (triggerEl) {
    triggerEl.addEventListener("click", function (e) {
      e.preventDefault();
      toggleSidenav(triggerEl);
    });
  });

  if (sidenav_close_button) {
    sidenav_close_button.addEventListener("click", function (e) {
      e.preventDefault();
      toggleSidenav(sidenav_triggers[0]);
    });
  }

  window.addEventListener("click", function (e) {
    var clickedTrigger = false;
    sidenav_triggers.forEach(function (triggerEl) {
      if (triggerEl.contains(e.target)) clickedTrigger = true;
    });

    if (!sidenav.contains(e.target) && !clickedTrigger) {
      if (sidenav.classList.contains("translate-x-0")) {
        toggleSidenav(sidenav_triggers[0]);
      }
    }
  });
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initSidenavBurger);
} else {
  initSidenavBurger();
}
