// SPDX-FileCopyrightText: 2026 Randy Northrup
// SPDX-License-Identifier: MIT
// Films the three videos in assets/video again, from CrossChat's own pages with the made-up stream of pictures.cjs:
//
//   node scripts/videos.cjs [overview | theme-studio | companion-vertical ...]
//
// Needs what pictures.cjs needs, and ffmpeg. The page's clock is moved by hand, one frame at a time, so a slow PC films
// the same video as a fast one. It takes some minutes.
'use strict';
const { spawn } = require('child_process');
const fs = require('fs'), path = require('path');
const { HUB, HOME, NOW, VERSION, SETTINGS, COUNTS, chromium, msg, alert, feed, hub, json, picture, total } = require('./pictures.cjs');

const OUT = path.join(__dirname, '..', 'assets', 'video'), FPS = 30, FRAME = 1000 / FPS;
const ADDRESS = 'github.com/RandyNorthrup/crosschat-obs';
const NAMES = ['Twitch', 'YouTube', 'Kick', 'X', 'TikTok', 'Facebook', 'Instagram', 'Rumble'];

// ---- the stage: a page with the scene, the pages in frames, captions, title cards and a mouse ----------------------------
const STYLE = `
  *{box-sizing:border-box} html,body{margin:0;overflow:hidden;background:#0d141c;color:#f3eee6;font-family:"Segoe UI Variable Display","Segoe UI",sans-serif}
  iframe{position:absolute;border:0;background:transparent;transform-origin:0 0;color-scheme:light}
  #bg{position:absolute;inset:0;background:radial-gradient(1100px 620px at 8% 6%,#43302a 0,transparent 62%),radial-gradient(900px 620px at 102% 104%,#0f4550 0,transparent 60%),linear-gradient(150deg,#0d141c,#152335)}
  .brand{position:absolute;display:flex;align-items:center;gap:14px;font-weight:700;font-size:34px}.brand i,.card i{font-style:normal;color:#e3a57b}
  .label{position:absolute;font:600 15px "Cascadia Mono",Consolas,monospace;letter-spacing:.14em;color:#e3a57b}
  .scene{position:absolute;overflow:hidden;border-radius:14px;box-shadow:0 20px 60px #0008}
  .scene svg{position:absolute;inset:0;width:100%;height:100%}
  #caption{position:absolute;opacity:0}#caption b{display:block;font-size:44px;line-height:1.15}#caption span{display:block;margin-top:8px;font-size:23px;color:#a9b4c2}
  .card{position:absolute;inset:0;display:grid;place-content:center;justify-items:center;text-align:center;opacity:0;pointer-events:none;
    background:radial-gradient(1100px 620px at 8% 6%,#43302a 0,transparent 62%),radial-gradient(900px 620px at 102% 104%,#0f4550 0,transparent 60%),linear-gradient(150deg,#0d141c,#152335)}
  .card h1{display:flex;align-items:center;gap:36px;margin:0;font-size:118px}.card p{margin:26px 0 0;font-size:44px;font-weight:600;line-height:1.3}
  .card .chips{display:flex;flex-wrap:wrap;justify-content:center;gap:14px;margin-top:34px;max-width:1200px;font-size:25px;font-weight:600}
  .card .chips span{padding:9px 22px;border:1px solid #33475d;border-radius:99px;background:#15202c}.card code{margin-top:28px;font:600 30px "Cascadia Mono",Consolas,monospace;color:#e3a57b}
  #mouse{position:absolute;left:0;top:0;width:34px;height:34px;pointer-events:none;filter:drop-shadow(0 2px 3px #000a)}
  #tap{position:absolute;width:74px;height:74px;margin:-37px 0 0 -37px;border-radius:50%;background:#fff5;border:2px solid #fff9;opacity:0;pointer-events:none}`;
const SCENE = `<svg viewBox="0 0 1920 1080" preserveAspectRatio="none"><defs><linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0f2a38"/><stop offset=".55" stop-color="#22303f"/>
  <stop offset="1" stop-color="#6b452f"/></linearGradient><radialGradient id="u"><stop offset="0" stop-color="#ffd9a0"/><stop offset=".5" stop-color="#f2a55e"/><stop offset="1" stop-color="#f2a55e00"/></radialGradient></defs>
  <rect width="1920" height="1080" fill="url(#s)"/><circle cx="1330" cy="800" r="150" fill="url(#u)"/>
  <path fill="#24384a" d="M0 880 230 720 430 850 640 660 860 840 1080 690 1300 850 1520 700 1720 830 1920 720V1080H0z"/>
  <path fill="#142433" d="M0 960 260 850 500 950 760 810 1010 950 1270 830 1540 960 1790 860 1920 930V1080H0z"/></svg>`;
// The four widgets where a stream has them, on a 1920 × 1080 scene shown at `scale`.
const widgets = (scale) => [['viewers', 40, 40, 1000, 120], ['alerts', 560, 110, 800, 300], ['chat', 1450, 130, 440, 800], ['featured', 60, 800, 900, 260]]
  .map(([name, x, y, w, h]) => `<iframe src="${HUB}/overlay/${name}" width="${w}" height="${h}" style="left:${x * scale}px;top:${y * scale}px;transform:scale(${scale})"></iframe>`).join('');
const logo = (size) => `<img width="${size}" height="${size}" src="${picture('brand', 'icon-512.png')}">`;
const card = (id, under, code, chips = [], size = 132) => `<div class="card" id="${id}"><h1>${logo(size)}<span>Cross<i>Chat</i></span></h1><p>${under}</p>`
  + (chips.length ? `<div class="chips">${chips.map((c) => `<span>${c}</span>`).join('')}</div>` : '') + (code ? `<code>${code}</code>` : '') + '</div>';
const MOUSE = '<svg id="mouse" viewBox="0 0 24 24"><path d="M4 2 4 19 8.6 15 11.6 21.5 14.6 20.2 11.7 13.8 18 13.4z" fill="#fff" stroke="#111" stroke-width="1.3"/></svg>';

const FEW = () => feed({}, [
  msg('twitch', 'pixel_pirate', 'evening everyone 👋', { color: '#ff7f50' }, 60),
  msg('youtube', 'Maya Chen', 'this overlay looks so clean', { badges: ['member'] }, 50),
  msg('kick', 'turbo_kat', 'made it on time today', { color: '#53fc18' }, 40),
  msg('facebook', 'Ines Moreau', 'watching from Lyon tonight', {}, 30),
]);
const LIVE = [['x', 'Dev Daily', 'found this from the announcement, hello', { handle: 'devdaily', first: 'stream' }], ['tiktok', 'lofi.leo', 'the audio sounds great'],
  ['youtube', 'Sam Ortiz', 'does it work with Kick too?'], ['rumble', 'GrizzlyGrant', 'love the theme', { badges: ['premium'] }], ['instagram', 'noor.studio', 'so cozy 😍'],
  ['twitch', 'quietstorm', 'which font is that?', { color: '#00ced1', badges: ['subscriber'] }], ['twitch', 'follower_shop', 'cheap followers!!! dm me for a deal', { color: '#8a8a8a' }],
  ['kick', 'glitchfox', 'gg that was close', { color: '#f5a623' }], ['x', 'Lena Park', 'huge fan of the new layout', { handle: 'lenapark' }],
  ['facebook', 'Tom Okafor', 'how do replies reach every platform?'], ['youtube', 'Rafael Gomes', 'chat is moving fast today'], ['tiktok', 'mira_makes', 'love these late streams'],
  ['twitch', 'nightowl_42', 'be kind in here please', { color: '#1e90ff', badges: ['moderator'] }], ['rumble', 'DeepDiveDan', 'best part of my Friday']];

// ---- the camera ----------------------------------------------------------------------------------------------------------
class Film {
  constructor(name, page, size) { Object.assign(this, { name, page, size, t: 0, x: size.width * 0.62, y: size.height * 0.6, seen: new Map(), later: [] }); }
  start() {
    this.ffmpeg = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '21',
      '-pix_fmt', 'yuv420p', '-movflags', '+faststart', path.join(OUT, this.name + '.mp4')], { stdio: ['pipe', 'inherit', 'inherit'] });
    this.done = new Promise((good, bad) => this.ffmpeg.on('exit', (code) => (code ? bad(new Error('ffmpeg ' + code)) : good())));
  }
  // What every page hears from the hub.
  async say(m) {
    if (m.type === 'msg') this.seen.set(m.id, m);
    for (const frame of this.page.frames()) await frame.evaluate((e) => { if (window.madeUpFeed) window.madeUpFeed.say(e); }, m).catch(() => {});
  }
  after(seconds, job) { this.later.push({ at: this.t + seconds * 1000, job }); }
  async frame() {
    this.t += FRAME;
    for (const due of this.later.filter((l) => l.at <= this.t)) { this.later.splice(this.later.indexOf(due), 1); await due.job(); }
    await this.page.clock.runFor(Math.round(this.t) - Math.round(this.t - FRAME));
    for (const frame of this.page.frames()) {
      await frame.evaluate((step) => document.getAnimations().forEach((a) => {           // animations have a clock of their own
        if (a.playState === 'finished') return;
        if (a.byHand === undefined) { a.pause(); a.byHand = 0; } else a.byHand += step;
        const end = a.effect.getComputedTiming().endTime;
        if (a.byHand >= end) a.finish(); else a.currentTime = a.byHand;
      }), FRAME).catch(() => {});
    }
    const picture_ = await this.page.screenshot({ type: 'jpeg', quality: 94, scale: 'css', animations: 'allow', timeout: 120000 });
    if (!this.ffmpeg.stdin.write(picture_)) await new Promise((go) => this.ffmpeg.stdin.once('drain', go));
  }
  async wait(seconds, each) { const n = Math.round(seconds * FPS); for (let i = 1; i <= n; i++) { if (each) await each(i / n); await this.frame(); } }
  style(id, css) { return this.page.evaluate(([i, c]) => Object.assign(document.getElementById(i).style, c), [id, css]); }
  fade(id, from, to, seconds = 0.45) { return this.wait(seconds, (k) => this.style(id, { opacity: from + (to - from) * k })); }
  async caption(title, text) {
    await this.fade('caption', 1, 0, 0.2);
    await this.page.evaluate(([a, b]) => { const c = document.getElementById('caption'); c.querySelector('b').textContent = a; c.querySelector('span').textContent = b; }, [title, text]);
    await this.fade('caption', 0, 1, 0.3);
  }
  async move(x, y, seconds = 0.7) {
    const fx = this.x, fy = this.y;
    await this.wait(seconds, async (k) => {
      const e = k < 0.5 ? 2 * k * k : 1 - 2 * (1 - k) * (1 - k);
      this.x = fx + (x - fx) * e; this.y = fy + (y - fy) * e;
      await this.style('mouse', { transform: `translate(${this.x - 5}px,${this.y - 3}px)` });
      await this.page.mouse.move(this.x, this.y);
    });
  }
  async to(locator, seconds, at = 0.5) {
    const box = await locator.boundingBox();
    if (!box) throw new Error(this.name + ': nothing to point at');
    await this.move(box.x + box.width * at, box.y + box.height / 2, seconds);
  }
  async click(locator, seconds) { await this.to(locator, seconds); await this.wait(0.15); await this.page.mouse.click(this.x, this.y); await this.wait(0.1); }
  async tap(locator) {
    const box = await locator.boundingBox(), x = box.x + box.width / 2, y = box.y + box.height / 2;
    await this.style('tap', { left: x + 'px', top: y + 'px' });
    await this.fade('tap', 0, 1, 0.2);
    await this.page.touchscreen.tap(x, y);
    await this.fade('tap', 1, 0, 0.25);
  }
  async type(locator, text) { for (const letter of text) { await locator.pressSequentially(letter); await this.wait(0.07); } }
  async end() { this.ffmpeg.stdin.end(); await this.done; console.log(this.name + ' ' + Math.round(this.t / 1000) + ' s'); }
}

let browser;
async function stage(name, size, html, { phone = false, remote = false, events = FEW() } = {}) {
  const context = await browser.newContext({ viewport: size, deviceScaleFactor: 1, colorScheme: 'dark', locale: 'en-US', hasTouch: phone, isMobile: phone });
  const page = await context.newPage(), film = new Film(name, page, size);
  events.filter((m) => m.type === 'msg').forEach((m) => film.seen.set(m.id, m));
  await page.clock.install({ time: NOW - 120000 });
  await page.addInitScript((list) => {
    window.EventSource = class {
      constructor() { window.madeUpFeed = this; setTimeout(() => { if (this.onopen) this.onopen({}); list.forEach((m) => this.say(m)); }, 30); }
      say(m) { if (this.onmessage) this.onmessage({ data: JSON.stringify(m) }); }
      close() { /* it never ends */ }
    };
    document.addEventListener('DOMContentLoaded', () => { document.documentElement.dataset.crosschat = '99'; });
  }, events);
  await page.route(HUB + '/**', async (route) => {              // the chat window and the Studio refuse to be framed; here they may be
    const got = await route.fetch(), headers = got.headers();
    delete headers['x-frame-options']; delete headers['content-security-policy'];
    await route.fulfill({ response: got, headers });
  });
  await page.route(HUB + '/whoami', (r) => r.fulfill(json({ remote, device: remote ? 'iPhone' : null, version: VERSION, lan_url: null, app: 'obs' })));
  await page.route(HUB + '/config/editable', (r) => r.fulfill(json({ settings: SETTINGS, restart: [], custom_window: false, first_run: false })));
  let job = 0;
  const answer = (route, body) => route.fulfill(json({ ok: true, ...body }));
  await page.route(HUB + '/feature', async (r) => { const { id } = r.request().postDataJSON(); await answer(r); film.after(0.1, () => film.say({ type: 'feature', msg: film.seen.get(id) || null })); });
  await page.route(HUB + '/star', async (r) => { const { id } = r.request().postDataJSON(); await answer(r); film.after(0.1, () => film.say({ type: 'starred', ids: [id] })); });
  await page.route(HUB + '/send', async (r) => {
    const { to, text } = r.request().postDataJSON(), id = 'job' + (++job);
    await answer(r, { job_id: id });
    to.forEach((p, i) => film.after(0.3 + i * 0.12, () => film.say(msg(p, 'you', text, { color: '#e3a57b', badges: ['broadcaster'], t: NOW + film.t }))));
    film.after(0.5 + to.length * 0.12, () => film.say({ type: 'sent', job_id: id, answer: Object.fromEntries(to.map((p) => [p, { ok: true }])) }));
  });
  await page.route(HUB + '/mod', async (r) => {
    const { message_id: mid } = r.request().postDataJSON(), id = 'job' + (++job), target = [...film.seen.values()].find((m) => m.mid === mid);
    await answer(r, { job_id: id });
    film.after(0.4, () => film.say({ type: 'delete', id: target.id }));
    film.after(0.5, () => film.say({ type: 'sent', job_id: id, answer: { ok: true } }));
  });
  await page.route(HUB + '/stage', (r) => r.fulfill({ status: 200, contentType: 'text/html; charset=utf-8',
    body: `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=${size.width}"><style>${STYLE}</style><div id="bg"></div>${html}` }));
  await page.goto(HUB + '/stage');
  await page.waitForLoadState('load');
  await page.clock.pauseAt(NOW);
  await page.clock.runFor(1500);
  await page.waitForTimeout(800);
  await film.style('mouse', { transform: `translate(${film.x}px,${film.y}px)` });
  film.start();
  return film;
}
// Chat goes on by itself while the film runs, and the viewer counts with it.
function chatter(film, every = 1.7, lines = LIVE) {
  let n = 0;
  const counts = { ...COUNTS };
  const next = async () => {
    const [p, name, text, more] = lines[n % lines.length];
    await film.say(msg(p, name, text, { ...more, t: NOW + film.t }));
    if (++n % 3 === 0) { Object.keys(counts).forEach((c, i) => { counts[c] += (n * (i + 3)) % 6 - 1; }); await film.say({ type: 'viewers', counts: { ...counts }, total: total(counts) }); }
    if (n < lines.length) film.after(every, next);
  };
  film.after(0.6, next);
}

// ---- the three films -----------------------------------------------------------------------------------------------------
const FILMS = {
  async overview() {
    const film = await stage('overview', { width: 1920, height: 1080 },
      `<div class="brand" style="left:40px;top:24px">${logo(46)}<span>Cross<i>Chat</i></span></div><div class="label" style="left:40px;top:92px">WHAT VIEWERS SEE</div>`
      + `<div class="scene" style="left:40px;top:120px;width:1350px;height:760px">${SCENE}${widgets(1350 / 1920)}</div><div class="label" style="left:1430px;top:92px">YOUR CHAT WINDOW</div>`
      + `<div class="scene" style="left:1430px;top:120px;width:460px;height:930px"><iframe id="window" src="${HUB}/" width="460" height="930" style="left:0;top:0"></iframe></div>`
      + '<div id="caption" style="left:44px;top:912px;padding-left:22px;border-left:5px solid #e3a57b"><b></b><span></span></div>'
      + card('open', 'Every stream chat in one window', '', NAMES) + card('close', 'Free and open source · Windows, Mac and Linux', ADDRESS) + MOUSE);
    const chat = film.page.frameLocator('#window'), row = (text) => chat.locator('.m', { hasText: text }).first();
    await film.style('open', { opacity: 1 }); await film.style('mouse', { opacity: 0 });
    await film.wait(2.4); chatter(film); await film.fade('open', 1, 0, 0.6); await film.style('mouse', { opacity: 1 });
    await film.caption('Every platform’s chat, in one window', 'Twitch, YouTube, Kick, X, TikTok, Facebook, Instagram and Rumble, with viewer counts');
    await film.wait(5.5);
    await film.caption('Put any message on stream', 'Point at it and press show: it appears big on stream');
    await film.to(row('does it work with Kick too?'), 0.8, 0.4);
    await film.click(row('does it work with Kick too?').locator('.show'), 0.5);
    await film.wait(3);
    await film.caption('Reply to every platform at once', 'Type once: it goes out everywhere you’re live');
    await film.click(chat.locator('#say'), 0.8);
    await film.type(chat.locator('#say'), 'Thanks all! Welcome in 👋');
    await film.click(chat.locator('#send'), 0.6);
    await film.wait(3.4);
    await film.caption('Moderate from the same window', 'Delete a message, time someone out or ban them, where the platform allows it');
    await film.to(row('cheap followers'), 0.7, 0.4);
    await film.click(row('cheap followers').locator('.more'), 0.5);
    await film.wait(1);
    await film.click(chat.locator('#sheet-menu .item, #sheet-menu button', { hasText: 'Delete message' }).first(), 0.6);
    await film.wait(2.6);
    await film.caption('Questions, picked out for you', 'So none gets lost while chat runs on');
    await film.click(chat.locator('#view-questions'), 0.8);
    await film.wait(2.6);
    await film.click(chat.locator('#view-all'), 0.4);
    await film.caption('Alerts, viewer counts, featured messages', 'Four widgets for your stream, made to look like yours in the Theme Studio');
    await film.say(alert('twitch', 'AriaPlays', 'raid', '42', 'AriaPlays is raiding with 42 viewers', '', -film.t / 1000));
    await film.move(1300, 1010, 1);
    await film.wait(5);
    await film.fade('close', 0, 1, 0.6); await film.wait(3.2);
    return film.end();
  },

  async 'theme-studio'() {
    const film = await stage('theme-studio', { width: 1920, height: 1080 },
      `<iframe id="studio" src="${HUB}/studio" width="1920" height="1080" style="left:0;top:0"></iframe>`
      + '<div id="caption" style="left:50%;bottom:78px;transform:translateX(-50%);padding:18px 40px;border-radius:16px;background:#0d141cee;border:1px solid #33475d;text-align:center;white-space:nowrap"><b></b><span></span></div>'
      + card('open', 'Theme Studio', 'Make chat on stream look like yours') + card('close', 'Free and open source · Windows, Mac and Linux', ADDRESS) + MOUSE);
    const studio = film.page.frameLocator('#studio'), theme = (name) => studio.locator('#themes button', { hasText: name }).first();
    const control = (label) => studio.locator('#controls .field', { has: film.page.frameLocator('#studio').locator('label, .legend', { hasText: label }) }).first();
    await film.style('open', { opacity: 1 }); await film.style('mouse', { opacity: 0 });
    await film.wait(2.2); await film.fade('open', 1, 0, 0.6); await film.style('mouse', { opacity: 1 });
    await film.caption('Eight built-in looks', 'See them over a game scene before they go on stream');
    for (const name of ['Neon', 'Bubbles', 'Glass', 'Minimal outline', 'Classic']) { await film.click(theme(name), 0.6); await film.wait(1.7); }
    await film.caption('Change anything, see it at once', 'Colors, fonts, layout, animation, platform logos, custom CSS');
    const drag = async (label, to) => {
      const slider = control(label).locator('input[type="range"]'); await slider.scrollIntoViewIfNeeded(); await film.frame();
      const box = await slider.boundingBox(), y = box.y + box.height / 2;
      const [min, max, now] = await slider.evaluate((s) => [Number(s.min), Number(s.max), Number(s.value)]), at = (v) => box.x + 8 + (box.width - 16) * (v - min) / (max - min);
      await film.move(at(now), y, 0.7); await film.page.mouse.down(); await film.move(at(to), y, 1.3); await film.page.mouse.up(); await film.wait(0.9);
    };
    await drag('Size (px)', 27);
    const accent = control('Background').locator('input[type="color"]').first();
    await accent.scrollIntoViewIfNeeded(); await film.frame(); await film.to(accent, 0.6);
    for (const color of ['#12202e', '#1a2440', '#2a1f4a', '#3b1d4f']) { await accent.evaluate((i, c) => { i.value = c; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); }, color); await film.wait(0.4); }
    await film.wait(0.8);
    const messages = studio.locator('#controls summary', { hasText: /^Messages$/ });
    await messages.scrollIntoViewIfNeeded(); await film.frame(); await film.click(messages, 0.6);
    const layout = control('Layout').locator('select'); await layout.scrollIntoViewIfNeeded(); await film.frame(); await film.to(layout, 0.6);
    await layout.selectOption({ label: 'Bubble' }); await film.wait(2);
    await film.caption('A look for every scene', 'Save it, make it the default, or share it as a file');
    await film.to(studio.locator('footer.savebar button', { hasText: 'Save as copy' }), 0.9); await film.wait(2.4);
    await film.fade('close', 0, 1, 0.6); await film.wait(3);
    return film.end();
  },

  async 'companion-vertical'() {
    const scale = 1000 / 1920;
    const film = await stage('companion-vertical', { width: 1080, height: 1920 },
      `<div class="brand" style="left:0;right:0;justify-content:center;top:44px;font-size:46px">${logo(62)}<span>Cross<i>Chat</i></span></div><div class="label" style="left:40px;top:146px">ON STREAM</div>`
      + `<div class="scene" style="left:40px;top:176px;width:1000px;height:562px">${SCENE}${widgets(scale)}</div>`
      + '<div id="caption" style="left:0;right:0;top:772px;text-align:center"><b></b><span></span></div>'
      + `<div class="scene" style="left:290px;top:902px;width:500px;height:990px;border-radius:58px;border:12px solid #05080c;outline:2px solid #33475d"><iframe id="phone" src="${HUB}/" width="390" height="792" style="left:0;top:0;transform:scale(${476 / 390})"></iframe></div>`
      + card('open', 'Your stream chat,<br>on your phone', '', NAMES, 110) + card('close', 'Free and open source<br>Windows, Mac and Linux', ADDRESS, [], 110) + '<div id="tap"></div><i id="mouse"></i>', { phone: true, remote: true });
    const chat = film.page.frameLocator('#phone'), row = (text) => chat.locator('.m', { hasText: text }).first();
    await film.style('open', { opacity: 1 }); await film.wait(2.2); chatter(film, 1.6); await film.fade('open', 1, 0, 0.6);
    await film.caption('Your chat, on your phone', 'Every platform, paired with one scan'); await film.wait(5);
    await film.caption('Put a question on stream', 'Tap it, then Show on stream');
    await film.tap(row('does it work with Kick too?').locator('.words')); await film.wait(1.2);
    await film.tap(chat.locator('#sheet-menu button, #sheet-menu .item', { hasText: 'Show on stream' }).first()); await film.wait(2.6);
    await film.caption('Quick replies, one tap', 'To every platform you’re live on');
    await film.tap(chat.locator('#quick button', { hasText: 'Welcome in!' })); await film.wait(3.4);
    await film.caption('Moderate from the couch', 'Delete, time out or ban, where the platform allows it');
    await film.tap(row('cheap followers').locator('.words')); await film.wait(1);
    const remove = chat.locator('#sheet-menu button, #sheet-menu .item', { hasText: 'Delete message' }).first();
    await remove.scrollIntoViewIfNeeded(); await film.wait(0.3); await film.tap(remove); await film.wait(2.4);
    await film.caption('Questions, picked out', 'So none gets lost while you play');
    await film.tap(chat.locator('#view-questions')); await film.wait(2.8);
    await film.fade('close', 0, 1, 0.6); await film.wait(3);
    return film.end();
  },
};

// The README shows a video as a moving picture: GitHub plays no MP4 there.
function moving(name) {
  const child = spawn('ffmpeg', ['-v', 'error', '-y', '-i', path.join(OUT, name + '.mp4'), '-vf', 'fps=8,scale=800:-1:flags=lanczos', '-c:v', 'libwebp', '-loop', '0', '-q:v', '42',
    '-compression_level', '6', path.join(OUT, name + '.webp')], { stdio: 'inherit' });
  return new Promise((good, bad) => child.on('exit', (code) => (code ? bad(new Error('ffmpeg ' + code)) : good())));
}

async function main() {
  const wanted = process.argv.slice(2), child = await hub(), failed = [];
  browser = await chromium.launch();
  try {
    await Promise.all(Object.entries(FILMS).filter(([name]) => !wanted.length || wanted.includes(name)).map(async ([name, film]) => {
      try { await film(); } catch (error) { failed.push(name); console.error(name + ': ' + String(error.stack).split('\n').slice(0, 6).join('\n')); return; }
      if (name !== 'companion-vertical') await moving(name).catch((error) => { failed.push(name + '.webp'); console.error(String(error)); });
    }));
  } finally {
    await browser.close();
    child.kill();
    await new Promise((done) => setTimeout(done, 500));
    fs.rmSync(HOME, { recursive: true, force: true });
  }
  process.exit(failed.length ? 1 : 0);
}
main();
