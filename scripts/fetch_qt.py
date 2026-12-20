"""생명의 삶 본문 + 서울드림교회 새벽기도회 영상을 날짜별로 가져와 묵상노트 days/<date> 문서(JSON)로 저장.

사용: python3 fetch_qt.py 2026-12-04 [2026-12-05 ...] --out DIR
"""
import html, json, os, re, sys, unicodedata, urllib.request
from datetime import date as Date

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36"
CHANNEL = "UCqiK2ueYzLrH-7TlxM9kQ2Q"  # 서울드림교회
NEXTDREAM = "PLj4Pg2i55MPkBWlMGIUfvGZmnE031R3Zw"  # 재생목록 "주일 설교 l 넥스트드림" — 1~3부가 아니라서 뺀다
# 교회 특별새벽기도회 본문표 {"2027-01-04": {"ref": "느헤미야 1:1-11", "title": "설교 제목(선택)"}} — 웹사이트 저장소에 둔다
SPECIAL_URL = "https://raw.githubusercontent.com/patissieryoorim/qt-note/main/data/special.json"


def get(url, enc="utf-8"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko"})
    return urllib.request.urlopen(req, timeout=30).read().decode(enc, "replace")


def text(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def passage(d, ver="k"):
    s = get(f"https://www.duranno.com/qt/view/bible.asp?qtDate={d}&d={ver}", "euc-kr")
    s = s.replace("&nbsp;", " ")
    m = re.search(r"<h1><span>(.*?)</span><em>(.*?)</em></h1>", s, re.S)
    if not m:
        return None
    ref = re.sub(r"\s+", " ", text(m.group(1))).replace(" : ", ":")
    title = re.sub(r"\s+", " ", text(m.group(2)).replace("\xa0", " "))
    s = re.sub(r"<script.*?</script>|<style.*?</style>", "", s, flags=re.S)
    lines = [html.unescape(l).strip() for l in re.sub(r"<[^>]+>", "\n", s).split("\n")]
    lines = [l for l in lines if l and l != "-->"]
    hymn = next((l.strip("()") for l in lines if l.startswith("(새 ")), "")
    try:
        start = lines.index("NIV") + 1
        end = lines.index("아멘하기")
    except ValueError:
        return None
    body = [l for l in lines[start:end] if not l.endswith("아멘하셨습니다.") and l not in ("오늘의 찬송",)]
    sections, cur, k = [], None, 0
    while k < len(body):
        l = body[k]
        if l.isdigit() and k + 1 < len(body):
            if cur is None:
                cur = {"h": "", "verses": []}
                sections.append(cur)
            cur["verses"].append({"n": int(l), "t": body[k + 1]})
            k += 2
            continue
        if l.startswith("(새 ") or l.startswith("(경배와 찬양)"):
            k += 1
            continue
        cur = {"h": l, "verses": []}
        sections.append(cur)
        k += 1
    sections = [x for x in sections if x["verses"]]
    prayer = ""
    if "오늘의 기도" in lines:
        prayer = lines[lines.index("오늘의 기도") + 1]
    return {"date": d, "ref": ref, "title": title, "sections": sections, "hymn": hymn, "prayer": prayer}


# 성경 66권 (holybible.or.kr 권 번호 = 순서 + 1) — 이름과 흔한 약어
BIBLE = [("창세기","창"),("출애굽기","출"),("레위기","레"),("민수기","민"),("신명기","신"),("여호수아","수"),("사사기","삿"),("룻기","룻"),
         ("사무엘상","삼상"),("사무엘하","삼하"),("열왕기상","왕상"),("열왕기하","왕하"),("역대상","대상"),("역대하","대하"),("에스라","스"),
         ("느헤미야","느"),("에스더","에"),("욥기","욥"),("시편","시"),("잠언","잠"),("전도서","전"),("아가","아"),("이사야","사"),("예레미야","렘"),
         ("예레미야애가","애"),("에스겔","겔"),("다니엘","단"),("호세아","호"),("요엘","욜"),("아모스","암"),("오바댜","옵"),("요나","욘"),
         ("미가","미"),("나훔","나"),("하박국","합"),("스바냐","습"),("학개","학"),("스가랴","슥"),("말라기","말"),("마태복음","마"),
         ("마가복음","막"),("누가복음","눅"),("요한복음","요"),("사도행전","행"),("로마서","롬"),("고린도전서","고전"),("고린도후서","고후"),
         ("갈라디아서","갈"),("에베소서","엡"),("빌립보서","빌"),("골로새서","골"),("데살로니가전서","살전"),("데살로니가후서","살후"),
         ("디모데전서","딤전"),("디모데후서","딤후"),("디도서","딛"),("빌레몬서","몬"),("히브리서","히"),("야고보서","약"),("베드로전서","벧전"),
         ("베드로후서","벧후"),("요한일서","요일"),("요한이서","요이"),("요한삼서","요삼"),("유다서","유"),("요한계시록","계")]
BOOK_NO = {}
for i, (full, ab) in enumerate(BIBLE):
    BOOK_NO[full] = BOOK_NO[ab] = i + 1
BOOK_NO.update({"시": 19, "요한계시록": 66, "계시록": 66, "행전": 44})


def parse_ref(ref):
    """"창세기 3:7-21, 로마서 8:1-2" → [(권, 장, 시작절, 끝장, 끝절), ...]"""
    ref = re.sub(r"\(.*?\)", "", ref).replace("~", "-").replace("–", "-")
    out, book = [], None
    for seg in [x.strip() for x in ref.split(",") if x.strip()]:
        m = re.match(r"^([가-힣]+)?\s*(\d+)\s*:\s*(\d+)(?:\s*-\s*(?:(\d+)\s*:\s*)?(\d+))?$", seg)
        if not m:
            continue
        if m.group(1):
            book = BOOK_NO.get(m.group(1))
        if not book:
            continue
        c1, v1 = int(m.group(2)), int(m.group(3))
        c2 = int(m.group(4)) if m.group(4) else c1
        v2 = int(m.group(5)) if m.group(5) else v1
        out.append((book, c1, v1, c2, v2))
    return out


_chapters = {}


def chapter_gae(book, chap):
    """개역개정 한 장 → {절: 본문} (holybible.or.kr)"""
    if (book, chap) not in _chapters:
        s = get(f"http://www.holybible.or.kr/B_GAE/cgi/bibleftxt.php?VR=GAE&VL={book}&CN={chap}&CV=99", "euc-kr")
        verses = {}
        for start, block in re.findall(r"<ol start=(\d+)[^>]*>(.*?)</td>", s, re.S):
            n = int(start)
            for li in re.findall(r"<li>(.*?)(?=<li>|$)", block, re.S):
                t = re.sub(r"\s+", " ", text(li))
                if t:
                    verses[n] = t
                    n += 1
        _chapters[(book, chap)] = verses
    return _chapters[(book, chap)]


def sermon_sections(passage_ref):
    """설교 본문 참조 → 개역개정 [{h: "히브리서 11:13-16", verses: [{n, t}]}] (장이 바뀌면 소제목을 나눈다)"""
    secs = []
    for book, c1, v1, c2, v2 in parse_ref(passage_ref):
        name = BIBLE[book - 1][0]
        for c in range(c1, c2 + 1):
            vs = chapter_gae(book, c)
            lo = v1 if c == c1 else 1
            hi = v2 if c == c2 else max(vs or [0])
            verses = [{"n": n, "t": vs[n]} for n in range(lo, hi + 1) if n in vs]
            if verses:
                secs.append({"h": f"{name} {c}:{lo}-{hi}" if lo != hi else f"{name} {c}:{lo}", "verses": verses})
    return secs


_special = None


def special(d):
    """교회 특별새벽기도회 기간이면 그날 교회 본문(개역개정) → {name?, ref, title?, sections}, 아니면 None.
    본문표는 저장소의 data/special.json(있으면) 또는 SPECIAL_URL. 본문을 못 가져오면 예외를 그대로 낸다."""
    global _special
    if _special is None:
        local = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "special.json")
        _special = json.load(open(local, encoding="utf-8")) if os.path.exists(local) else json.loads(get(SPECIAL_URL))
    e = _special.get(d)
    if not e or not e.get("ref"):
        return None
    secs = sermon_sections(e["ref"])
    return {**e, "sections": secs} if secs else None

def nextdream_ids():
    xml = get(f"https://www.youtube.com/feeds/videos.xml?playlist_id={NEXTDREAM}")
    return set(re.findall(r"<yt:videoId>([^<]+)</yt:videoId>", xml))


def feed():
    xml = get(f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL}")
    # 유튜브 제목이 한글 자모 분리(NFD)로 오는 경우가 있어 NFC로 맞춘다
    return [(vid, unicodedata.normalize("NFC", html.unescape(t))) for vid, t in re.findall(
        r"<yt:videoId>([^<]+)</yt:videoId>\s*<yt:channelId>[^<]*</yt:channelId>\s*<title>([^<]+)</title>", xml)]



def streams(limit=12):
    """채널 '실시간' 탭의 최근 방송 → [(id, 제목)]. RSS 피드가 막히거나(503) 늦을 때를 대비한다.
    오래된 방송은 연도 없이 같은 날짜 제목이 있을 수 있어 최근 것만 본다."""
    s = get(f"https://www.youtube.com/channel/{CHANNEL}/streams")
    out = []
    for ch in s.split('"lockupViewModel":')[1:limit + 1]:
        c = re.search(r'"contentId":"([\w-]{11})"', ch)
        t = re.search(r'"title":\{"content":"((?:[^"\\]|\\.)*)"', ch)
        if c and t:
            out.append((c.group(1), unicodedata.normalize("NFC", json.loads('"' + t.group(1) + '"'))))
    return out


def channel_items():
    """RSS 피드 + 실시간 탭. 한쪽이 실패해도 다른 쪽으로 계속한다 (둘 다 실패하면 예외)."""
    items, errs = [], []
    for f in (feed, streams):
        try:
            items += f()
        except Exception as e:
            errs.append(f"{f.__name__}: {e}")
            print(f.__name__, "실패:", e)
    if len(errs) == 2:
        raise RuntimeError("; ".join(errs))
    return items

def video(d, items):
    y, m, dd = map(int, d.split("-"))
    for vid, title in items:
        if "새벽" in title and re.search(rf"(^|\D){m}월\s*{dd}일", title):
            return {"id": vid, "title": title}
    return None


def services(d, items):
    """주일 낮 예배 1~3부 실시간 영상: "[서울드림교회] 12월 20일 주일 예배 1부 (LIVE)" → [{id, title, part}]"""
    y, m, dd = map(int, d.split("-"))
    found = {}
    for vid, title in items:
        # "주일 1부 예배"와 "주일 예배 1부" 두 가지 제목이 다 쓰인다
        mm = re.search(rf"(^|\D){m}월\s*{dd}일\s*주일\s*(?:예배\s*)?([1-3])부", title)
        if mm and int(mm.group(2)) not in found:
            found[int(mm.group(2))] = {"id": vid, "title": title, "part": int(mm.group(2))}
    return [found[k] for k in sorted(found)]


def sermons(items, skip):
    """주일 설교(1~3부): "[서울드림교회]제목_본문_OOO 목사_YYYYMMDD" → {날짜: [설교...]}"""
    out = {}
    for vid, title in items:
        if vid in skip:
            continue
        m = re.match(r"^\[서울드림교회\](.*?)[_\s]+(\d{8})\s*$", title)  # 날짜 앞이 "_" 대신 공백인 제목도 있음
        if not m:
            continue
        parts = [x.strip() for x in m.group(1).split("_") if x.strip()]
        d = f"{m.group(2)[:4]}-{m.group(2)[4:6]}-{m.group(2)[6:]}"
        name = parts[0] if parts else title
        preacher = next((x for x in parts if x.endswith("목사")), "")
        passage = next((x for x in parts[1:] if x != preacher), "")
        item = {"id": vid, "title": title, "name": name, "passage": passage, "preacher": preacher}
        try:
            item["sections"] = sermon_sections(passage)
        except Exception as e:  # 본문을 못 가져와도 영상 링크는 넣는다
            print("설교 본문 실패:", passage, e)
        out.setdefault(d, []).append(item)
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    out = args[args.index("--out") + 1] if "--out" in args else "."
    dates = [a for a in args if re.fullmatch(r"\d{4}-\d{2}-\d{2}", a)]
    items = channel_items()
    try:
        skip = nextdream_ids()
        sm = sermons(items, skip)
    except Exception as e:  # 넥스트드림 목록을 모르면 주일 설교는 이번엔 건너뛴다 (잘못 넣지 않도록)
        print("넥스트드림 목록 실패, 주일 설교 건너뜀:", e)
        skip, sm = set(), {}
    json.dump(sm, open(f"{out}/sermons.json", "w"), ensure_ascii=False)
    json.dump(sorted(skip), open(f"{out}/exclude.json", "w"))
    print("주일 설교:", {k: len(v) for k, v in sm.items()})
    for d in dates:
        doc = passage(d, "w")  # 우리말성경(기본 표시)
        gae = passage(d, "k")  # 개역개정(선택)
        if not doc or not gae:
            print(d, "본문 없음")
            continue
        doc["sectionsGae"] = gae["sections"]
        c = special(d)
        if c:
            doc["church"] = c
        v = video(d, items) if d >= Date.today().isoformat() else None
        if v:
            doc["video"] = v
        sv = services(d, items) if d >= Date.today().isoformat() else []
        if sv:
            doc["services"] = sv
        json.dump(doc, open(f"{out}/{d}.json", "w"), ensure_ascii=False)
        print(d, doc["ref"], doc["title"], sum(len(s["verses"]) for s in doc["sections"]), "절", "영상" if v else "",
              "교회 본문: " + c["ref"] if c else "")
