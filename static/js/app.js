document.addEventListener("DOMContentLoaded", function () {
  var path = window.location.pathname;
  document.querySelectorAll(".navbar .nav-link").forEach(function (link) {
    if (link.getAttribute("href") === path) {
      link.classList.add("active");
    }
  });
});
