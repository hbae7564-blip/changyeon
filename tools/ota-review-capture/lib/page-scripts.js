// 브라우저 페이지 안에서 실행되는 함수들.
// page.evaluate()로 함수 본문만 넘어가므로, 함수 밖의 변수나 헬퍼를 참조하면 안 된다.

/** 페이지 크기 지표. 값이 바뀌면 리뷰가 더 불러와졌다고 본다. */
function pageSize() {
  return document.body.textContent.length + ':' + document.getElementsByTagName('*').length;
}

/**
 * 리뷰 목록 펼치기 한 라운드: '리뷰 더보기'류 버튼을 누르고, 페이지와 스크롤 상자를 맨 아래로 내린다.
 * 넓은 '더보기' 버튼(목록 하단 버튼)은 매 라운드 다시 누르고, 좁은 '더보기'(리뷰 본문 펼치기)는 한 번만 누른다.
 */
function expandOnce() {
  const REVIEW_MORE = /^(리뷰|후기|이용\s?후기|숙박\s?후기|방문자\s?리뷰)\s*(\d[\d,]*\s*개?\s*)?(더\s?보기|더\s?불러오기)|^(show|load|see|view|read)\s+more(\s+reviews?)?$|^more\s+reviews?$/i;
  const PLAIN_MORE = /^[+\s]*(더\s?보기|더\s?불러오기)[+\s]*(\(\d[\d,]*\))?[+\s]*$/;
  const OPEN_ALL = /^(리뷰|후기|이용\s?후기)\s*(\d[\d,]*\s*개?\s*)?(전체\s?보기|모두\s?보기)|^(show|see|read|view)\s+all(\s+\d[\d,]*)?\s+reviews?/i;

  const targets = [];
  for (const el of document.querySelectorAll('button, [role="button"], a')) {
    if (el.closest('header, nav, footer')) continue;
    const t = (el.innerText || '').trim().replace(/\s+/g, ' ');
    if (!t || t.length > 40) continue;
    if (el.tagName === 'A') {
      const h = el.getAttribute('href') || '';
      if (h && h !== '#' && !h.startsWith('javascript')) continue; // 다른 페이지로 넘어가는 링크는 누르지 않는다
    }
    if (el.disabled || el.getAttribute('aria-disabled') === 'true') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0 || getComputedStyle(el).visibility === 'hidden') continue;
    let repeat;
    if (REVIEW_MORE.test(t)) repeat = true;
    else if (PLAIN_MORE.test(t)) repeat = r.width >= 160;
    else if (OPEN_ALL.test(t)) repeat = false;
    else continue;
    if (!repeat && el.hasAttribute('data-orc-clicked')) continue;
    targets.push(el);
  }
  // <button><span>더보기</span></button>처럼 겹친 경우 바깥 요소 하나만 누른다
  const outer = targets.filter(el => !targets.some(o => o !== el && o.contains(el)));
  for (const el of outer) {
    el.setAttribute('data-orc-clicked', '');
    el.click();
  }

  window.scrollTo(0, document.documentElement.scrollHeight);
  for (const el of document.body.getElementsByTagName('*')) {
    if (el.clientHeight > 150 && el.scrollHeight > el.clientHeight + 50) {
      const oy = getComputedStyle(el).overflowY;
      if (oy === 'auto' || oy === 'scroll') el.scrollTop = el.scrollHeight;
    }
  }
  return { clicked: outer.length };
}

/**
 * 리뷰 카드 찾기: 같은 모양으로 반복되는 형제 요소 묶음 중, 대부분이 날짜를 포함하고
 * 글이 충분히 긴 묶음을 리뷰 목록으로 본다. 찾은 카드에는 data-orc-id를 붙인다.
 */
/** 이전 감지 표시(테두리)를 지운다. */
function clearMarks() {
  document.getElementById('__orc_style')?.remove();
  for (const el of document.querySelectorAll('[data-orc-mark]')) el.removeAttribute('data-orc-mark');
}

function detectReviews() {
  document.getElementById('__orc_style')?.remove();
  for (const el of document.querySelectorAll('[data-orc-id]')) {
    el.removeAttribute('data-orc-id');
    el.removeAttribute('data-orc-mark');
  }

  const MON = '(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\\.?';
  const DATE_RE = new RegExp([
    '(?:19|20)\\d{2}\\s*[.\\-/년]\\s*\\d{1,2}',        // 2025.10 · 2025-10 · 2025년 10월
    '(?:^|[^\\d])\\d{2}\\.\\d{1,2}\\.\\d{1,2}(?!\\d)',  // 25.10.12
    '\\d{1,2}\\.\\d{1,2}\\.?\\s*[월화수목금토일]',       // 10.12.월 (네이버)
    '\\d{1,2}\\s*월\\s*\\d{1,2}\\s*일',                 // 10월 12일
    '\\d+\\s*(?:일|주|개월|달|년|시간|분)\\s*전',         // 3일 전
    MON + '\\s+(?:\\d{1,2},?\\s+)?(?:19|20)\\d{2}',      // Oct 12, 2025 · October 2025
    '\\d{1,2}\\s+' + MON + '\\s+(?:19|20)\\d{2}',        // 12 October 2025
    '\\b(?:a|an|\\d+)\\s+(?:day|week|month|year)s?\\s+ago',
  ].join('|'), 'i');
  const STATE_CLASS = /^(is-|has-)?(active|selected|open|opened|expanded|collapsed|first|last|odd|even|on|show|shown|hover|focus)/i;
  const SKIP = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'SVG', 'PATH', 'IMG', 'BR', 'IFRAME', 'TEMPLATE']);
  const sig = el => el.tagName + '.' + Array.from(el.classList).filter(c => !STATE_CLASS.test(c)).sort().join('.');

  const groups = new Map();
  for (const el of document.body.getElementsByTagName('*')) {
    if (SKIP.has(el.tagName.toUpperCase())) continue;
    const p = el.parentElement;
    if (!p) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 150 || r.height < 30) continue;
    const key = sig(p) + '>' + sig(el);
    let g = groups.get(key);
    if (!g) groups.set(key, g = []);
    g.push(el);
  }

  let best = null;
  for (const els of groups.values()) {
    if (els.length < 2) continue;
    let total = 0, dated = 0;
    for (const e of els) {
      const t = e.innerText || '';
      total += Math.min(t.length, 1500);
      if (DATE_RE.test(t)) dated++;
    }
    const avg = total / els.length;
    const ratio = dated / els.length;
    if (avg < 25 || ratio < 0.5) continue;
    const score = els.length * Math.min(avg, 600) * ratio;
    if (!best || score > best.score) best = { els, score };
  }
  if (!best) return { ids: [] };

  const run = Date.now().toString(36);
  const ids = best.els.map((e, i) => {
    const id = run + '-' + i;
    e.setAttribute('data-orc-id', id);
    return id;
  });
  return { ids };
}

/** 카드 안의 '더보기'(긴 리뷰 본문 펼치기)를 한 번씩 누른다. 누른 개수 반환. */
function expandCards(ids) {
  const RE = /^(\.{3}|…)?\s*(더\s?보기|전체\s?보기|펼치기|펼쳐\s?보기|내용\s?더\s?보기|read more|show more|see more|more)\s*$/i;
  const targets = [];
  for (const id of ids) {
    const card = document.querySelector(`[data-orc-id="${id}"]`);
    if (!card) continue;
    for (const el of card.querySelectorAll('button, [role="button"], a, span')) {
      if (el.hasAttribute('data-orc-clicked')) continue;
      const t = (el.innerText || '').trim();
      if (!t || t.length > 15 || !RE.test(t)) continue;
      if (el.tagName === 'A') {
        const h = el.getAttribute('href') || '';
        if (h && h !== '#' && !h.startsWith('javascript')) continue;
      }
      if (el.tagName === 'SPAN' && getComputedStyle(el).cursor !== 'pointer') continue;
      targets.push(el);
    }
  }
  const outer = targets.filter(el => !targets.some(o => o !== el && o.contains(el)));
  for (const el of outer) {
    el.setAttribute('data-orc-clicked', '');
    el.click();
  }
  return outer.length;
}

/** 카드의 글과 aria-label/title/alt(별점이 아이콘으로만 표시될 때 쓰임)를 읽는다. */
function readCards(ids) {
  return ids.map(id => {
    const card = document.querySelector(`[data-orc-id="${id}"]`);
    if (!card) return { id, text: '', attrs: '' };
    const attrs = [];
    for (const el of [card, ...card.querySelectorAll('[aria-label], [title], img[alt]')]) {
      for (const a of ['aria-label', 'title', 'alt']) {
        const v = el.getAttribute(a);
        if (v && v.length < 200) attrs.push(v.trim());
      }
      if (attrs.length > 60) break;
    }
    return { id, text: (card.innerText || '').trim(), attrs: attrs.join(' | ') };
  });
}

/** 캡쳐에 끼어드는 고정 헤더·채팅 버튼 등(position: fixed/sticky)을 잠시 숨긴다. 카드를 감싼 것은 남긴다. */
function hideOverlays(refId) {
  const card = document.querySelector(`[data-orc-id="${refId}"]`);
  if (!card) return 0;
  let n = 0;
  for (const el of document.body.getElementsByTagName('*')) {
    const pos = getComputedStyle(el).position;
    if (pos !== 'fixed' && pos !== 'sticky') continue;
    if (el.contains(card) || card.contains(el)) continue;
    el.setAttribute('data-orc-hidden', el.style.visibility);
    el.style.visibility = 'hidden';
    n++;
  }
  return n;
}

function restoreOverlays() {
  for (const el of document.querySelectorAll('[data-orc-hidden]')) {
    el.style.visibility = el.getAttribute('data-orc-hidden');
    el.removeAttribute('data-orc-hidden');
  }
}

/** 브라우저 창에서 확인할 수 있게 감지 결과를 테두리로 표시한다 (빨강=부정 리뷰, 파랑 점선=그 외). */
function highlight({ neg, all }) {
  const negSet = new Set(neg);
  for (const id of all) {
    const el = document.querySelector(`[data-orc-id="${id}"]`);
    if (el) el.setAttribute('data-orc-mark', negSet.has(id) ? 'neg' : 'ok');
  }
  const style = document.createElement('style');
  style.id = '__orc_style';
  style.textContent =
    '[data-orc-mark="neg"]{outline:3px solid #e5484d !important;outline-offset:-3px}' +
    '[data-orc-mark="ok"]{outline:2px dashed #3b82f6 !important;outline-offset:-2px}';
  document.head.appendChild(style);
}

module.exports = { pageSize, expandOnce, clearMarks, detectReviews, expandCards, readCards, hideOverlays, restoreOverlays, highlight };
