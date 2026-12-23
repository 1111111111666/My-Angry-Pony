PONIES = {
    "twilight": {"mass": 1.0, "powerMul": 1.0, "radius": 35, "super": False, "comboOnly": False},
    "rainbow": {"mass": 0.7, "powerMul": 1.3, "radius": 28, "super": False, "comboOnly": False},
    "applejack": {"mass": 1.1, "powerMul": 1.1, "radius": 32, "super": False, "comboOnly": False},
    "rarity": {"mass": 0.9, "powerMul": 1.05, "radius": 30, "super": False, "comboOnly": False},
    "fluttershy": {"mass": 0.88, "powerMul": 1.12, "radius": 40, "super": False, "comboOnly": True},
    "pinkie": {"mass": 1.3, "powerMul": 0.9, "radius": 45, "super": True, "comboOnly": False},
}

TOP = {"x": 810, "y": 120, "w": 200, "h": 140, "window": {"x": 810, "y": 150, "w": 30, "h": 80}}
MID = {"x": 810, "y": 280, "w": 200, "h": 140, "window": {"x": 810, "y": 310, "w": 30, "h": 80}}
BOT = {"x": 810, "y": 440, "w": 200, "h": 150, "window": {"x": 810, "y": 460, "w": 30, "h": 70}}

LEVELS = [
    {
        "id": 1,
        "name": "Ворота Кантерлота",
        "maxShots": 4,
        "levelMul": 1.0,
        "pinkieShots": 0,
        "allowedPonies": ["twilight", "rainbow"],
        "rooms": [{**TOP, "id": "l1r1"}, {**MID, "id": "l1r2"}],
        "enemies": [
            {"id": "l1e1", "roomId": "l1r1", "x": 875, "y": 210, "hp": 1, "type": "enemy1"},
            {"id": "l1e2", "roomId": "l1r1", "x": 955, "y": 210, "hp": 1, "type": "enemy2"},
            {"id": "l1e3", "roomId": "l1r2", "x": 925, "y": 370, "hp": 1, "type": "enemy3"},
        ],
    },
    {
        "id": 2,
        "name": "Башни Понивилля",
        "maxShots": 5,
        "levelMul": 1.2,
        "pinkieShots": 1,
        "allowedPonies": ["rainbow", "pinkie", "applejack"],
        "rooms": [{**TOP, "id": "l2r1"}, {**MID, "id": "l2r2"}, {**BOT, "id": "l2r3"}],
        "enemies": [
            {"id": "l2e1", "roomId": "l2r1", "x": 872, "y": 210, "hp": 1, "type": "enemy1"},
            {"id": "l2e2", "roomId": "l2r1", "x": 958, "y": 210, "hp": 1, "type": "enemy2"},
            {"id": "l2e3", "roomId": "l2r1", "x": 915, "y": 218, "hp": 1, "type": "enemy3"},
            {"id": "l2e4", "roomId": "l2r2", "x": 870, "y": 372, "hp": 1, "type": "enemy4"},
            {"id": "l2e5", "roomId": "l2r3", "x": 920, "y": 555, "hp": 1, "type": "enemy2"},
        ],
    },
    {
        "id": 3,
        "name": "Цитадель Дискорда",
        "maxShots": 5,
        "levelMul": 1.5,
        "pinkieShots": 1,
        "fluttershyShots": 1,
        "allowedPonies": ["twilight", "rainbow", "fluttershy", "pinkie"],
        "rooms": [{**TOP, "id": "l3r1"}, {**MID, "id": "l3r2"}, {**BOT, "id": "l3r3"}],
        "enemies": [
            {"id": "l3e1", "roomId": "l3r1", "x": 872, "y": 214, "hp": 1, "type": "enemy1"},
            {"id": "l3e2", "roomId": "l3r1", "x": 955, "y": 224, "hp": 1, "type": "enemy2"},
            {"id": "l3e3", "roomId": "l3r2", "x": 870, "y": 362, "hp": 1, "type": "enemy3"},
            {"id": "l3e4", "roomId": "l3r2", "x": 955, "y": 378, "hp": 1, "type": "enemy4"},
            {"id": "l3e5", "roomId": "l3r3", "x": 875, "y": 542, "hp": 1, "type": "enemy2"},
            {"id": "l3e6", "roomId": "l3r3", "x": 955, "y": 545, "hp": 1, "type": "enemy3"},
        ],
    },
]


def get_level(level_id: int):
    return next((level for level in LEVELS if level["id"] == level_id), None)
