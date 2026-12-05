(function () {
  var script = document.currentScript;
  var gtmId = script ? script.getAttribute("data-gtm-id") : "";
  var KEY = "bbu_analytics_consent";
  if (!gtmId) { return; }

  function read() {
    try { return window.localStorage.getItem(KEY); } catch (e) { return null; }
  }
  function write(value) {
    try { window.localStorage.setItem(KEY, value); } catch (e) { /* ignore */ }
  }
  function loadTagManager() {
    if (window.__gtmLoaded) { return; }
    window.__gtmLoaded = true;
    window.dataLayer = window.dataLayer || [];
    window.dataLayer.push({ "gtm.start": new Date().getTime(), event: "gtm.js" });
    var tag = document.createElement("script");
    tag.async = true;
    tag.src = "https://www.googletagmanager.com/gtm.js?id=" + encodeURIComponent(gtmId);
    document.head.appendChild(tag);
  }

  var banner = document.getElementById("consent-banner");
  function show() { if (banner) { banner.hidden = false; } }
  function hide() { if (banner) { banner.hidden = true; } }

  var choice = read();
  if (choice === "granted") {
    loadTagManager();
  } else if (choice !== "denied") {
    show();
  }

  var accept = document.getElementById("consent-accept");
  var decline = document.getElementById("consent-decline");
  if (accept) {
    accept.addEventListener("click", function () {
      write("granted");
      hide();
      loadTagManager();
    });
  }
  if (decline) {
    decline.addEventListener("click", function () {
      var wasGranted = read() === "granted";
      write("denied");
      hide();
      if (wasGranted) { window.location.reload(); }
    });
  }
  var reopen = document.getElementById("cookie-settings-link");
  if (reopen) {
    reopen.addEventListener("click", function (event) {
      event.preventDefault();
      show();
    });
  }
})();
