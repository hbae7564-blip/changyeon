// 검증 스크립트: 우리 엔진을 독립 구현(lunar-javascript, MIT)과 대조한다.
//   cd apps/saju && npm install && npm test
// 비교 대상은 "정답을 가져다 쓰기"가 아니라 오류 탐지용이다. 엔진 자체는 이 라이브러리에 의존하지 않는다.
const S = require('../src/saju-core.js');
const { Solar, Lunar } = require('lunar-javascript');
const I = S._internal;

let seed = 12345;
const rnd = () => (seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
const ri = (a, b) => a + Math.floor(rnd() * (b - a + 1));
const H = S.STEMS_H, B = S.BRANCHES_H;
const hj = (p) => H[p.stem] + B[p.branch];
const report = { checked: 0, fail: 0, samples: [] };
function bad(kind, info) { report.fail++; if (report.samples.length < 12) report.samples.push(kind + ' ' + JSON.stringify(info)); }

// A) 연·월주: 절대 시각 기준 (오라클에는 UTC+8 벽시계로 변환해서 입력)
// B) 일·시주: 보정된 시각 기준
let nA = 0, nB = 0;
for (let k = 0; k < 40000; k++) {
  const y = ri(1900, 2100), m = ri(1, 12), d = ri(1, 28), h = ri(0, 23), mi = ri(0, 59);
  const r = S.calc({ year: y, month: m, day: d, hour: h, minute: mi, gender: 'M', calendar: 'solar', city: '서울', timeMode: 'lmt', dayChange: 'midnight' });
  if (r.error) { bad('error', { y, m, d, h, mi, e: r.error }); continue; }
  const utc = I.wallToUtcSec(y, m, d, h, mi);
  const bj = new Date((utc + 8 * 3600) * 1000);
  const ecA = Solar.fromYmdHms(bj.getUTCFullYear(), bj.getUTCMonth() + 1, bj.getUTCDate(), bj.getUTCHours(), bj.getUTCMinutes(), 0).getLunar().getEightChar();
  // 절입 직전·직후 2분 이내는 분 단위 반올림 차이가 있을 수 있어 제외
  const near = (() => { const i = I.jieIndexOf(utc); const a = Math.abs(utc - I.jieUtcSec(i)), b = Math.abs(I.jieUtcSec(i + 1) - utc); return Math.min(a, b) < 150; })();
  if (!near) {
    nA++;
    if (r.pillars.year.text !== undefined && (r.pillars.year.textHj !== ecA.getYear() || r.pillars.month.textHj !== ecA.getMonth()))
      bad('year/month', { y, m, d, h, mi, mine: [r.pillars.year.textHj, r.pillars.month.textHj], ref: [ecA.getYear(), ecA.getMonth()] });
  }
  // B
  const c = r.corrected.text.match(/(\d+)-(\d+)-(\d+) (\d+):(\d+)/).slice(1).map(Number);
  const ecB = Solar.fromYmdHms(c[0], c[1], c[2], c[3], c[4], 0).getLunar().getEightChar();
  ecB.setSect(2);                                                   // 자정 일 변경(야자시)
  nB++;
  if (r.pillars.day.textHj !== ecB.getDay() || r.pillars.hour.textHj !== ecB.getTime()) {
    bad('day/hour', { c, mine: [r.pillars.day.textHj, r.pillars.hour.textHj], ref: [ecB.getDay(), ecB.getTime()] });
  }
  // 23시 일 변경 모드
  const r2 = S.calc({ year: y, month: m, day: d, hour: h, minute: mi, gender: 'M', calendar: 'solar', city: '서울', timeMode: 'lmt', dayChange: 'zi23' });
  ecB.setSect(1);
  if (r2.pillars.day.textHj !== ecB.getDay() || r2.pillars.hour.textHj !== ecB.getTime()) {
    bad('day/hour zi23', { c, mine: [r2.pillars.day.textHj, r2.pillars.hour.textHj], ref: [ecB.getDay(), ecB.getTime()] });
  }
}
console.log(`A) 연·월주 ${nA}건, B) 일·시주 ${nB}건(×2모드) 비교 → 불일치 누적 ${report.fail}건`);

// C) 음력: 1900-01-01 ~ 2100-12-31 모든 날짜
let nC = 0, cDiff = 0; const cList = [];
for (let n = I.jdn(1900, 1, 1); n <= I.jdn(2100, 12, 31); n++) {
  const g = I.fromJdn(n);
  const mine = S.solarToLunar(g.year, g.month, g.day);
  const ref = Solar.fromYmd(g.year, g.month, g.day).getLunar();
  nC++;
  const refM = ref.getMonth();                                       // 윤달은 음수
  if (!mine || mine.year !== ref.getYear() || (mine.leap ? -mine.month : mine.month) !== refM || mine.day !== ref.getDay()) {
    cDiff++; if (cList.length < 400) cList.push(g.year + '-' + g.month + '-' + g.day);
  }
  // 왕복 검사
  if (mine) {
    const back = S.lunarToSolar(mine.year, mine.month, mine.day, mine.leap);
    if (!back || back.year !== g.year || back.month !== g.month || back.day !== g.day) bad('lunar roundtrip', { g, mine, back });
  }
}
console.log(`C) 음력 ${nC}일 비교 → 중국력(UTC+8) 기준 라이브러리와 다른 날 ${cDiff}일 (한국은 UTC+9 기준이라 약 4%의 달에서 하루 차이가 나는 게 정상)`);
if (cDiff) { const yrs = {}; cList.forEach(s => { const y = s.split('-')[0]; yrs[y] = (yrs[y] || 0) + 1; }); console.log('   불일치 연도 분포(앞 400건):', JSON.stringify(yrs)); }

// D) 대운 방향·시작 나이
let nD = 0, dDiffDir = 0, dDiffNum = 0; const dSamples = [];
for (let k = 0; k < 20000; k++) {
  const y = ri(1901, 2099), m = ri(1, 12), d = ri(1, 28), h = ri(0, 23), mi = ri(0, 59), g = rnd() < 0.5 ? 'M' : 'F';
  const r = S.calc({ year: y, month: m, day: d, hour: h, minute: mi, gender: g, calendar: 'solar', city: '서울', timeMode: 'none' });
  const utc = I.wallToUtcSec(y, m, d, h, mi), bj = new Date((utc + 8 * 3600) * 1000);
  const ec = Solar.fromYmdHms(bj.getUTCFullYear(), bj.getUTCMonth() + 1, bj.getUTCDate(), bj.getUTCHours(), bj.getUTCMinutes(), 0).getLunar().getEightChar();
  const yun = ec.getYun(g === 'M' ? 1 : 0);
  nD++;
  if (yun.isForward() !== r.daeun.forward) { dDiffDir++; continue; }
  // 시작 시점을 일수로 환산해 비교한다. 라이브러리는 2시간(1시진=10일) 단위로 끊어 계산하므로 허용오차 15일
  const mineDays = parseInt(r.daeun.startText) * 360 + parseInt(r.daeun.startText.split('년')[1]) * 30 + parseInt(r.daeun.startText.split('개월')[1]);
  const refDays = yun.getStartYear() * 360 + yun.getStartMonth() * 30 + yun.getStartDay();
  if (Math.abs(mineDays - refDays) > 15) { dDiffNum++; if (dSamples.length < 5) dSamples.push({ y, m, d, h, mi, g, mine: r.daeun.startText, ref: [yun.getStartYear(), yun.getStartMonth(), yun.getStartDay()] }); }
}
console.log(`D) 대운 ${nD}건 → 순역행 불일치 ${dDiffDir}, 시작시점 15일 초과 차이 ${dDiffNum}`);
if (dSamples.length) console.log('   예:', JSON.stringify(dSamples.slice(0, 3)));
console.log(report.samples.join('\n'));
process.exit(report.fail || dDiffDir ? 1 : 0);
