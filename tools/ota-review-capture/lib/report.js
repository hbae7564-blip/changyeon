// 캡쳐 결과를 report.html · 리뷰목록.csv · PDF로 만든다.
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');

const CONTENT_W = 700; // A4 세로, 좌우 여백 12mm일 때 본문 폭(px, 96dpi 기준)
const SLICE_H = 880;   // 이미지 한 조각의 최대 표시 높이(px). 더 긴 캡쳐는 여러 조각으로 나눠 다음 쪽으로 넘긴다.
const TEXT_MAX = 1500; // PDF에 함께 싣는 추출 글자 수 상한

const CATEGORY = { low: '저평점', keyword: '불만 키워드', screen: '화면 캡쳐' };
const RANK = { low: 0, keyword: 1, screen: 2 };

const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const pad = n => String(n).padStart(2, '0');
const fmtTime = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;

function pngSize(file) {
  const b = Buffer.alloc(24);
  const fd = fs.openSync(file, 'r');
  fs.readSync(fd, b, 0, 24, 0);
  fs.closeSync(fd);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}

/** 사이트별(처음 캡쳐한 순서)로 묶고, 그 안에서 저평점(낮은 점수부터) → 불만 키워드 → 화면 캡쳐 순. */
function ordered(captures) {
  const sites = [...new Set(captures.map(c => c.site))];
  return sites.flatMap(s => captures
    .filter(c => c.site === s)
    .sort((a, b) => RANK[a.category] - RANK[b.category] || (a.score10 ?? 99) - (b.score10 ?? 99) || a.seq - b.seq));
}

function imageHtml(outDir, c) {
  const { w, h } = pngSize(path.join(outDir, 'images', c.file));
  const dw = Math.min(CONTENT_W, Math.round(w / (c.dpr || 1)));
  const dh = h * dw / w;
  const n = Math.max(1, Math.ceil(dh / SLICE_H));
  const sh = Math.ceil(dh / n);
  const src = esc('images/' + c.file);
  return Array.from({ length: n }, (_, i) =>
    `<div class="slice" style="width:${dw}px;height:${i === n - 1 ? Math.ceil(dh - sh * i) : sh}px">` +
    `<img src="${src}" style="width:${dw}px;margin-top:-${sh * i}px"></div>`);
}

function buildHtml(outDir, list, meta) {
  const sites = [...new Set(list.map(c => c.site))];
  const count = (s, cat) => list.filter(c => c.site === s && (!cat || c.category === cat)).length;
  const rows = sites.map(s => `<tr><td>${esc(s)}</td><td>${count(s, 'low')}</td><td>${count(s, 'keyword')}</td><td>${count(s, 'screen')}</td><td><b>${count(s)}</b></td></tr>`).join('');
  const kws = (meta.negative.keywords || []).join(', ');

  let n = 0;
  const sections = sites.map(s => {
    const items = list.filter(c => c.site === s).map(c => {
      n++;
      const tags = [`<span class="tag ${c.category}">${CATEGORY[c.category]}</span>`];
      if (c.scoreLabel) tags.push(`평점 ${esc(c.scoreLabel)}${c.scoreLabel.endsWith('/10') ? '' : ` (10점 환산 ${c.score10})`}`);
      if (c.keywords?.length) tags.push(`키워드: ${esc(c.keywords.join(', '))}`);
      tags.push(`캡쳐 ${fmtTime(c.capturedAt)}`);
      const [first, ...rest] = imageHtml(outDir, c);
      const flat = (c.text || '').replace(/\s+/g, ' ').trim();
      const text = flat ? `<div class="text">${esc(flat.length > TEXT_MAX ? flat.slice(0, TEXT_MAX) + ' …' : flat)}</div>` : '';
      return `<div class="item">
  <div class="keep"><div class="head"><b>#${n}</b> ${tags.join(' · ')}</div>
  <div class="url">${esc(c.title ? c.title + ' — ' : '')}${esc(c.url)}</div>${first}</div>
  ${rest.join('\n  ')}${text}
</div>`;
    }).join('\n');
    return `<section><h2>${esc(s)} <small>${count(s)}건</small></h2>\n${items}</section>`;
  }).join('\n');

  return `<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><title>${esc(meta.hotelName)} OTA 부정 리뷰</title>
<style>
  body{font-family:"Malgun Gothic","Apple SD Gothic Neo","Noto Sans KR","WenQuanYi Zen Hei",sans-serif;color:#1f2328;margin:0;font-size:12px}
  .cover{page-break-after:always;padding-top:40px}
  h1{font-size:24px;margin:0 0 6px} .sub{color:#57606a;margin:0 0 24px;font-size:14px}
  table{border-collapse:collapse;margin:12px 0 20px;min-width:420px} th,td{border:1px solid #d0d7de;padding:6px 10px;text-align:center} th{background:#f6f8fa} td:first-child{text-align:left}
  .crit li{margin:4px 0} .note{color:#57606a;font-size:11px;margin-top:18px;line-height:1.6}
  section{page-break-before:always} section:first-of-type{page-break-before:auto}
  h2{font-size:18px;border-bottom:2px solid #1f2328;padding-bottom:4px;margin:0 0 12px} h2 small{font-size:12px;color:#57606a;font-weight:normal}
  .item{margin:0 0 18px}
  .keep,.slice{break-inside:avoid;page-break-inside:avoid}
  .head{font-size:11px;margin-bottom:2px} .url{font-size:9px;color:#8c959f;margin-bottom:4px;word-break:break-all}
  .tag{display:inline-block;padding:1px 6px;border-radius:3px;color:#fff;font-weight:bold}
  .tag.low{background:#cf222e} .tag.keyword{background:#bf8700} .tag.screen{background:#57606a}
  .slice{overflow:hidden;border:1px solid #d0d7de}
  .slice img{display:block}
  .text{font-size:9px;color:#57606a;margin-top:4px;line-height:1.45}
</style></head><body>
<div class="cover">
  <h1>${esc(meta.hotelName)}</h1>
  <p class="sub">OTA 부정 리뷰 캡쳐 모음 · ${fmtTime(meta.createdAt)} 생성 · 총 ${list.length}건</p>
  <table><tr><th>사이트</th><th>저평점</th><th>불만 키워드</th><th>화면 캡쳐</th><th>합계</th></tr>${rows}</table>
  <ul class="crit">
    <li><b>저평점</b>: 리뷰 평점이 10점 환산 ${meta.negative.lowScore10 ?? 6}점 이하</li>
    <li><b>불만 키워드</b>: 평점과 관계없이 불만 표현이 들어있는 리뷰 ("소음 없어요"처럼 부정어가 붙은 표현은 제외)</li>
    <li><b>화면 캡쳐</b>: 자동 판정 없이 직접 찍은 화면</li>
  </ul>
  <p class="note">캡쳐 이미지는 각 사이트 화면을 그대로 찍은 것입니다. 저평점/불만 키워드 분류는 자동이라 일부 잘못 분류된 리뷰가 섞일 수 있습니다.<br>
  이미지 아래 회색 글씨는 화면에서 자동 추출한 원문입니다(검색용).<br>
  불만 키워드 목록: ${esc(kws)}</p>
</div>
${sections}
</body></html>`;
}

function csvCell(v) {
  const s = String(v ?? '');
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

function writeCsv(file, list) {
  const head = ['번호', '사이트', '판정', '평점', '10점 환산', '키워드', '캡쳐 시각', '페이지 주소', '이미지 파일', '리뷰 내용'];
  const lines = [head, ...list.map((c, i) => [
    i + 1, c.site, CATEGORY[c.category], c.scoreLabel, c.score10, (c.keywords || []).join(', '),
    fmtTime(c.capturedAt), c.url, 'images/' + c.file, c.text,
  ])].map(r => r.map(csvCell).join(','));
  fs.writeFileSync(file, '﻿' + lines.join('\r\n') + '\r\n'); // BOM: 엑셀에서 한글이 깨지지 않게
}

/**
 * launchPdfBrowser: PDF 인쇄용 헤드리스 브라우저를 띄우는 함수 (capture.js에서 넘김)
 * 반환: { html, csv, pdf } 파일 경로
 */
async function writeReport({ outDir, captures, meta, pdfName, launchPdfBrowser }) {
  const list = ordered(captures);
  const html = path.join(outDir, 'report.html');
  const csv = path.join(outDir, '리뷰목록.csv');
  const pdf = path.join(outDir, pdfName);
  fs.writeFileSync(html, buildHtml(outDir, list, meta));
  writeCsv(csv, list);

  const browser = await launchPdfBrowser();
  try {
    const page = await browser.newPage();
    await page.goto(pathToFileURL(html).href, { waitUntil: 'load' });
    await page.pdf({
      path: pdf,
      format: 'A4',
      printBackground: true,
      margin: { top: '12mm', bottom: '14mm', left: '12mm', right: '12mm' },
      displayHeaderFooter: true,
      headerTemplate: '<span></span>',
      footerTemplate: '<div style="font-size:8px;width:100%;text-align:center;color:#888"><span class="pageNumber"></span> / <span class="totalPages"></span></div>',
    });
  } finally {
    await browser.close();
  }
  return { html, csv, pdf };
}

module.exports = { writeReport };
