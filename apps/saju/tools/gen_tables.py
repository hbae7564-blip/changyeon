#!/usr/bin/env python3
"""절기·음력·한국 표준시 이력 테이블을 생성해 src/data.js 로 저장한다.

외부 만세력 프로그램의 코드나 데이터는 사용하지 않고, 천문 계산(ephem)과
IANA 시간대 DB(zoneinfo)만으로 만든다.

  python3 -I tools/gen_tables.py > src/data.js
"""
import json, math, os, sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import ephem

Y0, Y1 = 1899, 2101                    # 데이터 범위(양끝은 계산 여유분)
KST = ZoneInfo('Asia/Seoul')
UTC = timezone.utc
EPOCH0 = datetime(1899, 12, 31, tzinfo=UTC)        # 분 단위 시각의 기준점


# ---------- 천문 계산 ----------
def sun_lon(d):
    s = ephem.Sun(); s.compute(d, epoch=d)
    return math.degrees(ephem.Ecliptic(ephem.Equatorial(s.g_ra, s.g_dec, epoch=d), epoch=d).lon) % 360

def wrap(x): return (x + 180) % 360 - 180

def solve_term(target, guess):
    t = guess
    for _ in range(40):
        t2 = t - wrap(sun_lon(t) - target) / 0.9856
        if abs(t2 - t) < 1e-9: return t2
        t = t2
    return t

def ephem_to_dt(d):
    return datetime.strptime(str(ephem.Date(d)).split('.')[0], '%Y/%m/%d %H:%M:%S').replace(tzinfo=UTC)

def dt_to_ephem(dt): return ephem.Date(dt.strftime('%Y/%m/%d %H:%M:%S'))

def approx_guess(year, target):
    # 춘분(0°)이 3/20.5 무렵이라고 보고 선형 추정
    days = ((target + 360 - 0) % 360) / 0.9856
    base = ephem.Date('%d/3/20 12:00' % year)
    return float(base) + days if target < 270 or True else 0

# 12절(節)만 런타임에 필요: 소한285 입춘315 경칩345 청명15 입하45 망종75 소서105 입추135 백로165 한로195 입동225 대설255
JIE = [285, 315, 345, 15, 45, 75, 105, 135, 165, 195, 225, 255]

def term_time(year, target):
    """해당 양력 연도 안에서 태양 황경이 target 이 되는 순간(ephem date)."""
    # 대략 시각: 해당 연도 1/1 부터 (target-280)/0.9856 일 (280°는 1월 초)
    start = float(ephem.Date('%d/1/1' % year))
    est = start + ((target - 280) % 360) / 0.9856 - 3
    return solve_term(target, est)

def minutes_since_epoch(dt):
    return int(round((dt - EPOCH0).total_seconds() / 60))


# ---------- 1) 12절 시각 ----------
jie = []
for y in range(Y0, Y1 + 1):
    for tgt in JIE:
        jie.append(minutes_since_epoch(ephem_to_dt(term_time(y, tgt))))


# ---------- 2) 한국 시간대 이력 (zoneinfo) ----------
def off_at(dt_utc): return int(dt_utc.astimezone(KST).utcoffset().total_seconds())

tz = []
t = datetime(1890, 1, 1, tzinfo=UTC); end = datetime(2101, 1, 1, tzinfo=UTC)
prev = off_at(t); tz.append([int(t.timestamp()), prev])
step = timedelta(days=1)
while t < end:
    n = t + step
    o = off_at(n)
    if o != prev:
        lo, hi = t, n                           # 이진 탐색으로 전환 순간(초) 찾기
        while (hi - lo).total_seconds() > 1:
            mid = lo + (hi - lo) / 2
            mid = mid.replace(microsecond=0)
            if off_at(mid) == prev: lo = mid
            else: hi = mid
        tz.append([int(hi.timestamp()), o]); prev = o
    t = n

FIXED_OFFSET = os.environ.get('SAJU_FIXED_OFFSET_HOURS')   # 검증용: 모든 시기를 고정 UTC+N 으로 계산(예: 8 = 중국력)

def std_offset(dt_utc):
    """서머타임을 뺀 그 시기의 표준시 오프셋(초)."""
    if FIXED_OFFSET: return int(float(FIXED_OFFSET) * 3600)
    loc = dt_utc.astimezone(KST)
    return int((loc.utcoffset() - (loc.dst() or timedelta(0))).total_seconds())


# ---------- 3) 음력 ----------
def jdn_of(dt_local_date):     # 그레고리력 날짜 -> 율리우스 일수(JDN)
    y, m, d = dt_local_date.year, dt_local_date.month, dt_local_date.day
    a = (14 - m) // 12; yy = y + 4800 - a; mm = m + 12 * a - 3
    return d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045

def local_jdn(dt_utc):
    off = std_offset(dt_utc)
    return jdn_of((dt_utc + timedelta(seconds=off)).date())

# 삭(朔) 목록
new_moons = []
d = ephem.Date('%d/11/1' % (Y0 - 1))
limit = float(ephem.Date('%d/3/1' % (Y1 + 1)))
while True:
    nm = ephem.next_new_moon(d)
    if float(nm) > limit: break
    new_moons.append(ephem_to_dt(nm)); d = ephem.Date(float(nm) + 1)
starts = [local_jdn(x) for x in new_moons]                # 각 음력월의 첫날(현지 날짜)

# 중기(中氣): 0°,30°,...,330°  (동지 = 270°)
zhong = []   # (jdn, longitude)
for y in range(Y0 - 1, Y1 + 2):
    for tgt in range(0, 360, 30):
        zhong.append((local_jdn(ephem_to_dt(term_time(y, tgt))), tgt))

has_zhong = []
winter = []
for i in range(len(starts) - 1):
    a, b = starts[i], starts[i + 1]
    zs = [lon for (j, lon) in zhong if a <= j < b]
    has_zhong.append(bool(zs))
    winter.append(270 in zs)

months = []   # dict(start, len, num, leap, year)
widx = [i for i, w in enumerate(winter) if w]
for k in range(len(widx) - 1):
    a, b = widx[k], widx[k + 1]
    n = b - a                                   # 12 또는 13
    leap_at = None
    if n == 13:
        for j in range(a + 1, b):
            if not has_zhong[j]: leap_at = j; break
    num = 11
    ylabel = ephem_to_dt(new_moons[a]).astimezone(KST).year   # 동지가 든 해 = 11·12월의 음력 연도
    for j in range(a, b):
        if j == a: cur, leap = 11, False
        elif j == leap_at: cur, leap = num, True
        else:
            cur = 1 if num == 12 else num + 1; leap = False
        num = cur
        y = ylabel if cur >= 11 else ylabel + 1
        months.append(dict(start=starts[j], len=starts[j + 1] - starts[j], num=cur, leap=leap, year=y))

# 연도별 요약: [정월1일 JDN, 윤달(0=없음), 월 길이 비트(30일=1, 달 순서대로 최대 13개)]
years = {}
for m in months:
    years.setdefault(m['year'], []).append(m)
lunar = []
for y in range(Y0, Y1):
    ms = sorted(years.get(y, []), key=lambda m: m['start'])
    ms = [m for m in ms if not (m['num'] >= 11 and m['start'] < 0)]
    # 한 음력 해는 1월부터 12월까지(윤달 포함)여야 한다 -> 11,12월은 이전 연도 변수에 들어 있으므로 정렬 기준 보정
    ms = [m for m in ms if m['num'] <= 12]
    ms.sort(key=lambda m: m['start'])
    first = next((m for m in ms if m['num'] == 1 and not m['leap']), None)
    if not first: continue
    seq = [m for m in ms if m['start'] >= first['start']]
    mask = 0
    for i, m in enumerate(seq):
        if m['len'] == 30: mask |= (1 << i)
    leapm = next((m['num'] for m in seq if m['leap']), 0)
    lunar.append([y, first['start'], leapm, len(seq), mask])

out = {
    'y0': Y0, 'y1': Y1,
    'epoch0': int(EPOCH0.timestamp()),   # jie 의 분 단위 기준 시각(unix 초)
    'jie': jie,
    'tz': tz,
    'lunar': lunar,
}
sys.stdout.write('// 자동 생성 파일 — tools/gen_tables.py (직접 수정하지 마세요)\n')
sys.stdout.write('var SAJU_DATA = ' + json.dumps(out, separators=(',', ':')) + ';\n')
sys.stdout.write('if (typeof module !== "undefined") module.exports = SAJU_DATA;\n')
