# -*- coding: utf-8 -*-
import json
import os

os.makedirs("assets/data", exist_ok=True)

prefixes = [
    "들", "산", "물가", "돌틈", "그늘", "햇살", "이슬", "바람", "달빛", "별",
    "안개", "습지", "고원", "숲속", "길가", "연못", "모래", "이끼", "낙엽", "담장",
]
suffixes = [
    "풀", "나물", "줄기", "이파리", "꽃대", "씨앗", "덩굴", "새싹", "수염", "방울",
    "송이", "갓", "순", "뿌리", "포자",
]
colors = ["초록", "연두", "노란", "하얀", "보랏빛", "파란", "분홍", "회색", "검빛", "주황"]
traits = [
    "끈질긴", "부드러운", "뾰족한", "향기로운", "축축한", "건조한", "반짝", "얼룩",
    "큰", "작은", "둥근", "길쭉한", "가시", "달콤", "씁쓸",
]

plan = [
    ("잡초", "normal", 1, 0.00, 0, 70),
    ("독초", "toxic", 4, 0.08, 5, 30),
    ("오염초", "pollute", 8, 0.12, 3, 20),
    ("식용풀", "food", 0, 0.00, 0, 10),
    ("희귀초", "rare", 12, 0.05, 3, 10),
    ("전설초", "legend", 20, 0.10, 2, 5),
    ("위장종", "mimic", 0, 0.25, 1, 5),
]

rarity_map = {
    "normal": 1,
    "toxic": 2,
    "pollute": 3,
    "food": 2,
    "rare": 4,
    "legend": 5,
    "mimic": 5,
}
weight_map = {1: 40, 2: 18, 3: 10, 4: 6, 5: 3}

plants = []
pid = 1
for cat, kind, pay, hurt, grade, count in plan:
    for i in range(count):
        name = (
            f"{prefixes[i % len(prefixes)]}"
            f"{colors[(i * 3) % len(colors)]}"
            f"{traits[(i * 5) % len(traits)]}"
            f"{suffixes[i % len(suffixes)]}"
        )
        if kind == "mimic":
            name = f"위장{prefixes[i % len(prefixes)]}괴물초{i + 1}"
        grade_req = grade
        if i <= count // 3 and grade >= 3:
            grade_req = 5 if grade == 5 else max(0, grade)
        rarity = rarity_map[kind]
        plants.append(
            {
                "id": f"p{pid:03d}",
                "name": name,
                "category": cat,
                "kind": kind,
                "pay": pay + (i % 3),
                "hurt": round(hurt + (0.01 if i % 4 == 0 and hurt > 0 else 0), 2),
                "gradeReq": grade_req,
                "rarity": rarity,
                "desc": (
                    f"{cat}. 뽑으면 컨디션이 조금 회복된다."
                    if kind == "food"
                    else f"{cat} 계열. {traits[i % len(traits)]} 특성이 있으며 제초 시 주의가 필요하다."
                ),
                "examTrap": kind in ("toxic", "pollute", "mimic"),
                "weight": 2 if kind == "mimic" else weight_map[rarity],
            }
        )
        pid += 1

assert len(plants) == 150, len(plants)

with open("assets/data/plants.json", "w", encoding="utf-8") as f:
    json.dump({"plants": plants}, f, ensure_ascii=False, indent=2)

chars = {
    "characters": [
        {
            "id": "chii",
            "name": "치이카와",
            "stats": {"str": 4, "agi": 5, "vit": 7, "sense": 6, "luck": 5, "brave": 3},
            "skill": "안정 오라 — 주변 부상 확률 30%↓",
            "weapon": "분홍 사스마타",
        },
        {
            "id": "hachiware",
            "name": "하치와레",
            "stats": {"str": 7, "agi": 6, "vit": 6, "sense": 9, "luck": 6, "brave": 8},
            "skill": "어떻게든 되라 — 하루 1회 치명적 사고 무효",
            "weapon": "파란 사스마타",
        },
        {
            "id": "usagi",
            "name": "우사기",
            "stats": {"str": 8, "agi": 9, "vit": 5, "sense": 4, "luck": 8, "brave": 7},
            "skill": "야하 폭발 — 크리티컬 확률↑, 가끔 풀 섭취",
            "weapon": "노란 폭발봉",
        },
    ]
}
with open("assets/data/characters.json", "w", encoding="utf-8") as f:
    json.dump(chars, f, ensure_ascii=False, indent=2)

qs = []
for p in plants:
    qs.append(
        {
            "id": f"q_{p['id']}",
            "plantId": p["id"],
            "prompt": f"이 식물을 지금 뽑아도 될까?\n[{p['name']}]\n{p['desc']}",
            "correctSafe": p["kind"] in ("normal", "food", "rare", "legend"),
            "explain": (
                "위험종(독/오염/위장)은 잘못 뽑으면 감점·부상."
                if p["examTrap"]
                else "안전·식용·허가 희귀종은 제초 가능."
            ),
            "kind": p["kind"],
            "name": p["name"],
        }
    )

# Hard exam: many traps mixed, timed mentally by count
hard = [q for q in qs if q["correctSafe"] is False][:40]
safe = [q for q in qs if q["correctSafe"] is True][:40]
bank = hard + safe
with open("assets/data/exam_questions.json", "w", encoding="utf-8") as f:
    json.dump({"questions": bank}, f, ensure_ascii=False, indent=2)

print("plants", len(plants), "questions", len(bank))
