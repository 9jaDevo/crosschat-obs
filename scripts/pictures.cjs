// SPDX-FileCopyrightText: 2026 Randy Northrup
// SPDX-License-Identifier: MIT
// Takes the documents' pictures of CrossChat's own pages again, so they show the pages as they are now:
//
//   node scripts/pictures.cjs [name ...]        all of them, or only those whose name contains one of the words
//
// Needs Playwright (PLAYWRIGHT is its folder if it isn't installed here) and the Python that runs CrossChat (PYTHON).
// It starts a demo hub of its own on port 4497 (or PORT) with made-up settings and history in a temporary folder, and feeds the
// pages a made-up stream: nobody's real chat, accounts, network or settings can get into a picture.
'use strict';
const { spawn } = require('child_process');
const fs = require('fs'), os = require('os'), path = require('path');
const { chromium } = require(process.env.PLAYWRIGHT || 'playwright');

const ROOT = path.join(__dirname, '..'), OUT = path.join(ROOT, 'assets', 'screenshots'), STORE = path.join(ROOT, 'assets', 'webstore');
const PORT = Number(process.env.PORT) || 4497, HUB = 'http://127.0.0.1:' + PORT, HOME = fs.mkdtempSync(path.join(os.tmpdir(), 'crosschat-pictures-'));
const NOW = new Date(2026, 11, 27, 19, 42, 10).getTime();          // every picture is taken at 7:42 PM
const VERSION = /^VERSION = "(.+)"/m.exec(fs.readFileSync(path.join(ROOT, 'hub', 'hub.py'), 'utf8'))[1];
const only = process.argv.slice(2);

// ---- the made-up stream ------------------------------------------------------------------------------------------------
const PREFIX = { twitch: 'tw', youtube: 'yt', kick: 'kk', x: 'x', tiktok: 'tt', facebook: 'fb', instagram: 'ig', rumble: 'rm' };
let made = 0;
function msg(p, name, text, more = {}, ago = 0) {
  const raw = 'pic' + (++made);
  return { type: 'msg', id: PREFIX[p] + '-' + raw, mid: raw, t: NOW - ago * 1000, p, name, text, color: '', badges: [], kind: 'chat',
           uid: 'u-' + name.toLowerCase().replace(/\W/g, ''), first: '', question: /\?\s*$/.test(text), ...more };
}
const LINES = ['this overlay looks so clean', 'hello from Lisbon 👋', 'the audio sounds great', 'gg that was close', 'can you explain that last part again?', 'love the theme',
  'chat is moving fast today', 'what are we building today?', 'huge fan of the new layout', 'that boss fight 😂', 'is this open source?', 'good luck on the next run',
  'made it on time today', 'how do replies reach every platform?', 'drop the settings pls 🙏', 'watching with my sister', 'the raid was wild', 'best part of my Friday'];
const PEOPLE = [['twitch', 'pixel_pirate'], ['youtube', 'Maya Chen'], ['kick', 'turbo_kat'], ['x', 'Dev Daily'], ['tiktok', 'lofi.leo'], ['twitch', 'nightowl_42'],
  ['facebook', 'Ines Moreau'], ['rumble', 'GrizzlyGrant'], ['youtube', 'Sam Ortiz'], ['instagram', 'noor.studio'], ['twitch', 'quietstorm']];
const alert = (p, name, kind, amount, system, text = '', ago = 0) =>
  msg(p, name, text, { kind: 'event', alert: kind, amount, system, question: false }, ago);
const CHAT = () => {
  made = 0;
  return [
    msg('twitch', 'pixel_pirate', 'evening everyone 👋', { color: '#ff7f50' }, 230),
    msg('youtube', 'Maya Chen', 'this overlay looks so clean', { badges: ['member'] }, 205),
    msg('kick', 'turbo_kat', 'back from lunch, what did I miss?', { color: '#53fc18' }, 180),
    msg('x', 'Dev Daily', 'found this from the announcement, hello', { handle: 'devdaily', first: 'stream' }, 160),
    msg('tiktok', 'lofi.leo', 'the audio sounds great', {}, 142),
    msg('twitch', 'nightowl_42', 'be kind in here please', { color: '#1e90ff', badges: ['moderator'] }, 120),
    msg('facebook', 'Ines Moreau', 'watching from Lyon tonight', {}, 101),
    alert('twitch', 'kiwi_codes', 'resub', '7', 'kiwi_codes subscribed for 7 months', 'still here', 84),
    msg('rumble', 'GrizzlyGrant', 'love the theme', { badges: ['premium'] }, 66),
    msg('youtube', 'Sam Ortiz', 'does it work with Kick too?', {}, 48),
    msg('instagram', 'noor.studio', 'so cozy 😍', {}, 33),
    msg('twitch', 'quietstorm', 'which font is that?', { color: '#00ced1', badges: ['subscriber'] }, 15),
  ];
};
const COUNTS = { twitch: 131, youtube: 345, kick: 47, x: 85, tiktok: 263, facebook: 58, instagram: 94, rumble: 36 };
const total = (counts) => Object.values(counts).reduce((a, b) => a + b, 0);
const QUICK = ['Welcome in! 👋', 'Thanks for the follow!', 'Good question, one sec', 'GG', '❤️', 'Be right back, 2 minutes'];
const HEALTH = Object.fromEntries(Object.keys(COUNTS).map((p, i) =>
  [p, { since: NOW - (i + 3) * 754000, last: NOW - (i * 4 + 3) * 1000, reconnects: p === 'kick' ? 1 : 0 }]));
const BASE = {
  status: { status: Object.fromEntries(Object.keys(COUNTS).map((p) => [p, 'on'])), live: true, yt: '', health: HEALTH },
  viewers: { counts: COUNTS, total: total(COUNTS) }, feature: { msg: null }, starred: { ids: [] }, quick: { replies: QUICK },
  twitch_auth: { state: 'on', login: 'yourname' }, kick_auth: { state: 'on', login: 'yourname' }, rumble_auth: { state: 'on' },
  discord_auth: { state: 'on', name: 'stream-chat', live: true, featured: true, chat: false }, emotes: { emotes: {} },
  tts: { settings: { enabled: true, read: 'questions', command: '!tts', names: true, max_chars: 200, skip_links: true, platforms: 'all', voice: '', rate: 1, volume: 0.8 } },
  filters: { settings: { words: ['buy followers', 'free robux'], users: ['spam_central'], hide_commands: true, bots: true, joins: false } },
  devices: { devices: [] }, companion: { tailscale: false, address: '', listening: false, why: '' },
  update: { check: false, version: '', url: '' }, executor: { present: true },
};
// The events a page gets when it connects. change: parts of BASE to replace; chat: the messages.
const feed = (change = {}, chat = CHAT()) => [...chat, ...Object.entries({ ...BASE, ...change }).map(([type, body]) => ({ type, ...body }))];

const SETTINGS = { twitch: 'yourname', youtube: '@yourname', kick: 'yourname', tiktok: 'yourname', facebook: true, instagram: true, broadcaster: 'auto',
                   'x.enabled': true, 'x.auto_go_live': true, 'x.title': 'Live now: building an overlay', 'x.title_file': '', 'x.source': 'OBS' };
const CARD = {
  ok: true, p: 'twitch', name: 'quietstorm', handle: '', uid: 'u-quietstorm', color: '#00ced1', badges: ['subscriber'], count: 4, first_seen: NOW - 3400000,
  first_ever: false, history: true, truncated: false, past_streams: 6,
  stream: ['which font is that?', 'the new layout is so much easier to read', 'gg that was close', 'made it on time today'].map((text, i) =>
    ({ id: 'c' + i, t: NOW - 15000 - i * 870000, p: 'twitch', name: 'quietstorm', text, kind: 'chat' })),
  past: ['good night all', 'what mic is that?', 'love these late streams'].map((text, i) =>
    ({ id: 'p' + i, t: NOW - (i + 2) * 86400000, p: 'twitch', name: 'quietstorm', text, kind: 'chat', stream: '2026-12-2' + (5 - i) + '_1900' })),
};

// ---- the hub and the browser ---------------------------------------------------------------------------------------------
function madeUpHistory() {
  const logs = path.join(HOME, 'logs');
  fs.mkdirSync(logs, { recursive: true });
  [['2026-12-20_1900', 7, 1240], ['2026-12-22_1930', 5, 903], ['2026-12-26_1905', 1, 1572]].forEach(([name, days, count]) => {
    const start = NOW - days * 86400000 - 2230000, lines = [];
    for (let i = 0; i < count; i++) lines.push({ ...msg(...PEOPLE[i * 7 % PEOPLE.length], LINES[i * 5 % LINES.length]), t: start + i * 6500 });
    fs.writeFileSync(path.join(logs, name + '.jsonl'), lines.map((m) => JSON.stringify(m)).join('\n') + '\n');
  });
}

async function hub() {
  fs.writeFileSync(path.join(HOME, 'config.json'), JSON.stringify({ port: PORT, emotes: { '7tv': false, bttv: false, ffz: false } }));
  madeUpHistory();
  const child = spawn(process.env.PYTHON || 'python', [path.join(ROOT, 'hub', 'hub.py'), '--demo', '--port', String(PORT), '--no-window', '--quiet',
    '--config', path.join(HOME, 'config.json')], { stdio: 'ignore' });
  for (let i = 0; i < 80; i++) {
    if (await fetch(HUB + '/version').then((r) => r.ok, () => false)) return child;
    await new Promise((done) => setTimeout(done, 250));
  }
  child.kill();
  throw new Error('the demo hub did not start');
}

const json = (body) => ({ status: 200, contentType: 'application/json', body: JSON.stringify(body) });
let browser;
// A page whose live feed is the made-up stream. who: what /whoami says beyond the usual.
async function open(where, { width, height, scale = 2, events = feed(), dark = true, who = {}, phone = false, settings = SETTINGS } = {}) {
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: scale, colorScheme: dark ? 'dark' : 'light', locale: 'en-US',
    isMobile: phone, hasTouch: phone, reducedMotion: 'reduce' });
  const page = await context.newPage();
  await page.clock.setFixedTime(NOW);
  await page.addInitScript(([list, light]) => {
    window.EventSource = class {
      constructor() {
        window.madeUpFeed = this;
        setTimeout(() => { if (this.onopen) this.onopen({}); list.forEach((m) => this.say(m)); }, 30);
      }
      say(m) { if (this.onmessage) this.onmessage({ data: JSON.stringify(m) }); }
      addEventListener() { /* the pages use the on… ones */ }
      close() { /* it never ends */ }
    };
    try { localStorage.setItem('theme', light ? 'light' : 'dark'); } catch (e) { /* no storage */ }
    document.addEventListener('DOMContentLoaded', () => { document.documentElement.dataset.crosschat = '99'; });    // the extension is here
  }, [events, !dark]);
  await page.route(HUB + '/whoami', (r) => r.fulfill(json({ remote: false, device: null, version: VERSION, lan_url: 'http://192.168.1.20:4467/', app: 'obs', ...who })));
  await page.route(HUB + '/viewer?*', (r) => r.fulfill(json(CARD)));
  await page.route(HUB + '/config/editable', async (r) => {
    const real = await (await r.fetch()).json();
    return r.fulfill(json({ ...real, settings: { ...real.settings, ...settings }, first_run: false }));
  });
  await page.goto(HUB + where);
  await page.waitForTimeout(500);
  return page;
}
const say = (page, m) => page.evaluate((e) => window.madeUpFeed.say(e), m);
const WINDOW = { width: 460, height: 940 };
async function section(page, id, block = 'start') {
  if (!await page.evaluate(() => document.getElementById('settings').open)) await page.click('#gear');
  await page.waitForTimeout(250);
  await page.evaluate(([what, how]) => {
    document.activeElement.blur();
    document.getElementById(what).scrollIntoView({ block: how });
  }, [id, block]);
  await page.waitForTimeout(150);
}

// ---- the pictures --------------------------------------------------------------------------------------------------------
// A widget as viewers see it, over a made-up evening scene. says: what the hub sends it once it is there.
async function widget(name, [width, height], says) {
  const page = await open('/overlay/' + name, { width, height, events: [{ type: 'status', ...BASE.status }] });
  await page.addStyleTag({ content: 'html{background:radial-gradient(120% 160% at 85% 110%,#5b3a4e 0,transparent 55%),radial-gradient(110% 150% at 10% -10%,#1f4c5c 0,transparent 60%),#101b2b!important}' });
  for (const m of says) await say(page, { ...m, t: NOW });
  await page.waitForTimeout(700);
  return page;
}
const ALERT = [800, 150];
const PICTURES = {
  'featured': () => widget('featured', [900, 170], [{ type: 'feature', msg: msg('youtube', 'Sam Ortiz', 'can you explain that last part again?') }]),
  'viewers': () => widget('viewers', [600, 120], [{ type: 'viewers', ...BASE.viewers }]),
  'alert-sub': () => widget('alerts', ALERT, [alert('twitch', 'kiwi_codes', 'sub', '', 'kiwi_codes subscribed')]),
  'alert-raid': () => widget('alerts', ALERT, [alert('twitch', 'raid_leader', 'raid', '37', '37 raiders from raid_leader have joined!')]),
  'alert-superchat': () => widget('alerts', ALERT, [alert('youtube', 'Sam Ortiz', 'superchat', '$5.00', 'Super Chat $5.00', 'Keep it up!')]),
  'alert-cheer': () => widget('alerts', ALERT, [alert('twitch', 'bitbucket', 'cheer', '500 bits', 'bitbucket cheered 500 bits', 'great stream')]),
  'chat-dark': () => open('/', WINDOW),
  'chat-light': () => open('/', { ...WINDOW, dark: false }),
  'chat-alerts': () => open('/', { ...WINDOW, events: feed({}, [
    alert('twitch', 'kiwi_codes', 'resub', '7', 'kiwi_codes subscribed for 7 months', 'still here', 300),
    msg('youtube', 'Maya Chen', 'congrats!!', { badges: ['member'] }, 280),
    alert('youtube', 'Rafael Gomes', 'superchat', '$5.00', 'Rafael Gomes sent $5.00', 'keep it up', 250),
    alert('twitch', 'AriaPlays', 'raid', '42', 'AriaPlays is raiding with 42 viewers', '', 200),
    msg('twitch', 'pixel_pirate', 'welcome raiders 🎉', { color: '#ff7f50' }, 190),
    alert('tiktok', 'sunny.daze', 'gift', 'Rose ×5', 'sunny.daze sent Rose ×5', '', 150),
    alert('kick', 'glitchfox', 'sub', '', 'glitchfox subscribed', '', 120),
    alert('rumble', 'mapleleaf_mo', 'superchat', '$10', 'mapleleaf_mo sent a $10 Rant', 'great show tonight', 80),
    alert('twitch', 'bitbucket', 'cheer', '500 bits', 'bitbucket cheered 500 bits', 'great stream', 40),
    msg('x', 'Lena Park', 'huge fan of the new layout', { handle: 'lenapark' }, 12),
  ]) }),
  'chat-questions': async () => { const page = await open('/', WINDOW); await page.click('#view-questions'); return page; },
  'chat-reply': async () => {
    const events = feed(), asked = events.find((m) => m.name === 'Sam Ortiz');
    events.push({ type: 'feature', msg: asked });
    const page = await open('/', { ...WINDOW, events });
    await page.locator('.m', { hasText: 'does it work with Kick too?' }).first().hover();
    await page.locator('.m', { hasText: 'does it work with Kick too?' }).first().locator('.re').click();
    await page.fill('#say', 'It does: chat, replies and moderation.');
    await page.mouse.move(3, 3);
    return page;
  },
  'chat-mod': async () => {
    const page = await open('/', WINDOW);
    await page.locator('.m', { hasText: 'which font is that?' }).first().click({ button: 'right' });
    await page.waitForTimeout(250);
    return page;
  },
  'chat-quick': async () => { const page = await open('/', WINDOW); await page.click('#quick button[aria-haspopup], #quick .edit, #quick button:last-child'); await page.waitForTimeout(250); return page; },
  'chat-history-list': async () => {
    const page = await open('/', WINDOW);
    await section(page, 'history-section');
    await page.click('#history-open'); await page.waitForSelector('#logs li');
    return page;
  },
  'viewer-card': async () => {
    const page = await open('/', WINDOW);
    await page.locator('.m', { hasText: 'which font is that?' }).first().getByText('quietstorm').click();
    await page.waitForTimeout(400);
    return page;
  },
  'chat-history': async () => {
    const page = await open('/', WINDOW);
    await section(page, 'history-section');
    await page.click('#history-open'); await page.waitForSelector('#logs li');
    await page.locator('#logs li button, #logs li').first().click(); await page.waitForSelector('#log-lines li');
    await page.waitForTimeout(400);
    return page;
  },
  'chat-settings': async () => { const page = await open('/', WINDOW); await section(page, 'channels-section'); return page; },
  'settings-channels': async () => { const page = await open('/', WINDOW); await section(page, 'cfg-broadcaster', 'center'); return page; },
  'chat-tts': async () => { const page = await open('/', WINDOW); await section(page, 'tts-section'); return page; },
  'chat-filters': async () => { const page = await open('/', WINDOW); await section(page, 'filters-section'); return page; },
  'chat-health': async () => { const page = await open('/', WINDOW); await section(page, 'connections-section'); return page; },
  'connect-twitch': async () => {
    const page = await open('/', { ...WINDOW, events: feed({
      twitch_auth: { state: 'pending', user_code: 'ABCDEFGH', verification_uri: 'https://www.twitch.tv/activate' }, kick_auth: { state: 'off' }, rumble_auth: { state: 'off' } }) });
    await section(page, 'twitch-section');
    return page;
  },
  'connect-discord': async () => { const page = await open('/', WINDOW); await section(page, 'discord-section', 'end'); return page; },
  'companion-pair': async () => {
    const page = await open('/', { ...WINDOW, events: feed({ devices: { devices: [
      { id: 'a', name: 'iPhone', created: NOW - 9 * 86400000, last_seen: NOW - 60000 }, { id: 'b', name: 'Windows PC', created: NOW - 3 * 86400000, last_seen: NOW - 86400000 }] } }) });
    await section(page, 'devices-section');
    await say(page, { type: 'pair', code: '482913', url: 'http://192.168.1.20:4467/pair?code=482913', expires: Math.round(NOW / 1000) + 298 });
    await section(page, 'devices-section');
    return page;
  },
  'companion-tailscale': async () => {
    const page = await open('/', { ...WINDOW, events: feed({ companion: { tailscale: true, address: '100.101.102.103', listening: true, why: '' } }) });
    await section(page, 'devices-section');
    return page;
  },
  'update-notice': () => open('/', { ...WINDOW, events: feed({ update: { check: true, version: '9.9.9', url: 'https://github.com/RandyNorthrup/crosschat-obs/releases/tag/v9.9.9' } }) }),
  'companion-phone': () => open('/', { width: 390, height: 844, phone: true, who: { remote: true, device: 'iPhone', lan_url: null } }),
  'companion-phone-mod': async () => {
    const page = await open('/', { width: 390, height: 844, phone: true, who: { remote: true, device: 'iPhone', lan_url: null } });
    await page.locator('.m', { hasText: 'which font is that?' }).first().tap();
    await page.waitForTimeout(300);
    return page;
  },
  'companion-desktop': () => open('/', { width: 1080, height: 675, who: { remote: true, device: 'Windows PC', lan_url: null } }),
  'studio': () => open('/studio', { width: 1600, height: 1000, scale: 1 }),
  'studio-light': () => open('/studio', { width: 1600, height: 1000, scale: 1, dark: false }),
  'studio-logos': async () => {
    const page = await open('/studio', { width: 1600, height: 1000, scale: 1 });
    await page.locator('#controls summary').evaluateAll((all) => all.forEach((s) => {
      s.parentElement.open = s.textContent.trim() === 'Platform logos and names';
    }));
    const logo = (color, shape) => ({ name: 'logo.svg', mimeType: 'image/svg+xml', buffer: Buffer.from(
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><rect width="24" height="24" rx="7" fill="' + color + '"/><path fill="#fff" d="' + shape + '"/></svg>') });
    const STAR = 'm12 4 2.4 5.2 5.6.6-4.2 3.8 1.2 5.6-5-2.9-5 2.9 1.2-5.6L4 9.8l5.6-.6z', BOLT = 'M13.5 3 6 13.5h5L10 21l8-11h-5.2z';
    for (const [key, file] of [['all', logo('#e2672f', STAR)], ['twitch', logo('#0f8f7a', BOLT)]]) {
      const [chooser] = await Promise.all([page.waitForEvent('filechooser'), page.locator('[data-logo="' + key + '"] button').first().click()]);
      await chooser.setFiles(file); await page.waitForTimeout(400);
    }
    await page.locator('[data-logo="youtube"] input').fill('Main stream');
    await page.waitForTimeout(600);
    return page;
  },
  'companion-pairing-page': async () => {
    const page = await open('/', { width: 390, height: 520, phone: true });
    await page.setContent(PAIR_PAGE);
    return page;
  },
};
// The page a phone opens from the QR code, with the code filled in: from hub.py itself (the demo doesn't pair).
const PAIR_PAGE = /<!doctype html>(?:(?!<!doctype)[\s\S])*?Pair with CrossChat[\s\S]*?<\/html>/i.exec(fs.readFileSync(path.join(ROOT, 'hub', 'hub.py'), 'utf8'))[0]
  .replace("new URLSearchParams(location.search).get('code')||''", "'482913'").replace("history.replaceState(null,'','/pair');", '');
// Pictures of a part of a page: [open it, what to keep of it]
const PARTS = {
  'start-stream': async () => {
    const few = { twitch: 'on', youtube: 'on', kick: 'on' }, heads = [];
    for (const live of [false, true]) {
      const page = await open('/', { ...WINDOW, who: { app: 'manual' }, events: feed({ status: { ...BASE.status, status: few, live },
        viewers: live ? { counts: { twitch: 131, youtube: 345, kick: 47 }, total: 523 } : { counts: {}, total: 0 } }, []) });
      heads.push((await page.locator('header').screenshot()).toString('base64'));
      await page.context().close();
    }
    return sheet('<div style="display:grid;gap:8px;width:460px;background:#fff">' + heads.map((h) => '<img width="460" src="data:image/png;base64,' + h + '">').join('') + '</div>');
  },
};
async function sheet(html, size = { width: 460, height: 400 }, scale = 2) {
  const page = await (await browser.newContext({ viewport: size, deviceScaleFactor: scale })).newPage();
  await page.setContent('<!doctype html><style>*{box-sizing:border-box}body{margin:0;font-family:"Segoe UI Variable Display","Segoe UI",sans-serif}img{display:block}</style>' + html);
  await page.waitForTimeout(200);
  return [page, page.locator('body > div')];
}
// The Chrome Web Store's, made from the ones above: [picture, headline, sentence]
const picture = (...parts) => 'data:image/png;base64,' + fs.readFileSync(path.join(ROOT, 'assets', ...parts)).toString('base64');
const shop = (name, headline, sentence) => () => sheet('<div style="width:1280px;height:800px;padding:0 90px 0 80px;display:flex;align-items:center;gap:70px;color:#f3eee6;'
  + 'background:linear-gradient(150deg,#0d141c,#1c2a3c)"><section style="flex:1"><p style="display:flex;align-items:center;gap:18px;margin:0 0 44px;font-size:34px;font-weight:700;color:#d98f5f">'
  + '<img width="64" src="' + picture('brand', 'icon-512.png') + '">CrossChat</p><h1 style="margin:0 0 26px;font-size:50px;line-height:1.18">' + headline + '</h1>'
  + '<p style="margin:0;font-size:25px;line-height:1.5;color:#a9b4c2">' + sentence + '</p></section>'
  + '<img height="720" style="border-radius:22px;box-shadow:0 18px 50px #0009" src="' + picture('screenshots', name + '.png') + '"></div>', { width: 1280, height: 800 }, 1);
const SHOP = {
  'screenshot-1-reply': shop('chat-reply', 'Answer every chat from one window', 'Your reply goes out as you, on the site it belongs to. Nothing goes through a CrossChat server: there is none.'),
  'screenshot-2-settings': shop('chat-mod', 'Moderate without switching tabs', 'Remove a message or time someone out from the same window, where the site lets you.'),
  'screenshot-3-desktop': () => sheet('<div style="width:1280px;height:800px;display:grid;place-items:center;background:linear-gradient(150deg,#0d141c,#14404a)">'
    + '<img width="1140" style="border-radius:12px;box-shadow:0 18px 50px #0009" src="' + picture('screenshots', 'companion-desktop.png') + '"></div>', { width: 1280, height: 800 }, 1),
  'screenshot-4-studio': async () => [await open('/studio', { width: 1600, height: 1000, scale: 0.8 }), null],
};

async function main() {
  const child = await hub();
  browser = await chromium.launch();
  const failed = [];
  try {
    const wanted = (name) => !only.length || only.some((word) => name.includes(word));
    const jobs = [...Object.entries(PICTURES).map(([name, job]) => [name, async () => [await job(), null]]), ...Object.entries(PARTS)].filter(([name]) => wanted(name));
    const next = async (folder) => {
      for (let job = jobs.shift(); job; job = jobs.shift()) {
        const [name, take] = job;
        try {
          const [page, part] = await take();
          await (part || page).screenshot({ path: path.join(folder, name + '.png') });
          await page.context().close();
          console.log(name);
        } catch (error) { failed.push(name); console.error(name + ': ' + String(error.message).split('\n').slice(0, 3).join(' ')); }
      }
    };
    const all = (folder) => Promise.all([next(folder), next(folder), next(folder), next(folder)]);
    await all(OUT);
    jobs.push(...Object.entries(SHOP).filter(([name]) => wanted(name)));            // (made from the ones just taken)
    await all(STORE);
  } finally {
    await browser.close();
    child.kill();
    await new Promise((done) => setTimeout(done, 500));
    fs.rmSync(HOME, { recursive: true, force: true });
  }
  if (failed.length) process.exit(1);
}
if (require.main === module) main();
module.exports = { HUB, HOME, NOW, VERSION, SETTINGS, COUNTS, chromium, msg, alert, feed, hub, json, picture, total };     // for videos.cjs
