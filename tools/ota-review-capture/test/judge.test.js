const test = require('node:test');
const assert = require('node:assert');
const { parseScore, findKeywords, judgeCards } = require('../lib/judge');
const { keywords } = require('../config.json').negative;

const NEG = { lowScore10: 6, maxScoreForKeywordHits: 10, keywords };

test('평점 표기 읽기', () => {
  assert.deepStrictEqual(parseScore('8/10 매우 좋음', ''), { value: 8, scale: 10 });
  assert.deepStrictEqual(parseScore('평점 2.5 / 5', ''), { value: 2.5, scale: 5 });
  assert.deepStrictEqual(parseScore('', '5점 만점에 2점'), { value: 2, scale: 5 });
  assert.deepStrictEqual(parseScore('', '별표 5개 중 3개를 받았습니다'), { value: 3, scale: 5 });
  assert.deepStrictEqual(parseScore('Rated 2 out of 5', ''), { value: 2, scale: 5 });
  assert.deepStrictEqual(parseScore('4.0 이** 2025.10.08 스탠다드', ''), { value: 4, scale: null });
});

test('닉네임·날짜·단위를 평점으로 오인하지 않기', () => {
  assert.deepStrictEqual(parseScore('10.0 박** 2025년 9월 30일', ''), { value: 10, scale: null });
  assert.deepStrictEqual(parseScore('8.0 배** 2025.09.02', ''), { value: 8, scale: null });
  assert.strictEqual(parseScore('2025.10.12 체크인, 역에서 1.5km', ''), null);
  assert.strictEqual(parseScore('2025/1/5 투숙', ''), null);
  assert.strictEqual(parseScore('25.10.12 작성', ''), null);
});

test('불만 키워드와 부정어 처리', () => {
  assert.deepStrictEqual(findKeywords('방에서 담배 냄새가 심했어요', keywords).sort(), ['냄새', '담배']);
  assert.deepStrictEqual(findKeywords('소음도 없고 냄새도 안 나서 좋았어요', keywords), []);
  assert.deepStrictEqual(findKeywords('불편한 점 하나도 없었습니다', keywords), []);
  assert.deepStrictEqual(findKeywords('아쉬운 점이 하나도 없어요', keywords), []);
  assert.deepStrictEqual(findKeywords('시끄럽지 않고 조용했어요', keywords), []);
  assert.deepStrictEqual(findKeywords('아쉬운 점은 조식 메뉴가 적다는 것', keywords), ['아쉬']);
  assert.deepStrictEqual(findKeywords('Not noisy at all, nothing dirty', keywords), []);
  assert.deepStrictEqual(findKeywords('The room was dirty', keywords), ['dirty']);
  assert.deepStrictEqual(findKeywords('Gold-plated lobby, bold design', keywords), []);
});

test('부정 리뷰 판정', () => {
  const r = judgeCards([
    { id: 'a', text: '9.0 김** 2025.10.12 깔끔하고 친절했어요', attrs: '' },
    { id: 'b', text: '4.0 이** 2025.10.08 그냥 그래요', attrs: '' },
    { id: 'c', text: '10.0 박** 2025.09.30 위치 최고. 아쉬운 점은 수건 냄새', attrs: '' },
    { id: 'd', text: '6.0 정** 2025.09.15 보통', attrs: '' },
  ], NEG, 10);
  assert.deepStrictEqual(r.map(x => x.category), [null, 'low', 'keyword', 'low']);
  assert.strictEqual(r[1].score10, 4);
});

test('평점 만점을 모르는 사이트: 5보다 큰 숫자가 있으면 10점제, 없으면 5점제', () => {
  const ten = judgeCards([
    { id: 'a', text: '9.0 2025.10.12 좋아요', attrs: '' },
    { id: 'b', text: '4.0 2025.10.08 그저 그래요', attrs: '' },
  ], NEG, null);
  assert.deepStrictEqual(ten.map(x => x.score10), [9, 4]);
  const five = judgeCards([
    { id: 'a', text: '5.0 2025.10.12 좋아요', attrs: '' },
    { id: 'b', text: '4.0 2025.10.08 좋아요', attrs: '' },
    { id: 'c', text: '2.0 2025.10.01 그저 그래요', attrs: '' },
  ], NEG, null);
  assert.deepStrictEqual(five.map(x => x.score10), [10, 8, 4]);
  assert.deepStrictEqual(five.map(x => x.category), [null, null, 'low']);
});

test('maxScoreForKeywordHits: 고평점 리뷰의 키워드는 무시할 수 있다', () => {
  const r = judgeCards([{ id: 'a', text: '9/10 2025.10.12 좋았는데 조식이 좀 아쉬웠어요', attrs: '' }], { ...NEG, maxScoreForKeywordHits: 8 }, 10);
  assert.strictEqual(r[0].negative, false);
});
