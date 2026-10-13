#!/usr/bin/env python3
"""TCI 기반 140문항 점검 도구.

문항 은행은 같은 폴더의 tci-140-prompt.md 표(표시번호 | 코드 | 문항 | 역)를 단일 출처로 쓴다.

  python3 tci_tool.py sheet            # 응시자용 문항지(코드·역채점 표시 없음) 출력
  python3 tci_tool.py score "<응답>"   # 채점 결과(마크다운) 출력

응답 형식: 표시번호 순서대로 140개 값. 1~5 또는 X(모름). 공백·쉼표·줄바꿈은 무시하며,
"4352..."처럼 붙여 써도 된다. "1~14:" 같은 쪽 표기는 숫자로 읽지 않도록 사전에 제거한다.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BANK = HERE / "tci-140-prompt.md"

DIMS = [
    ("NS", "자극추구", "기질"),
    ("HA", "위험회피", "기질"),
    ("RD", "사회적 민감성", "기질"),
    ("P", "인내력", "기질"),
    ("SD", "자율성", "성격"),
    ("CO", "연대감", "성격"),
    ("ST", "자기초월", "성격"),
]
SUBS = {
    "NS": ["탐색적 흥분", "충동성", "무절제(낭비)", "규칙 이완(무질서)"],
    "HA": ["예기불안", "불확실성에 대한 두려움", "낯선 사람에 대한 수줍음", "쉽게 피로함"],
    "RD": ["정서적 감수성", "따뜻한 의사소통", "애착", "의존(타인의 인정)"],
    "P": ["근면", "끈기", "성취 야망", "완벽주의"],
    "SD": ["책임감", "목적의식", "임기응변", "자기수용", "신념과 습관의 일치"],
    "CO": ["사회적 수용", "공감", "이타성", "동정심(용서)", "공정성(양심)"],
    "ST": ["몰입(창조적 자기망각)", "우주만물과의 일체감", "영성 수용"],
}
MIN_ANSWERED = 14  # 차원당 최소 응답 문항 수(20문항 중)


def sub_index(dim, idx):
    """차원 내 문항 번호(1~20) -> 하위척도 인덱스."""
    if dim in ("NS", "HA", "RD", "P"):
        return (idx - 1) // 5
    if dim in ("SD", "CO"):
        return (idx - 1) // 4
    return 0 if idx <= 7 else (1 if idx <= 14 else 2)  # ST


def load_bank():
    rows = []
    pat = re.compile(r"^\|\s*(\d+)\s*\|\s*([A-Z]+)(\d+)\s*\|\s*(.*?)\s*\|\s*([Y-])\s*\|\s*$")
    for line in BANK.read_text(encoding="utf-8").splitlines():
        m = pat.match(line)
        if m:
            n, dim, idx, text, rev = m.groups()
            rows.append({"n": int(n), "dim": dim, "idx": int(idx), "text": text, "rev": rev == "Y"})
    rows.sort(key=lambda r: r["n"])
    assert len(rows) == 140 and [r["n"] for r in rows] == list(range(1, 141)), "문항 은행 파싱 오류"
    return rows


def sheet(rows):
    out = ["# 성격 점검 문항지 (TCI 이론 기반 자체 제작)", "",
           "- 정답은 없습니다. 요즘의 기분이 아니라 **평소의 나**를 기준으로 떠오르는 대로 답해 주세요.",
           "- 너무 오래 고민하지 말고, 한 문항도 건너뛰지 않고 답해 주세요.",
           "- 이 점검은 자기 이해를 돕는 참고 자료이며, 진단이나 평가가 아닙니다.", "",
           "**답하는 방법**: 1=전혀 아니다 / 2=아니다 / 3=보통이다 / 4=그렇다 / 5=매우 그렇다", "",
           "**답 적는 형식**(쪽마다 한 줄): `1~14: 4 3 5 2 1 4 3 2 5 4 3 1 2 4`", ""]
    for p in range(10):
        a, b = p * 14 + 1, p * 14 + 14
        out += [f"## {p + 1}쪽 ({a}~{b}번)", ""]
        out += [f"{r['n']}. {r['text']}" for r in rows[a - 1:b]]
        out.append("")
    return "\n".join(out)


def parse_answers(raw):
    raw = re.sub(r"\d+\s*[~\-]\s*\d+\s*(번)?\s*:", " ", raw)  # "1~14:" 같은 쪽 표기 제거
    tokens = re.findall(r"[1-5xX]", raw)
    if len(tokens) != 140:
        raise SystemExit(f"응답이 {len(tokens)}개입니다. 140개여야 합니다.")
    return [None if t in "xX" else int(t) for t in tokens]


def level(score):
    r = int(score + 0.5)
    return "낮음" if r <= 33 else ("중간" if r <= 66 else "높음")


def scaled(vals):
    if not vals:
        return None, 0
    mean = sum(vals) / len(vals)
    return (mean - 1) / 4 * 100, len(vals)


def score(rows, answers):
    for r, a in zip(rows, answers):
        r["ans"] = a
        r["sc"] = None if a is None else (6 - a if r["rev"] else a)
    given = [a for a in answers if a is not None]
    dist = {k: given.count(k) for k in range(1, 6)}
    n_given = len(given)
    flags = []
    for k, c in dist.items():
        if n_given and c / n_given >= 0.5:
            flags.append(f"'{k}'이 응답의 {c / n_given:.0%}를 차지함 (50% 이상)")
    if n_given and dist[3] / n_given >= 0.4:
        flags.append(f"'3'이 응답의 {dist[3] / n_given:.0%}를 차지함 (40% 이상)")

    res, subres, mismatch = {}, {}, 0
    for dim, name, kind in DIMS:
        items = sorted((r for r in rows if r["dim"] == dim), key=lambda r: r["idx"])
        vals = [r["sc"] for r in items if r["sc"] is not None]
        s, n = scaled(vals)
        res[dim] = {"name": name, "kind": kind, "n": n, "sum": sum(vals), "scores": [r["sc"] for r in items],
                    "score": s if n >= MIN_ANSWERED else None}
        for si, sname in enumerate(SUBS[dim]):
            sub = [r for r in items if sub_index(dim, r["idx"]) == si]
            sv = [r["sc"] for r in sub if r["sc"] is not None]
            ss, sn = scaled(sv)
            subres[(dim, si)] = {"name": sname, "n": sn, "score": ss}
            fwd = [r["sc"] for r in sub if not r["rev"] and r["sc"] is not None]
            for r in sub:
                if r["rev"] and r["sc"] is not None and fwd and abs(r["sc"] - sum(fwd) / len(fwd)) >= 3:
                    mismatch += 1
                    break
    if mismatch >= 10:
        flags.append(f"역채점 문항이 같은 하위척도 나머지 문항과 3점 이상 어긋난 하위척도가 {mismatch}개 (10개 이상)")
    return dist, n_given, flags, res, subres, mismatch


def fmt(s):
    return "해석 보류" if s is None else f"{s:.1f}"


def report(rows, answers):
    dist, n_given, flags, res, subres, mismatch = score(rows, answers)
    o = ["## 응답 태도 점검", "",
         "| 응답값 | " + " | ".join(str(k) for k in range(1, 6)) + " | X(모름) |",
         "|---|" + "---|" * 6,
         "| 개수 | " + " | ".join(str(dist[k]) for k in range(1, 6)) + f" | {140 - n_given} |",
         "| 비율 | " + " | ".join(f"{dist[k] / max(n_given, 1):.0%}" for k in range(1, 6)) + " | |", ""]
    o.append("판정: " + ("**응답 신뢰도 주의** — " + "; ".join(flags) if flags else "특이사항 없음")
             + f" (역채점 어긋남 하위척도 {mismatch}/29)")
    o += ["", "## 7개 차원 요약", "", "| 구분 | 차원 | 응답 문항 수 | 점수 합 | 환산 점수(0~100) | 수준 |", "|---|---|---|---|---|---|"]
    for dim, d in res.items():
        o.append(f"| {d['kind']} | {dim} {d['name']} | {d['n']}/20 | {d['sum']} | {fmt(d['score'])} | "
                 f"{'-' if d['score'] is None else level(d['score'])} |")
    o += ["", "## 차원별 계산 과정 (역채점 반영 문항 점수, 문항 코드 01~20 순서)", ""]
    for dim, d in res.items():
        sc = " ".join("X" if v is None else str(v) for v in d["scores"])
        o.append(f"- {dim}: {sc} → 합 {d['sum']} ÷ {d['n']} = 평균 {d['sum'] / d['n']:.2f}" if d["n"] else f"- {dim}: 응답 없음")
    o += ["", "## 하위척도 (29개, 참고용)", "", "| 차원 | 하위척도 | 응답 수 | 환산 점수 | 수준 |", "|---|---|---|---|---|"]
    for (dim, si), s in subres.items():
        o.append(f"| {dim} | {s['name']} | {s['n']} | {fmt(s['score']) if s['n'] else '-'} | "
                 f"{'-' if s['score'] is None else level(s['score'])} |")
    return "\n".join(o)


def main():
    rows = load_bank()
    if len(sys.argv) >= 2 and sys.argv[1] == "sheet":
        print(sheet(rows))
    elif len(sys.argv) >= 2 and sys.argv[1] == "score":
        raw = sys.argv[2] if len(sys.argv) > 2 else sys.stdin.read()
        print(report(rows, parse_answers(raw)))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
