"""매일 아침 GitHub Actions가 실행: 오늘(한국 시간) 생명의 삶 본문 + 새벽 영상 + 주일 설교를 data/days/<날짜>.json에 넣는다.

- 이미 있는 파일은 합친다: 새벽 영상은 9시 이후 목록에서 사라지므로 한 번 들어온 영상은 지우지 않는다.
- 주일 설교는 영상 id 기준으로 합친다 (주중에 하나씩 올라올 수 있음).
사용: python3 scripts/update.py [YYYY-MM-DD ...]   (날짜를 빼면 오늘과 어제)
"""
import json, os, sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
import fetch_qt as q

DAYS = os.path.join(os.path.dirname(__file__), "..", "data", "days")
KST = timezone(timedelta(hours=9))


def load(d):
    try:
        return json.load(open(os.path.join(DAYS, f"{d}.json"), encoding="utf-8"))
    except FileNotFoundError:
        return {}


def save(d, doc):
    path = os.path.join(DAYS, f"{d}.json")
    new = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    if os.path.exists(path) and open(path, encoding="utf-8").read() == new:
        return False
    open(path, "w", encoding="utf-8").write(new)
    return True


def main():
    os.makedirs(DAYS, exist_ok=True)
    today = datetime.now(KST).date()
    dates = sys.argv[1:] or [str(today - timedelta(days=1)), str(today)]
    items = q.channel_items()
    try:
        skip = q.nextdream_ids()
    except Exception as e:  # 넥스트드림 목록을 모르면 주일 설교는 이번엔 건너뛴다 (잘못 넣지 않도록)
        print("넥스트드림 목록 실패, 주일 설교 건너뜀:", e)
        skip = None

    for d in dates:
        old = load(d)
        doc = dict(old)
        try:
            w, k = q.passage(d, "w"), q.passage(d, "k")
        except Exception as e:
            print(d, "본문 실패:", e)
            w = k = None
        print(d, "두란노:", w["ref"] if w else "없음", "/ 영상:", "있음" if q.video(d, items) else "없음")
        if w and k:
            w["sectionsGae"] = k["sections"]
            doc.update(w)
        # 교회 특별새벽기도회 기간(data/special.json에 적은 날)엔 교회 본문을 church 필드로
        try:
            c = q.special(d)
            if c:
                doc["church"] = c
            else:
                doc.pop("church", None)
        except Exception as e:
            print(d, "교회 본문 실패:", e)
        v = q.video(d, items)
        if v:
            doc["video"] = v
        # 주일 낮 예배(1~3부) 실시간 영상: 주일 당일 올라올 때 넣고, 한 번 들어온 부는 지우지 않는다
        sv = {s["part"]: s for s in doc.get("services", [])}
        for s in q.services(d, items):
            sv.setdefault(s["part"], s)
        if sv:
            doc["services"] = [sv[k] for k in sorted(sv)]
        if doc and doc != old:
            save(d, doc)
            print(d, "갱신:", doc.get("ref", ""), "영상" if doc.get("video") else "")
        else:
            print(d, "변화 없음")

    for d, found in (q.sermons(items, skip) if skip is not None else {}).items():
        doc = load(d)
        cur = {s["id"]: s for s in doc.get("sermons", []) if s.get("id") not in skip}
        for s in found:
            if s.get("sections") or s["id"] not in cur:
                cur[s["id"]] = s
        doc["sermons"] = list(cur.values())
        if save(d, doc):
            print(d, "주일 설교:", len(doc["sermons"]))


if __name__ == "__main__":
    main()
