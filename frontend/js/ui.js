/* My Angry Pony — экраны, модалки и связка с API-заглушкой. */
(function () {
  const CFG = window.GameConfig;
  const API = window.API;
  const $ = (id) => document.getElementById(id);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));
  const esc = (s) => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const ACTIVE_LEVEL_KEY = 'map_active_level_v1';

  const state = {
    screen: 'home',
    pendingAction: null,
    currentLevelId: null,
    selectedAvatar: 'assets/ponies/twilight.webp',
    modalAction: null,
    nextLevelId: null
  };

  let game = null;
  let toastTimer = null;
  let rulesPausedGame = false;

  const user = () => API.currentUser();
  const isAuthed = () => API.isAuthed();
  const forgetActiveLevel = () => sessionStorage.removeItem(ACTIVE_LEVEL_KEY);

  function toast(message, duration = 2200) {
    const el = $('toast');
    el.textContent = message;
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('show'), duration);
  }

  /* ---------- экраны ---------- */
  function showScreen(name) {
    if (state.screen === 'game' && name !== 'game' && game) {
      game.stop();
      closePause();
    }
    $$('.screen').forEach(s => s.classList.toggle('active', s.dataset.screen === name));
    state.screen = name;
    if (name === 'home') updateAuthButton();
    if (name === 'auth') clearFormErrors();
    if (name === 'profile') openProfile();
    if (name === 'leaderboard') renderLeaderboard();
    window.scrollTo({ top: 0, behavior: 'instant' });
  }

  function updateAuthButton() {
    const btn = $('authBtn');
    if (btn) btn.textContent = isAuthed() ? 'Профиль' : 'Войти / Регистрация';
  }

  function clearFormErrors() {
    $('loginError').textContent = '';
    $('registerError').textContent = '';
  }

  /* ---------- авторизация ---------- */
  function switchTab(tab) {
    const login = tab === 'login';
    $('loginTab').classList.toggle('active', login);
    $('registerTab').classList.toggle('active', !login);
    $('loginTab').setAttribute('aria-selected', String(login));
    $('registerTab').setAttribute('aria-selected', String(!login));
    $('loginForm').classList.toggle('hidden', !login);
    $('registerForm').classList.toggle('hidden', login);
    clearFormErrors();
  }

  function openAuthFor(action) {
    state.pendingAction = action || null;
    switchTab('login');
    showScreen('auth');
    setTimeout(() => $('loginEmail').focus(), 60);
  }

  function afterAuth() {
    updateAuthButton();
    const pending = state.pendingAction;
    state.pendingAction = null;
    if (pending === 'play') { startNextLevel(); return; }
    if (pending === 'profile') { showScreen('profile'); return; }
    showScreen('home');
  }

  async function onLoginSubmit(e) {
    e.preventDefault();
    const error = $('loginError');
    error.textContent = '';
    const button = e.submitter || e.target.querySelector('button[type="submit"]');
    if (button) button.disabled = true;
    try {
      await API.login({ email: $('loginEmail').value, password: $('loginPassword').value });
      toast('С возвращением!');
      afterAuth();
    } catch (err) {
      error.textContent = err.message || 'Не удалось войти.';
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function onRegisterSubmit(e) {
    e.preventDefault();
    const error = $('registerError');
    error.textContent = '';
    const button = e.submitter || e.target.querySelector('button[type="submit"]');
    if (button) button.disabled = true;
    try {
      const email = $('registerEmail').value;
      const password = $('registerPassword').value;
      await API.register({ email, login: $('registerLogin').value, password });
      await API.login({ email, password });
      toast('Аккаунт создан!');
      afterAuth();
    } catch (err) {
      error.textContent = err.message || 'Не удалось зарегистрироваться.';
    } finally {
      if (button) button.disabled = false;
    }
  }

  /* ---------- профиль ---------- */
  function openProfile() {
    if (!isAuthed()) { openAuthFor('profile'); return; }
    const u = user();
    $('profileLogin').value = u.login;
    $('profileEmail').value = u.email;
    $('profileLoginLabel').textContent = u.login;
    $('profileEmailLabel').textContent = u.email;
    $('profileAvatar').src = u.avatarUrl || 'assets/ponies/twilight.webp';
    $('profileError').textContent = '';
    state.selectedAvatar = u.avatarUrl || 'assets/ponies/twilight.webp';
    renderAvatarPicker();
  }

  function renderAvatarPicker() {
    const wrap = $('avatarPicker');
    wrap.innerHTML = CFG.PONY_ORDER.map(id => {
      const p = CFG.PONIES[id];
      const selected = state.selectedAvatar === p.sprite;
      return `<button type="button" class="avatar-choice ${selected ? 'selected' : ''}" data-avatar="${p.sprite}"
        title="${esc(p.name)}" aria-label="${esc(p.name)}" aria-pressed="${selected ? 'true' : 'false'}">
        <img src="${p.sprite}" alt="">
      </button>`;
    }).join('');
  }

  function onAvatarPick(e) {
    const btn = e.target.closest('[data-avatar]');
    if (!btn) return;
    state.selectedAvatar = btn.dataset.avatar;
    $('profileAvatar').src = state.selectedAvatar;
    $$('#avatarPicker .avatar-choice').forEach(b => {
      const selected = b.dataset.avatar === state.selectedAvatar;
      b.classList.toggle('selected', selected);
      b.setAttribute('aria-pressed', String(selected));
    });
  }

  async function onProfileSubmit(e) {
    e.preventDefault();
    const error = $('profileError');
    error.textContent = '';
    try {
      const updated = await API.updateProfile({
        login: $('profileLogin').value,
        email: $('profileEmail').value,
        avatarUrl: state.selectedAvatar
      });
      $('profileLoginLabel').textContent = updated.login;
      $('profileEmailLabel').textContent = updated.email;
      $('profileAvatar').src = updated.avatarUrl;
      toast('Профиль сохранён');
    } catch (err) {
      error.textContent = err.message || 'Не удалось сохранить профиль.';
    }
  }

  async function onLogout() {
    forgetActiveLevel();
    await API.logout();
    updateAuthButton();
    toast('Вы вышли из аккаунта');
    showScreen('home');
  }

  /* ---------- лидерборд ---------- */
  async function renderLeaderboard() {
    const rows = await API.getLeaderboard();
    const wrap = $('leaderboardRows');
    wrap.innerHTML = rows.length
      ? rows.map((r, i) => `<div class="lb-row ${r.isMe ? 'is-me' : ''}">
          <span class="lb-rank">${i + 1}</span>
          <span class="lb-avatar"><img src="${esc(r.avatar || 'assets/ponies/twilight.webp')}" alt=""></span>
          <span class="lb-login">${esc(r.login)}${r.isMe ? ' · это ты' : ''}</span>
          <span class="lb-score">${Number(r.total).toLocaleString('ru-RU')}</span>
        </div>`).join('')
      : '<p style="text-align:center;margin:20px 0;color:#8a70b0">Пока пусто. Сыграй первый уровень!</p>';
  }

  /* ---------- игра ---------- */
  async function startNextLevel() {
    if (!isAuthed()) { openAuthFor('play'); return; }
    const levels = await API.getLevels();
    const progress = await API.getProgress();
    const done = new Set(progress.filter(p => p.completed).map(p => p.levelId));
    const next = levels.find(l => !done.has(l.id));
    openGame(next ? next.id : levels[0].id);
  }

  async function openGame(levelId) {
    try {
      const level = await API.getLevel(levelId);
      if (!level) { toast('Уровень не найден'); return; }
      await API.startGame(level.id);
      await game.prepareLevel(level);
      closeAllModals();
      closePause();
      state.currentLevelId = level.id;
      sessionStorage.setItem(ACTIVE_LEVEL_KEY, String(level.id));
      showScreen('game');
      $('pauseOverlay').hidden = true;
      game.start(level);
    } catch (err) {
      toast(err.message || 'Не удалось начать уровень');
    }
  }

  async function restoreActiveGame() {
    if (!isAuthed()) return false;
    const levelId = Number(sessionStorage.getItem(ACTIVE_LEVEL_KEY));
    if (![1, 2, 3].includes(levelId)) return false;

    try {
      const { gameState } = await API.getGameState(levelId);
      if (!gameState || gameState.levelId !== levelId || gameState.completed || gameState.shotsLeft <= 0) {
        forgetActiveLevel();
        return false;
      }
      const level = await API.getLevel(levelId);
      if (!level) {
        forgetActiveLevel();
        return false;
      }
      await game.prepareLevel(level);
      closeAllModals();
      closePause();
      state.currentLevelId = level.id;
      showScreen('game');
      $('pauseOverlay').hidden = true;
      game.start(level, gameState);
      toast(`Партия продолжена: уровень ${level.id}`);
      return true;
    } catch (_) {
      forgetActiveLevel();
      return false;
    }
  }

  async function syncGameAfterConflict(error) {
    const serverState = error && error.data && error.data.gameState;
    if (!serverState || ![1, 2, 3].includes(serverState.levelId)) {
      toast('Партия уже изменилась. Нажмите «Играть», чтобы начать заново.');
      forgetActiveLevel();
      showScreen('home');
      return;
    }
    if (serverState.completed || serverState.shotsLeft <= 0) {
      forgetActiveLevel();
      showScreen('home');
      toast('Эта партия уже завершена в другой вкладке');
      return;
    }
    try {
      const level = await API.getLevel(serverState.levelId);
      await game.prepareLevel(level);
      state.currentLevelId = level.id;
      sessionStorage.setItem(ACTIVE_LEVEL_KEY, String(level.id));
      showScreen('game');
      game.start(level, serverState);
      toast('Партия изменена в другой вкладке — загружено актуальное состояние', 8000);
    } catch (_) {
      forgetActiveLevel();
      showScreen('home');
      toast('Не удалось синхронизировать партию');
    }
  }

  function showShotNetworkError() {
    toast(
      navigator.onLine
        ? 'Сервер не ответил — выстрел не сохранён'
        : 'Нет соединения — выстрел не сохранён',
      6000
    );
  }

  async function syncGameAfterOnline() {
    if (!isAuthed() || state.screen !== 'game') return;
    const levelId = state.currentLevelId;
    if (![1, 2, 3].includes(levelId)) return;
    try {
      const { gameState } = await API.getGameState(levelId);
      if (!gameState || gameState.completed || gameState.shotsLeft <= 0) return;
      const level = await API.getLevel(levelId);
      await game.prepareLevel(level);
      game.start(level, gameState);
      toast('Соединение восстановлено — партия синхронизирована', 5000);
    } catch (_) {}
  }

  function closeAllModals() {
    $$('.modal.open').forEach(m => m.classList.remove('open'));
  }
  function openModal(id) {
    closeAllModals();
    $(id).classList.add('open');
  }
  function closeModal(id) {
    $(id).classList.remove('open');
    if (id === 'rulesModal' && rulesPausedGame) {
      rulesPausedGame = false;
      if (game && game.active && !game.ended) game.setPaused(false);
    }
  }

  function openRulesModal(pauseGame) {
    if (pauseGame && game && game.active && !game.ended) {
      game.setPaused(true);
      rulesPausedGame = true;
    }
    openModal('rulesModal');
  }

  async function onWin(result) {
    await game.pendingShot;
    forgetActiveLevel();
    $('levelDecor').src = 'assets/ui/win_rainbow.webp';
    const levels = await API.getLevels();
    if (result.levelId === levels[levels.length - 1].id) {
      const total = await API.getProgressTotal();
      $('finishScore').textContent = Number(total).toLocaleString('ru-RU');
      openModal('finishModal');
      return;
    }
    const index = levels.findIndex(l => l.id === result.levelId);
    state.nextLevelId = levels[index + 1] ? levels[index + 1].id : null;
    state.modalAction = 'next';
    $('levelStars').classList.remove('hidden');
    $('levelStars').textContent = '★'.repeat(result.stars) + '☆'.repeat(3 - result.stars);
    $('levelTitle').textContent = 'Уровень пройден!';
    $('levelScore').textContent = Number(result.score).toLocaleString('ru-RU');
    $('levelPrimaryBtn').textContent = 'Следующий уровень';
    openModal('levelModal');
    closePause();
  }

  function onLose(result) {
    forgetActiveLevel();
    $('levelDecor').src = 'assets/ui/game_over_flatter.webp';
    state.modalAction = 'retry';
    state.nextLevelId = null;
    $('levelStars').classList.add('hidden');
    $('levelTitle').textContent = 'Попробуй ещё!';
    $('levelScore').textContent = Number(result.score).toLocaleString('ru-RU');
    $('levelPrimaryBtn').textContent = 'Повторить';
    openModal('levelModal');
    closePause();
  }

  function onLevelPrimary() {
    const modal = $('levelModal');
    modal.classList.remove('open');
    if (state.modalAction === 'retry') openGame(state.currentLevelId);
    else if (state.modalAction === 'next' && state.nextLevelId) openGame(state.nextLevelId);
  }

  function closePause() {
    const overlay = $('pauseOverlay');
    if (!overlay) return;
    overlay.hidden = true;
    if (game && game.active && game.paused) game.setPaused(false);
  }

  function openPause() {
    if (!game || !game.active || game.ended) return;
    game.setPaused(true);
    $('pauseOverlay').hidden = false;
  }

  /* ---------- правила ---------- */
  function renderRulesStats() {
    const wrap = $('rulesStats');
    wrap.innerHTML = CFG.PONY_ORDER.map(id => {
      const p = CFG.PONIES[id];
      return `<div class="stat-card">
        <img src="${p.sprite}" alt="">
        <div>
          <div class="stat-name">${esc(p.name)}</div>
          <div class="stat-role">${esc(p.role)}</div>
          <div class="stat-values">сила ${p.powerMul} · масса ${p.mass} · радиус ${p.radius} · урон ${p.damage}</div>
        </div>
      </div>`;
    }).join('');
  }

  /* ---------- события ---------- */
  function bindEvents() {
    $('playBtn').addEventListener('click', startNextLevel);
    $('authBtn').addEventListener('click', () => {
      if (isAuthed()) showScreen('profile'); else openAuthFor(null);
    });
    $('leaderboardBtn').addEventListener('click', () => showScreen('leaderboard'));
    $('rulesBtn').addEventListener('click', () => openRulesModal(false));

    $$('.back-btn[data-nav="home"]').forEach(btn => btn.addEventListener('click', () => {
      if (state.screen === 'auth') state.pendingAction = null;
      showScreen('home');
    }));

    $('loginTab').addEventListener('click', () => switchTab('login'));
    $('registerTab').addEventListener('click', () => switchTab('register'));
    $('loginForm').addEventListener('submit', onLoginSubmit);
    $('registerForm').addEventListener('submit', onRegisterSubmit);

    $('avatarPicker').addEventListener('click', onAvatarPick);
    $('profileForm').addEventListener('submit', onProfileSubmit);
    $('logoutBtn').addEventListener('click', onLogout);

    $('pauseBtn').addEventListener('click', openPause);
    $('resumeBtn').addEventListener('click', closePause);
    $('restartBtn').addEventListener('click', () => {
      closePause();
      if (state.currentLevelId) openGame(state.currentLevelId);
    });
    $('gameHomeBtn').addEventListener('click', () => {
      forgetActiveLevel();
      closePause();
      closeAllModals();
      showScreen('home');
    });
    $('gameHelpBtn').addEventListener('click', () => openRulesModal(true));

    $('levelPrimaryBtn').addEventListener('click', onLevelPrimary);
    $('levelHomeBtn').addEventListener('click', () => {
      forgetActiveLevel();
      closeAllModals();
      showScreen('home');
    });
    $('finishHomeBtn').addEventListener('click', () => {
      forgetActiveLevel();
      closeAllModals();
      showScreen('home');
    });
    window.addEventListener('online', syncGameAfterOnline);

    $('rulesModal').addEventListener('click', (e) => {
      if (e.target === $('rulesModal')) closeModal('rulesModal');
    });
    $$('.modal-close').forEach(btn => btn.addEventListener('click', () => closeModal(btn.dataset.close)));
    document.addEventListener('keydown', (e) => {
      if (e.key !== 'Escape') return;
      const rules = $('rulesModal');
      if (rules.classList.contains('open')) { closeModal('rulesModal'); return; }
      if (!$('pauseOverlay').hidden) closePause();
    });
  }

  function animateHomeLogo() {
    const logo = document.querySelector('.home-logo');
    if (!logo) return;
    const duration = 4200;
    const startedAt = performance.now();
    const frame = (now) => {
      const phase = ((now - startedAt) % duration) / duration;
      const wave = (1 - Math.cos(phase * Math.PI * 2)) / 2;
      logo.style.transform = `scale(${1 + wave * 0.04})`;
      requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
  }

  async function init() {
    renderRulesStats();
    bindEvents();
    animateHomeLogo();
    game = new window.Game($('gameCanvas'), {
      onWin,
      onLose,
      onConflict: syncGameAfterConflict,
      onNetworkError: showShotNetworkError,
      onShot: (shot) => API.shot(shot)
    });
    await API.restoreSession();
    updateAuthButton();
    const restored = await restoreActiveGame();
    if (!restored) showScreen('home');
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
