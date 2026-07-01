// Temporary compatibility loader for cached pages.
// Remove only after production telemetry records negligible requests for 30 days.
(function loadCanonicalEcomomAPI() {
  'use strict';

  if (window.ecomomAPI) {
    window.alpineAPI = window.ecomomAPI;
    return;
  }

  if (window.__ECOMOM_API_LOADING__) return;
  window.__ECOMOM_API_LOADING__ = true;

  const current = document.currentScript;
  const query = current && current.src.includes('?')
    ? current.src.slice(current.src.indexOf('?'))
    : '';
  const canonicalURL = `/static/js/ecomom-api.js${query}`;

  if (document.readyState === 'loading') {
    document.write(`<script src="${canonicalURL}"><\/script>`);
    return;
  }

  const script = document.createElement('script');
  script.src = canonicalURL;
  script.async = false;
  script.onload = () => {
    window.alpineAPI = window.ecomomAPI;
  };
  script.onerror = () => {
    window.__ECOMOM_API_LOADING__ = false;
    console.error('Ecomom API compatibility loader could not load the canonical asset');
  };
  document.head.appendChild(script);
})();
