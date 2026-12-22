/* 사주 만세력 화면 로직 — 계산은 모두 SajuCore 가 한다. */
(function () {
  'use strict';
  var C = window.SajuCore;
  var $ = function (id) { return document.getElementById(id); };
  var EL = { '목': 'wood', '화': 'fire', '토': 'earth', '금': 'metal', '수': 'water' };
  var STORE = 'saju.records.v1';
  var current = null;                       // { input, result }

  // ───────── 작은 DOM 도우미 ─────────
  function h(tag, cls, kids) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    (kids || []).forEach(function (k) {
      if (k == null) return;
      e.appendChild(typeof k === 'string' ? document.createTextNode(k) : k);
    });
    return e;
  }
  function t(text) { return document.createTextNode(text); }
  function toast(msg) {
    var el = $('toast'); el.textContent = msg; el.className = 'toast show';
    clearTimeout(toast._t); toast._t = setTimeout(function () { el.className = 'toast'; }, 1800);
  }
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function kstText(iso) {                   // ISO(UTC) → 한국 시각 문자열(그 시기의 법정시 기준)
    var sec = Date.parse(iso) / 1000, off = C._internal.offsetAtUtc(sec), d = new Date((sec + off) * 1000);
    return d.getUTCFullYear() + '-' + pad(d.getUTCMonth() + 1) + '-' + pad(d.getUTCDate()) + ' ' + pad(d.getUTCHours()) + ':' + pad(d.getUTCMinutes());
  }

  // ───────── 폼 ─────────
  function initForm() {
    var sel = $('city');
    Object.keys(C.CITIES).forEach(function (c) {
      var o = document.createElement('option'); o.value = c; o.textContent = c; sel.appendChild(o);
    });
    sel.value = '서울';
    var cals = document.getElementsByName('cal');
    for (var i = 0; i < cals.length; i++) cals[i].addEventListener('change', syncCal);
    $('notime').addEventListener('change', syncTime);
    $('form').addEventListener('submit', function (ev) { ev.preventDefault(); run(); });
    $('btnReset').addEventListener('click', function () {
      $('form').reset(); $('city').value = '서울'; syncCal(); syncTime(); $('err').style.display = 'none'; $('result').style.display = 'none'; current = null;
    });
    syncCal(); syncTime();
  }
  function radio(name) { var r = document.getElementsByName(name); for (var i = 0; i < r.length; i++) if (r[i].checked) return r[i].value; return null; }
  function setRadio(name, v) { var r = document.getElementsByName(name); for (var i = 0; i < r.length; i++) r[i].checked = (r[i].value === v); }
  function syncCal() { $('leapWrap').style.display = radio('cal') === 'lunar' ? 'flex' : 'none'; if (radio('cal') !== 'lunar') $('leap').checked = false; }
  function syncTime() { var no = $('notime').checked; $('h').disabled = no; $('mi').disabled = no; }

  function readForm() {
    var no = $('notime').checked;
    var o = {
      name: $('name').value.trim(), gender: radio('gender'), calendar: radio('cal'), leap: $('leap').checked,
      year: parseInt($('y').value, 10), month: parseInt($('m').value, 10), day: parseInt($('d').value, 10),
      hour: no || $('h').value === '' ? null : parseInt($('h').value, 10),
      minute: no || $('mi').value === '' ? 0 : parseInt($('mi').value, 10),
      city: $('city').value, timeMode: $('timeMode').value, dayChange: $('dayChange').value
    };
    return o;
  }
  function writeForm(o) {
    $('name').value = o.name || ''; setRadio('gender', o.gender); setRadio('cal', o.calendar || 'solar'); $('leap').checked = !!o.leap;
    $('y').value = o.year; $('m').value = o.month; $('d').value = o.day;
    $('notime').checked = o.hour == null; $('h').value = o.hour == null ? '' : o.hour; $('mi').value = o.hour == null ? '' : o.minute;
    $('city').value = o.city || '서울'; $('timeMode').value = o.timeMode || 'lmt'; $('dayChange').value = o.dayChange || 'midnight';
    syncCal(); syncTime();
  }
  function showErr(msg) { var e = $('err'); e.textContent = msg; e.style.display = msg ? 'block' : 'none'; }

  function run() {
    var o = readForm();
    if (isNaN(o.year) || isNaN(o.month) || isNaN(o.day)) { showErr('연·월·일을 모두 입력해 주세요.'); return; }
    var r = C.calc(o);
    if (r.error) { showErr(r.error); return; }
    showErr('');
    current = { input: o, result: r };
    render(r);
    $('result').scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // ───────── 결과 그리기 ─────────
  function cls(el) { return 'el-' + EL[el]; }

  function pillarCell(label, p, isDay) {
    if (!p) {
      return h('div', 'pil', [h('div', 'lab', [label]), h('div', 'gz', [h('div', 'ko', ['시간 모름'])]), h('div', 'hid', ['—'])]);
    }
    var stem = h('div', 'gz ' + cls(p.stemEl), [h('div', 'big hj', [p.stemHj]), h('div', 'ko', [p.stemKo + ' · ' + (p.stemYang ? '양' : '음') + p.stemEl])]);
    var br = h('div', 'gz ' + cls(p.branchEl), [h('div', 'big hj', [p.branchHj]), h('div', 'ko', [p.branchKo + ' · ' + (p.branchYang ? '양' : '음') + p.branchEl])]);
    var hid = h('div', 'hid', p.hidden.map(function (x, i) {
      var main = i === p.hidden.length - 1;
      var s = h(main ? 'b' : 'span', 't-' + EL[x.el], [x.stem]);
      return h('span', null, [s, t(' ')]);
    }));
    return h('div', 'pil' + (isDay ? ' me' : ''), [
      h('div', 'lab', [label + (isDay ? ' (나)' : '')]),
      h('div', 'god', [isDay ? '일간' : p.stemGod]),
      stem, br,
      h('div', 'god', [p.branchGod]),
      hid,
      h('div', 'stg', [p.stage])
    ]);
  }

  function luckCell(topLabel, item, isNow) {
    return h('div', 'lk' + (isNow ? ' now' : ''), [
      h('div', 'age', [topLabel]),
      h('div', 'g', [item.stemGod]),
      h('div', 'z', [
        h('div', 'big hj t-' + EL[item.stemEl], [item.textHj.charAt(0)]),
        h('div', 'big hj t-' + EL[item.branchEl], [item.textHj.charAt(1)])
      ]),
      h('div', 'g', [item.branchGod]),
      h('div', 's', [item.stage])
    ]);
  }

  function render(r) {
    var box = $('result'); box.innerHTML = ''; box.style.display = 'block';
    var i = r.input;

    // 기본 정보
    var lunarTxt = r.lunar ? (r.lunar.year + '년 ' + (r.lunar.leap ? '윤' : '') + r.lunar.month + '월 ' + r.lunar.day + '일') : '—';
    var timeTxt = i.hour == null ? '시간 모름' : (pad(i.hour) + ':' + pad(i.minute));
    var corr = r.corrected.correctionMinutes;
    var dl = h('dl', 'info', [
      h('dt', null, ['이름']), h('dd', null, [(i.name || '(이름 없음)') + ' · ' + (i.gender === 'M' ? '남' : '여')]),
      h('dt', null, ['양력']), h('dd', null, [r.solar.year + '년 ' + r.solar.month + '월 ' + r.solar.day + '일 ' + timeTxt]),
      h('dt', null, ['음력']), h('dd', null, [lunarTxt]),
      i.hour == null ? null : h('dt', null, ['보정 시각']),
      i.hour == null ? null : h('dd', null, [r.corrected.text + ' (' + (corr > 0 ? '+' : '') + corr + '분' + (r.corrected.utcOffsetHours !== 9 ? ', 당시 표준시 UTC' + (r.corrected.utcOffsetHours >= 0 ? '+' : '') + (Math.round(r.corrected.utcOffsetHours * 100) / 100) : '') + ')']),
      h('dt', null, ['절기']), h('dd', null, [r.term.current + ' 이후 · 다음 ' + r.term.next + ' ' + kstText(r.term.nextUtc)]),
      h('dt', null, ['공망']), h('dd', null, [r.kong.join(' · ')])
    ]);
    box.appendChild(h('section', 'card', [h('h2', null, ['기본 정보']), dl]));

    // 원국
    var P = r.pillars;
    var grid = h('div', 'pillars', [pillarCell('시주', P.hour), pillarCell('일주', P.day, true), pillarCell('월주', P.month), pillarCell('연주', P.year)]);
    box.appendChild(h('section', 'card', [h('h2', null, ['사주 원국']), grid,
      h('p', 'hint', ['위에서부터: 천간 십성 · 천간 · 지지 · 지지 십성 · 지장간(굵은 글씨가 본기) · 12운성'])]));

    // 오행
    var total = r.elements.reduce(function (a, e) { return a + e.count; }, 0) || 1;
    var bars = h('div', 'bars', r.elements.map(function (e) {
      var fill = h('div', 'fill f-' + EL[e.name]); fill.style.width = (e.count / total * 100) + '%';
      return h('div', 'bar', [h('span', 't-' + EL[e.name], [e.name]), h('div', 'track', [fill]), h('span', null, [String(e.count)])]);
    }));
    var many = r.elements.filter(function (e) { return e.count === Math.max.apply(null, r.elements.map(function (x) { return x.count; })); }).map(function (e) { return e.name; });
    var none = r.elements.filter(function (e) { return e.count === 0; }).map(function (e) { return e.name; });
    box.appendChild(h('section', 'card', [h('h2', null, ['오행 분포']), bars,
      h('p', 'hint', ['가장 많은 오행: ' + many.join('·') + (none.length ? ' · 없는 오행: ' + none.join('·') : ' · 없는 오행 없음') + ' (천간·지지 글자 수, 지장간 제외)'])]));

    // 대운
    var D = r.daeun, nowYear = new Date().getFullYear(), curIdx = -1;
    D.list.forEach(function (x, idx) { if (x.year <= nowYear) curIdx = idx; });
    var lk = h('div', 'luck', D.list.map(function (x, idx) { return luckCell(x.age + '세', x, idx === curIdx); }));
    box.appendChild(h('section', 'card', [
      h('h2', null, ['대운']),
      h('p', 'hint', ['대운수 ' + D.startNumber + ' · ' + (D.forward ? '순행' : '역행') + ' · 첫 대운 시작 ' + D.startDate.slice(0, 4) + '년 ' + parseInt(D.startDate.slice(5, 7), 10) + '월경 (태어나서 ' + D.startText + ' 뒤). 굵은 테두리가 지금 대운.']),
      h('div', 'scroll', [lk])
    ]));

    // 세운
    var sl = h('div', 'luck', r.seun.map(function (x) { return luckCell(x.year + '년', x, x.year === nowYear); }));
    box.appendChild(h('section', 'card', [h('h2', null, ['세운 (해마다의 운)']), h('div', 'scroll', [sl])]));

    // 동작 버튼
    var b1 = h('button', 'primary', ['이 명식 저장']), b2 = h('button', null, ['글로 복사']), b3 = h('button', null, ['JSON 복사']), b4 = h('button', null, ['인쇄']);
    b1.type = b2.type = b3.type = b4.type = 'button';
    b1.addEventListener('click', saveCurrent);
    b2.addEventListener('click', function () { copy(summaryText(r), '글로 복사했어요'); });
    b3.addEventListener('click', function () { copy(JSON.stringify(r, null, 2), 'JSON을 복사했어요'); });
    b4.addEventListener('click', function () { window.print(); });
    box.appendChild(h('div', 'btns noprint', [b1, b2, b3, b4]));
  }

  function summaryText(r) {
    var P = r.pillars, i = r.input;
    function one(p) { return p ? p.textHj + '(' + p.text + ')' : '시간 모름'; }
    var lines = [
      (i.name || '(이름 없음)') + ' · ' + (i.gender === 'M' ? '남' : '여'),
      '양력 ' + r.solar.text + (i.hour == null ? '' : ' ' + pad(i.hour) + ':' + pad(i.minute)) + (r.lunar ? ' / 음력 ' + r.lunar.year + '.' + (r.lunar.leap ? '윤' : '') + r.lunar.month + '.' + r.lunar.day : ''),
      '시주 ' + one(P.hour) + '  일주 ' + one(P.day) + '  월주 ' + one(P.month) + '  연주 ' + one(P.year),
      '오행 ' + r.elements.map(function (e) { return e.name + e.count; }).join(' '),
      '대운수 ' + r.daeun.startNumber + ' (' + (r.daeun.forward ? '순행' : '역행') + '): ' + r.daeun.list.map(function (x) { return x.age + '세 ' + x.textHj; }).join(', ')
    ];
    return lines.join('\n');
  }
  function copy(text, okMsg) {
    function fallback() {
      var ta = document.createElement('textarea'); ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); toast(okMsg); } catch (e) { toast('복사하지 못했어요'); }
      document.body.removeChild(ta);
    }
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(function () { toast(okMsg); }, fallback);
    else fallback();
  }

  // ───────── 저장/불러오기 ─────────
  function loadAll() { try { return JSON.parse(localStorage.getItem(STORE)) || []; } catch (e) { return []; } }
  function storeAll(list) { try { localStorage.setItem(STORE, JSON.stringify(list)); return true; } catch (e) { toast('이 브라우저에서는 저장할 수 없어요 (내보내기를 쓰세요)'); return false; } }
  function saveCurrent() {
    if (!current) return;
    var list = loadAll(), o = current.input;
    var rec = JSON.parse(JSON.stringify(o)); rec.id = Date.now().toString(36) + Math.random().toString(36).slice(2, 6); rec.savedAt = new Date().toISOString();
    list.unshift(rec);
    if (storeAll(list)) { renderSaved(); toast('저장했어요'); }
  }
  function renderSaved() {
    var ul = $('saved'); ul.innerHTML = '';
    var list = loadAll();
    if (!list.length) { ul.appendChild(h('li', 'empty', ['아직 저장한 명식이 없습니다.'])); return; }
    list.forEach(function (rec) {
      var who = h('div', 'who', [h('b', null, [rec.name || '(이름 없음)']), h('small', null, [
        (rec.calendar === 'lunar' ? '음력 ' + (rec.leap ? '윤 ' : '') : '양력 ') + rec.year + '.' + rec.month + '.' + rec.day + (rec.hour == null ? ' 시간모름' : ' ' + pad(rec.hour) + ':' + pad(rec.minute)) + ' · ' + (rec.gender === 'M' ? '남' : '여')
      ])]);
      var open = h('button', 'small', ['열기']), del = h('button', 'small danger', ['삭제']);
      open.type = del.type = 'button';
      open.addEventListener('click', function () { writeForm(rec); run(); });
      del.addEventListener('click', function () {
        if (!window.confirm((rec.name || '이 명식') + '을(를) 삭제할까요?')) return;
        storeAll(loadAll().filter(function (x) { return x.id !== rec.id; })); renderSaved();
      });
      ul.appendChild(h('li', null, [who, open, del]));
    });
  }
  function exportAll() {
    var list = loadAll();
    if (!list.length) { toast('내보낼 명식이 없어요'); return; }
    var blob = new Blob([JSON.stringify({ app: 'saju', version: 1, exportedAt: new Date().toISOString(), records: list }, null, 2)], { type: 'application/json' });
    var a = document.createElement('a'), d = new Date();
    a.href = URL.createObjectURL(blob); a.download = 'saju-명식-' + d.getFullYear() + pad(d.getMonth() + 1) + pad(d.getDate()) + '.json';
    document.body.appendChild(a); a.click(); document.body.removeChild(a); setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  }
  function importFile(file) {
    var fr = new FileReader();
    fr.onload = function () {
      try {
        var data = JSON.parse(fr.result), recs = Array.isArray(data) ? data : data.records;
        if (!Array.isArray(recs)) throw new Error('형식');
        var list = loadAll(), ids = {}; list.forEach(function (x) { ids[x.id] = 1; });
        var added = 0;
        recs.forEach(function (x) {
          if (!x || !x.year || !x.month || !x.day || (x.gender !== 'M' && x.gender !== 'F')) return;
          if (!x.id) x.id = Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
          if (ids[x.id]) return; ids[x.id] = 1; list.push(x); added++;
        });
        if (storeAll(list)) { renderSaved(); toast(added + '건 가져왔어요'); }
      } catch (e) { toast('읽을 수 없는 파일이에요'); }
    };
    fr.readAsText(file);
  }

  // ───────── 시작 ─────────
  initForm(); renderSaved();
  $('btnExport').addEventListener('click', exportAll);
  $('btnImport').addEventListener('click', function () { $('fileImport').click(); });
  $('fileImport').addEventListener('change', function () { if (this.files[0]) importFile(this.files[0]); this.value = ''; });
})();
