import math

from .level_data import PONIES, get_level

WORLD = {"width": 1280, "height": 720, "groundY": 620}
SLING = {"x": 190, "y": 580}
ENEMY_HIT_PADDING = 50
PINKIE_BAND = 52
COMBO_DISTANCE = 40


def dist(a, b):
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"])


def inside(point, rect):
    return rect["x"] <= point["x"] <= rect["x"] + rect["w"] and rect["y"] <= point["y"] <= rect["y"] + rect["h"]


def make_points(pony, angle, power):
    a = math.radians(angle)
    dx, dy = math.cos(a), -math.sin(a)
    if pony.get("super"):
        length = (WORLD["width"] - SLING["x"]) / dx if dx > 0 else 0
        count = max(1, math.ceil(length / 6))
        return [
            {"x": SLING["x"] + dx * length * i / count, "y": SLING["y"] + dy * length * i / count}
            for i in range(count + 1)
        ]
    v0 = 100 * max(0, min(100, power)) / 100 * pony["powerMul"]
    g = 9.8 * pony["mass"]
    vx, vy = v0 * dx, v0 * dy
    points = []
    t = 0.0
    while t <= 30:
        x, y = SLING["x"] + vx * t, SLING["y"] + vy * t + 0.5 * g * t * t
        points.append({"x": x, "y": y})
        if y > WORLD["groundY"] + 180 or x > WORLD["width"] + 180 or y < -220 or x < -180:
            break
        t += 0.016
    return points


def trace(points, level):
    inside_room = None
    inside_index = 0
    for i, point in enumerate(points):
        if inside_room:
            if inside(point, inside_room):
                inside_index = i
                continue
            last = points[max(inside_index, 0)]
            return {
                "type": "inside",
                "x": last["x"],
                "y": last["y"],
                "roomId": inside_room["id"],
                "pointIndex": max(inside_index, 0),
            }
        room = next((r for r in level["rooms"] if r.get("window") and inside(point, r["window"])), None)
        if room:
            inside_room = room
            inside_index = i
            continue
        if any(inside(point, r) for r in level["rooms"]):
            return {"type": "outside", "x": point["x"], "y": point["y"], "pointIndex": i}
        if point["y"] >= WORLD["groundY"] or point["x"] < 0 or point["x"] > WORLD["width"] or point["y"] < 0:
            kind = "ground" if point["y"] >= WORLD["groundY"] else "outside"
            return {"type": kind, "x": point["x"], "y": point["y"], "pointIndex": i}
    point = points[-1]
    return {"type": "outside", "x": point["x"], "y": point["y"], "pointIndex": len(points) - 1}


def new_state(level):
    return {
        "levelId": level["id"],
        "shotsLeft": level["maxShots"],
        "score": 0,
        "completed": False,
        "killedIds": [],
        "lying": [],
        "pinkieShotsLeft": level.get("pinkieShots", 0),
        "fluttershyShotsLeft": level.get("fluttershyShots"),
    }


def apply_shot(state, level, pony_id, angle, power):
    if state.get("levelId") != level["id"]:
        raise ValueError("Партия относится к другому уровню")
    if state.get("completed"):
        raise ValueError("Уровень уже пройден")
    if state.get("shotsLeft", 0) <= 0:
        raise ValueError("Выстрелы закончились")
    pony = PONIES.get(pony_id)
    if not pony or pony_id not in level["allowedPonies"]:
        raise ValueError("Этот пони недоступен на уровне")
    if not (0 <= angle <= 89 and 0 <= power <= 100):
        raise ValueError("Недопустимый угол или сила выстрела")
    if pony.get("super"):
        if state.get("pinkieShotsLeft", 0) <= 0:
            raise ValueError("Супер-выстрелы закончились")
        state["pinkieShotsLeft"] -= 1
    if pony_id == "fluttershy" and level.get("fluttershyShots") is not None:
        if state.get("fluttershyShotsLeft", 0) <= 0:
            raise ValueError("Выстрелы Fluttershy закончились")
        state["fluttershyShotsLeft"] -= 1

    points = make_points(pony, angle, power)
    collision = {"type": "line", "x": points[-1]["x"], "y": points[-1]["y"], "pointIndex": len(points) - 1}
    if not pony.get("super"):
        collision = trace(points, level)
    killed_ids = set(state.get("killedIds", []))
    alive = [enemy for enemy in level["enemies"] if enemy["id"] not in killed_ids]
    victims = []
    combo = False

    if pony.get("comboOnly"):
        if collision["type"] == "inside":
            room = next((item for item in level["rooms"] if item["id"] == collision.get("roomId")), None)
            lie_x = collision["x"]
            lie_y = collision["y"]
            if room:
                lie_x = max(room["x"] + 41, min(room["x"] + room["w"] - 41, lie_x))
                lie_y = room["y"] + room["h"] - 41
            state.setdefault("lying", []).append({"x": lie_x, "y": lie_y})
    elif pony.get("super"):
        a = math.radians(angle)
        dx, dy = math.cos(a), -math.sin(a)
        total = dist(points[0], points[-1])
        for enemy in alive:
            rx, ry = enemy["x"] - SLING["x"], enemy["y"] - SLING["y"]
            along = rx * dx + ry * dy
            if 0 <= along <= total and abs(rx * dy - ry * dx) <= PINKIE_BAND / 2:
                victims.append(enemy)
    elif collision["type"] == "inside":
        lying = state.get("lying", [])
        hit_radius = pony["radius"] + ENEMY_HIT_PADDING
        match = next((item for item in lying if dist(item, collision) <= hit_radius), None)
        combo = match is not None
        if combo:
            lying.remove(match)
        radius = hit_radius * (1.5 if combo else 1)
        victims = [enemy for enemy in alive if dist(enemy, collision) <= radius]

    for enemy in victims:
        killed_ids.add(enemy["id"])
    killed = len(victims)
    score_delta = round(100 * killed * (2 if combo else 1) * level["levelMul"])
    state["killedIds"] = sorted(killed_ids)
    state["shotsLeft"] -= 1
    state["score"] += score_delta
    won = killed_ids.issuperset(enemy["id"] for enemy in level["enemies"])
    if won:
        state["score"] += 50 * state["shotsLeft"]
        state["completed"] = True
    return {
        "collision": collision,
        "killed": killed,
        "combo": combo,
        "scoreDelta": score_delta,
        "won": won,
        "gameState": state,
    }
