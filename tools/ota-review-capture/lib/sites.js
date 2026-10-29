// 주소(호스트명)로 OTA 사이트 이름과 리뷰 평점 만점을 알아낸다.
// scale: 숫자만 덩그러니 적힌 평점(예: "4.0")을 몇 점 만점으로 볼지.
//        null이면 확실하지 않다는 뜻 — 페이지에 보이는 숫자들로 추정한다(judge.js).
const SITES = [
  { match: /(^|\.)agoda\./, name: '아고다', slug: 'agoda', scale: 10 },
  { match: /(^|\.)booking\.com$/, name: '부킹닷컴', slug: 'booking', scale: 10 },
  { match: /(^|\.)(yanolja\.com|nol\.yanolja\.com)$/, name: '야놀자', slug: 'yanolja', scale: null },
  { match: /(^|\.)(yeogi\.com|goodchoice\.kr)$/, name: '여기어때', slug: 'yeogi', scale: null },
  { match: /(^|\.)(trip\.com|ctrip\.com)$/, name: '트립닷컴', slug: 'trip', scale: null },
  { match: /(^|\.)expedia\./, name: '익스피디아', slug: 'expedia', scale: 10 },
  { match: /(^|\.)hotels\.com$/, name: '호텔스닷컴', slug: 'hotels', scale: 10 },
  { match: /(^|\.)tripadvisor\./, name: '트립어드바이저', slug: 'tripadvisor', scale: 5 },
  { match: /(^|\.)interpark\.com$/, name: '인터파크', slug: 'interpark', scale: null },
  { match: /(^|\.)(hotelscombined\.|kayak\.)/, name: '호텔스컴바인', slug: 'hotelscombined', scale: 10 },
  { match: /(^|\.)airbnb\./, name: '에어비앤비', slug: 'airbnb', scale: 5 },
  { match: /(^|\.)(naver\.com|naver\.me)$/, name: '네이버', slug: 'naver', scale: 5 },
  { match: /(^|\.)google\./, name: '구글', slug: 'google', scale: 5 },
];

function siteFor(url) {
  let host;
  try { host = new URL(url).hostname.toLowerCase(); } catch { return null; }
  const s = SITES.find(x => x.match.test(host));
  return s ? { name: s.name, slug: s.slug, scale: s.scale } : null;
}

module.exports = { siteFor };
