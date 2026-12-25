/* Клиент FastAPI. Токены и публичный профиль храним только для восстановления сессии. */
(function (root) {
  const ACCESS_KEY = 'map_access_v1';
  const REFRESH_KEY = 'map_refresh_v1';
  const USER_KEY = 'map_user_v1';
  const levelCache = new Map();

  const readUser = () => {
    try { return JSON.parse(localStorage.getItem(USER_KEY)); }
    catch { return null; }
  };
  const storeTokens = (data) => {
    localStorage.setItem(ACCESS_KEY, data.accessToken);
    localStorage.setItem(REFRESH_KEY, data.refreshToken);
  };
  const clearSession = () => {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
    localStorage.removeItem(USER_KEY);
    current = null;
  };

  let current = readUser();

  async function refreshTokens() {
    const refreshToken = localStorage.getItem(REFRESH_KEY);
    if (!refreshToken) throw new Error('Нужно войти.');
    const response = await fetch('/api/auth/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refreshToken })
    });
    if (!response.ok) {
      clearSession();
      throw new Error('Сессия истекла. Войдите снова.');
    }
    const data = await response.json();
    storeTokens(data);
    return data;
  }

  async function request(path, options = {}, canRefresh = true) {
    const headers = { ...(options.headers || {}) };
    if (options.body !== undefined) headers['Content-Type'] = 'application/json';
    const access = localStorage.getItem(ACCESS_KEY);
    if (access && options.auth !== false) headers.Authorization = `Bearer ${access}`;
    const response = await fetch(`/api${path}`, {
      method: options.method || 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body)
    });
    if (response.status === 401 && canRefresh && options.auth !== false && localStorage.getItem(REFRESH_KEY)) {
      await refreshTokens();
      return request(path, options, false);
    }
    if (!response.ok) {
      let detail = 'Ошибка запроса';
      let errorData = null;
      try {
        errorData = await response.json();
        detail = Array.isArray(errorData.detail)
          ? errorData.detail.map(item => item.msg).join(', ')
          : errorData.detail || detail;
      } catch (_) {}
      const error = new Error(detail);
      error.status = response.status;
      error.data = errorData;
      throw error;
    }
    return response.status === 204 ? null : response.json();
  }

  async function loadProfile() {
    current = await request('/profile');
    localStorage.setItem(USER_KEY, JSON.stringify(current));
    return current;
  }

  const API = {
    currentUser() { return current; },
    isAuthed() { return !!localStorage.getItem(ACCESS_KEY); },

    async restoreSession() {
      if (!localStorage.getItem(ACCESS_KEY)) {
        current = null;
        return null;
      }
      try { return await loadProfile(); }
      catch (_) {
        clearSession();
        return null;
      }
    },

    async register(data) {
      return request('/auth/register', { method: 'POST', body: data, auth: false });
    },

    async login(data) {
      const tokens = await request('/auth/login', { method: 'POST', body: data, auth: false });
      storeTokens(tokens);
      await loadProfile();
      return tokens;
    },

    async logout() {
      try {
        if (this.isAuthed()) await request('/auth/logout', { method: 'POST' });
      } finally {
        clearSession();
      }
    },

    async getProfile() { return loadProfile(); },

    async updateProfile(data) {
      current = await request('/profile', { method: 'PUT', body: data });
      localStorage.setItem(USER_KEY, JSON.stringify(current));
      return current;
    },

    async getProgress() { return request('/progress'); },

    async getLeaderboard() {
      const rows = await request('/leaderboard', { auth: false });
      const me = current && current.login;
      return rows.map(row => ({
        login: row.login,
        total: row.total,
        avatar: row.avatarUrl || 'assets/ponies/twilight.webp',
        isMe: !!me && row.login === me
      }));
    },

    async getLevels() {
      return request('/levels', { auth: false });
    },

    async getLevel(id) {
      const key = Number(id);
      if (!levelCache.has(key)) {
        levelCache.set(key, await request(`/levels/${key}`, { auth: false }));
      }
      return levelCache.get(key);
    },

    async startGame(levelId) {
      return request('/game/start', { method: 'POST', body: { levelId } });
    },

    async getGameState(levelId) {
      return request(`/game/state?levelId=${Number(levelId)}`);
    },

    async shot(data) {
      return request('/shot', { method: 'POST', body: data });
    },

    async getProgressTotal() {
      const rows = await this.getProgress();
      return rows.filter(row => row.completed).reduce((sum, row) => sum + (row.bestScore || 0), 0);
    },

    getPony(id) { return root.GameConfig.PONIES[id] || null; }
  };

  root.API = API;
})(window);
