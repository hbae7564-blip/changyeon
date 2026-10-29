#!/usr/bin/env node
// OTA 부정 리뷰 캡쳐 도구 — 사용법은 README.md 참고.
//   node capture.js [--config 설정.json] [--out 결과폴더] [--headless]
const fs = require('fs');
const path = require('path');
const readline = require('readline');
const { execSync, spawn } = require('child_process');
const { pathToFileURL } = require('url');
const { chromium } = require('playwright');
const scripts = require('./lib/page-scripts');
const { judgeCards, normalizeKey } = require('./lib/judge');
const { siteFor } = require('./lib/sites');
const { writeReport } = require('./lib/report');

const pad = n => String(n).padStart(2, '0');
const now = new Date();
const stamp = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}_${pad(now.getHours())}${pad(now.getMinutes())}`;

const args = parseArgs(process.argv.slice(2));
const cfgPath = path.resolve(args.config || path.join(__dirname, 'config.json'));
const cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
const headless = !!args.headless;
const outDir = path.resolve(args.out || path.join(__dirname, 'output', stamp));
const imgDir = path.join(outDir, 'images');
const CHANNELS = ['chrome', 'msedge', undefined]; // 설치된 크롬 → 엣지 → Playwright 내장 크로미움 순으로 시도

const HELP = '  [Enter] 자동 캡쳐   c 펼치지 않고 캡쳐   s 보이는 화면 캡쳐   f 페이지 전체 캡쳐   n 다음 사이트   q 끝내고 PDF 만들기';

function parseArgs(argv) {
  const o = {};
  for (let i = 0; i < argv.length; i++) {
    if (!argv[i].startsWith('--')) continue;
    const k = argv[i].slice(2);
    o[k] = argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : true;
  }
  return o;
}

// ── 터미널 입력 ─────────────────────────────────────────────
// 입력이 끝나거나(Ctrl+C, 파이프 종료) 브라우저 창이 닫히면 'q'로 처리해 지금까지 캡쳐한 것으로 PDF를 만든다.
const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
const pending = [];
let waiter = null;
let inputDone = false;
function feed(line) {
  if (waiter) { const w = waiter; waiter = null; w(line); } else pending.push(line);
}
function stopInput() { inputDone = true; if (waiter) feed('q'); }
rl.on('line', feed);
rl.on('close', stopInput);
rl.on('SIGINT', stopInput);
function ask(prompt) {
  process.stdout.write(prompt);
  if (pending.length) return Promise.resolve(pending.shift());
  if (inputDone) return Promise.resolve('q');
  return new Promise(r => { waiter = r; });
}

// ── 브라우저 ────────────────────────────────────────────────
async function withBrowserFallback(launch) {
  let lastErr;
  for (const channel of CHANNELS) {
    try { return await launch(channel); } catch (e) { lastErr = e; }
  }
  if (/Executable doesn't exist|playwright install/i.test(String(lastErr && lastErr.message))) {
    console.log('\n크롬/엣지를 찾지 못해 내장 브라우저를 설치합니다 (처음 한 번, 1~2분)...');
    execSync('npx playwright install chromium', { stdio: 'inherit', cwd: __dirname });
    return launch(undefined);
  }
  throw lastErr;
}

function launchContext() {
  return withBrowserFallback(channel => chromium.launchPersistentContext(
    // 로그인·로봇확인 상태를 다음 실행에도 유지하도록 이 폴더 안에 브라우저 프로필을 둔다
    path.join(__dirname, '.browser-profile', channel || 'chromium'),
    {
      channel,
      headless,
      locale: 'ko-KR',
      viewport: headless ? { width: 1366, height: 900 } : null,
      args: headless ? [] : ['--start-maximized'],
    },
  ));
}

const launchPdfBrowser = () => withBrowserFallback(channel => chromium.launch({ channel, headless: true }));

/** 사용자가 지금 보고 있는 탭 (새 탭으로 호텔 페이지가 열린 경우도 따라간다) */
async function currentPage(ctx) {
  const pages = ctx.pages().filter(p => !p.isClosed());
  for (const p of [...pages].reverse()) {
    const vis = await p.evaluate(() => document.visibilityState).catch(() => null);
    if (vis === 'visible') return p;
  }
  return pages[pages.length - 1] || ctx.newPage();
}

// ── 캡쳐 ───────────────────────────────────────────────────
const state = { captures: [], seen: new Set(), siteIdx: -1, seq: 0 };

function resolveSite(page) {
  const url = page.url();
  const known = siteFor(url);
  if (known) return known;
  const entry = cfg.sites[state.siteIdx] || {};
  let host = 'etc';
  try { host = new URL(url).hostname || 'etc'; } catch {}
  return { name: entry.name || host, slug: host.replace(/^www\./, '').split('.')[0] || 'etc', scale: entry.scale || null };
}

function nextFile(site) {
  state.seq++;
  return `${String(state.seq).padStart(3, '0')}_${site.slug}.png`;
}

async function openNextSite(ctx) {
  state.siteIdx++;
  const entry = cfg.sites[state.siteIdx];
  if (!entry) {
    console.log('\n설정된 사이트를 모두 열었습니다. 브라우저에서 다른 페이지로 직접 이동해 계속 캡쳐하거나, q로 마치세요.');
    return;
  }
  console.log(`\n=== [${state.siteIdx + 1}/${cfg.sites.length}] ${entry.name} ===`);
  if (entry.note) console.log('  ' + entry.note);
  const page = await currentPage(ctx);
  try {
    // http(s) 주소가 아니면 설정 파일 기준 상대 경로의 로컬 파일로 본다 (테스트용)
    const url = /^[a-z]+:/i.test(entry.url) ? new URL(entry.url).href : pathToFileURL(path.resolve(path.dirname(cfgPath), entry.url)).href;
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
  } catch (e) {
    console.log('  [!] 페이지를 여는 중 문제가 생겼습니다: ' + e.message.split('\n')[0]);
  }
  await page.bringToFront().catch(() => {});
  console.log('  1) 브라우저에서 이 숙소의 리뷰 목록이 보이게 이동하세요 (가능하면 "낮은 평점순" 정렬).');
  console.log('  2) 준비되면 여기서 Enter.');
}

async function expandList(page) {
  const rounds = cfg.maxExpandRounds ?? 40;
  const wait = cfg.expandWaitMs ?? 1500;
  process.stdout.write('  리뷰 목록 펼치는 중 ');
  let still = 0;
  for (let i = 0; i < rounds && still < 2; i++) {
    const before = await page.evaluate(scripts.pageSize);
    await page.evaluate(scripts.expandOnce);
    await page.waitForTimeout(wait);
    const after = await page.evaluate(scripts.pageSize);
    still = after === before ? still + 1 : 0;
    process.stdout.write('.');
  }
  process.stdout.write('\n');
}

async function captureReviews(page, { expand }) {
  const site = resolveSite(page);
  if (expand) await expandList(page);
  const { ids } = await page.evaluate(scripts.detectReviews);
  if (!ids.length) {
    console.log('  [!] 리뷰 목록을 찾지 못했습니다. 리뷰가 화면에 보이게 한 뒤 다시 Enter, 또는 s(보이는 화면 캡쳐)를 쓰세요.');
    return;
  }
  if (await page.evaluate(scripts.expandCards, ids)) await page.waitForTimeout(900);
  const cards = await page.evaluate(scripts.readCards, ids);
  const judged = judgeCards(cards, cfg.negative, site.scale);
  const negatives = judged.filter(j => j.negative);
  const dpr = await page.evaluate(() => window.devicePixelRatio || 1);
  const title = await page.title().catch(() => '');

  let fresh = 0, dup = 0, failed = 0;
  const todo = negatives.filter(j => {
    if (!state.seen.has(site.name + '|' + normalizeKey(j.text))) return true;
    dup++;
    return false;
  });
  if (todo.length) {
    await page.evaluate(scripts.hideOverlays, todo[0].id);
    try {
      for (const j of todo) {
        const file = nextFile(site);
        try {
          await page.locator(`[data-orc-id="${j.id}"]`).screenshot({ path: path.join(imgDir, file), animations: 'disabled', timeout: 15000 });
        } catch (e) {
          failed++;
          continue;
        }
        state.seen.add(site.name + '|' + normalizeKey(j.text));
        state.captures.push({
          kind: 'review', seq: state.seq, site: site.name, url: page.url(), title, capturedAt: new Date(), file, dpr,
          text: j.text, score10: j.score10, scoreLabel: j.scoreLabel, keywords: j.keywords, category: j.category,
        });
        fresh++;
        process.stdout.write(`\r  캡쳐 중 ${fresh}/${todo.length}`);
      }
      if (fresh) process.stdout.write('\n');
    } finally {
      await page.evaluate(scripts.restoreOverlays).catch(() => {});
    }
  }
  await page.evaluate(scripts.highlight, { neg: negatives.map(j => j.id), all: ids }).catch(() => {});

  const low = negatives.filter(j => j.category === 'low').length;
  console.log(`  [완료] ${site.name}: 리뷰 ${ids.length}개 감지 → 부정 ${negatives.length}개 (저평점 ${low}, 불만 키워드 ${negatives.length - low})`);
  console.log(`    새로 캡쳐 ${fresh}개${dup ? `, 이미 캡쳐됨 ${dup}개` : ''}${failed ? `, 캡쳐 실패 ${failed}개` : ''} · 지금까지 총 ${state.captures.length}장`);
  for (const j of negatives.slice(0, 3)) {
    const why = j.category === 'low' ? `평점 ${j.scoreLabel}` : `키워드 ${j.keywords.join(',')}`;
    console.log(`    - [${why}] ${j.text.replace(/\s+/g, ' ').slice(0, 60)}...`);
  }
  console.log('    브라우저에 빨간 테두리 = 캡쳐한 부정 리뷰, 파란 점선 = 부정이 아니라고 본 리뷰.');
  console.log('    다음 페이지로 넘기거나 정렬을 바꿨다면 다시 Enter (중복은 자동으로 건너뜀).');
}

async function captureScreen(page, fullPage) {
  const site = resolveSite(page);
  const file = nextFile(site);
  await page.evaluate(scripts.clearMarks).catch(() => {});
  await page.screenshot({ path: path.join(imgDir, file), fullPage, animations: 'disabled', timeout: 60000 });
  state.captures.push({
    kind: 'screen', seq: state.seq, site: site.name, url: page.url(), title: await page.title().catch(() => ''),
    capturedAt: new Date(), file, dpr: await page.evaluate(() => window.devicePixelRatio || 1), text: '', category: 'screen',
  });
  console.log(`  [완료] ${fullPage ? '페이지 전체' : '보이는 화면'} 캡쳐 완료 (${site.name}) · 지금까지 총 ${state.captures.length}장`);
}

function openFile(file) {
  const cmd = process.platform === 'win32' ? ['cmd', ['/c', 'start', '', file]]
    : process.platform === 'darwin' ? ['open', [file]] : ['xdg-open', [file]];
  try { spawn(cmd[0], cmd[1], { detached: true, stdio: 'ignore' }).unref(); } catch {}
}

async function finish(ctx) {
  await ctx.close().catch(() => {});
  if (!state.captures.length) {
    console.log('\n캡쳐한 리뷰가 없어 PDF를 만들지 않았습니다.');
    return;
  }
  console.log(`\nPDF 만드는 중... (${state.captures.length}장)`);
  const safeName = cfg.hotelName.replace(/[\\/:*?"<>|]/g, '').replace(/\s+/g, '_');
  const out = await writeReport({
    outDir,
    captures: state.captures,
    meta: { hotelName: cfg.hotelName, negative: cfg.negative, createdAt: new Date() },
    pdfName: `${safeName}_OTA_부정리뷰_${stamp}.pdf`,
    launchPdfBrowser,
  });
  console.log('\n완료!');
  console.log('  PDF      : ' + out.pdf);
  console.log('  엑셀(CSV): ' + out.csv);
  console.log('  캡쳐 원본: ' + imgDir);
  if (!headless) openFile(out.pdf);
}

async function main() {
  fs.mkdirSync(imgDir, { recursive: true });
  console.log(`\n${cfg.hotelName} — OTA 부정 리뷰 캡쳐`);
  console.log('브라우저를 여는 중...');
  const ctx = await launchContext();
  ctx.on('close', stopInput);
  if (!ctx.pages().length) await ctx.newPage();
  console.log('(로봇 확인·로그인 화면이 나오면 브라우저에서 직접 풀어주세요. 다음 실행부터는 기억합니다.)');

  await openNextSite(ctx);
  for (;;) {
    console.log(HELP);
    const cmd = (await ask('> ')).trim().toLowerCase();
    if (cmd === 'q') break;
    try {
      if (cmd === 'n') { await openNextSite(ctx); continue; }
      const page = await currentPage(ctx);
      if (cmd === '') await captureReviews(page, { expand: true });
      else if (cmd === 'c') await captureReviews(page, { expand: false });
      else if (cmd === 's') await captureScreen(page, false);
      else if (cmd === 'f') await captureScreen(page, true);
      else console.log('  알 수 없는 입력입니다.');
    } catch (e) {
      console.log('  [!] 오류: ' + e.message.split('\n')[0]);
    }
  }
  rl.close();
  await finish(ctx);
}

main().catch(e => {
  console.error('\n실행 중 오류: ' + (e && e.stack || e));
  process.exitCode = 1;
}).finally(() => rl.close());
