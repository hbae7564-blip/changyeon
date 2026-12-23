#!/usr/bin/env node
// 다른 프로그램에서 호출하기 위한 명령줄 도구. 결과는 JSON 으로 출력한다.
//   node src/cli.js 1990-05-15 14:30 M                 (양력, 서울)
//   node src/cli.js 1990-04-21 -   F --lunar            (음력, 시간 모름)
//   node src/cli.js 2023-02-01 09:00 F --lunar --leap --city 부산 --time-mode kst30 --day-change zi23
const S = require('./saju-core.js');
const a = process.argv.slice(2);
if (a.length < 3 || a.includes('-h') || a.includes('--help')) {
  console.error('사용법: node src/cli.js YYYY-MM-DD HH:MM|- M|F [--lunar] [--leap] [--city 서울] [--time-mode lmt|kst30|none] [--day-change midnight|zi23] [--name 이름] [--now YYYY-MM-DD]');
  process.exit(a.length < 3 ? 2 : 0);
}
const opt = (k, def) => { const i = a.indexOf(k); return i >= 0 && a[i + 1] ? a[i + 1] : def; };
const [y, m, d] = a[0].split('-').map(Number);
const hasTime = a[1] !== '-';
const [hh, mi] = hasTime ? a[1].split(':').map(Number) : [null, 0];
const r = S.calc({
  name: opt('--name', ''), year: y, month: m, day: d, hour: hh, minute: mi, gender: a[2].toUpperCase(),
  calendar: a.includes('--lunar') ? 'lunar' : 'solar', leap: a.includes('--leap'),
  now: opt('--now', undefined), city: opt('--city', '서울'), timeMode: opt('--time-mode', 'lmt'), dayChange: opt('--day-change', 'midnight')
});
console.log(JSON.stringify(r, null, 2));
process.exit(r.error ? 1 : 0);
