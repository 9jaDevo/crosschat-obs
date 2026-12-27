// SPDX-FileCopyrightText: 2026 Randy Northrup
// SPDX-License-Identifier: MIT
// Which link of a Live Producer comment names its writer, whose profile a link leads to, and what is left of the words. facebook.js reads the page.
globalThis.CrossChatFacebookComments = (() => {
  const { clean } = globalThis.CrossChatCommon;

  // The link with the commenter's name. Facebook marks each comment as an article whose links carry the comment's own
  // id; a viewer's comment starts with their picture, a link too (hidden from screen readers, no text), so the first
  // link with text is the name.
  const nameLink = (article) => [...article.querySelectorAll('a[href*="comment_id="]')].find((a) => clean(a.textContent)) || null;

  // Whose profile a link leads to: its number, or the name in its address. '' when it leads to none. Two people can have
  // the same display name, never the same profile.
  function profile(href) {
    let url;
    try { url = new URL(href, 'https://www.facebook.com/'); } catch (e) { return ''; }
    if (!/(^|\.)facebook\.com$/.test(url.hostname)) return '';
    if (/^\/profile\.php\/?$/i.test(url.pathname)) return url.searchParams.get('id') || '';
    const path = /^\/([\w.-]+)\/?$/.exec(url.pathname);
    return path ? path[1].toLowerCase() : '';
  }

  // The words of a comment, from the text around the links: without the "·" Facebook puts between the name and the
  // comment, and without its own "Posting…" under a fresh comment.
  const words = (raw) => clean(raw).replace(/^[·•]\s*/, '').replace(/\s*Posting(…|\.\.\.)$/i, '');

  return { nameLink, profile, words };
})();
