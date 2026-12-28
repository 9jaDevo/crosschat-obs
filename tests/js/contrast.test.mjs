// SPDX-FileCopyrightText: 2026 Randy Northrup
// SPDX-License-Identifier: MIT
// The chat window's text can be read on its backgrounds: at least 4.5:1, WCAG 2.2's level AA. Run: node --test tests/js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';

const { contrast, readable } = createRequire(import.meta.url)('../../hub/web/app.js');
const css = readFileSync(new URL('../../hub/web/app.css', import.meta.url), 'utf8');
const hub = readFileSync(new URL('../../hub/hub.py', import.meta.url), 'utf8');

const colors = (selector) => {
  const block = css.split(selector + ' { --bg')[1].split('}')[0].replace(/^/, '--bg');
  return Object.fromEntries([...block.matchAll(/--([a-z-]+): (#[0-9a-f]{6}|linear-gradient\([^)]*\))/g)].map(([, name, value]) => [name, value]));
};
const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
const THEMES = { dark: colors('\n:root'), light: colors(':root[data-theme="light"]') };
const PLATFORMS = ['twitch', 'youtube', 'kick', 'x', 'facebook', 'tiktok', 'instagram', 'rumble'];
const TEXT = ['text', 'strong', 'muted', 'hint', 'accent-hi', 'warn', 'alert', 'ok'];
const GROUNDS = ['bg', 'panel', 'raised', 'foot'];

const low = (pairs) => pairs.map(([name, a, b]) => [name, contrast(rgb(a), rgb(b))]).filter(([, ratio]) => ratio < 4.5)
  .map(([name, ratio]) => name + ': ' + ratio.toFixed(2));

test('a light theme chosen and a light system look the same', () => {
  assert.deepEqual(colors(':root:not([data-theme])'), THEMES.light);
});

for (const [theme, c] of Object.entries(THEMES)) {
  test('text stands out from every background, ' + theme, () => {
    assert.deepEqual(low([...TEXT, ...PLATFORMS].flatMap((name) => GROUNDS.map((ground) => [name + ' on ' + ground, c[name], c[ground]]))), []);
    assert.deepEqual(low([['white on a button', '#ffffff', c.fill], ['white on a red button', '#ffffff', c.live], ['the state when off', c.text, c.line],
      ...PLATFORMS.map((p) => ['the tag of ' + p, c['tag-ink'], c[p]])]), []);
  });
  test('any name color a viewer picks can be read, ' + theme, () => {
    for (let n = 0; n < 0x1000; n += 7) {
      const picked = '#' + [...n.toString(16).padStart(3, '0')].map((digit) => digit + digit).join('');
      const shown = readable(picked, theme === 'light').match(/\d+/g).map(Number);
      GROUNDS.forEach((ground) => assert.ok(contrast(shown, rgb(c[ground])) >= 4.5, picked + ' on ' + ground));
    }
  });
}

test('the pairing page\'s button can be read', () => {
  const [, ground, ink] = /button\{[^}]*background:(#[0-9a-f]{6});color:(#[0-9a-f]{3,6})/.exec(hub);
  assert.ok(contrast(rgb(ink.length === 4 ? '#ffffff' : ink), rgb(ground)) >= 4.5);
});
