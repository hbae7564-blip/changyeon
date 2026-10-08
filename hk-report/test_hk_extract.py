import os
import tempfile
import unittest
from datetime import date, time

import openpyxl
from openpyxl.styles import Font

import hk_extract as hk

TODAY = date(2026, 10, 8)

# 스크린샷에 보이는 탭 구성 (10월~12월은 연도 없는 탭, 이후는 YY.MM)
TABS = ["지속인계", "10월", "11월", "12월", "26.1월", "26.2월", "26.03", "26.04", "26.05",
        "26.06", "26.07", "26.08", "26.09", "26.10", "야간 특이사항"]


def add_tab(wb, title, rows):
    """A=날짜 문자열, B:S 병합 본문, T=작성자 — 스크린샷과 같은 배치."""
    ws = wb.create_sheet(title)
    ws["A1"] = "인수인계사항"
    ws["A2"], ws["B2"] = "HK 전달사항", "16층 4~19호 26~30호는 정비가 완료 되었습니다 공사 완료되면 클린으로 돌려놔주세요"
    for i, (d, body, who, strike) in enumerate(rows, 3):
        ws.cell(i, 1, d)
        ws.merge_cells(start_row=i, start_column=2, end_row=i, end_column=19)
        c = ws.cell(i, 2, body)
        if strike:
            c.font = Font(strike=True)
        ws.cell(i, 20, who)


def make_book(path, extra_tabs=()):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for t in TABS + list(extra_tabs):
        rows = []
        if t == "10월":
            rows = [
                ("10/19", "#1106 진영복님 조식당에서 삼성(검정케이스)폰 분실", "은지", False),
                ("10/20", "경남체육회 잔여객실 3건 강제입실 (#1511-25033120, #1601-25033122, #1619-25033123)", "지훈", False),
                ("10/20", "충북 KBS(1102, 1423) 21일 체크아웃 시 결제 10만원씩 2객실, 20만원. 7,000원 600,000원", "은지", False),
                ("10/21", "1107호 에어컨 고쳤습니다. 오후에 AS옵니다.-수리완료", "아-", False),
                ("10/21", "청주시 체육회 2,700,000원 결제완료", "아-", True),
                ("10/22", "922호 고객님 객실 침대 시트에 머리카락, 욕실 더럽다고 컴플레인. 11시 HK 재청소 요청", "동건", False),
                ("10/22", "922호 재청소 후에도 냄새 심하다고 하셔서 룸체인지 1607호로 변경 오후 3시", "동건", False),
            ]
        elif t == "26.10":
            rows = [("10/05", "1515, 1613 객실 정비 안 되어 있어서 미리 확인 요청", "지훈", False)]
        elif t == "26.1월":
            rows = [("12/31", "연말 마감 특이사항 없음", "은지", False)]
        add_tab(wb, t, rows)
    wb.save(path)


class TabDiscovery(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.book = os.path.join(self.dir, "fo.xlsx")

    def run_book(self, **kw):
        return hk.read_workbook(self.book, "엑셀1", TODAY, **kw)

    def test_every_tab_is_read(self):
        make_book(self.book)
        _, inv = self.run_book()
        self.assertEqual([i["탭"] for i in inv], TABS)

    def test_new_tabs_are_picked_up_without_code_change(self):
        make_book(self.book, extra_tabs=["26.11", "26.12", "27.01", "27.02", "27.03"])
        recs, inv = self.run_book()
        names = [i["탭"] for i in inv]
        for t in ("26.11", "26.12", "27.01", "27.03"):
            self.assertIn(t, names)
        ym = {i["탭"]: i["탭 해석"] for i in inv}
        self.assertEqual(ym["27.01"], "2027-01")
        self.assertEqual(ym["26.1월"], "2026-01")
        self.assertEqual(ym["26.03"], "2026-03")
        self.assertEqual(ym["10월"], "2025-10")      # 연도 없는 탭은 26.1월 바로 앞 해
        self.assertEqual(ym["12월"], "2025-12")
        self.assertEqual(ym["지속인계"], "(월 탭 아님)")
        self.assertTrue(any(r.container == "27.03" for r in recs))   # 새 탭 행도 레코드로 들어옴

    def test_row_dates_follow_tab_year(self):
        make_book(self.book)
        recs, _ = self.run_book()
        by = {(r.container, r.row): r for r in recs}
        self.assertEqual(by[("10월", 3)].date, date(2025, 10, 19))
        self.assertEqual(by[("26.1월", 3)].date, date(2025, 12, 31))   # 1월 탭 안의 12/31 -> 전년도

    def test_columns_split(self):
        make_book(self.book)
        recs, _ = self.run_book()
        r = next(r for r in recs if r.container == "10월" and r.row == 3)
        self.assertEqual(r.author, "은지")
        self.assertTrue(r.text.startswith("#1106 진영복님"))
        self.assertNotIn("은지", r.text)

    def test_strikethrough_is_kept(self):
        make_book(self.book)
        recs, _ = self.run_book()
        self.assertTrue(next(r for r in recs if "2,700,000" in r.text).strike)

    def test_empty_tab_warns(self):
        wb = openpyxl.Workbook()
        wb.active.title = "26.11"
        wb.save(self.book)
        _, inv = self.run_book()
        self.assertIn("확인", inv[0]["경고"])


class Parsing(unittest.TestCase):
    def test_rooms(self):
        f = hk.extract_rooms
        self.assertEqual(f("(#1511-25033120, #1601-25033122)"), ["1511", "1601"])
        self.assertEqual(f("1515, 1613 임지수님"), ["1515", "1613"])
        self.assertEqual(f("충북 KBS(1102,1423) 체크아웃"), ["1102", "1423"])
        self.assertEqual(f("10/21 922호, 1607호"), ["1607", "922"])
        self.assertEqual(f("7,000원 600,000원 2,700,000원 6명 11시 20만원"), [])
        self.assertEqual(f("전화 010-1234-5678"), [])

    def test_classify(self):
        c = lambda t: hk.classify(t)[0]
        self.assertIn("청소미흡", c("욕실이 더럽다고 하심"))
        self.assertIn("정비누락", c("청소 안 됨"))
        self.assertIn("정비누락", c("정비가 안 되어 있어서"))
        self.assertNotIn("정비누락", c("교체 안내 드렸습니다"))
        self.assertIn("재정비", c("재청소 요청"))
        self.assertIn("룸체인지", c("룸 체인지 요청"))
        self.assertIn("룸체인지", c("객실 변경 해드림"))
        self.assertIn("시설(비HK참고)", c("에어컨 고쳤습니다"))
        self.assertEqual(hk.classify("조식 결제 완료")[1], 0)

    def test_time_hint(self):
        self.assertEqual(hk.time_hints("11시 FIT 오후 3시 30분 15:20"), "11시, 오후3시30분, 15:20")

    def test_tab_names(self):
        for name, want in [("26.10", (2026, 10)), ("26.1월", (2026, 1)), ("2027-01", (2027, 1)),
                           ("10월", (None, 10)), ("지속인계", None), ("야간 특이사항", None), ("12", None), ("26.13", None)]:
            self.assertEqual(hk.parse_tab(name, TODAY), want, name)


class TxtAndLinking(unittest.TestCase):
    def txt(self, body):
        p = os.path.join(tempfile.mkdtemp(), "chat.txt")
        with open(p, "w", encoding="utf-8") as f:
            f.write(body)
        return p

    def test_kakao_pc_and_mobile(self):
        p = self.txt("카카오톡 대화\n저장한 날짜 : 2025-10-23\n"
                     "2025년 10월 22일 오후 2:41, 하키팀 : 922호 정비 완료했습니다\n"
                     "2025년 10월 22일 오후 3:05, 동건 : 922호 고객님 더럽다고 룸체인지 원하심\n이어지는 줄\n"
                     "--------------- 2025년 10월 23일 목요일 ---------------\n"
                     "[동건] [오전 9:07] 1607호 정리 부탁\n")
        recs, inv = hk.read_txt(p, "TXT1", TODAY)
        msgs = [r for r in recs if r.time]
        self.assertEqual([(r.date, r.time) for r in msgs],
                         [(date(2025, 10, 22), time(14, 41)), (date(2025, 10, 22), time(15, 5)), (date(2025, 10, 23), time(9, 7))])
        self.assertIn("이어지는 줄", msgs[1].text)
        self.assertEqual(msgs[1].rooms, ["922"])

    def test_plain_lines_fallback(self):
        p = self.txt("10/22 922호 청소 안 됨\n메모만 있는 줄\n")
        recs, _ = hk.read_txt(p, "TXT1", TODAY)
        self.assertEqual(len(recs), 2)
        self.assertEqual(recs[0].date, date(2025, 10, 22))

    def test_cross_file_event_is_merged_once(self):
        d = tempfile.mkdtemp()
        book, txt = os.path.join(d, "fo.xlsx"), os.path.join(d, "chat.txt")
        make_book(book)
        with open(txt, "w", encoding="utf-8") as f:
            f.write("2025년 10월 22일 오후 3:05, 동건 : 922호 더럽다고 룸체인지 원하심\n")
        out = os.path.join(d, "out", "r.xlsx")
        hk.main(["--xlsx", book, "--txt", txt, "--out", out], today=TODAY)
        wb = openpyxl.load_workbook(out)
        self.assertEqual(wb.sheetnames, ["탭목록", "전체레코드", "후보", "사건", "요약"])
        events = [[c.value for c in row] for row in wb["사건"].iter_rows(min_row=2)]
        e922 = [e for e in events if "922" in (e[4] or "")]
        self.assertEqual(len(e922), 1)                       # 시트 2행 + TXT 1행 -> 사건 1건
        self.assertIn("엑셀1/10월#9", e922[0][8])
        self.assertIn("TXT1/chat.txt#1", e922[0][8])
        self.assertEqual(e922[0][6], "있음")                 # 룸체인지 언급
        self.assertIn("1607", e922[0][4])                    # 변경 후 객실도 같은 사건에 포함


if __name__ == "__main__":
    unittest.main()
