// 리뷰 카드 글을 보고 '부정 리뷰'인지 판정한다.
//  - 저평점: 10점 환산 점수가 기준 이하
//  - 불만 키워드: 점수와 상관없이 불만 표현이 들어있음 ("소음 없어요"처럼 부정어가 붙은 건 제외)

// 만점이 글에 드러난 평점 표기
const EXPLICIT = [
  [/(?<![\d./])(\d{1,2}(?:\.\d{1,2})?)\s*\/\s*10(?![\d/])/g, 10],
  [/(?<![\d./])(\d(?:\.\d{1,2})?)\s*\/\s*5(?![\d/])/g, 5],
  [/10\s*점\s*만점\s*(?:에|중|기준)?\s*(\d{1,2}(?:\.\d)?)/g, 10],
  [/5\s*점\s*만점\s*(?:에|중|기준)?\s*(\d(?:\.\d)?)/g, 5],
  [/별표\s*5\s*개\s*중\s*(\d(?:\.\d)?)/g, 5],
  [/별표\s*(\d(?:\.\d)?)\s*개/g, 5],
  [/별\s*(\d(?:\.\d)?)\s*개/g, 5],
  [/(\d{1,2}(?:\.\d)?)\s*out\s*of\s*10\b/gi, 10],
  [/(\d(?:\.\d)?)\s*out\s*of\s*5\b/gi, 5],
  [/(?<![\d.])(\d(?:\.\d)?)\s*stars?\b/gi, 5],
];
// 만점을 알 수 없는 평점 표기 — 사이트 기준이나 페이지 전체 숫자로 만점을 추정한다
const AMBIGUOUS = [
  /(?:별점|평점|점수|총점|rating|score)\s*:?\s*(\d{1,2}(?:\.\d)?)(?![\d.])/gi,
  /(?<![\d.])(\d{1,2}(?:\.\d)?)\s*점(?!\s*만점)/g,
  // 단위가 붙은 숫자(1.5km, 2.5배, 1.5만원)는 제외. 한글 단위는 바로 붙은 경우만 — "8.0 배**"(닉네임)은 평점으로 읽어야 한다
  /(?<![\d.:/])(\d{1,2}\.\d)(?![\d.%:/])(?!\s?(?:km|m\b|cm|kg)|배|시간|분|만|천|원|박)/g,
];
const AMBIGUOUS_HEAD = 200; // 애매한 숫자는 카드 앞부분(평점이 보통 놓이는 곳)에서만 찾는다

function firstInRange(src, re, max) {
  for (const m of src.matchAll(re)) {
    const v = parseFloat(m[1]);
    if (v >= 0 && v <= max) return v;
  }
  return null;
}

function parseScore(text, attrs) {
  for (const src of [attrs, text]) {
    for (const [re, scale] of EXPLICIT) {
      const v = firstInRange(src, re, scale);
      if (v !== null) return { value: v, scale };
    }
  }
  for (const src of [attrs, text.slice(0, AMBIGUOUS_HEAD)]) {
    for (const re of AMBIGUOUS) {
      const v = firstInRange(src, re, 10);
      if (v !== null) return { value: v, scale: null };
    }
  }
  return null;
}

const KO_NEGATED_AFTER = /^[^.!?\n]{0,10}?(없|않|안\s?나|안\s?났|안\s?들|안\s?느껴|못\s?느|전혀|괜찮|적(?:고|어|었|은|다))/;
const KO_NEGATED_BEFORE = /(전혀|하나도|별로\s?안|(?:^|\s)안)\s*$/;
const EN_NEGATED_BEFORE = /\b(not|no|never|wasn't|isn't|weren't|didn't|without|nothing)\s+(?:\w+\s+)?$/;

function isNegated(lower, idx, len, ascii) {
  if (ascii) return EN_NEGATED_BEFORE.test(lower.slice(Math.max(0, idx - 20), idx));
  return KO_NEGATED_AFTER.test(lower.slice(idx + len, idx + len + 14)) ||
    KO_NEGATED_BEFORE.test(lower.slice(Math.max(0, idx - 6), idx));
}

function findKeywords(text, keywords) {
  const lower = text.toLowerCase();
  const hits = [];
  for (const kw of keywords) {
    const k = kw.toLowerCase();
    const ascii = /^[\x00-\x7f]+$/.test(k);
    for (let from = 0, idx; (idx = lower.indexOf(k, from)) !== -1; from = idx + k.length) {
      if (ascii && idx > 0 && /[a-z0-9]/.test(lower[idx - 1])) continue; // 영어는 단어 앞부분이 맞아야 함 (old ≠ gold)
      if (isNegated(lower, idx, k.length, ascii)) continue;
      hits.push(kw);
      break;
    }
  }
  return hits;
}

/**
 * cards: [{ id, text, attrs }]
 * neg: config.json의 negative 설정 { lowScore10, maxScoreForKeywordHits, keywords }
 * siteScale: 사이트 평점 만점(10/5) 또는 null(모름)
 */
function judgeCards(cards, neg, siteScale) {
  const parsed = cards.map(c => parseScore(c.text, c.attrs || ''));
  // 만점이 애매한 숫자: 사이트 만점을 모르면, 5보다 큰 숫자가 하나라도 있으면 10점제, 아니면 5점제로 본다
  const amb = parsed.filter(p => p && p.scale === null).map(p => p.value);
  const pageScale = siteScale || (amb.some(v => v > 5) ? 10 : 5);
  const low10 = neg.lowScore10 ?? 6;
  const kwMax = neg.maxScoreForKeywordHits ?? 10;

  return cards.map((c, i) => {
    const p = parsed[i];
    let score10 = null, scoreLabel = null;
    if (p) {
      const scale = p.scale || pageScale;
      score10 = Math.round(p.value * (10 / scale) * 10) / 10;
      scoreLabel = `${p.value}/${scale}`;
    }
    const keywords = findKeywords(c.text, neg.keywords || []);
    let category = null;
    if (score10 !== null && score10 <= low10) category = 'low';
    else if (keywords.length && (score10 === null || score10 <= kwMax)) category = 'keyword';
    return { ...c, score10, scoreLabel, keywords, category, negative: category !== null };
  });
}

/** 같은 리뷰를 두 번 캡쳐하지 않도록 비교용 키를 만든다. */
function normalizeKey(text) {
  return text.replace(/더\s?보기|접기|\.\.\.|…/g, '').replace(/\s+/g, ' ').trim();
}

module.exports = { parseScore, findKeywords, judgeCards, normalizeKey };
