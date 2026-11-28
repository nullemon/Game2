// Lightweight pooled particle system (world space).

export class Particles {
  constructor(max = 900) {
    this.max = max;
    this.list = [];
  }

  add(p) {
    if (this.list.length >= this.max) this.list.shift();
    p.life = p.life ?? 1;
    p.age = 0;
    p.vx = p.vx ?? 0; p.vy = p.vy ?? 0;
    p.rot = p.rot ?? Math.random() * Math.PI * 2;
    p.vr = p.vr ?? 0;
    p.size = p.size ?? 4;
    p.grav = p.grav ?? 0;
    p.drag = p.drag ?? 0.98;
    this.list.push(p);
    return p;
  }

  // kind: 'spark' (additive dot), 'puff' (soft blob), 'feather' (rotating sliver), 'ring'
  burst(x, y, { n = 10, kind = 'spark', color = '#fff', speed = 120, life = 0.8, size = 4, grav = 0, spread = Math.PI * 2, dir = 0, drag = 0.95 } = {}) {
    for (let i = 0; i < n; i++) {
      const a = dir + (Math.random() - 0.5) * spread;
      const s = speed * (0.35 + Math.random() * 0.65);
      this.add({
        x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s, kind, color,
        life: life * (0.6 + Math.random() * 0.6), size: size * (0.6 + Math.random() * 0.8),
        grav, drag, vr: (Math.random() - 0.5) * 8,
      });
    }
  }

  update(dt) {
    const L = this.list;
    let w = 0;
    for (let i = 0; i < L.length; i++) {
      const p = L[i];
      p.age += dt;
      if (p.age >= p.life) continue;
      const d = Math.pow(p.drag, dt * 60);
      p.vx *= d; p.vy = p.vy * d + p.grav * dt;
      if (p.kind === 'feather') { p.vx += Math.sin(p.age * 5 + p.rot) * 30 * dt; }
      p.x += p.vx * dt; p.y += p.vy * dt;
      p.rot += p.vr * dt;
      L[w++] = p;
    }
    L.length = w;
  }
}
