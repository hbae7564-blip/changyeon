/*!
 * saju-core.js — 사주(四柱) 계산 엔진 (순수 함수, 의존성 없음)
 *
 * 브라우저에서는 window.SajuCore, Node 에서는 require() 로 쓸 수 있다.
 * 입력/출력이 모두 JSON 이라서 다른 앱에서 그대로 불러다 쓰기 쉽다.
 *
 *   const r = SajuCore.calc({ year:1990, month:5, day:15, hour:14, minute:30,
 *                             gender:'M', calendar:'solar', city:'서울' });
 *
 * 천문 데이터(절기, 음력, 한국 시간대 이력)는 data.js 에서 온다.
 */
(function (root, factory) {
  var data = (typeof module !== 'undefined' && module.exports) ? require('./data.js') : root.SAJU_DATA;
  var api = factory(data);
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.SajuCore = api;
})(typeof self !== 'undefined' ? self : this, function (D) {
  'use strict';

  // ───────────── 기본 상수 ─────────────
  var STEMS = '갑을병정무기경신임계'.split('');
  var STEMS_H = '甲乙丙丁戊己庚辛壬癸'.split('');
  var BRANCHES = '자축인묘진사오미신유술해'.split('');
  var BRANCHES_H = '子丑寅卯辰巳午未申酉戌亥'.split('');
  var ELEMENTS = ['목', '화', '토', '금', '수'];
  var STEM_EL = [0, 0, 1, 1, 2, 2, 3, 3, 4, 4];                       // 천간 오행
  var BRANCH_EL = [4, 2, 0, 0, 2, 1, 1, 2, 3, 3, 2, 4];               // 지지 오행(본기 기준)
  var STEM_YANG = [1, 0, 1, 0, 1, 0, 1, 0, 1, 0];                     // 1=양
  var BRANCH_YANG = [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0];

  // 지장간: [천간 index, 일수] 순서 = 여기, 중기, 정기(마지막이 본기)
  var HIDDEN = [
    [[8, 10], [9, 20]],                       // 자: 임 계
    [[9, 9], [7, 3], [5, 18]],                // 축: 계 신 기
    [[4, 7], [2, 7], [0, 16]],                // 인: 무 병 갑
    [[0, 10], [1, 20]],                       // 묘: 갑 을
    [[1, 9], [9, 3], [4, 18]],                // 진: 을 계 무
    [[4, 7], [6, 7], [2, 16]],                // 사: 무 경 병
    [[2, 10], [5, 9], [3, 11]],               // 오: 병 기 정
    [[3, 9], [1, 3], [5, 18]],                // 미: 정 을 기
    [[4, 7], [8, 7], [6, 16]],                // 신: 무 임 경
    [[6, 10], [7, 20]],                       // 유: 경 신
    [[7, 9], [3, 3], [4, 18]],                // 술: 신 정 무
    [[4, 7], [0, 7], [8, 16]]                 // 해: 무 갑 임
  ];

  var TEN_GODS = ['비견', '겁재', '식신', '상관', '편재', '정재', '편관', '정관', '편인', '정인'];
  var STAGES = ['장생', '목욕', '관대', '건록', '제왕', '쇠', '병', '사', '묘', '절', '태', '양'];
  var STAGE_START = [11, 6, 2, 9, 2, 9, 5, 0, 8, 3];                  // 각 천간의 장생 지지(甲亥 乙午 丙寅 丁酉 戊寅 己酉 庚巳 辛子 壬申 癸卯)

  var CITIES = {   // 출생지 경도(동경). 'LMT' 보정에 사용
    '서울': 126.98, '인천': 126.71, '수원': 127.01, '춘천': 127.73, '강릉': 128.90, '대전': 127.38,
    '청주': 127.49, '전주': 127.15, '광주': 126.85, '목포': 126.39, '여수': 127.66, '대구': 128.60,
    '안동': 128.73, '포항': 129.37, '울산': 129.31, '부산': 129.08, '창원': 128.68, '진주': 128.11,
    '제주': 126.53, '평양': 125.75, '해외/직접입력': 135.0
  };

  // ───────────── 날짜 유틸 ─────────────
  function jdn(y, m, d) {                                              // 그레고리력 → JDN
    var a = Math.floor((14 - m) / 12), yy = y + 4800 - a, mm = m + 12 * a - 3;
    return d + Math.floor((153 * mm + 2) / 5) + 365 * yy + Math.floor(yy / 4) - Math.floor(yy / 100) + Math.floor(yy / 400) - 32045;
  }
  function fromJdn(n) {
    var a = n + 32044, b = Math.floor((4 * a + 3) / 146097), c = a - Math.floor(146097 * b / 4);
    var d = Math.floor((4 * c + 3) / 1461), e = c - Math.floor(1461 * d / 4), m = Math.floor((5 * e + 2) / 153);
    return { day: e - Math.floor((153 * m + 2) / 5) + 1, month: m + 3 - 12 * Math.floor(m / 10), year: 100 * b + d - 4800 + Math.floor(m / 10) };
  }
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function mod(a, n) { return ((a % n) + n) % n; }

  // 한국 시간대 이력 — 벽시계 시각(현지) → UTC 초
  function offsetAtUtc(sec) {
    var tz = D.tz, off = tz[0][1];
    for (var i = 0; i < tz.length; i++) { if (tz[i][0] <= sec) off = tz[i][1]; else break; }
    return off;
  }
  function wallToUtcSec(y, mo, d, h, mi) {
    var wall = Date.UTC(y, mo - 1, d, h, mi, 0) / 1000;               // 벽시계를 UTC 로 읽은 값
    // 오프셋을 두 번 반복 보정(전환 시각 근처 안정화)
    var off = offsetAtUtc(wall - 32400);
    var u = wall - off;
    off = offsetAtUtc(u);
    return wall - off;
  }

  // ───────────── 절기 ─────────────
  // D.jie: 연도별 12절(소한·입춘·…·대설) UTC 분(1899-12-31 기준)
  function jieUtcSec(idx) { return D.epoch0 + D.jie[idx] * 60; }
  function jieIndexOf(sec) {                                          // sec 이전의 가장 가까운 절기 index
    var lo = 0, hi = D.jie.length - 1;
    if (sec < jieUtcSec(0)) return -1;
    while (lo < hi) { var mid = (lo + hi + 1) >> 1; if (jieUtcSec(mid) <= sec) lo = mid; else hi = mid - 1; }
    return lo;
  }
  var JIE_NAMES = ['소한', '입춘', '경칩', '청명', '입하', '망종', '소서', '입추', '백로', '한로', '입동', '대설'];
  // 절기 index(0=소한) → 월지(丑=1, 寅=2, …, 子=0)
  var JIE_BRANCH = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 0];

  // ───────────── 간지 ─────────────
  function ganzhi(idx60) { idx60 = mod(idx60, 60); return { stem: idx60 % 10, branch: idx60 % 12, idx: idx60 }; }
  function pillarOf(stem, branch) {                                    // (천간, 지지) → 60갑자 인덱스
    for (var i = 0; i < 60; i++) if (i % 10 === stem && i % 12 === branch) return i;
    return -1;
  }
  function dayPillarIdx(jdnValue) { return mod(jdnValue + 49, 60); }   // 2000-01-01 = 무오일(54)

  // ───────────── 십성·12운성 ─────────────
  function tenGod(dayStem, other) {
    var de = STEM_EL[dayStem], oe = STEM_EL[other];
    var same = STEM_YANG[dayStem] === STEM_YANG[other];
    var rel = mod(oe - de, 5);                                         // 0 비겁 1 식상 2 재 3 관 4 인
    var base = [0, 2, 4, 6, 8][rel];
    return TEN_GODS[base + (same ? 0 : 1)];
  }
  function stage12(dayStem, branch) {
    var s = STAGE_START[dayStem];
    var k = STEM_YANG[dayStem] ? mod(branch - s, 12) : mod(s - branch, 12);
    return STAGES[k];
  }
  function mainHidden(branch) { var h = HIDDEN[branch]; return h[h.length - 1][0]; }

  // ───────────── 음력 ─────────────
  function lunarYearEntry(y) { for (var i = 0; i < D.lunar.length; i++) if (D.lunar[i][0] === y) return D.lunar[i]; return null; }
  function lunarMonths(y) {                                            // [{num, leap, startJdn, len}]
    var e = lunarYearEntry(y); if (!e) return null;
    var start = e[1], leapm = e[2], cnt = e[3], mask = e[4], out = [];
    var num = 1, prevNormal = 0, leapDone = false;
    for (var i = 0; i < cnt; i++) {
      var len = ((mask >> i) & 1) ? 30 : 29;
      var isLeap = !!leapm && !leapDone && prevNormal === leapm;       // 윤달은 같은 번호 정상달 바로 다음
      if (isLeap) { leapDone = true; out.push({ num: leapm, leap: true, startJdn: start, len: len }); }
      else { out.push({ num: num, leap: false, startJdn: start, len: len }); prevNormal = num; num++; }
      start += len;
    }
    return out;
  }
  function solarToLunar(y, m, d) {
    var n = jdn(y, m, d);
    for (var ly = y; ly >= y - 1; ly--) {
      var ms = lunarMonths(ly); if (!ms) continue;
      var first = ms[0].startJdn, last = ms[ms.length - 1];
      if (n >= first && n < last.startJdn + last.len) {
        for (var i = 0; i < ms.length; i++) {
          if (n >= ms[i].startJdn && n < ms[i].startJdn + ms[i].len)
            return { year: ly, month: ms[i].num, day: n - ms[i].startJdn + 1, leap: ms[i].leap, monthLen: ms[i].len };
        }
      }
    }
    return null;
  }
  function lunarToSolar(y, m, d, leap) {
    var ms = lunarMonths(y); if (!ms) return null;
    for (var i = 0; i < ms.length; i++) {
      if (ms[i].num === m && ms[i].leap === !!leap) {
        if (d < 1 || d > ms[i].len) return null;
        return fromJdn(ms[i].startJdn + d - 1);
      }
    }
    return null;
  }

  // ───────────── 메인 계산 ─────────────
  /**
   * @param {Object} o
   *  year, month, day            생년월일 (calendar 가 'lunar' 이면 음력)
   *  leap                        음력 윤달 여부
   *  hour, minute                출생 시각(24시, 벽시계). hour 가 null 이면 시주 없음
   *  gender                      'M' | 'F'
   *  calendar                    'solar' | 'lunar'
   *  city                        CITIES 의 키
   *  longitude                   city 대신 경도를 직접 줄 때
   *  timeMode                    'lmt'(출생지 평균태양시, 기본) | 'kst30'(동경 127.5° 기준 −30분) | 'none'(보정 없음)
   *  dayChange                   'midnight'(자정 일 변경·야자시, 기본) | 'zi23'(23시 일 변경)
   *  now                         세운 기준 시각(테스트용), 기본 현재
   */
  function calc(o) {
    var err = validate(o); if (err) return { error: err };
    var cal = o.calendar === 'lunar' ? 'lunar' : 'solar';
    var sy = o.year, sm = o.month, sd = o.day, lunarIn = null;
    if (cal === 'lunar') {
      var s = lunarToSolar(o.year, o.month, o.day, o.leap);
      if (!s) return { error: '존재하지 않는 음력 날짜입니다(윤달/말일 확인).' };
      lunarIn = { year: o.year, month: o.month, day: o.day, leap: !!o.leap };
      sy = s.year; sm = s.month; sd = s.day;
    }
    var hasTime = o.hour !== null && o.hour !== undefined && o.hour !== '';
    var hh = hasTime ? +o.hour : 12, mi = hasTime ? (+o.minute || 0) : 0;
    var lon = o.longitude != null ? +o.longitude : (CITIES[o.city || '서울'] || CITIES['서울']);
    var timeMode = o.timeMode || 'lmt';
    var dayChange = o.dayChange || 'midnight';

    var utc = wallToUtcSec(sy, sm, sd, hh, mi);                        // 절대 시각(UTC 초)
    var offSec = offsetAtUtc(utc);
    var solarSec;                                                      // 일주·시주에 쓰는 "보정된 시각"
    if (timeMode === 'none') solarSec = utc + offSec;
    else if (timeMode === 'kst30') solarSec = utc + 30600;
    else solarSec = utc + Math.round(lon / 15 * 3600);
    var corrMin = Math.round((solarSec - (utc + offSec)) / 60);
    var st = new Date(solarSec * 1000);                                // UTC getter 가 곧 보정된 벽시계
    var cy = st.getUTCFullYear(), cm = st.getUTCMonth() + 1, cd = st.getUTCDate(), ch = st.getUTCHours(), cmi = st.getUTCMinutes();

    // 연·월주 : 절대 시각 기준
    var ji = jieIndexOf(utc);
    if (ji < 0) return { error: '지원 범위(1900~2100년)를 벗어났습니다.' };
    var jieK = ji % 12;                                                // 0=소한 … 11=대설
    var calYear = D.y0 + Math.floor(ji / 12);
    var sajuYear = jieK >= 1 ? calYear : calYear - 1;                  // 소한(1월)은 전년도 소속
    var yearP = ganzhi(sajuYear - 4);
    var mBranch = JIE_BRANCH[jieK];                                    // 월지
    var monthOrder = mod(mBranch - 2, 12);                             // 인월=0 … 축월=11
    var yearStemOf = ganzhi(sajuYear - 4).stem;
    var monthStem = mod((yearStemOf % 5) * 2 + 2 + monthOrder, 10);    // 오호둔
    var monthP = ganzhi(pillarOf(monthStem, mBranch));

    // 일·시주 : 보정된 시각 기준
    var minOfDay = ch * 60 + cmi;
    var dJdn = jdn(cy, cm, cd);
    var effJdn = dJdn;
    if (hasTime && dayChange === 'zi23' && ch >= 23) effJdn = dJdn + 1;
    var dayP = ganzhi(dayPillarIdx(effJdn));
    var hourP = null, hourBranch = null;
    if (hasTime) {
      hourBranch = ch === 23 ? 0 : Math.floor((ch + 1) / 2) % 12;
      // 시간 천간은 "그 시진이 속한 날(자시는 다음날)"의 일간 기준 — 야자시/조자시 모두 동일 기준
      var stemDay = ch >= 23 ? ganzhi(dayPillarIdx(dJdn + 1)).stem : dayP.stem;
      var hs = mod((stemDay % 5) * 2 + hourBranch, 10);
      hourP = ganzhi(pillarOf(hs, hourBranch));
    }

    var dayStem = dayP.stem;
    function describe(p, isDay) {
      if (!p) return null;
      return {
        stem: p.stem, branch: p.branch,
        stemKo: STEMS[p.stem], branchKo: BRANCHES[p.branch], stemHj: STEMS_H[p.stem], branchHj: BRANCHES_H[p.branch],
        stemEl: ELEMENTS[STEM_EL[p.stem]], branchEl: ELEMENTS[BRANCH_EL[p.branch]],
        stemYang: !!STEM_YANG[p.stem], branchYang: !!BRANCH_YANG[p.branch],
        stemGod: isDay ? '일간' : tenGod(dayStem, p.stem),
        branchGod: tenGod(dayStem, mainHidden(p.branch)),
        hidden: HIDDEN[p.branch].map(function (h) { return { stem: STEMS[h[0]], stemHj: STEMS_H[h[0]], el: ELEMENTS[STEM_EL[h[0]]], days: h[1], god: tenGod(dayStem, h[0]) }; }),
        stage: stage12(dayStem, p.branch),
        text: STEMS[p.stem] + BRANCHES[p.branch], textHj: STEMS_H[p.stem] + BRANCHES_H[p.branch]
      };
    }
    var pillars = { year: describe(yearP), month: describe(monthP), day: describe(dayP, true), hour: describe(hourP) };

    // 오행 분포: 천간 4 + 지지 4 (본기 기준, 지장간 제외)
    var elCount = [0, 0, 0, 0, 0], list = [yearP, monthP, dayP].concat(hourP ? [hourP] : []);
    list.forEach(function (p) { elCount[STEM_EL[p.stem]]++; elCount[BRANCH_EL[p.branch]]++; });
    var elements = ELEMENTS.map(function (n, i) { return { name: n, count: elCount[i] }; });

    // 공망(空亡): 일주가 속한 순(旬)에서 빠진 두 지지
    var xun = Math.floor(dayP.idx / 10) * 10;
    var xunStartBranch = xun % 12;
    var kong = [mod(xunStartBranch + 10, 12), mod(xunStartBranch + 11, 12)].map(function (b) { return BRANCHES[b] + '(' + BRANCHES_H[b] + ')'; });

    // 대운
    var forward = (STEM_YANG[yearP.stem] === 1) === (o.gender === 'M');   // 양남음녀 순행
    var nextIdx = ji + 1, prevIdx = ji;                                    // 순행: 다음 절기 / 역행: 직전(이미 지난) 절기
    var targetSec = forward ? jieUtcSec(nextIdx) : jieUtcSec(prevIdx);
    var diffDays = Math.abs(targetSec - utc) / 86400;
    var yrsF = diffDays / 3;
    var startYears = Math.floor(yrsF), remD = (yrsF - startYears) * 3;     // 남은 일수(최대 3일)
    var startMonths = Math.floor(remD * 4), startDays = Math.floor(((remD * 4) - startMonths) * 30);
    var daeNum = Math.max(1, Math.round(yrsF));                            // 통용 표기(반올림, 최소 1)
    var startDate = new Date(Date.UTC(sy + startYears, sm - 1 + startMonths, sd + startDays));
    var daeun = [];
    for (var i = 1; i <= 10; i++) {
      var idx = mod(monthP.idx + (forward ? i : -i), 60), p = ganzhi(idx);
      var ageStart = daeNum + (i - 1) * 10;
      daeun.push({
        order: i, age: ageStart, ageEnd: ageStart + 9, year: startDate.getUTCFullYear() + (i - 1) * 10,
        stemKo: STEMS[p.stem], branchKo: BRANCHES[p.branch], textHj: STEMS_H[p.stem] + BRANCHES_H[p.branch], text: STEMS[p.stem] + BRANCHES[p.branch],
        stemGod: tenGod(dayStem, p.stem), branchGod: tenGod(dayStem, mainHidden(p.branch)), stage: stage12(dayStem, p.branch),
        stemEl: ELEMENTS[STEM_EL[p.stem]], branchEl: ELEMENTS[BRANCH_EL[p.branch]]
      });
    }

    // 세운 (현재 연도 기준 앞뒤)
    var nowD = o.now ? new Date(o.now) : new Date();
    var nowYear = nowD.getFullYear();
    var seun = [];
    for (var yv = nowYear - 1; yv <= nowYear + 9; yv++) {
      var q = ganzhi(yv - 4);
      seun.push({ year: yv, age: yv - sy + 1, text: STEMS[q.stem] + BRANCHES[q.branch], textHj: STEMS_H[q.stem] + BRANCHES_H[q.branch],
        stemGod: tenGod(dayStem, q.stem), branchGod: tenGod(dayStem, mainHidden(q.branch)), stage: stage12(dayStem, q.branch),
        stemEl: ELEMENTS[STEM_EL[q.stem]], branchEl: ELEMENTS[BRANCH_EL[q.branch]] });
    }

    var lunarOut = solarToLunar(sy, sm, sd);
    return {
      input: { name: o.name || '', gender: o.gender, calendar: cal, year: o.year, month: o.month, day: o.day, leap: !!o.leap,
        hour: hasTime ? hh : null, minute: hasTime ? mi : null, city: o.city || '서울', timeMode: timeMode, dayChange: dayChange },
      solar: { year: sy, month: sm, day: sd, text: sy + '-' + pad(sm) + '-' + pad(sd) },
      lunar: lunarOut || lunarIn,
      corrected: { text: cy + '-' + pad(cm) + '-' + pad(cd) + ' ' + pad(ch) + ':' + pad(cmi), correctionMinutes: corrMin, utcOffsetHours: offSec / 3600, longitude: lon },
      pillars: pillars,
      dayStem: { stem: STEMS[dayStem], stemHj: STEMS_H[dayStem], el: ELEMENTS[STEM_EL[dayStem]], yang: !!STEM_YANG[dayStem] },
      elements: elements,
      kong: kong,
      term: { current: JIE_NAMES[jieK], currentUtc: new Date(jieUtcSec(ji) * 1000).toISOString(), next: JIE_NAMES[(jieK + 1) % 12], nextUtc: new Date(jieUtcSec(ji + 1) * 1000).toISOString() },
      daeun: { forward: forward, startNumber: daeNum, startText: startYears + '년 ' + startMonths + '개월 ' + startDays + '일', startDate: startDate.toISOString().slice(0, 10), list: daeun },
      seun: seun
    };
  }

  function validate(o) {
    if (!o) return '입력이 없습니다.';
    var y = +o.year, m = +o.month, d = +o.day;
    if (!(y >= 1900 && y <= 2100)) return '연도는 1900~2100 사이여야 합니다.';
    if (!(m >= 1 && m <= 12)) return '월을 확인하세요.';
    if (!(d >= 1 && d <= 31)) return '일을 확인하세요.';
    if (o.calendar !== 'lunar') { var t = new Date(Date.UTC(y, m - 1, d)); if (t.getUTCMonth() !== m - 1) return '존재하지 않는 양력 날짜입니다.'; }
    if (o.hour !== null && o.hour !== undefined && o.hour !== '') {
      if (!(+o.hour >= 0 && +o.hour <= 23)) return '시는 0~23 사이여야 합니다.';
      if (!(+o.minute >= 0 && +o.minute <= 59) && o.minute !== undefined && o.minute !== '') return '분은 0~59 사이여야 합니다.';
    }
    if (o.gender !== 'M' && o.gender !== 'F') return '성별을 선택하세요.';
    return null;
  }

  return {
    calc: calc, solarToLunar: solarToLunar, lunarToSolar: lunarToSolar, lunarMonths: lunarMonths,
    CITIES: CITIES, STEMS: STEMS, BRANCHES: BRANCHES, STEMS_H: STEMS_H, BRANCHES_H: BRANCHES_H,
    _internal: { jdn: jdn, fromJdn: fromJdn, wallToUtcSec: wallToUtcSec, offsetAtUtc: offsetAtUtc, jieUtcSec: jieUtcSec, jieIndexOf: jieIndexOf, dayPillarIdx: dayPillarIdx, tenGod: tenGod, stage12: stage12 }
  };
});
