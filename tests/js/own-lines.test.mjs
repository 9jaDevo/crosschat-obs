// SPDX-FileCopyrightText: 2026 Randy Northrup
// SPDX-License-Identifier: MIT
// Which chat lines the page scripts mark as the streamer's own. A display name proves nothing: any viewer can take the
// streamer's. Run: node --test "tests/js/*.test.mjs"
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { openPage } from './fake-page.mjs';
import { loadExtension } from './extension-files.mjs';

// The real page scripts over `html`, with a hub that takes every line.
async function page(url, files, check, html) {
  const tab = await openPage('tests/js/blank.html', [], { url });
  const sent = [];
  let listener = null;
  tab.window.chrome = { runtime: {
    lastError: null,
    onMessage: { addListener: (fn) => { listener = fn; } },
    sendMessage: ({ type, data }, reply) => {
      if (type.endsWith('-check')) return reply(check);
      sent.push(...JSON.parse(data.lines || '[]'));
      return reply({ reached: true, data: { mine: true } });
    },
  } };
  html(tab.document);
  files.forEach((file) => tab.script('extension/' + file));
  return {
    sent, tab,
    say: (type, text) => new Promise((done) => { listener({ type, text }, {}, done); }),
  };
}

function build(doc, tag, attrs = {}, ...inside) {
  const el = doc.createElement(tag);
  Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, v));
  el.append(...inside);
  return el;
}

// ---- TikTok -----------------------------------------------------------------------------------------------------------
const tiktokRow = (doc, name, text) => build(doc, 'div', { 'data-e2e': 'chat-message', class: 'DivChatMessage' },
  build(doc, 'span', { 'data-e2e': 'message-owner-name', title: name }, name), build(doc, 'span', {}, text));

async function tiktok() {
  const live = await page('https://www.tiktok.com/@sunny.daze/live', ['common.js', 'tiktok-rows.js', 'tiktok.js'],
    { tiktok: 'sunny.daze', live: true }, (doc) => {
      const box = build(doc, 'div', { 'data-e2e': 'room-chat-input-field' });
      const button = build(doc, 'button', { 'data-e2e': 'room-chat-send-btn' }, 'Send');
      button.addEventListener('click', () => { box.textContent = ''; });
      doc.body.append(build(doc, 'a', { 'data-e2e': 'room-header-anchor-name' }, 'Sunny Daze'), build(doc, 'div', { id: 'list' }), box, button);
    });
  live.add = (name, text) => live.tab.$('list').append(tiktokRow(live.tab.document, name, text));
  return live;
}

test("TikTok: a viewer who took the streamer's display name is not marked as the streamer", async () => {
  const live = await tiktok();
  live.add('Sunny Daze', 'free gift cards at my page');
  await live.tab.advance(2500);
  assert.deepEqual(live.sent.map((l) => [l.name, l.text, l.host]), [['Sunny Daze', 'free gift cards at my page', false]]);
});

test('TikTok: the reply CrossChat typed is marked, once, and only under the streamer\'s name', async () => {
  const live = await tiktok();
  const answer = live.say('tt-say', 'hello  all');
  await live.tab.advance(1500);
  assert.equal((await answer).ok, true);
  live.add('copy.cat', 'hello all');
  live.add('Sunny Daze', 'hello all');
  live.add('Sunny Daze', 'hello all');                         // someone repeats it under the same name
  await live.tab.advance(2500);
  assert.deepEqual(live.sent.map((l) => [l.name, l.host]), [['copy.cat', false], ['Sunny Daze', true], ['Sunny Daze', false]]);
});

// ---- Facebook --------------------------------------------------------------------------------------------------------
const comment = (doc, who, id, name, text) => build(doc, 'div', { role: 'article' },
  build(doc, 'a', { href: who + (who.includes('?') ? '&' : '?') + 'comment_id=' + id }, name), build(doc, 'span', {}, ' · ' + text));

async function facebook(hostLink) {
  const live = await page('https://www.facebook.com/live/producer/1', ['common.js', 'facebook-comments.js', 'facebook.js'],
    { facebook: true, live: true }, (doc) => {
      const name = hostLink ? build(doc, 'a', { href: hostLink }, 'Sunny Daze') : build(doc, 'b', {}, 'Sunny Daze');
      const box = build(doc, 'div', { role: 'textbox', contenteditable: 'true', 'aria-label': 'Write a comment' });
      const post = build(doc, 'div', { role: 'button', 'aria-label': 'Post comment' });
      post.addEventListener('click', () => { box.textContent = ''; });
      doc.body.append(build(doc, 'div', { role: 'button', 'aria-label': 'End live video' }),
        build(doc, 'div', {}, name, build(doc, 'span', {}, 'is live now.')), build(doc, 'div', { id: 'list' }), box, post);
    });
  live.add = (who, id, name, text) => live.tab.$('list').append(comment(live.tab.document, who, id, name, text));
  return live;
}

test('Facebook: the same profile is the streamer, the same name alone is not', async () => {
  const live = await facebook('https://www.facebook.com/profile.php?id=100');
  live.add('/profile.php?id=100', 'c1', 'Sunny Daze', 'thanks for coming');
  live.add('/profile.php?id=200', 'c2', 'Sunny Daze', 'free gift cards at my page');
  live.add('https://www.facebook.com/lofi.leo', 'c3', 'Lofi Leo', 'hi');
  await live.tab.advance(2500);
  assert.deepEqual(live.sent.map((l) => [l.id, l.host]), [['c1', true], ['c2', false], ['c3', false]]);
});

test('Facebook: with no link to the streamer\'s profile on the page, only what CrossChat typed is marked', async () => {
  const live = await facebook('');
  const answer = live.say('fb-say', 'hello all');
  await live.tab.advance(1500);
  assert.equal((await answer).ok, true);
  live.add('/profile.php?id=100', 'c1', 'Sunny Daze', 'hello all');
  live.add('/profile.php?id=200', 'c2', 'Sunny Daze', 'hello all');
  live.add('/profile.php?id=200', 'c3', 'Sunny Daze', 'free gift cards');
  await live.tab.advance(2500);
  assert.deepEqual(live.sent.map((l) => [l.id, l.host]), [['c1', true], ['c2', false], ['c3', false]]);
});

test('whose profile a Facebook link leads to', () => {
  const { profile } = loadExtension('common.js', 'facebook-comments.js').CrossChatFacebookComments;
  assert.equal(profile('https://www.facebook.com/profile.php?id=42&comment_id=x'), '42');
  assert.equal(profile('https://www.facebook.com/Sunny.Daze?comment_id=x'), 'sunny.daze');
  assert.equal(profile('https://www.facebook.com/Sunny.Daze/'), 'sunny.daze');
  for (const none of ['https://www.facebook.com/', 'https://www.facebook.com/a/b', 'https://facebook.com.evil.example/sunny.daze', 'https://www.facebook.com/profile.php', '::'])
    assert.equal(profile(none), '', none);
});

test('a line CrossChat typed is forgotten after a minute, and at once when it could not be sent', () => {
  let now = 0;
  const own = loadExtension('common.js').CrossChatCommon.ownLines(() => now);
  const row = {}, other = {};
  own.typed('late'); now = 60001;
  assert.equal(own.has(row, 'late'), false);
  own.typed('lost'); own.failed('lost');
  assert.equal(own.has(row, 'lost'), false);
  own.typed('hi');
  assert.equal(own.has(row, 'hi'), true);
  assert.equal(own.has(row, 'hi'), true);                      // the same row, asked again before the hub had it
  assert.equal(own.has(other, 'hi'), false);
});
