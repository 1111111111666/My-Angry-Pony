/* My Angry Pony — Canvas-игра (пока полностью на клиенте, данные — заглушки). */
(function (root) {
  const CFG = root.GameConfig;
  const B = root.Ballistics;
  const W = CFG.WORLD;
  const SLING = CFG.SLING;
  const PONIES = CFG.PONIES;
  const clamp = B.clamp;
  const TAU = Math.PI * 2;

  const ENEMY_TYPES = ['enemy1', 'enemy2', 'enemy3', 'enemy4'];

  class Game {
    constructor(canvas, options = {}) {
      this.canvas = canvas;
      this.ctx = canvas.getContext('2d');
      this.onWin = options.onWin || (() => {});
      this.onLose = options.onLose || (() => {});
      this.onConflict = options.onConflict || null;
      this.onNetworkError = options.onNetworkError || null;
      this.onShot = options.onShot || null;
      this.ui = {
        level: document.getElementById('hudLevel'),
        score: document.getElementById('hudScore'),
        shots: document.getElementById('hudShots'),
        strip: document.getElementById('ponyStrip'),
        hint: document.getElementById('aimHint')
      };

      this.images = {};
      this.active = false;
      this.pendingShot = Promise.resolve();
      this.waitingForShot = false;
      this.paused = false;
      this.raf = null;
      this.lastTs = 0;
      this.timers = [];
      this.level = null;
      this.enemies = [];
      this.lying = [];
      this.fx = [];
      this.texts = [];
      this.aim = null;
      this.flight = null;
      this.selectedId = null;
      this.ended = false;
      this.won = false;
      this.score = 0;
      this.shotsLeft = 0;
      this.pinkieShotsLeft = 0;
      this.fluttershyShotsLeft = Infinity;
      this.allowed = [];
      this.hintUsed = false;

      this.boundTick = this.tick.bind(this);

      this.canvas.addEventListener('pointerdown', (e) => this.onPointerDown(e));
      this.canvas.addEventListener('pointermove', (e) => this.onPointerMove(e));
      this.canvas.addEventListener('pointerup', (e) => this.onPointerUp(e));
      this.canvas.addEventListener('pointercancel', (e) => this.onPointerCancel(e));
      if (this.ui.strip) {
        this.ui.strip.addEventListener('click', (e) => {
          const btn = e.target.closest('[data-pony]');
          if (btn) this.selectPony(btn.dataset.pony);
        });
      }
    }

    loadImage(id, src) {
      if (this.images[id]) return Promise.resolve(this.images[id]);
      const img = new Image();
      img.decoding = 'async';
      this.images[id] = img;
      const ready = new Promise((resolve) => {
        img.onload = () => resolve(img);
        img.onerror = () => resolve(img);
      });
      img.src = src;
      return ready;
    }

    prepareLevel(level) {
      for (const id of level.allowedPonies) this.loadImage(id, PONIES[id].sprite);
      for (const id of ENEMY_TYPES) this.loadImage(id, `assets/enemies/${id}.webp`);
      for (const id of ['bam1', 'bam2']) this.loadImage(id, `assets/effects/${id}.webp`);
      return this.loadImage(`level${level.id}`, `assets/levels/level${level.id}.webp`);
    }

    /* ---------- состояние ---------- */
    start(level, restoredState = null) {
      this.clearTimers();
      const saved = restoredState && restoredState.levelId === level.id ? restoredState : null;
      const killed = new Set(saved && Array.isArray(saved.killedIds) ? saved.killedIds : []);
      this.level = level;
      this.allowed = level.allowedPonies.slice();
      this.maxShots = level.maxShots;
      this.shotsLeft = saved ? Number(saved.shotsLeft) : level.maxShots;
      this.pinkieShotsLeft = saved ? Number(saved.pinkieShotsLeft || 0) : (level.pinkieShots || 0);
      this.fluttershyShotsLeft = saved
        ? (Number.isFinite(saved.fluttershyShotsLeft) ? saved.fluttershyShotsLeft : Infinity)
        : (Number.isFinite(level.fluttershyShots) ? level.fluttershyShots : Infinity);
      this.score = saved ? Number(saved.score || 0) : 0;
      this.ended = false;
      this.won = false;
      this.paused = false;
      this.hintUsed = saved ? this.shotsLeft < this.maxShots : false;
      this.aim = null;
      this.flight = null;
      this.fx = [];
      this.texts = [];
      this.lying = saved && Array.isArray(saved.lying)
        ? saved.lying.map(item => ({ x: Number(item.x), y: Number(item.y) }))
        : [];
      this.enemies = level.enemies.map(e => ({
        ...e,
        hp: 1,
        maxHp: 1,
        alive: !killed.has(e.id)
      }));
      this.selectedId = null;
      this.refreshSelected();
      this.active = true;
      this.pendingShot = Promise.resolve();
      this.waitingForShot = false;
      this.lastTs = 0;
      this.updateHud();
      this.renderPonyStrip();
      this.updateHint();
      this.ensureLoop();
    }

    stop() {
      this.active = false;
      this.paused = false;
      this.aim = null;
      this.flight = null;
      this.ended = false;
      this.clearTimers();
      if (this.raf) cancelAnimationFrame(this.raf);
      this.raf = null;
      this.lastTs = 0;
      this.updateHint();
    }

    setPaused(value) {
      if (!this.active || this.ended) return;
      this.paused = !!value;
      if (this.paused) this.aim = null;
      this.updateHint();
    }

    clearTimers() {
      for (const id of this.timers) clearTimeout(id);
      this.timers = [];
    }
    schedule(fn, ms) { this.timers.push(setTimeout(fn, ms)); }

    ensureLoop() {
      if (!this.raf) this.raf = requestAnimationFrame(this.boundTick);
    }

    ponyAvailable(id) {
      const p = PONIES[id];
      if (!p || !this.allowed.includes(id)) return false;
      if (p.super && this.pinkieShotsLeft <= 0) return false;
      if (id === 'fluttershy' && this.fluttershyShotsLeft <= 0) return false;
      return true;
    }
    refreshSelected() {
      if (!this.selectedId || !this.ponyAvailable(this.selectedId)) {
        this.selectedId = this.allowed.find(id => this.ponyAvailable(id)) || null;
      }
    }
    canShoot() {
      return this.active && !this.paused && !this.ended && !this.flight && !this.waitingForShot && this.shotsLeft > 0 &&
        !!this.selectedId && this.ponyAvailable(this.selectedId);
    }

    selectPony(id) {
      if (!this.active || this.paused || this.ended || this.flight) return;
      if (!this.ponyAvailable(id)) return;
      this.selectedId = id;
      this.renderPonyStrip();
      this.updateHint();
    }

    updateHud() {
      if (!this.level) return;
      if (this.ui.level) this.ui.level.textContent = `Уровень ${this.level.id}`;
      if (this.ui.score) this.ui.score.textContent = `Очки: ${this.score}`;
      if (this.ui.shots) this.ui.shots.textContent = `Выстрелы: ${this.shotsLeft}`;
    }

    updateHint() {
      if (!this.ui.hint) return;
      const show = this.level && this.level.id === 1 && this.active && !this.paused && !this.ended && !this.flight && !this.hintUsed;
      this.ui.hint.classList.toggle('hidden', !show);
    }

    renderPonyStrip() {
      if (!this.ui.strip) return;
      const busy = this.ended || this.paused || !!this.flight || !!this.aim;
      this.ui.strip.innerHTML = CFG.PONY_ORDER.map(id => {
        const p = PONIES[id];
        const allowed = this.allowed.includes(id);
        const flutterLimited = id === 'fluttershy' && Number.isFinite(this.fluttershyShotsLeft);
        const limit = (p.super && this.pinkieShotsLeft <= 0) || (flutterLimited && this.fluttershyShotsLeft <= 0);
        const disabled = busy || !allowed || limit;
        const selected = id === this.selectedId;
        const badge = p.super && allowed
          ? `×${this.pinkieShotsLeft}`
          : (flutterLimited && allowed ? `×${this.fluttershyShotsLeft}` : '');
        const title = !allowed ? `${p.name} — не на этом уровне` :
          (limit ? `${p.name} — выстрелы закончились` : `${p.name}: ${p.role}`);
        return `<button type="button" class="pony-pick ${selected ? 'selected' : ''} ${disabled ? 'is-disabled' : ''}"
          data-pony="${id}" title="${title}" aria-label="${title}" aria-pressed="${selected ? 'true' : 'false'}"
          style="--pony-color:${p.color}" ${disabled ? 'disabled' : ''}>
          <img src="${p.sprite}" alt=""><span class="pony-badge">${badge}</span>
        </button>`;
      }).join('');
    }

    /* ---------- ввод ---------- */
    toWorld(e) {
      const r = this.canvas.getBoundingClientRect();
      const isRotatedPhone = window.matchMedia('(orientation: portrait) and (max-width: 760px) and (pointer: coarse)').matches;
      if (isRotatedPhone) {
        return {
          x: ((e.clientY - r.top) / r.height) * W.width,
          y: ((r.right - e.clientX) / r.width) * W.height
        };
      }
      return {
        x: ((e.clientX - r.left) / r.width) * W.width,
        y: ((e.clientY - r.top) / r.height) * W.height
      };
    }

    onPointerDown(e) {
      if (!this.canShoot()) return;
      const p = this.toWorld(e);
      if (B.dist(p, SLING) > 320) return;
      this.aim = {
        pointerId: e.pointerId,
        pointer: p,
        power: 0,
        angle: 45,
        launchDir: { x: Math.cos(Math.PI / 4), y: -Math.sin(Math.PI / 4) },
        ponyPos: { x: SLING.x, y: SLING.y },
        preview: null
      };
      try { this.canvas.setPointerCapture(e.pointerId); } catch (_) {}
      this.renderPonyStrip();
      this.updateHint();
      this.onPointerMove(e);
      e.preventDefault();
    }

    onPointerMove(e) {
      if (!this.aim || e.pointerId !== this.aim.pointerId) return;
      const p = this.toWorld(e);
      const dx = p.x - SLING.x;
      const dy = p.y - SLING.y;
      const raw = Math.hypot(dx, dy);
      if (raw < 2) return;
      let angle = (Math.atan2(dy, -dx) * 180) / Math.PI;
      angle = clamp(angle, 0, 89);
      const power = clamp((raw / CFG.MAX_DRAG) * 100, 0, 100);
      const a = B.rad(angle);
      const launchDir = { x: Math.cos(a), y: -Math.sin(a) };
      const pull = Math.min(raw, CFG.MAX_DRAG);
      const pony = PONIES[this.selectedId];
      if (!pony) return;
      const points = B.makeTrajectory(pony, angle, power, SLING);
      const collision = pony.super
        ? { type: 'line', pointIndex: points.length - 1 }
        : B.traceTrajectory(points, this.level);
      const end = Math.max(0, Math.min(collision.pointIndex, points.length - 1));
      const trimmed = points.slice(0, end + 1);
      this.aim = {
        ...this.aim,
        pointer: p,
        power,
        angle,
        launchDir,
        ponyPos: { x: SLING.x - launchDir.x * pull, y: SLING.y - launchDir.y * pull },
        preview: { points: trimmed, collision, pony }
      };
      e.preventDefault();
    }

    onPointerUp(e) {
      if (!this.aim || e.pointerId !== this.aim.pointerId) return;
      const shot = { angle: this.aim.angle, power: this.aim.power };
      this.aim = null;
      try { this.canvas.releasePointerCapture(e.pointerId); } catch (_) {}
      if (shot.power > 4 && this.canShoot()) this.fireShot(shot);
      else { this.renderPonyStrip(); this.updateHint(); }
    }

    onPointerCancel(e) {
      if (!this.aim || e.pointerId !== this.aim.pointerId) return;
      this.aim = null;
      this.renderPonyStrip();
      this.updateHint();
    }

    fireShot(shot) {
      const pony = PONIES[this.selectedId];
      if (!pony || this.shotsLeft <= 0) return;
      const snapshot = {
        shotsLeft: this.shotsLeft,
        score: this.score,
        selectedId: this.selectedId,
        hintUsed: this.hintUsed,
        pinkieShotsLeft: this.pinkieShotsLeft,
        fluttershyShotsLeft: this.fluttershyShotsLeft,
        lying: this.lying.map(item => ({ ...item })),
        enemies: this.enemies.map(enemy => ({ ...enemy }))
      };
      this.waitingForShot = true;
      const request = this.onShot
        ? Promise.resolve(this.onShot({
            levelId: this.level.id,
            ponyId: pony.id,
            angle: shot.angle,
            power: shot.power
          })).then(
            response => {
              this.waitingForShot = false;
              return { ok: true, response };
            },
            error => {
              this.waitingForShot = false;
              if (this.flight && this.flight.snapshot === snapshot) this.flight = null;
              this.restoreSnapshot(snapshot);
              if (error && error.status === 409) {
                if (this.onConflict) Promise.resolve(this.onConflict(error)).catch(() => {});
              } else if (this.onNetworkError) {
                Promise.resolve(this.onNetworkError(error)).catch(() => {});
              }
              return { ok: false, error };
            }
          )
        : Promise.resolve({ ok: true });
      this.pendingShot = request;
      const points = B.makeTrajectory(pony, shot.angle, shot.power, SLING);
      const collision = pony.super
        ? { type: 'line', pointIndex: points.length - 1 }
        : B.traceTrajectory(points, this.level);
      const end = Math.max(0, Math.min(collision.pointIndex, points.length - 1));
      const clipped = points.slice(0, end + 1);
      const duration = pony.super ? 1100 : clamp(1000 + clipped.length * 0.5, 1000, 1750);
      this.flight = {
        pony, angle: shot.angle, power: shot.power,
        points: clipped, collision, elapsed: 0, duration, resolved: false, snapshot, request
      };
    }

    /* ---------- игровой цикл ---------- */
    tick(ts) {
      if (!this.active) { this.raf = null; return; }
      const dt = Math.min(0.05, this.lastTs ? (ts - this.lastTs) / 1000 : 0);
      this.lastTs = ts;
      if (!this.paused) this.update(dt);
      this.draw();
      this.raf = requestAnimationFrame(this.boundTick);
    }

    update(dt) {
      if (this.flight) {
        this.flight.elapsed += dt * 1000;
        if (this.flight.elapsed >= this.flight.duration) this.resolveFlight(this.flight);
      }
      for (const f of this.fx) f.age += dt;
      this.fx = this.fx.filter(f => f.age < f.life);
      for (const t of this.texts) t.age += dt;
      this.texts = this.texts.filter(t => t.age < t.life);
    }

    addFx(fx) { this.fx.push({ ...fx, age: 0 }); }
    addText(x, y, text, color = '#ffffff', size = 28) {
      this.texts.push({ x, y, text, color, size, age: 0, life: 1.15 });
    }

    async resolveFlight(flight) {
      if (flight !== this.flight || flight.resolved) return;
      flight.resolved = true;
      this.flight = null;
      const outcome = await flight.request;
      if (!outcome.ok) return;
      this.shotsLeft--;
      this.hintUsed = true;
      if (flight.pony.super) this.pinkieShotsLeft = Math.max(0, this.pinkieShotsLeft - 1);
      if (flight.pony.id === 'fluttershy' && Number.isFinite(this.fluttershyShotsLeft)) {
        this.fluttershyShotsLeft = Math.max(0, this.fluttershyShotsLeft - 1);
      }
      this.updateHud();
      this.renderPonyStrip();
      this.updateHint();
      const pony = flight.pony;
      const collision = flight.collision;
      const levelMul = this.level.levelMul;
      let killed = 0;
      let combo = false;
      let scoreDelta = 0;

      if (pony.comboOnly && collision.type === 'inside') {
        const room = this.level.rooms.find(r => r.id === collision.roomId);
        const lieX = room ? clamp(collision.x, room.x + 41, room.x + room.w - 41) : collision.x;
        const lieY = room ? room.y + room.h - 41 : collision.y;
        this.lying.push({ x: lieX, y: lieY, ponyId: 'fluttershy' });
        this.addText(lieX, lieY - 44, 'Ждёт пару…', '#fff2a8', 22);
      } else if (pony.super) {
        const victims = B.pinkieKills(this.enemies, SLING, flight.angle, flight.points);
        for (const e of victims) {
          e.alive = false; e.hp = 0; killed++;
          this.addFx({ type: 'burst', image: 'bam1', x: e.x, y: e.y, size: 145, life: 1.05 });
        }
        const last = flight.points[flight.points.length - 1];
        this.addFx({ type: 'beam', x1: SLING.x, y1: SLING.y, x2: last.x, y2: last.y, life: 0.5 });
        scoreDelta = B.calcShotScore(killed, false, levelMul);
        if (killed > 0) this.addText(last.x - 80, last.y + 50, `СУПЕР! +${scoreDelta}`, '#ff6fb5', 30);
        else this.addText(last.x - 60, last.y + 50, 'СУПЕР!', '#ff6fb5', 30);
      } else if (collision.type === 'inside') {
        const hitRadius = pony.radius + CFG.ENEMY_HIT_PADDING;
        const comboPony = B.checkCombo(collision, this.lying, pony, hitRadius);
        combo = !!comboPony;
        const radius = hitRadius * (combo ? 1.5 : 1);
        const victims = B.enemiesInRadius(this.enemies, collision, radius);
        for (const e of victims) {
          e.alive = false;
          e.hp = 0;
          killed++;
        }
        if (comboPony) this.lying = this.lying.filter(f => f !== comboPony);
        scoreDelta = B.calcShotScore(killed, combo, levelMul);
        this.addFx({
          type: 'burst', image: combo ? 'bam2' : 'bam1',
          x: collision.x, y: collision.y, size: combo ? 180 : 150, life: combo ? 1.25 : 1.05
        });
        if (combo) this.addText(collision.x, collision.y - 55, 'КОМБО ×2', '#ff4f9e', 34);
        else if (killed > 0) this.addText(collision.x, collision.y - 55, `+${scoreDelta}`, '#ffe14d', 30);
        else this.addText(collision.x, collision.y - 55, 'Мимо', '#ffffff', 24);
      } else {
        this.addText(collision.x, collision.y - 45, 'Мимо', '#ffffff', 22);
      }

      if (scoreDelta) {
        this.score += scoreDelta;
        this.updateHud();
      }

      const won = this.enemies.length > 0 && this.enemies.every(e => !e.alive);
      if (won) {
        const bonus = B.calcUnusedBonus(this.shotsLeft);
        this.score += bonus;
        this.updateHud();
        this.ended = true;
        this.won = true;
        this.selectedId = null;
        if (bonus > 0) this.addText(SLING.x + 20, 180, `Бонус +${bonus}`, '#d8ff9a', 30);
        this.renderPonyStrip();
        this.updateHint();
        const result = this.result();
        this.schedule(() => this.onWin(result), 900);
      } else if (this.shotsLeft <= 0) {
        this.ended = true;
        this.won = false;
        this.selectedId = null;
        this.renderPonyStrip();
        this.updateHint();
        const result = this.result();
        this.schedule(() => this.onLose(result), 900);
      } else {
        this.refreshSelected();
        this.renderPonyStrip();
        this.updateHint();
      }
    }

    restoreSnapshot(snapshot) {
      this.clearTimers();
      this.shotsLeft = snapshot.shotsLeft;
      this.score = snapshot.score;
      this.hintUsed = snapshot.hintUsed;
      this.pinkieShotsLeft = snapshot.pinkieShotsLeft;
      this.fluttershyShotsLeft = snapshot.fluttershyShotsLeft;
      this.selectedId = snapshot.selectedId;
      this.lying = snapshot.lying;
      this.enemies = snapshot.enemies;
      this.ended = false;
      this.won = false;
      this.flight = null;
      this.refreshSelected();
      this.updateHud();
      this.renderPonyStrip();
      this.updateHint();
    }

    result() {
      return {
        levelId: this.level.id,
        score: this.score,
        shotsLeft: this.shotsLeft,
        maxShots: this.maxShots,
        won: this.won,
        stars: this.shotsLeft >= 2 ? 3 : this.shotsLeft === 1 ? 2 : 1
      };
    }

    /* ---------- рисование ---------- */
    tickProgress(flight) {
      if (!flight || !flight.points.length) return { x: SLING.x, y: SLING.y };
      const t = clamp(flight.elapsed / flight.duration, 0, 1);
      const pos = t * (flight.points.length - 1);
      const i = Math.floor(pos);
      const j = Math.min(flight.points.length - 1, i + 1);
      const k = pos - i;
      const a = flight.points[i];
      const b = flight.points[j];
      return { x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k };
    }

    draw() {
      const ctx = this.ctx;
      ctx.clearRect(0, 0, W.width, W.height);
      this.drawBackdrop(ctx);
      if (this.level) {
        for (const room of this.level.rooms) this.drawRoom(ctx, room);
        for (const e of this.enemies) if (e.alive) this.drawEnemy(ctx, e);
        for (const f of this.lying) this.drawLyingFluttershy(ctx, f);
      }
      this.drawBursts(ctx);
      this.drawSlingshot(ctx);
      if (this.aim) this.drawAimPreview(ctx, this.aim);
      if (this.canShoot() && this.selectedId) {
        const pos = this.aim ? this.aim.ponyPos : { x: SLING.x, y: SLING.y };
        this.drawPony(ctx, this.selectedId, pos.x, pos.y, 92, 1);
      }
      if (this.flight) {
        const pos = this.tickProgress(this.flight);
        if (this.flight.pony.super) {
          const g = ctx.createLinearGradient(SLING.x, SLING.y, pos.x, pos.y);
          g.addColorStop(0, 'rgba(255, 110, 200, 0)');
          g.addColorStop(1, 'rgba(255, 110, 200, .8)');
          ctx.save(); ctx.strokeStyle = g; ctx.lineWidth = 14; ctx.lineCap = 'round';
          ctx.beginPath(); ctx.moveTo(SLING.x, SLING.y); ctx.lineTo(pos.x, pos.y); ctx.stroke(); ctx.restore();
        }
        const t = clamp(this.flight.elapsed / this.flight.duration, 0, 1);
        for (let i = 0; i < 6; i++) {
          const tt = Math.max(0, t - i * 0.035);
          const idx = tt * (this.flight.points.length - 1);
          const p = this.flight.points[Math.floor(idx)] || this.flight.points[0];
          ctx.save(); ctx.globalAlpha = 0.25 * (1 - i / 6); ctx.fillStyle = this.flight.pony.color;
          ctx.beginPath(); ctx.arc(p.x, p.y, 14 - i, 0, TAU); ctx.fill(); ctx.restore();
        }
        this.drawPony(ctx, this.flight.pony.id, pos.x, pos.y, 92, 1);
      }
      this.drawEffects(ctx);
      this.drawTexts(ctx);
    }

    drawBackdrop(ctx) {
      ctx.fillStyle = '#9edcff';
      ctx.fillRect(0, 0, W.width, W.height);
      const levelImage = this.level ? this.images[`level${this.level.id}`] : null;
      if (levelImage && levelImage.complete && levelImage.naturalWidth) {
        const scale = Math.max(W.width / levelImage.naturalWidth, W.height / levelImage.naturalHeight);
        const width = levelImage.naturalWidth * scale;
        const height = levelImage.naturalHeight * scale;
        const offsetY = this.level && [1, 3].includes(this.level.id) ? 25 : 0;
        ctx.drawImage(levelImage, (W.width - width) / 2, (W.height - height) / 2 + offsetY, width, height);
      }
    }

    drawRoom(ctx, room) {
      const w = room.w, h = room.h;
      ctx.save();
      // комната
      this.roundRect(ctx, room.x, room.y, w, h, 20);
      ctx.fillStyle = '#f9efff'; ctx.fill();
      ctx.lineWidth = 7; ctx.strokeStyle = '#5b3a91'; ctx.stroke();
      // внутренняя рамка
      this.roundRect(ctx, room.x + 12, room.y + 12, w - 24, h - 24, 12);
      ctx.lineWidth = 2; ctx.strokeStyle = 'rgba(153,121,208,.55)'; ctx.stroke();
      // каменная кладка
      ctx.save();
      this.roundRect(ctx, room.x + 12, room.y + 12, w - 24, h - 24, 12);
      ctx.clip();
      ctx.strokeStyle = 'rgba(146,117,198,.22)'; ctx.lineWidth = 2;
      for (let y = room.y + 36; y < room.y + h; y += 28) {
        ctx.beginPath(); ctx.moveTo(room.x, y); ctx.lineTo(room.x + w, y); ctx.stroke();
      }
      ctx.restore();
      // пол
      ctx.beginPath(); ctx.rect(room.x + 8, room.y + h - 28, w - 16, 20); ctx.fillStyle = 'rgba(219,187,234,.7)'; ctx.fill();

      // окно-проём
      const win = room.window;
      if (win) {
        this.roundRect(ctx, win.x - 3, win.y - 4, win.w + 6, win.h + 8, 11);
        ctx.fillStyle = '#51317f'; ctx.fill();
        this.roundRect(ctx, win.x + 3, win.y + 3, win.w - 6, win.h - 6, 8);
        const glow = ctx.createLinearGradient(win.x, win.y, win.x + win.w, win.y + win.h);
        glow.addColorStop(0, '#fff7b0'); glow.addColorStop(1, '#ffd36e');
        ctx.fillStyle = glow; ctx.fill();
        ctx.strokeStyle = 'rgba(120,80,40,.35)'; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.moveTo(win.x + win.w / 2, win.y + 5); ctx.lineTo(win.x + win.w / 2, win.y + win.h - 5); ctx.stroke();
        ctx.fillStyle = 'rgba(255,255,255,.65)';
        for (let i = 0; i < 3; i++) {
          const sx = win.x + 8 + ((i * 13) % Math.max(10, win.w - 18));
          const sy = win.y + 18 + ((i * 23) % Math.max(10, win.h - 35));
          ctx.beginPath(); ctx.arc(sx, sy, 2.4, 0, TAU); ctx.fill();
        }
      }
      ctx.restore();
    }

    drawEnemy(ctx, e) {
      ctx.save();
      ctx.translate(e.x, e.y);
      ctx.fillStyle = 'rgba(70,35,100,.18)';
      ctx.beginPath(); ctx.ellipse(0, 38, 34, 10, 0, 0, TAU); ctx.fill();
      const img = this.images[e.type];
      if (img && img.complete && img.naturalWidth) {
        const size = 86;
        ctx.shadowColor = 'rgba(61, 32, 104, .3)';
        ctx.shadowBlur = 10;
        ctx.shadowOffsetY = 5;
        ctx.drawImage(img, -size / 2, -size / 2, size, size);
      } else {
        ctx.fillStyle = '#8f62d8';
        ctx.strokeStyle = '#4b2c8a';
        ctx.lineWidth = 4;
        ctx.beginPath(); ctx.arc(0, 0, 34, 0, TAU); ctx.fill(); ctx.stroke();
      }
      ctx.restore();
    }

    drawLyingFluttershy(ctx, f) {
      this.drawPony(ctx, 'fluttershy', f.x, f.y, 82, 0.95);
    }

    drawSlingshot(ctx) {
      const S = SLING;
      const leftTip = { x: S.x - 30, y: S.y - 18 };
      const rightTip = { x: S.x + 30, y: S.y - 18 };
      const rest = this.aim ? this.aim.ponyPos : { x: S.x, y: S.y };
      ctx.save();
      ctx.lineCap = 'round';
      // резинки
      ctx.strokeStyle = '#5a3554'; ctx.lineWidth = 8;
      ctx.beginPath(); ctx.moveTo(leftTip.x, leftTip.y); ctx.lineTo(rest.x, rest.y); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(rightTip.x, rightTip.y); ctx.lineTo(rest.x, rest.y); ctx.stroke();
      ctx.strokeStyle = '#ff77ad'; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(leftTip.x, leftTip.y); ctx.lineTo(rest.x, rest.y); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(rightTip.x, rightTip.y); ctx.lineTo(rest.x, rest.y); ctx.stroke();

      // деревянная рогатка
      ctx.strokeStyle = '#4d2f3a'; ctx.lineWidth = 16;
      ctx.beginPath(); ctx.moveTo(S.x, 610); ctx.lineTo(S.x, S.y + 42); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(S.x, S.y + 42); ctx.lineTo(leftTip.x, leftTip.y); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(S.x, S.y + 42); ctx.lineTo(rightTip.x, rightTip.y); ctx.stroke();
      ctx.strokeStyle = '#b87548'; ctx.lineWidth = 10;
      ctx.beginPath(); ctx.moveTo(S.x, 610); ctx.lineTo(S.x, S.y + 42); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(S.x, S.y + 42); ctx.lineTo(leftTip.x, leftTip.y); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(S.x, S.y + 42); ctx.lineTo(rightTip.x, rightTip.y); ctx.stroke();
      ctx.fillStyle = '#ffd84d'; ctx.strokeStyle = '#6b3b55'; ctx.lineWidth = 2;
      for (const tip of [leftTip, rightTip]) {
        ctx.beginPath(); ctx.arc(tip.x, tip.y, 8, 0, TAU); ctx.fill(); ctx.stroke();
      }
      ctx.restore();
    }

    drawAimPreview(ctx, aim) {
      if (!aim.preview || !aim.preview.points || !aim.preview.points.length) return;
      const { points, pony } = aim.preview;
      ctx.save();
      ctx.setLineDash(pony.super ? [16, 12] : [9, 13]);
      ctx.lineWidth = pony.super ? 4 : 3;
      ctx.lineCap = 'round';
      ctx.strokeStyle = pony.super ? 'rgba(255, 85, 180, .9)' : 'rgba(255, 255, 255, .95)';
      ctx.beginPath();
      for (let i = 0; i < points.length; i += 3) {
        if (i === 0) ctx.moveTo(points[i].x, points[i].y);
        else ctx.lineTo(points[i].x, points[i].y);
      }
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.restore();
    }

    drawPony(ctx, id, x, y, size, alpha) {
      const img = this.images[id];
      ctx.save();
      ctx.globalAlpha = alpha;
      if (img && img.complete && img.naturalWidth) {
        ctx.shadowColor = 'rgba(61, 32, 104, .35)';
        ctx.shadowBlur = 12;
        ctx.shadowOffsetY = 6;
        ctx.drawImage(img, x - size / 2, y - size / 2, size, size);
      } else {
        ctx.fillStyle = PONIES[id].color;
        ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 4;
        ctx.beginPath(); ctx.arc(x, y, size * 0.34, 0, TAU); ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#ffffff'; ctx.font = '700 24px "Baloo 2", sans-serif'; ctx.textAlign = 'center';
        ctx.fillText(PONIES[id].short.slice(0, 1), x, y + 8);
      }
      ctx.restore();
    }

    drawBursts(ctx) {
      for (const f of this.fx) {
        if (f.type !== 'burst') continue;
        const img = this.images[f.image];
        if (!img || !img.complete || !img.naturalWidth) continue;
        const t = clamp(f.age / f.life, 0, 1);
        const grow = 1 - Math.pow(1 - t, 2.2);
        const fadeIn = clamp(t / 0.16, 0, 1);
        const fadeOut = 1 - clamp((t - 0.72) / 0.28, 0, 1);
        const size = f.size * (0.28 + 0.72 * grow);
        ctx.save();
        ctx.globalAlpha = fadeIn * fadeOut;
        ctx.drawImage(img, f.x - size / 2, f.y - size / 2, size, size);
        ctx.restore();
      }
    }

    drawEffects(ctx) {
      for (const f of this.fx) {
        const t = clamp(f.age / f.life, 0, 1);
        const alpha = 1 - t;
        ctx.save();
        if (f.type === 'sparkle') {
          ctx.globalAlpha = alpha;
          ctx.fillStyle = '#fff3a6'; ctx.strokeStyle = '#ffbf4d'; ctx.lineWidth = 2;
          for (let i = 0; i < 8; i++) {
            const a = (i / 8) * TAU;
            const r = f.radius * (0.6 + 0.5 * (1 - t));
            ctx.beginPath(); ctx.arc(f.x + Math.cos(a) * r, f.y + Math.sin(a) * r, 3.2, 0, TAU); ctx.fill();
          }
        } else if (f.type === 'beam') {
          ctx.globalAlpha = alpha * 0.85;
          const g = ctx.createLinearGradient(f.x1, f.y1, f.x2, f.y2);
          g.addColorStop(0, 'rgba(255,120,200,0)'); g.addColorStop(0.4, 'rgba(255,150,215,.7)'); g.addColorStop(1, 'rgba(255,255,255,.95)');
          ctx.strokeStyle = g; ctx.lineWidth = 18 * (1 - t * 0.4); ctx.lineCap = 'round';
          ctx.beginPath(); ctx.moveTo(f.x1, f.y1); ctx.lineTo(f.x2, f.y2); ctx.stroke();
        }
        ctx.restore();
      }
    }

    drawTexts(ctx) {
      ctx.save();
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      for (const t of this.texts) {
        const k = t.age / t.life;
        ctx.globalAlpha = Math.min(1, (1 - k) * 1.6);
        const y = t.y - k * 46;
        ctx.font = `800 ${t.size}px "Baloo 2", "Nunito", sans-serif`;
        ctx.lineWidth = 6; ctx.strokeStyle = 'rgba(66, 35, 113, .85)';
        ctx.strokeText(t.text, t.x, y);
        ctx.fillStyle = t.color; ctx.fillText(t.text, t.x, y);
      }
      ctx.restore();
    }

    roundRect(ctx, x, y, w, h, r) {
      ctx.beginPath();
      ctx.roundRect(x, y, w, h, r);
    }
  }

  root.Game = Game;
})(window);
