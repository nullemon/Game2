// Easter eggs: discovery persistence, seasons and the lines shown when found.

const KEY = 'mosswing.secrets';

export const SECRETS = {
  retro: 'Retro cartridge',
  moon: 'The moon winked back',
  owl: 'The old owl',
  glades: 'All five glades: golden jelly unlocked',
  hat: 'The seedling in a hat',
  patience: 'A patient visitor',
  flock: 'Nobody left behind',
  seasons: 'A seasonal surprise',
};
export const SECRET_IDS = Object.keys(SECRETS);
// one hidden glade per level; finding them all unlocks the golden jelly
export const GLADES_TOTAL = 5;

export class Secrets {
  constructor() {
    this.data = { found: {}, glades: {}, skin: 'default', retro: false, first: null };
    try { Object.assign(this.data, JSON.parse(localStorage.getItem(KEY) || '{}')); } catch (e) { /* ignore */ }
    if (!this.data.first) { this.data.first = new Date().toISOString().slice(0, 10); this.save(); }
  }

  save() { try { localStorage.setItem(KEY, JSON.stringify(this.data)); } catch (e) { /* ignore */ } }

  has(id) { return !!this.data.found[id]; }
  get count() { return SECRET_IDS.filter((id) => this.data.found[id]).length; }
  get total() { return SECRET_IDS.length; }

  // returns true if newly found
  find(id) {
    if (this.data.found[id]) return false;
    this.data.found[id] = Date.now();
    this.save();
    return true;
  }

  glade(levelId) {
    if (this.data.glades[levelId]) return false;
    this.data.glades[levelId] = true;
    this.save();
    return true;
  }
  get gladeCount() { return Object.keys(this.data.glades).length; }
  // (players who earned it back when there were three glades keep it)
  get goldUnlocked() { return this.gladeCount >= GLADES_TOTAL || !!this.data.found.glades; }

  set(k, v) { this.data[k] = v; this.save(); }
}

// Season by device date (or ?season= override): 'winter' | 'halloween' | 'anniversary' | null
export function season(first, override) {
  if (override) return override === 'none' ? null : override;
  const d = new Date(), m = d.getMonth() + 1, day = d.getDate();
  if ((m === 12 && day >= 15) || (m === 1 && day <= 5)) return 'winter';
  if ((m === 10 && day >= 25) || (m === 11 && day <= 2)) return 'halloween';
  if (first) {
    const f = new Date(first + 'T00:00:00');
    if (f.getMonth() + 1 === m && f.getDate() === day && d.getFullYear() > f.getFullYear()) return 'anniversary';
  }
  return null;
}
