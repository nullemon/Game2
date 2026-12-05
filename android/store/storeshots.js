// store screenshots (Google Play): the play8 playthrough at 2400x1080 (20:9, DPR 1), HUD on, saving only the six store moments.
// usage: PORT=8801 TIER=hd node storeshots.js [TAG] [W H]   (default CSS 960x432 x DPR 2.5 = 2400x1080 px; env DPR)   env OUT=dir (default ./storeshots), PICK='{"play8-shot-name":"out-name",...}'
// based on play8.js;  env TIER=light|hd PORT MODE=full|over SHOTS=1
/* real 2400x1080 phones run at DPR ~2.5 (CSS ~960x432): capture at that CSS size x DPR so the HUD has its phone size;
   lib8.open makes DPR-1 pages, so newPage is wrapped here (DPR=1 W=2400 H=1080 gives the literal 2400 CSS px version) */
const DPR = +(process.env.DPR || 2.5);
const pw = require('playwright'); const _launch = pw.chromium.launch.bind(pw.chromium);
pw.chromium.launch = async o => { const b = await _launch(o); const np = b.newPage.bind(b); b.newPage = opt => np({ ...opt, deviceScaleFactor: DPR }); return b; };
const L = require('./lib8.js');
const [TAG = 'S', W = String(Math.round(2400 / DPR)), H = String(Math.round(1080 / DPR))] = process.argv.slice(2);
const SH = process.env.SHOTS !== '0', MODE = process.env.MODE || 'full';
(async () => {
  const o = await L.open(W, H); const { b, p, f, E, S, st, step, until, errors } = o;
  const log = []; const check = (ok, m) => { log.push((ok ? 'PASS ' : 'FAIL ') + m); console.log((ok ? 'PASS ' : 'FAIL ') + m); };
  /* store screenshots: only the six chosen moments, renamed; everything else in the play8 flow just runs */
  const PICK = JSON.parse(process.env.PICK || 'null') || { '01-alka-door': '1-true-story', '06-chase-behind': '2-she-roams', '07-family': '3-family', '05-torch-hall': '4-puzzles', '05-bed-lean': '5-eyes-closed', '02-living-room': '6-any-phone' };
  const OUT = process.env.OUT || 'storeshots'; require('fs').mkdirSync(OUT, { recursive: true });
  const shot = async n => { if (!PICK[n]) return; await step(0.02); await p.waitForTimeout(400); await p.screenshot({ path: `${OUT}/${PICK[n]}.png` }); const s_ = await st(); console.log('SHOT', PICK[n], JSON.stringify({ ch: s_.ch, phase: s_.phase, seq: s_.seq, speaker: s_.speaker, x: s_.x, z: s_.z, frontOpen: s_.frontOpen })); if (process.env.STOP_AFTER === PICK[n]) { await b.close(); process.exit(0); } };
  const gl = async n => { const g = await S('gl'); log.push(`GL ${n}: calls ${g.calls} tris ${g.tris} tex ${g.tex}`); };
  const use = async (id, stand) => { const got = await S('useId', id, stand); await step(.15); return got; };
  const lineDone = () => until(s => !s.speaking, 30, .2, 'line');
  if ((process.env.TIER = process.env.TIER || 'light')) await E(hd => { const i = document.querySelector('[data-tr-setting=hd]'); for (const v of [!hd, hd]) { i.checked = v; i.dispatchEvent(new Event('input', { bubbles: true })); } }, process.env.TIER === 'hd');
  const START = +(process.env.START || 0);
  if (START) { await E(() => localStorage.setItem('pf:chapter', '7')); await E(n => { const b = document.createElement('button'); b.dataset.trAction = 'chapter'; b.dataset.trCh = String(n); document.querySelector('.tr-ui').append(b); b.click(); }, START); }
  else await E(() => document.querySelector('[data-tr-action=start]').click());
  await f.waitForFunction(() => window.__studio && __studio.state().page === 'game', null, { timeout: 60000 });
  await S('hold', true); await S('seed', 7); await S('encOn', false); let s;
  if (START <= 0) {
  /* 0 journey */
  await step(1.5); await shot('00-card'); await step(4); await S('aim', 1.2, -.1); await shot('00-car-cousin'); await gl('ch0');
  s = await until(s => s.phase === 'parked', 80, .5, 'parked'); check(s.phase === 'parked' && s.ch === 1, 'journey -> parked (ch1)');
  }
  if (START <= 1) {
  if (START === 1) await step(2);
  await step(5);
  await use('exit'); s = await st(); check(s.phase === 'gate', 'step out -> gate');
  await step(3); await S('aim', 0, 0); await shot('01-arrival-dark-house');
  await until(s => !s.seq, 40, .3, 'arrival lines');
  await S('_pose', 0, 9.6); await use('gate'); await step(2);
  await S('_pose', -1.0, 9.35); await use('postbox'); await step(.25); await shot('01-crow'); await step(1.5);
  s = await st(); check(s.key === 1, 'crow, key dropped');
  await use('key'); await use('gate'); s = await st(); check(s.gateOpen && s.phase === 'walk', 'gate unlocked -> walk');
  await step(2); await S('_pose', 0, 4); await step(.5);
  s = await until(s => s.phase === 'door', 5, .1); await S('_pose', 0, 3.6); await step(.3);
  s = await st(); if (s.phase !== 'door') { await S('_pose', 0, 3.1); await step(.2); }
  s = await until(s => s.phase === 'door', 8, .1); check(s.phase === 'door', 'veranda -> the door opens by itself');
  await p.waitForTimeout(8000); await step(1.0); await p.waitForTimeout(4000); await step(5.8); await S('aim', 0, .05); await shot('01-alka-door'); await gl('ch1');
  s = await until(s => s.phase === 'enter', 30, .25, 'enter'); check(s.frontOpen, 'Alka: come in -> enter');
  await S('_pose', 0, -1.5); await step(.3);
  s = await until(s => s.ch === 2, 5, .1); check(s.ch === 2 && s.phase === 'chores', 'inside -> chapter 2 chores');
  }
  if (START <= 2) {
  await step(6); await shot('02-evening-card'); await until(s => !s.seq, 40, .3, 'evening intro');
  await S('aim', -Math.PI / 2 * 0, 0); await shot('02-living-room'); await gl('ch2-living');
  /* chores */
  await S('_pose', -1.0, 2.7); await S('aim', 0, -.6); await step(.3); await shot('02-porch-bags'); await S('_pose', .4, 2.9); await S('aim', .72, -.45); await step(.3); await shot('02-porch-bags2');
  for (let i = 1; i <= 3; i++) { await S('_pose', -1.0, 2.2); await use('bag_' + i); s = await st(); check(s.carrying === 'bag', 'bag ' + i + ' picked up'); if (i === 1 || i === 3) { await S('_pose', 1.3, -8.9); await S('aim', -Math.PI * .8, -.15); await step(.3); await shot('02-carry-bag' + (i === 3 ? '3' : '')); }
    await S('_pose', 2.95, -8.0); await use('gbed'); s = await st(); check(s.bags === i, 'bag ' + i + ' on the bed'); }
  await S('_pose', 2.95, -5.9); await S('aim', 0, -.4); await step(.3); await shot('02-guest-bags'); await S('_pose', 1.3, -8.9); await S('aim', -Math.PI * .8, -.35); await step(.3); await shot('02-guest-bags2');
  await S('_pose', -1.1, -2.4); await use('photo'); await step(.5); await shot('02-photo-glimpse'); await lineDone(); s = await st(); check(s.chores.photo, 'family photo looked at');
  for (let i = 1; i <= 5; i++) { await S('_pose', -2.6, -11.0); await use('box_' + i); await lineDone(); }
  await step(4); s = await st(); check(s.chores.charger, 'charger found in the last box'); await S('_pose', -1.2, -11.0); await S('aim', Math.PI / 2, -.15); await step(.3); await shot('02-storage');
  await S('_pose', -3.4, -8.3); await use('calendar'); await lineDone();
  for (let k = 0; k < 3; k++) { await S('_pose', -1.3, -8.4); await use('stack'); for (let i = 1; i <= 4; i++) { await S('_pose', -2.3, -8.0); await use('seat_' + i); } }
  s = await st(); check(s.chores.table, 'table set (12/12)'); await S('aim', 0.6, -.5); await shot('02-table');
  await S('_pose', 0, -11.0); await S('aim', 0, 0); await shot('02-hall-dark-section'); await gl('ch2-hall');
  s = await until(s => s.phase === 'dinnercall' || s.ch === 3, 6, .2); check(s.phase === 'dinnercall' || s.ch === 3, 'all chores -> dinner call');
  await S('_pose', -1.7, -8.0); await step(.3);
  s = await until(s => s.ch === 3, 5, .1); check(s.ch === 3 && s.seated, 'dinner: seated');
  }
  if (START <= 3) {
  await step(3); await shot('03-dinner');
  for (let i = 0; i < 3; i++) { await use('plate'); await step(.6); }
  s = await until(s => s.phase === 'clear', 60, .3, 'clear'); check(s.carrying === 'plate', 'clear your plate');
  await S('_pose', -4.3, -8.3); await use('sink'); s = await st(); check(s.phase === 'toC2', 'plate in the sink -> go to Cousin 2');
  await step(2); await S('_pose', 2.0, -10.6); await step(.3);
  s = await until(s => s.ch === 4, 6, .1); check(s.ch === 4, "Cousin 2's room");
  }
  if (START <= 4) {
  /* 4: topics */
  s = await until(s => s.choice, 30, .2, 'topic'); await shot('04-topics'); await gl('ch4');
  for (let i = 0; i < 3; i++) { s = await until(s => s.choice, 30, .2, 'topic' + i); await S('choose', [1, 0, 2][i]); await step(1); }
  s = await until(s => s.power === 0, 40, .2, 'power cut'); check(s.power === 0, 'power cut after 3 topics');
  await step(2.4); await shot('04-lighter');
  s = await until(s => s.choice, 60, .2, 'story choice'); await shot('04-story-choice'); await S('choose', 2);
  s = await until(s => s.choice, 90, .25, 'stay awake 1'); await shot('04-sleepy'); await S('choose', 0);
  s = await until(s => s.choice, 15, .2, 'stay awake 2'); await S('choose', 0);
  s = await until(s => s.ch === 5, 30, .25, 'midnight'); check(s.ch === 5 && s.phase === 'wake', 'fell asleep -> midnight');
  }
  if (START <= 5) {
  /* 5 midnight */
  const eyeLabel = () => E(() => !document.querySelector('.tr-eyes').hidden && document.querySelector('.tr-eyes-label').textContent);
  for (let i = 0; i < 80; i++) { const l = await eyeLabel(); if (l === 'Ignore it') { await S('eyes', true); await step(1); await shot('05-eyes-closed'); } if (l === 'Open your eyes') break; await step(.5); }
  await S('eyes', false); await step(.25);
  await shot('05-bed-lean'); s = await st(); check(s.her && s.her.anim === 'lean', 'eyes open: she leans over the bed');
  await S('eyes', null); s = await until(s => s.phase === 'siblings', 10, .2); check(s.phase === 'siblings', 'siblings won\'t wake');
  for (const w of ['cousin', 'cousin', 'sister', 'sister']) { await use(w); await lineDone(); }
  await step(5); await lineDone();
  await use('window'); await lineDone(); await use('phone'); s = await until(s => s.phase === 'search', 10, .2); check(s.torch > 0, 'phone torch on'); await S('encOn', false); /* scripted run: the director is tested in scares8.js */
  await S('_pose', 0.2, -8.4); await S('aim', 0, 0); await step(.3); await shot('05-torch-hall'); await gl('ch5-hall-dark');
  for (const [x, z, r, lv] of [[0, -2.5, 'living'], [-3.0, -7.5, 'kitchen'], [2.0, -15.5, 'parents'], [3.0, -10.4, 'cousin2']]) { await S('_pose', x, z); await step(1.6); }
  await S('_pose', -3.0, -8.2); await use('fuse_k'); await S('_pose', -3.9, -11.0); await use('fuse_p');
  await S('_pose', 0, -14.3); await use('fusebox'); await lineDone();
  await S('_pose', 2.2, -2.5); await use('radio'); s = await st(); check(s.overlay === 'radio', 'radio overlay'); await shot('05-radio'); await S('solveRadio');
  s = await until(s => s.radioDone, 6, .1); check(s.radioDone, "radio: Mom's voice"); await lineDone();
  await S('_pose', -1.2, -21.0, 1); await step(1.6); await shot('05-rooftop'); await use('fuse_r'); await step(4);
  s = await st(); check(s.searched.roof && s.fuses.r, 'rooftop searched (empty), third fuse'); await gl('ch5-roof');
  s = await st(); check(Object.keys(s.searched).length >= 5, 'every room searched: ' + JSON.stringify(s.searched));
  await S('_pose', 0, -14.0); await use('fusebox'); await step(2.6); await S('aim', 0, 0); await shot('05-fuse-lights-her');
  s = await until(s => s.phase === 'loop', 8, .2); check(s.phase === 'loop', 'lights blow -> the hallway loop');
  for (let k = 0; k < 4 && (await st()).phase === 'loop'; k++) { await S('_pose', 0, -15.8); await S('aim', 0, k >= 2 ? -.7 : 0); for (let i = 0; i < 30 && (await st()).z < -13.6 && (await st()).phase === 'loop'; i++) await step(.1, ['KeyW']); if (k === 2) await shot('05-loop-her'); await step(.5); }
  s = await until(s => s.phase === 'lock', 6, .2); check(s.phase === 'lock', 'escaped the loop (looked down)');
  await S('_pose', 0.3, -17.4); await use('lock'); await S('lock', '1984'); await S('lockPull'); await step(.8); await S('lock', '1974'); await shot('05-lock'); await S('lockPull'); await step(1.4);
  s = await st(); check(s.lockDone, 'code 1974 (calendar 19, 7 in the photo, 4 plates)');
  await use('roomdoor'); s = await until(s => s.ch === 6, 3, .1); check(s.ch === 6, 'push the door -> the room');
  }
  if (START <= 6) {
  /* 6 the room */
  await step(2.5); await shot('06-card'); await S('_pose', 0, -19.2); await S('aim', 0, 0); s = await until(s => s.frozen, 20, .1, 'cold'); await step(1.5); await shot('06-cold');
  s = await until(s => s.her && s.her.anim === 'stand', 20, .1); await shot('06-her-torchlight');
  s = await until(s => !s.frozen, 10, .1); await step(.2, ['KeyS', 'KeyS']); for (let i = 0; i < 6; i++) await step(.1, ['KeyS']);
  s = await until(s => s.phase === 'chase', 6, .1); check(s.phase === 'chase', 'step back -> RUN');
  await S('aim', Math.PI, 0); let glances = 0, gshot = 0;
  for (let i = 0; i < 120 && (await st()).phase === 'chase'; i++) { await step(.1, ['KeyW']); const F = await S('F'); if (Math.abs(F.glance) > 2.8) { glances++; if (gshot < 2 && glances % 3 === 1) await shot('06-chase-behind' + (gshot++ ? '2' : '')); } }
  check(glances >= 4, 'the chase: two glances back at her (' + glances + ' frames)');
  s = await until(s => s.ch === 7, 8, .2); check(s.ch === 7, 'escaped the hallway: scream -> explanation');
  }
  s = await until(s => s.speaker === 'MOM', 40, .2, 'mom'); await step(.5); await p.waitForTimeout(1200); await shot('07-family'); await gl('ch7');
  s = await until(s => s.speaker === 'AUNT ALKA' || s.speaker === 'ALKA', 60, .2, 'alka'); await step(1); await shot('07-alka-confused');
  s = await until(s => s.speaker === 'DAD', 30, .2, 'dad'); s = await until(s => s.speaker === 'YOU', 30, .2, 'you'); s = await until(s => s.speaker === 'DAD', 30, .2, 'roof'); await step(1); await shot('07-roof-talk');
  { const c = await S('castPos'); check(['dad', 'mom', 'alka', 'cousin2'].every(k => c[k] && c[k][4]), 'ending: Dad, Mom, Alka and Cousin 2 are there'); }
  s = await until(s => s.page === 'end', 120, .5, 'end'); check(s.page === 'end', 'end card');
  await p.waitForTimeout(800); await shot('07-endcard');
  log.push('director ' + JSON.stringify(s.enc && s.enc.counts));
  log.push(errors.length ? 'CONSOLE ERRORS:\n  ' + errors.join('\n  ') : 'no console errors');
  console.log(log.filter(l => !l.startsWith('PASS')).join('\n'));
  console.log('PASSED ' + log.filter(l => l.startsWith('PASS')).length + ' FAILED ' + log.filter(l => l.startsWith('FAIL')).length);
  if (process.env.USAGE) { try { const u = await f.evaluate(() => __studio.usage()); require('fs').writeFileSync(process.env.USAGE, JSON.stringify(u)); } catch (e) { console.log('usage dump failed', e.message); } }
  await b.close();
})();
