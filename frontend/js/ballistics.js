/* My Angry Pony — баллистика. Позже этот же расчёт должен жить на сервере. */
(function (root) {
  const CFG = root.GameConfig;
  const W = CFG.WORLD;
  const SLING = CFG.SLING;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const rad = (deg) => (deg * Math.PI) / 180;
  const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

  function pointInRect(p, r) {
    return p.x >= r.x && p.x <= r.x + r.w && p.y >= r.y && p.y <= r.y + r.h;
  }

  /* Прямая линия Pinkie: без гравитации, до выхода за поле. */
  function makeLine(angle, start) {
    const a = rad(angle);
    const dx = Math.cos(a);
    const dy = -Math.sin(a);
    const tRight = dx > 0 ? (W.width - start.x) / dx : Infinity;
    const tTop = dy < 0 ? start.y / -dy : Infinity;
    const length = Math.max(0, Math.min(tRight, tTop));
    const count = Math.ceil(length / 6);
    const points = [];
    for (let i = 0; i <= count; i++) {
      const t = (length * i) / Math.max(1, count);
      points.push({ x: start.x + dx * t, y: start.y + dy * t });
    }
    return points;
  }

  /* Обычная баллистическая траектория.
     power 0..100, формула из ТЗ с нормировкой power/100 (иначе 100*power даёт
     нереальные скорости). Точки идут с мелким шагом по времени, чтобы не
     проскакивать окна. */
  function makeTrajectory(pony, angle, power, start) {
    start = start || SLING;
    if (pony.super) return makeLine(angle, start);

    const p = clamp(power, 0, 100) / 100;
    const v0 = 100 * p * pony.powerMul;
    const g = 9.8 * pony.mass;
    const a = rad(angle);
    const vx = v0 * Math.cos(a);
    const vy = -v0 * Math.sin(a);
    const dt = 0.016;
    const points = [];
    for (let t = 0; t <= 30; t += dt) {
      const x = start.x + vx * t;
      const y = start.y + vy * t + 0.5 * g * t * t;
      points.push({ x, y });
      if (y > W.groundY + 180 || x > W.width + 180 || y < -220 || x < -180) break;
    }
    return points;
  }

  /* Первое столкновение.
     Вход в окно/дверь разрешает пролёт внутрь; взрыв происходит уже внутри,
     когда пони упирается во внутреннюю стену/пол. */
  function traceTrajectory(points, level) {
    if (!points.length) return { type: 'outside', x: SLING.x, y: SLING.y, pointIndex: 0 };
    const rooms = level.rooms || [];
    let insideRoom = null;
    let insideIndex = -1;

    for (let i = 0; i < points.length; i++) {
      const p = points[i];

      if (insideRoom) {
        if (pointInRect(p, insideRoom)) {
          insideIndex = i;
          continue;
        }
        const last = points[Math.max(insideIndex, 0)];
        return { type: 'inside', x: last.x, y: last.y, roomId: insideRoom.id, pointIndex: Math.max(insideIndex, 0) };
      }

      let entered = null;
      for (const room of rooms) {
        if (room.window && pointInRect(p, room.window)) { entered = room; break; }
      }
      if (entered) {
        insideRoom = entered;
        insideIndex = i;
        continue;
      }

      for (const room of rooms) {
        if (pointInRect(p, room)) {
          return { type: 'outside', x: p.x, y: p.y, roomId: room.id, pointIndex: i };
        }
      }

      if (p.y >= W.groundY) {
        return { type: 'ground', x: p.x, y: p.y, pointIndex: i };
      }
      if (p.x < 0 || p.x > W.width || p.y < 0) {
        return { type: 'outside', x: p.x, y: p.y, pointIndex: i };
      }
    }

    const last = points[points.length - 1];
    return { type: 'outside', x: last.x, y: last.y, pointIndex: points.length - 1 };
  }

  function enemiesInRadius(enemies, point, radius) {
    return enemies.filter(e => e.alive && dist(e, point) <= radius);
  }

  /* Второй пони взорвался рядом с лежащей Fluttershy? */
  function checkCombo(point, lying, pony, radius = CFG.COMBO_DISTANCE) {
    if (!pony || pony.super || pony.comboOnly) return null;
    let best = null;
    let bestD = Infinity;
    for (const f of lying) {
      const d = dist(point, f);
      if (d <= radius && d < bestD) { best = f; bestD = d; }
    }
    return best;
  }

  /* Pinkie: все враги в полосе ±15 px от луча. */
  function pinkieKills(enemies, start, angle, linePoints) {
    const a = rad(angle);
    const dx = Math.cos(a);
    const dy = -Math.sin(a);
    const total = linePoints && linePoints.length ? dist(linePoints[0], linePoints[linePoints.length - 1]) : 2000;
    return enemies.filter(e => {
      if (!e.alive) return false;
      const rx = e.x - start.x;
      const ry = e.y - start.y;
      const along = rx * dx + ry * dy;
      if (along < 0 || along > total) return false;
      const perp = Math.abs(rx * dy - ry * dx);
      return perp <= CFG.PINKIE_BAND / 2;
    });
  }

  function calcShotScore(killed, combo, levelMul) {
    return Math.round(100 * killed * (combo ? 2 : 1) * levelMul);
  }
  function calcUnusedBonus(shotsLeft) { return 50 * Math.max(0, shotsLeft); }

  function validateShot(angle, power) {
    return Number.isFinite(angle) && Number.isFinite(power) && angle >= 0 && angle <= 89 && power >= 0 && power <= 100;
  }

  root.Ballistics = {
    clamp, rad, dist, pointInRect, makeTrajectory, makeLine, traceTrajectory,
    enemiesInRadius, checkCombo, pinkieKills, calcShotScore, calcUnusedBonus, validateShot
  };
})(typeof window !== 'undefined' ? window : globalThis);
