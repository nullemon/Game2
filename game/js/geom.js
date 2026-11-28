// Geometry helpers: polyline sampling, polygon triangulation.

export function yAt(poly, x) {
  if (x <= poly[0][0]) return poly[0][1];
  // binary search
  let lo = 0, hi = poly.length - 1;
  if (x >= poly[hi][0]) return poly[hi][1];
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (poly[mid][0] <= x) lo = mid; else hi = mid;
  }
  const [x0, y0] = poly[lo], [x1, y1] = poly[hi];
  const t = x1 === x0 ? 0 : (x - x0) / (x1 - x0);
  return y0 + (y1 - y0) * t;
}

export function signedArea(pts) {
  let a = 0;
  for (let i = 0; i < pts.length; i++) {
    const [x0, y0] = pts[i], [x1, y1] = pts[(i + 1) % pts.length];
    a += x0 * y1 - x1 * y0;
  }
  return a / 2;
}

function pointInTri(p, a, b, c) {
  const d1 = (p[0] - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (p[1] - b[1]);
  const d2 = (p[0] - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (p[1] - c[1]);
  const d3 = (p[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (p[1] - a[1]);
  const neg = d1 < 0 || d2 < 0 || d3 < 0, pos = d1 > 0 || d2 > 0 || d3 > 0;
  return !(neg && pos);
}

// Ear clipping for a simple polygon. Returns list of triangles [[p,p,p],...]
export function triangulate(input) {
  let pts = input.slice();
  if (signedArea(pts) < 0) pts.reverse(); // make positive orientation
  const tris = [];
  let guard = 0;
  while (pts.length > 3 && guard++ < 5000) {
    let clipped = false;
    for (let i = 0; i < pts.length; i++) {
      const a = pts[(i + pts.length - 1) % pts.length], b = pts[i], c = pts[(i + 1) % pts.length];
      const cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
      if (cross <= 0) continue; // reflex
      let inside = false;
      for (const p of pts) {
        if (p === a || p === b || p === c) continue;
        if (pointInTri(p, a, b, c)) { inside = true; break; }
      }
      if (inside) continue;
      tris.push([a, b, c]);
      pts.splice(i, 1);
      clipped = true;
      break;
    }
    if (!clipped) break;
  }
  if (pts.length === 3) tris.push(pts);
  return tris;
}

// Merge adjacent triangles into larger convex polygons (fewer internal edges).
export function convexMerge(tris) {
  const polys = tris.map((t) => t.slice());
  const isConvex = (p) => {
    let sign = 0;
    for (let i = 0; i < p.length; i++) {
      const a = p[i], b = p[(i + 1) % p.length], c = p[(i + 2) % p.length];
      const cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]);
      if (Math.abs(cr) < 1e-6) continue;
      const s = Math.sign(cr);
      if (sign === 0) sign = s; else if (s !== sign) return false;
    }
    return true;
  };
  let merged = true;
  while (merged) {
    merged = false;
    outer: for (let i = 0; i < polys.length; i++) {
      for (let j = i + 1; j < polys.length; j++) {
        const A = polys[i], B = polys[j];
        // find shared edge A[k]->A[k+1] == B[m+1]->B[m]
        for (let k = 0; k < A.length; k++) {
          const a0 = A[k], a1 = A[(k + 1) % A.length];
          for (let m = 0; m < B.length; m++) {
            const b0 = B[m], b1 = B[(m + 1) % B.length];
            if (a0 === b1 && a1 === b0) {
              // build merged polygon: A from a1 around to a0, then B from b0+1.. to b1-1
              const res = [];
              for (let t = 0; t < A.length; t++) res.push(A[(k + 1 + t) % A.length]);
              for (let t = 2; t < B.length; t++) res.push(B[(m + t) % B.length]);
              if (res.length <= 8 && isConvex(res)) {
                polys[i] = res; polys.splice(j, 1); merged = true; break outer;
              }
            }
          }
        }
      }
    }
  }
  return polys;
}

export function centroid(pts) {
  let x = 0, y = 0, a = 0;
  for (let i = 0; i < pts.length; i++) {
    const [x0, y0] = pts[i], [x1, y1] = pts[(i + 1) % pts.length];
    const f = x0 * y1 - x1 * y0;
    x += (x0 + x1) * f; y += (y0 + y1) * f; a += f;
  }
  if (Math.abs(a) < 1e-9) return [pts[0][0], pts[0][1]];
  a *= 0.5;
  return [x / (6 * a), y / (6 * a)];
}

export const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
export const lerp = (a, b, t) => a + (b - a) * t;

// Douglas-Peucker simplification of an open polyline.
export function simplify(pts, tol = 2.5) {
  if (pts.length < 3) return pts.slice();
  const keep = new Uint8Array(pts.length);
  keep[0] = keep[pts.length - 1] = 1;
  const stack = [[0, pts.length - 1]];
  while (stack.length) {
    const [a, b] = stack.pop();
    const [ax, ay] = pts[a], [bx, by] = pts[b];
    const dx = bx - ax, dy = by - ay, len = Math.hypot(dx, dy) || 1;
    let best = -1, bd = tol;
    for (let i = a + 1; i < b; i++) {
      const d = Math.abs((pts[i][0] - ax) * dy - (pts[i][1] - ay) * dx) / len;
      if (d > bd) { bd = d; best = i; }
    }
    if (best >= 0) { keep[best] = 1; stack.push([a, best], [best, b]); }
  }
  return pts.filter((_, i) => keep[i]);
}

export function simplifyClosed(pts, tol = 2) {
  if (pts.length < 8) return pts.slice();
  const half = pts.length >> 1;
  const a = simplify(pts.slice(0, half + 1), tol), b = simplify(pts.slice(half).concat([pts[0]]), tol);
  return a.slice(0, -1).concat(b.slice(0, -1));
}
