/* My Angry Pony — клиентские параметры физики и спрайтов.
   Уровни, аккаунты, прогресс и лидерборд приходят из FastAPI. */
(function (root) {
  const PONIES = {
    twilight: {
      id: 'twilight', name: 'Twilight Sparkle', short: 'Twilight',
      role: 'Умная и универсальная',
      mass: 1.0, powerMul: 1.0, radius: 35, damage: 1,
      sprite: 'assets/ponies/twilight.webp', color: '#a878ff'
    },
    rainbow: {
      id: 'rainbow', name: 'Rainbow Dash', short: 'Rainbow',
      role: 'Быстрая, летает дальше и выше всех',
      mass: 0.7, powerMul: 1.3, radius: 28, damage: 1,
      sprite: 'assets/ponies/rainbow.webp', color: '#56bdf5'
    },
    applejack: {
      id: 'applejack', name: 'Applejack', short: 'Applejack',
      role: 'Сильная и надёжная',
      mass: 1.1, powerMul: 1.1, radius: 32, damage: 1,
      sprite: 'assets/ponies/applejack.webp', color: '#ffb347'
    },
    rarity: {
      id: 'rarity', name: 'Rarity', short: 'Rarity',
      role: 'Утончённая и точная',
      mass: 0.9, powerMul: 1.05, radius: 30, damage: 1,
      sprite: 'assets/ponies/rarity.webp', color: '#c5a6ff'
    },
    fluttershy: {
      id: 'fluttershy', name: 'Fluttershy', short: 'Fluttershy',
      role: 'Комбо-пони: лежит и ждёт подрыва рядом',
      mass: 0.88, powerMul: 1.12, radius: 40, damage: 0,
      comboOnly: true,
      sprite: 'assets/ponies/fluttershy.webp', color: '#ffd84d'
    },
    pinkie: {
      id: 'pinkie', name: 'Pinkie Pie', short: 'Pinkie',
      role: 'Супер: прямая линия, всех на линии',
      mass: 1.3, powerMul: 0.9, radius: 45, damage: 1,
      super: true,
      sprite: 'assets/ponies/pinkie.webp', color: '#ff78bd'
    }
  };

  const PONY_ORDER = ['twilight', 'rainbow', 'applejack', 'rarity', 'fluttershy', 'pinkie'];
  const PINKIE_BAND = 52; // увеличенная полоса, чтобы не терять попадания
  const COMBO_DISTANCE = 40;
  const ENEMY_HIT_PADDING = 50;

  root.GameConfig = {
    WORLD: { width: 1280, height: 720, groundY: 620 },
    SLING: { x: 190, y: 580 },
    MAX_DRAG: 90,
    PONIES, PONY_ORDER,
    COMBO_DISTANCE, PINKIE_BAND, ENEMY_HIT_PADDING
  };
})(typeof window !== 'undefined' ? window : globalThis);
