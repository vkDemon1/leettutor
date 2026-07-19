// background.js — MV3 service worker.
// LEETTUTOR_URL points at the hosted LeetTutor page. Change this if you
// fork the repo or run it locally (e.g. http://localhost:8000/).
const LEETTUTOR_URL = 'http://localhost:8000/';

function guessCallString(code) {
  const match = code.match(/def\s+([a-zA-Z_]\w*)\s*\(([^)]*)\)/);
  if (!match) return '';
  const fnName = match[1];
  const isClassMethod = /class\s+Solution/.test(code);
  const prefix = isClassMethod ? 'Solution().' : '';

  if (/ListNode/.test(code)) {
    return `${prefix}${fnName}(to_list_node([1, 2, 3, 4, 5]))`;
  }
  if (/TreeNode/.test(code)) {
    return `${prefix}${fnName}(to_tree_node([1, 2, 3, None, 4]))`;
  }
  return `${prefix}${fnName}(/* add your test inputs */)`;
}

function toBase64Unicode(str) {
  return btoa(unescape(encodeURIComponent(str)));
}

chrome.action.onClicked.addListener(async (tab) => {
  if (!tab.id || !tab.url || !tab.url.includes('leetcode.com/problems/')) {
    chrome.tabs.create({ url: LEETTUTOR_URL });
    return;
  }

  let result;
  try {
    result = await chrome.tabs.sendMessage(tab.id, { action: 'LEETTUTOR_EXTRACT' });
  } catch (err) {
    // Content script not injected (e.g. page loaded before install) —
    // open LeetTutor empty rather than failing silently.
    chrome.tabs.create({ url: LEETTUTOR_URL });
    return;
  }

  if (!result || !result.code) {
    chrome.tabs.create({ url: LEETTUTOR_URL });
    return;
  }

  const codeB64 = toBase64Unicode(result.code);
  const callString = guessCallString(result.code);
  const callB64 = callString ? toBase64Unicode(callString) : '';

  const url = `${LEETTUTOR_URL}?code=${encodeURIComponent(codeB64)}${callB64 ? `&call=${encodeURIComponent(callB64)}` : ''}`;
  chrome.tabs.create({ url });
});
