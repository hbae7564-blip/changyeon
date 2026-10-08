#!/usr/bin/env python3
"""HK(하우스키핑) 정비 미흡 후보 추출기.

엑셀/구글시트 통합문서의 *모든* 탭 + TXT 대화 로그를 읽어 하나의 정규화된 레코드 표로 만들고,
HK 관련 후보를 표시한 뒤 날짜·객실 기준으로 같은 사건끼리 묶는다.

탭 이름 목록은 코드 어디에도 없다. 통합문서에 있는 탭을 전부 순회하므로
새 월 탭(26.11, 26.12, 27.01 ...)이 생겨도 코드 수정 없이 다음 실행 때 자동 포함된다.

이 스크립트는 '후보를 빠짐없이 모으는' 단계다. 정비 누락/미흡 여부, 룸체인지 원인 같은
최종 판단은 후보 표의 원문을 읽고 내려야 한다.
"""
import argparse
import difflib
import io
import os
import re
import ssl
import sys
import urllib.request
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

import openpyxl
from openpyxl.styles import Alignment, Font

# ---------------------------------------------------------------- 분류 사전
# 공백을 제거한 소문자 텍스트에 정규식을 적용한다. (이름: (가중치, 정규식))
CATS = {
    "룸체인지": (2, r"룸체인지|룸체인|룸변경|룸이동|객실변경|객실교체|객실이동|방변경|방이동|방교체|방을?바꿔|객실을?바꿔|객실로(?:변경|이동|교체)|다른객실|다른방|roomchange|r/c"),
    "정비누락": (3, r"(?:청소|정비|세팅|치우|치워|세탁|교체|비치|보충|리필|채워|닦)(?:[가를은는이도])?(?:되어)?(?:있지)?(?:않|안(?!내|전|부|심|녕)|못)|미(?:청소|정비|비치|교체|보충|세팅)|(?:청소|정비|세팅|비치|교체|보충)누락"),
    "청소미흡": (3, r"더럽|더러[운웠]|지저분|불결|먼지|얼룩|오염|머리카락|음식물|곰팡이|악취|냄새|쓰레기|담배|꽁초|이물질|벌레|바퀴벌레|토사물|물때|찌든|흔적|청소미흡|청소상태"),
    "재정비": (3, r"재정비|재청소|재점검|재세팅|재작업|다시(?:청소|정비|세팅|치|닦|클린)|추가청소"),
    "상태불량": (2, r"상태(?:불량|안좋|나쁨|엉망|심각)|불량|미흡|엉망"),
    "HK언급": (2, r"hk|하우스키핑|하우스키퍼|하키|룸메이드|메이드|객실팀|객실부|룸클린|클린|린넨실|housekeeping"),
    "침구린넨": (1, r"침구|린넨|리넨|이불|베개|베딩|침대보|침대시트|침대커버|토퍼|블랭킷|수건|타올|타월"),
    "어메니티비품": (1, r"어메니티|칫솔|치약|샴푸|린스|바디워시|바디로션|비누|슬리퍼|생수|휴지|티슈|드라이기|포트|가운|잠옷|비품|리필|보충|채워"),
    "점검확인": (1, r"점검|인스펙|검수|qc|확인미흡|미확인|확인(?:을)?(?:안|못|않)|체크(?:를)?(?:안|못|않)"),
    "고객불만": (1, r"컴플|클레임|불만|항의|불편|사과|보상|화가|화를|화내|짜증|언짢"),
    # 가중치 0: HK가 아닐 가능성을 알려주는 참고 표시 (후보 판정에는 쓰지 않음)
    "시설(비HK참고)": (0, r"에어컨|온수|수압|누수|전구|티비|tv|와이파이|도어락|키카드|수리|시설팀|엔지니어|보일러|냉장고|변기|막힘|소음|(?<![a-z])a/?s(?![a-z])"),
}
CAT_RE = {k: (w, re.compile(p)) for k, (w, p) in CATS.items()}

# ---------------------------------------------------------------- 탭 이름 -> (년, 월)
_TAB = re.compile(r"^\s*(?:(\d{4}|\d{2})\s*[.\-/년]\s*)?(\d{1,2})\s*(월)?\s*$")


def parse_tab(name, today):
    """'26.10' '26.1월' '2026-10' -> (2026, 10), '10월' -> (None, 10), 그 외 -> None."""
    m = _TAB.match(name)
    if not m:
        return None
    yy, mm, wol = m.groups()
    month = int(mm)
    if not 1 <= month <= 12:
        return None
    if yy is None:
        return (None, month) if wol else None
    year = int(yy) + (2000 if len(yy) == 2 else 0)
    if not today.year - 6 <= year <= today.year + 1:
        return None
    return (year, month)


def resolve_tabs(names, today, bare_year=None):
    """연도가 없는 '10월' 탭은 가장 이른 'YY.MM' 탭 바로 앞 해로 본다 (10월,11월,12월 -> 26.1월 앞 = 2025)."""
    parsed = {n: parse_tab(n, today) for n in names}
    explicit = [ym for ym in parsed.values() if ym and ym[0]]
    anchor = min(explicit) if explicit else None
    out = {}
    for n, ym in parsed.items():
        if ym is None or ym[0]:
            out[n] = ym
            continue
        m = ym[1]
        if bare_year:
            y = bare_year
        elif anchor:
            y = anchor[0] if m < anchor[1] else anchor[0] - 1
        else:
            y = today.year if m <= today.month else today.year - 1
        out[n] = (y, m)
    return out


# ---------------------------------------------------------------- 날짜/시간/객실
_YMD = re.compile(r"^\s*(\d{2}|\d{4})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*(?:\(.{1,3}\))?\s*\.?\s*$")
_MD = re.compile(r"^\s*(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*(?:\(.{1,3}\))?\s*$")


def make_date(month, day, tab_ym, today):
    """연도 없는 월/일 -> 탭의 연도 기준(±6개월 보정). 탭이 없으면 '오늘 이전의 가장 가까운 해'."""
    y = today.year
    if tab_ym:
        y, tm = tab_ym
        if month - tm > 6:
            y -= 1
        elif tm - month > 6:
            y += 1
    try:
        d = date(y, month, day)
        if not tab_ym and d > today + timedelta(days=7):
            d = date(y - 1, month, day)
        return d
    except ValueError:
        return None


def parse_date_cell(v, tab_ym, today):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    m = _YMD.match(s)
    if m:
        y = int(m.group(1)) + (2000 if len(m.group(1)) == 2 else 0)
        try:
            return date(y, int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    m = _MD.match(s)
    if m:
        return make_date(int(m.group(1)), int(m.group(2)), tab_ym, today)
    return None


_MONEY = re.compile(r"(?<!\d)\d{1,3}(?:,\d{3})+(?!\d)")
_ROOM_RESV = re.compile(r"#?(?<![\d])(\d{3,4})-\d{7,10}")
_ROOM = re.compile(
    r"(?<![\d\-./:])#?(\d{3,4})(?:\s*호)?"
    r"(?![\d\-./:]|\s*(?:원|만|천|백|%|명|개|시|분|층|년|월|일|건|박|인|차|대|객실))"
)


def extract_rooms(text):
    """3~4자리 객실번호 추출. 금액(7,000원), 인원/시각 숫자, '#1511-25033120'(객실-예약번호)을 구분한다."""
    rooms = set(_ROOM_RESV.findall(text))
    masked = _ROOM_RESV.sub(" ", _MONEY.sub(" ", text))
    rooms.update(_ROOM.findall(masked))
    ok = []
    for r in rooms:
        floor, unit = int(r[:-2]), int(r[-2:])
        if 2 <= floor <= 30 and 1 <= unit <= 40:
            ok.append(r)
    return sorted(ok)


_TIME_HINT = re.compile(r"(?:오전|오후|새벽|저녁|밤)?\s*\d{1,2}\s*시(?:\s*\d{1,2}\s*분)?|\d{1,2}:\d{2}")


def time_hints(text):
    return ", ".join(re.sub(r"\s+", "", t) for t in _TIME_HINT.findall(text))


def classify(text):
    sq = re.sub(r"\s+", "", text).casefold()
    hits, score = {}, 0
    for name, (w, rx) in CAT_RE.items():
        got = sorted(set(rx.findall(sq)))
        if got:
            hits[name] = got
            score += w
    return hits, score


# ---------------------------------------------------------------- 레코드
@dataclass
class Record:
    source: str            # 엑셀1 / 엑셀2 / TXT1 (근거 파일)
    container: str         # 탭 이름 또는 파일명
    row: int               # 시트 행 번호 / TXT 줄 번호
    date: object = None
    date_note: str = ""
    time: object = None    # 정확한 시각(TXT) — 시트 행에는 없음
    time_hint: str = ""    # 본문 속 '11시', '오후 3시' 같은 단서
    author: str = ""
    text: str = ""
    rooms: list = field(default_factory=list)
    strike: bool = False   # 취소선(처리/취소 완료 표시일 수 있음)
    cats: dict = field(default_factory=dict)
    score: int = 0

    def finish(self):
        self.cats, self.score = classify(f"{self.text} {self.author}")
        self.rooms = extract_rooms(self.text)
        self.time_hint = time_hints(self.text)
        return self

    @property
    def priority(self):
        return "상" if self.score >= 3 else "중" if self.score == 2 else "하" if self.score == 1 else ""

    @property
    def sort_key(self):
        return (self.date or date.max, self.time or time.min, self.source, self.container, self.row)


def clean(v):
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M")
    return re.sub(r"[ \t]+", " ", str(v).replace("\r", "").strip())


# ---------------------------------------------------------------- 엑셀 읽기
def read_workbook(path, label, today, bare_year=None):
    """모든 워크시트를 순회한다. 반환: (레코드 목록, 탭 점검표 목록)"""
    wb = openpyxl.load_workbook(path, data_only=True)
    tabs = resolve_tabs([ws.title for ws in wb.worksheets], today, bare_year)
    records, inventory = [], []
    for ws in wb.worksheets:
        tab_ym = tabs[ws.title]
        recs, prev_date, mismatch = [], None, 0
        for r_idx, row in enumerate(ws.iter_rows(), 1):
            cells = [c for c in row if c.value is not None and clean(c.value)]
            if not cells:
                continue
            d = parse_date_cell(cells[0].value, tab_ym, today)
            rest = cells[1:] if d else cells
            author = ""
            if d and len(rest) >= 2 and len(clean(rest[-1].value)) <= 10:
                author = clean(rest[-1].value)
                rest = rest[:-1]
            text = " | ".join(clean(c.value) for c in rest)
            note = ""
            if d is None and prev_date is not None:
                d, note = prev_date, "앞 행 날짜 상속(추정)"
            elif d is not None:
                prev_date = d
                if tab_ym and abs((d.year - tab_ym[0]) * 12 + d.month - tab_ym[1]) > 1:
                    note, mismatch = "탭 월과 날짜 불일치(추가 확인 필요)", mismatch + 1
            strike = any(c.font and c.font.strike for c in rest)
            comments = [c.comment.text.strip() for c in cells if c.comment]
            if comments:
                text += " [메모: " + " / ".join(comments) + "]"
            recs.append(Record(label, ws.title, r_idx, d, note, None, "", author, text, strike=strike).finish())
        records += recs
        dated = [r.date for r in recs if r.date and not r.date_note.startswith("앞 행")]
        inventory.append({
            "근거": label, "탭": ws.title,
            "탭 해석": f"{tab_ym[0]}-{tab_ym[1]:02d}" if tab_ym else "(월 탭 아님)",
            "상태": ws.sheet_state, "레코드": len(recs),
            "날짜 있는 행": len(dated), "후보": sum(1 for r in recs if r.score),
            "첫 날짜": min(dated) if dated else None, "끝 날짜": max(dated) if dated else None,
            "경고": ("행 0개 — 빈 탭이거나 레이아웃 확인 필요" if not recs else
                    "날짜 인식 0건 — 레이아웃 확인 필요" if not dated else
                    f"탭 월과 다른 날짜 {mismatch}건" if mismatch else ""),
        })
    return records, inventory


# ---------------------------------------------------------------- TXT 읽기
_HDR = re.compile(r"^-{3,}\s*(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일.*$|^(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일\s*[월화수목금토일]요일\s*$")
_PC = re.compile(r"^(\d{4})\s*[년.\-/]\s*(\d{1,2})\s*[월.\-/]\s*(\d{1,2})\s*[일.]?\s*(오전|오후)\s*(\d{1,2}):(\d{2})\s*,\s*(.+?)\s*:\s*(.*)$")
_MOBILE = re.compile(r"^\[(.+?)\]\s*\[(오전|오후)\s*(\d{1,2}):(\d{2})\]\s*(.*)$")
_GENERIC = re.compile(r"^\[?(\d{4})[-./]\s*(\d{1,2})[-./]\s*(\d{1,2})\.?[ T]+(\d{1,2}):(\d{2})(?::\d{2})?\]?\s*[,\-]?\s*(?:(.+?)\s*[:：]\s*)?(.*)$")
_LEAD_DATE = re.compile(r"^\s*\[?(\d{4}[./-]\d{1,2}[./-]\d{1,2}|\d{1,2}/\d{1,2})\]?")


def _h24(ap, h):
    return int(h) % 12 + (12 if ap == "오후" else 0)


def decode_bytes(raw):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    for enc in ("utf-8-sig", "cp949"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("utf-8", errors="replace")


def read_txt(path, label, today):
    with open(path, "rb") as f:
        lines = decode_bytes(f.read()).splitlines()
    cur, msgs, fallback = None, [], []

    def new(row, d, t, who, body):
        msgs.append(Record(label, os.path.basename(path), row, d, "", t, "", who, body))

    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        m = _PC.match(line)
        if m:
            y, mo, d, ap, h, mi, who, body = m.groups()
            cur = date(int(y), int(mo), int(d))
            new(n, cur, time(_h24(ap, h), int(mi)), who, body)
            continue
        m = _HDR.match(line)
        if m:
            g = [x for x in m.groups() if x]
            cur = date(int(g[0]), int(g[1]), int(g[2]))
            continue
        m = _MOBILE.match(line)
        if m:
            who, ap, h, mi, body = m.groups()
            new(n, cur, time(_h24(ap, h), int(mi)), who, body)
            continue
        m = _GENERIC.match(line)
        if m:
            y, mo, d, h, mi, who, body = m.groups()
            cur = date(int(y), int(mo), int(d))
            new(n, cur, time(int(h), int(mi)), who or "", body)
            continue
        if msgs:
            msgs[-1].text += "\n" + line.strip()   # 여러 줄 메시지의 이어지는 줄
        else:
            fallback.append((n, line.strip()))
    if not msgs:   # 타임스탬프를 하나도 못 찾으면 줄 단위로 읽는다
        print(f"[경고] {path}: 시각 형식을 인식하지 못해 줄 단위로 읽었습니다. 날짜는 줄 앞머리에서만 찾습니다.", file=sys.stderr)
        for n, line in fallback:
            lm = _LEAD_DATE.match(line)
            d = parse_date_cell(lm.group(1), None, today) if lm else None
            new(n, d, None, "", line)
    recs = [r.finish() for r in msgs]
    dated = [r.date for r in recs if r.date]
    inv = [{
        "근거": label, "탭": os.path.basename(path), "탭 해석": "(TXT)", "상태": "",
        "레코드": len(recs), "날짜 있는 행": len(dated), "후보": sum(1 for r in recs if r.score),
        "첫 날짜": min(dated) if dated else None, "끝 날짜": max(dated) if dated else None,
        "경고": "" if recs else "읽은 메시지 0개 — 형식 확인 필요",
    }]
    return recs, inv


# ---------------------------------------------------------------- 다운로드
def fetch(src, workdir):
    """URL(구글 시트/드라이브)이면 내려받아 xlsx 경로를 돌려주고, 로컬 경로면 그대로 돌려준다.
    시트 export는 탭 하나가 아니라 통합문서 전체(모든 탭)를 받는다 — URL의 gid는 쓰지 않는다."""
    m = re.search(r"docs\.google\.com/spreadsheets/d/([\w-]+)", src)
    if not m:
        return src
    fid = m.group(1)
    urls = [f"https://docs.google.com/spreadsheets/d/{fid}/export?format=xlsx",
            f"https://drive.google.com/uc?export=download&id={fid}"]   # 드라이브에 올린 .xlsx인 경우
    ctx = ssl.create_default_context()
    last = ""
    for url in urls:
        try:
            with urllib.request.urlopen(url, timeout=60, context=ctx) as r:
                data = r.read()
        except Exception as e:   # noqa: BLE001 - 사용자에게 사유를 그대로 보여준다
            last = f"{type(e).__name__}: {e}"
            continue
        if zipfile.is_zipfile(io.BytesIO(data)):
            os.makedirs(workdir, exist_ok=True)
            out = os.path.join(workdir, fid + ".xlsx")
            with open(out, "wb") as f:
                f.write(data)
            return out
        last = "응답이 xlsx가 아님(로그인 필요/공유 제한일 가능성)"
    raise SystemExit(f"내려받기 실패: {src}\n  사유: {last}\n"
                     "  → 시트 공유를 '링크가 있는 모든 사용자(보기)'로 바꾸거나, 파일 > 다운로드 > .xlsx 로 저장해 경로를 지정하세요.")


# ---------------------------------------------------------------- 같은 사건 묶기
def link_events(cands):
    """같은 날/다음 날 + 같은 객실이면 한 사건. 객실이 없으면 같은 날 + 본문 유사도 0.55 이상.
    날짜 없는 레코드는 묶지 않고 각각 '추가 확인 필요'로 둔다."""
    parent = list(range(len(cands)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        parent[find(i)] = find(j)

    by_date = defaultdict(list)
    for i, r in enumerate(cands):
        if r.date:
            by_date[r.date].append(i)
    for d, idx in by_date.items():
        pool = idx + by_date.get(d + timedelta(days=1), [])
        for a in idx:
            for b in pool:
                if b <= a and b in idx:
                    continue
                ra, rb = cands[a], cands[b]
                if ra.rooms and rb.rooms:
                    if set(ra.rooms) & set(rb.rooms):
                        union(a, b)
                elif ra.date == rb.date:
                    sa, sb = re.sub(r"\s+", "", ra.text), re.sub(r"\s+", "", rb.text)
                    if difflib.SequenceMatcher(None, sa, sb).ratio() >= 0.55:
                        union(a, b)
    # 날짜 없는 레코드: 본문이 같으면(탭마다 반복되는 고정 안내 등) 한 사건으로 묶는다
    same_text = {}
    for i, r in enumerate(cands):
        if r.date is None:
            union(i, same_text.setdefault(re.sub(r"\s+", "", r.text), i))
    groups = defaultdict(list)
    for i in range(len(cands)):
        groups[find(i)].append(cands[i])
    events = [sorted(g, key=lambda r: r.sort_key) for g in groups.values()]
    events.sort(key=lambda g: g[0].sort_key)
    return events


# ---------------------------------------------------------------- 출력
def write_report(path, records, inventory, events):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    bold, wrap = Font(bold=True), Alignment(wrap_text=True, vertical="top")

    def sheet(name, header, rows, widths):
        ws = wb.create_sheet(name)
        ws.append(header)
        for c in ws[1]:
            c.font = bold
        for r in rows:
            ws.append(r)
        ws.freeze_panes = "A2"
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = wrap
        return ws

    inv_cols = ["근거", "탭", "탭 해석", "상태", "레코드", "날짜 있는 행", "후보", "첫 날짜", "끝 날짜", "경고"]
    sheet("탭목록", inv_cols, [[i.get(c) for c in inv_cols] for i in inventory], [8, 18, 12, 8, 8, 10, 8, 12, 12, 40])

    def rec_row(r):
        return [r.source, r.container, r.row, r.date, r.date_note, r.time, r.time_hint, ", ".join(r.rooms),
                r.author, r.text, "취소선" if r.strike else "", ", ".join(r.cats), r.score, r.priority]

    rec_cols = ["근거", "탭/파일", "행", "날짜", "날짜 비고", "시각", "시각 단서", "객실", "작성자", "원문", "취소선", "분류", "점수", "우선순위"]
    rec_w = [8, 14, 6, 12, 18, 8, 10, 12, 10, 90, 8, 24, 6, 8]
    sheet("전체레코드", rec_cols, [rec_row(r) for r in sorted(records, key=lambda r: r.sort_key)], rec_w)
    cands = sorted((r for r in records if r.score), key=lambda r: r.sort_key)
    sheet("후보", rec_cols, [rec_row(r) for r in cands], rec_w)

    ev_rows = []
    for n, g in enumerate(events, 1):
        cats = sorted({c for r in g for c in r.cats if c != "시설(비HK참고)"})
        rooms = sorted({x for r in g for x in r.rooms})
        times = [r.time for r in g if r.time]
        ev_rows.append([
            f"E{n:03d}", g[0].date, g[-1].date, min(times) if times else None, ", ".join(rooms),
            ", ".join(cats), "있음" if "룸체인지" in cats else "", max(r.score for r in g),
            "; ".join(sorted({f"{r.source}/{r.container}#{r.row}" for r in g})),
            "\n".join(f"[{r.source}/{r.container}#{r.row}{' '+r.time.strftime('%H:%M') if r.time else ''}] {r.text}" for r in g),
        ])
    sheet("사건", ["사건ID", "시작일", "종료일", "최초 시각", "객실", "분류", "룸체인지 언급", "최고 점수", "근거 위치", "원문"],
          ev_rows, [8, 12, 12, 9, 14, 28, 10, 8, 30, 100])

    sheet("요약", ["구분(후보 기준·수작업 확인 전)", "항목", "건수"], summary_rows(records, events), [34, 28, 8])
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)


def summary_rows(records, events):
    rows = [["전체", "레코드", len(records)], ["전체", "후보 레코드(점수≥1)", sum(1 for r in records if r.score)],
            ["전체", "후보 사건(묶은 뒤)", len(events)]]
    cat_cnt = Counter(c for g in events for c in {c for r in g for c in r.cats})
    rows += [["분류별 사건 수", k, v] for k, v in cat_cnt.most_common()]
    month_cnt = Counter(g[0].date.strftime("%Y-%m") for g in events if g[0].date)
    rows += [["월별 사건 수", k, v] for k, v in sorted(month_cnt.items())]
    room_cnt = Counter(x for g in events for x in {x for r in g for x in r.rooms})
    rows += [["객실별 사건 수(2건 이상)", k, v] for k, v in room_cnt.most_common() if v >= 2]
    hour_cnt = Counter(r.time.hour for g in events for r in g if r.time)
    rows += [["시간대별(정확한 시각이 있는 레코드)", f"{h:02d}시", v] for h, v in sorted(hour_cnt.items())]
    rows.append(["참고", "날짜 없는 후보 레코드", sum(1 for g in events for r in g if not r.date)])
    return rows


# ---------------------------------------------------------------- CLI
def split_label(arg, default):
    return arg.split("::", 1) if "::" in arg else (default, arg)


def main(argv=None, today=None):
    ap = argparse.ArgumentParser(description="HK 정비 미흡 후보 추출 (엑셀 모든 탭 + TXT)")
    ap.add_argument("--xlsx", action="append", default=[], metavar="[라벨::]경로또는URL",
                    help="엑셀 파일 또는 구글시트 URL. 여러 번 지정 가능")
    ap.add_argument("--txt", action="append", default=[], metavar="[라벨::]경로", help="TXT 대화 로그. 여러 번 지정 가능")
    ap.add_argument("--out", default="out/hk_report.xlsx")
    ap.add_argument("--bare-year", type=int, help="'10월'처럼 연도 없는 탭의 연도(기본: 가장 이른 YY.MM 탭 바로 앞 해)")
    ap.add_argument("--since", type=date.fromisoformat, help="이 날짜 이후 레코드만 후보/사건에 포함 (YYYY-MM-DD)")
    a = ap.parse_args(argv)
    today = today or date.today()
    if not a.xlsx and not a.txt:
        ap.error("--xlsx 또는 --txt 가 하나 이상 필요합니다")

    records, inventory = [], []
    workdir = os.path.join(os.path.dirname(os.path.abspath(a.out)), "_download")
    for i, arg in enumerate(a.xlsx, 1):
        label, src = split_label(arg, f"엑셀{i}")
        r, inv = read_workbook(fetch(src, workdir), label, today, a.bare_year)
        records += r
        inventory += inv
    for i, arg in enumerate(a.txt, 1):
        label, src = split_label(arg, f"TXT{i}")
        r, inv = read_txt(src, label, today)
        records += r
        inventory += inv
    if a.since:
        records = [r for r in records if r.date is None or r.date >= a.since]
    events = link_events([r for r in records if r.score])
    write_report(a.out, records, inventory, events)

    print(f"{'근거':6} {'탭':16} {'해석':9} {'레코드':>6} {'후보':>5}  경고")
    for i in inventory:
        print(f"{i['근거']:6} {i['탭'][:16]:16} {i['탭 해석']:9} {i['레코드']:>6} {i['후보']:>5}  {i['경고']}")
    print(f"\n레코드 {len(records)}건 / 후보 {sum(1 for r in records if r.score)}건 / 사건 {len(events)}건 -> {a.out}")


if __name__ == "__main__":
    main()
