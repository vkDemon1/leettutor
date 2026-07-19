// content.js — runs in an isolated world on leetcode.com/problems/* pages.
// Monaco's editor instance lives in the PAGE's JS context, not ours, so we
// inject a small page-context script (inject.js) to read it and relay the
// result back to us via a CustomEvent.

function extractViaInjectedScript() {
  return new Promise((resolve) => {
    const handler = (e) => {
      window.removeEventListener('LEETTUTOR_CODE_RESULT', handler);
      resolve(e.detail || null);
    };
    window.addEventListener('LEETTUTOR_CODE_RESULT', handler);

    const script = document.createElement('script');
    script.src = chrome.runtime.getURL('inject.js');
    script.onload = () => script.remove();
    (document.head || document.documentElement).appendChild(script);

    // Safety timeout — must exceed inject.js's own MAX_WAIT_MS (3s) so we
    // don't cut it off mid-poll and fall back to DOM-scraping prematurely.
    setTimeout(() => {
      window.removeEventListener('LEETTUTOR_CODE_RESULT', handler);
      resolve(null);
    }, 3500);
  });
}

// Fallback: scrape the visible DOM text of the editor. This only sees
// currently-rendered (virtualized) lines, so it's a last resort — Monaco
// only renders lines in the viewport, meaning long solutions may come back
// truncated. We warn about this in the returned payload.
function extractViaDomFallback() {
  const lineNodes = document.querySelectorAll('.view-line');
  if (!lineNodes.length) return null;
  const lines = Array.from(lineNodes).map(n => n.textContent.replace(/\u00A0/g, ' '));
  return { code: lines.join('\n'), truncatedFallback: true };
}

async function extractCode() {
  const result = await extractViaInjectedScript();
  if (result && result.code) return result;
  const fallback = extractViaDomFallback();
  return fallback || { code: '', error: 'Could not locate the code editor on this page.' };
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.action !== 'LEETTUTOR_EXTRACT') return;
  extractCode().then(sendResponse);
  return true; // keep the message channel open for the async response
});
