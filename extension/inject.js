// inject.js — runs in the PAGE's JS context (not the isolated content-script
// world), so it can see LeetCode's global `monaco` object directly. This
// gives an exact, untruncated read of the editor contents, unlike scraping
// the virtualized DOM (which only contains whatever lines are currently
// scrolled into view — the single biggest source of "the code I got was
// cut off" reports, since a solution longer than one screenful would only
// partially exist in the DOM at any given scroll position).
(function () {
  const MAX_WAIT_MS = 3000;
  const POLL_INTERVAL_MS = 100;
  let waited = 0;

  function tryExtract() {
    try {
      if (window.monaco && window.monaco.editor) {
        const models = window.monaco.editor.getModels();
        if (models && models.length > 0) {
          // LeetCode usually has exactly one active model; if there are
          // several (e.g. multiple open tabs), take the longest — it's
          // almost always the real solution rather than a scratch buffer.
          const code = models.map(m => m.getValue()).sort((a, b) => b.length - a.length)[0] || '';
          window.dispatchEvent(new CustomEvent('LEETTUTOR_CODE_RESULT', {
            detail: { code, truncatedFallback: false }
          }));
          return true;
        }
      }
    } catch (err) {
      window.dispatchEvent(new CustomEvent('LEETTUTOR_CODE_RESULT', {
        detail: { code: '', error: String(err) }
      }));
      return true;
    }
    return false;
  }

  function poll() {
    if (tryExtract()) return;
    waited += POLL_INTERVAL_MS;
    if (waited >= MAX_WAIT_MS) {
      // Give up cleanly so content.js's DOM-scraping fallback can try —
      // that fallback is worse (only sees currently-rendered lines) but
      // still better than nothing.
      window.dispatchEvent(new CustomEvent('LEETTUTOR_CODE_RESULT', {
        detail: { code: '', error: 'window.monaco was not available after 3s' }
      }));
      return;
    }
    setTimeout(poll, POLL_INTERVAL_MS);
  }

  poll();
})();
