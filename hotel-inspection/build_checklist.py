#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""센트럴세븐호텔 객실 시설 전수점검 체크리스트(.xlsx) 생성기.

객실 리스트는 PMS 객실상황표 캡처(9F~16F, 13F 없음)에서 옮겨 적은 실제 번호이며
ROOMS_RAW 이외에서 객실번호를 만들어 내지 않는다. 객실이 바뀌면 ROOMS_RAW만 고쳐서 다시 실행.

    python3 build_checklist.py [출력경로.xlsx] [점검결과.json]

두 번째 인자(선택)로 scan_results.json을 주면 스캔한 점검 결과(○/×/△)를 층별 시트에 미리 입력한다.
형식: {"1001": {"cells": {"G": "불량", ...}, "note": "불량 및 특이사항 메모"}, ...}  (생략한 칸은 기본값 유지)
"""
import sys
import json
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.properties import PageSetupProperties
from openpyxl.worksheet.pagebreak import Break
from openpyxl.worksheet.page import PageMargins
from openpyxl.worksheet.hyperlink import Hyperlink
from openpyxl.comments import Comment

OUT = sys.argv[1] if len(sys.argv) > 1 else "센트럴세븐호텔_객실시설점검표.xlsx"
SCAN = {}
if len(sys.argv) > 2:
    with open(sys.argv[2], encoding="utf-8") as _f:
        SCAN = json.load(_f)

# ─────────────────────────────────────────────────────────────
# 1. 객실 리스트 (PMS 객실상황표 기준 / "객실번호 타입")
# ─────────────────────────────────────────────────────────────
ROOMS_RAW = {
    "9F": "0901 D2A,0902 SPF,0903 SPF,0904 SPF,0905 SPF,0906 SPF,0907 SPF,0908 SPF,0909 SPF,0910 SPF,"
          "0911 SPF,0912 SPF,0913 SPF,0914 DBB,0915 DBB,0916 DBB,0917 DBB,0918 DBB,0919 DBB,0920 DBB,"
          "0921 DBB,0922 DBB,0923 DBB,0924 DBA,0925 DSA,0926 DSA,0927 DSA",
    "10F": "1001 TWC,1002 STP,1003 TWC,1004 TWC,1005 TWC,1006 STP,1007 TWC,1008 DBC,1009 DBC,1010 DBC,"
           "1011 DBC,1012 DBC,1013 DBC,1014 TWC,1015 TWC,1016 DBC,1017 DBC,1018 TWC,1019 TWC,1020 TWC,"
           "1021 TWC,1022 TWC,1023 D2A,1024 TWC,1025 TWC,1026 TWC,1027 TWC,1028 TWC,1029 TWC,1030 DSA",
    "11F": "1101 TWC,1102 STP,1103 TWC,1104 TWC,1105 TWC,1106 STP,1107 TWC,1108 DBC,1109 DBC,1110 DBC,"
           "1111 DBC,1112 DBC,1113 DBC,1114 DBC,1115 TWC,1116 DBC,1117 DBC,1118 TWC,1119 TWC,1120 TWC,"
           "1121 TWC,1122 TWC,1123 D2A,1124 TWC,1125 TWC,1126 TWC,1127 TWC,1128 TWC,1129 TWC,1130 DSA",
    "12F": "1201 TWC,1202 STP,1203 TWC,1204 TWC,1205 TWC,1206 STP,1207 TWC,1208 DBC,1209 DBC,1210 DBC,"
           "1211 DBC,1212 DBC,1213 DBC,1214 DBC,1215 TWC,1216 DBC,1217 DBC,1218 DBC,1219 TWC,1220 TWC,"
           "1221 TWC,1222 TWC,1223 D2A,1224 TWC,1225 TWC,1226 TWC,1227 TWC,1228 TWC,1229 TWC,1230 DSA",
    "14F": "1401 TWC,1402 STP,1403 TWC,1404 TWC,1405 TWC,1406 STP,1407 TWC,1408 DBC,1409 DBC,1410 DBC,"
           "1411 DBC,1412 DBC,1413 DBC,1414 DBC,1415 TWC,1416 DBC,1417 DBC,1418 TWC,1419 DBC,1420 TWC,"
           "1421 DBC,1422 TWC,1423 D2A,1424 TWC,1425 TWC,1426 TWC,1427 TWC,1428 TWC,1429 TWC,1430 DSA",
    "15F": "1501 TWC,1502 STP,1503 TWC,1504 TWC,1505 TWC,1506 STP,1507 TWC,1508 DBC,1509 DBC,1510 DBC,"
           "1511 DBC,1512 DBC,1513 DBC,1514 DBC,1515 TWC,1516 DBC,1517 DBC,1518 TWC,1519 TWC,1520 TWC,"
           "1521 TWC,1522 TWC,1523 D2A,1524 TWC,1525 TWC,1526 TWC,1527 TWC,1528 TWC,1529 TWC,1530 DSA",
    "16F": "1601 TWC,1602 STP,1603 TWC,1604 TWC,1605 TWC,1606 STP,1607 TWC,1608 DBC,1609 DBC,1610 DBC,"
           "1611 DBC,1612 DBC,1613 DBC,1614 DBC,1615 DBC,1616 DBC,1617 DBC,1618 TWC,1619 TWC,1620 TWC,"
           "1621 TWC,1622 TWC,1623 DBA,1624 TWC,1625 TWC,1626 TWC,1627 TWC,1628 TWC,1629 TWC,1630 DBA",
}
FLOORS = list(ROOMS_RAW.keys())
ROOMS = {f: [tuple(x.split()) for x in raw.split(",")] for f, raw in ROOMS_RAW.items()}
for f, lst in ROOMS.items():  # 무결성 검증: 층 접두 일치, 중복 없음
    pref = f[:-1].zfill(2)
    assert all(r.startswith(pref) for r, _ in lst), f
    assert len({r for r, _ in lst}) == len(lst), f
TOTAL = sum(len(v) for v in ROOMS.values())

# ─────────────────────────────────────────────────────────────
# 2. 점검 항목 정의 (열 문자 고정: D~W)
# ─────────────────────────────────────────────────────────────
GEN_TYPES = ("TWC", "DBC", "DBB", "SPF", "STP", "DSA")   # 일반형: 소파 색상·헤짐 점검
# (열, 헤더, 짧은이름, 점검기준(셀 메모), 적용객실 설명)
CHECKS = [
    ("D", "카드키\n전원·점멸", "카드키·전원",
     "카드키 삽입 후 객실 전체 전원이 정상 공급되는지 확인.\n카드키를 댔을 때 전등이 깜박깜박(점멸)하면 '불량'을 선택 → ⑥ 카드키 점멸 통보에 자동 집계됩니다.", "전 객실"),
    ("E", "전등\n작동", "전등 작동", "점등 여부, 전구 고장, 깜빡임 여부", "전 객실"),
    ("F", "전등\n겉면 파손", "전등 파손", "전등 겉부분(갓·커버·유리·소켓) 깨짐, 금, 탈락, 변색 여부", "전 객실"),
    ("G", "전등\n색상", "전등 색상",
     "동일 구역 내 주광색·전구색 혼용 여부 및 기준 색상 일치 여부.\nD2A 객실은 일반 객실과 전등 색상 기준이 다름(예: 0901) → D2A 기준색으로 확인.", "전 객실 (D2A는 별도 기준)"),
    ("H", "테이블", "테이블", "흔들림, 파손, 오염, 표면 손상 여부", "전 객실"),
    ("I", "의자", "의자", "흔들림, 다리 파손, 찢김·오염 여부 (화장실 내 의자 포함)", "전 객실"),
    ("J", "소파", "소파",
     "TWC·DBC·DBB·SPF·STP·DSA·DBA: 소파 색상 상태 — 헤짐(마모) 정도, 변색, 오염, 찢김.\nD2A: 소파 개수와 상태.", "전 객실 (D2A는 개수·상태)"),
    ("K", "냉장고", "냉장고", "전원, 냉각 성능, 소음, 악취 및 내부 상태", "전 객실"),
    ("L", "금고", "금고", "잠금, 해제, 비밀번호 설정 및 배터리 상태", "전 객실"),
    ("M", "드라이기\n작동", "드라이기 작동", "전원, 온풍, 풍량 정상 작동 여부", "전 객실"),
    ("N", "드라이기\n날카로움\n·전선", "드라이기 안전", "직접 만져서 날카로운 부분(파손 모서리·거스러미)이 있는지, 전선 손상 여부", "전 객실"),
    ("O", "화장실\n유리", "화장실 유리", "유리 파손·금·모서리 이탈, 실리콘 이탈, 물때·얼룩 여부", "전 객실"),
    ("P", "샤워기\n헤드", "샤워기 헤드", "수압, 누수, 분사 불량, 물때 및 파손 여부", "전 객실"),
    ("Q", "환풍기\n작동", "환풍기 작동", "스위치 ON 시 정상 작동 여부. ★ 작동 소리만 듣고 판정하지 말고 반드시 [흡입력] 확인까지 완료할 것.", "전 객실 ★최우선"),
    ("R", "환풍기\n흡입력", "환풍기 흡입력",
     "환풍구에 휴지 한 장(또는 손바닥)을 대어 실제로 빨려 들어가는지 확인. 흡입 약함·환기 불량·악취 시 '불량' 또는 '보수 필요'.", "전 객실 ★최우선"),
    ("S", "환풍기\n소음·진동", "환풍기 소음", "소음, 진동, 이음(덜덜거림·마찰음) 여부", "전 객실 ★최우선"),
    ("T", "욕조\n(D2A·DBA)", "욕조", "욕조 파손·변색·물때·배수 상태, 마개 상태", "D2A, DBA"),
    ("U", "욕실커튼\n(D2A)", "화장실 커튼", "화장실 내 커튼 상태(오염·곰팡이·찢김·고리/레일 이탈)", "D2A"),
    ("V", "커튼봉\n(DBA)", "커튼봉", "커튼봉 고정 상태, 휨, 녹, 탈락 여부", "DBA"),
    ("W", "마스터\n스위치\n(D2A)", "마스터 스위치",
     "전등 일괄 소등(마스터) 스위치의 위치가 고객 눈에 잘 띄는지, 작동하는지 확인", "D2A"),
]
CHECK_COLS = [c[0] for c in CHECKS]           # D..W
FAN_COLS = ("Q", "R", "S")
NAME = {c[0]: c[2] for c in CHECKS}
FIRST_CHECK, LAST_CHECK = "D", "W"


def applicable(col, typ):
    if col == "T":
        return typ in ("D2A", "DBA")
    if col in ("U", "W"):
        return typ == "D2A"
    if col == "V":
        return typ == "DBA"
    return True


# ─────────────────────────────────────────────────────────────
# 3. 스타일
# ─────────────────────────────────────────────────────────────
FN = "맑은 고딕"
NAVY, NAVY2 = "1F3864", "D9E1F2"
AMB_HDR, AMB_LT, AMB_BORDER = "C55A11", "FFF2CC", "C55A11"
INPUT_FILL = "FFFFCC"
STATES = ["정상", "불량", "보수 필요", "미점검", "해당 없음"]
ST = {  # 판정: (배경, 글자)
    "정상": ("C6EFCE", "006100"),
    "불량": ("FF4B4B", "FFFFFF"),
    "보수 필요": ("FFA64D", "3B2300"),
    "미점검": ("D9D9D9", "595959"),
    "해당 없음": ("FFFFFF", "A6A6A6"),
}
ACTION_ST = {  # 조치 상태
    "조치 완료": ("C6EFCE", "006100"),
    "미조치": ("FF4B4B", "FFFFFF"),
    "요청 필요": ("FFA64D", "3B2300"),
    "재점검 필요": ("FFA64D", "3B2300"),
}
thin = Side(style="thin", color="808080")
hair = Side(style="hair", color="A6A6A6")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)


def F(size=10, bold=False, color="000000", italic=False):
    return Font(name=FN, size=size, bold=bold, color=color, italic=italic)


def FILL(c):
    return PatternFill("solid", start_color=c, end_color=c)


def q(name):
    return "'" + name + "'"


def s(txt):
    return '"' + txt + '"'


def put(ws, ref, value=None, font=None, fill=None, align=None, border=None, fmt=None):
    c = ws[ref]
    if value is not None:
        c.value = value
    c.font = font or F()
    if fill:
        c.fill = FILL(fill)
    if align:
        c.alignment = align
    if border:
        c.border = border
    if fmt:
        c.number_format = fmt
    return c


def add_status_cf(ws, rng, table=ST, border=False):
    for k, (bg, fg) in table.items():
        ws.conditional_formatting.add(
            rng,
            CellIsRule(operator="equal", formula=[s(k)],
                       fill=PatternFill(start_color=bg, end_color=bg, fill_type="solid"),
                       font=Font(color=fg, bold=(k in ("불량", "미조치"))),
                       border=Border(left=thin, right=thin, top=thin, bottom=thin) if border else None))


def status_dv():
    dv = DataValidation(type="list", formula1=s(",".join(STATES)), allow_blank=True,
                        showErrorMessage=True, errorTitle="입력 오류",
                        error="목록(정상/불량/보수 필요/미점검/해당 없음)에서 선택하세요.")
    return dv


def date_dv():
    return DataValidation(type="date", operator="greaterThanOrEqual", formula1="43831", allow_blank=True,
                          showErrorMessage=True, errorTitle="날짜 오류",
                          error="날짜 형식(예: 2026-12-11)으로 입력하세요.")


def setup_print(ws, area, title_rows=None, landscape=True, one_page=False):
    ws.page_setup.orientation = "landscape" if landscape else "portrait"
    ws.page_setup.paperSize = 8  # A3
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1 if one_page else 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.print_area = area
    if title_rows:
        ws.print_title_rows = title_rows
    ws.page_margins = PageMargins(left=0.4, right=0.4, top=0.5, bottom=0.6, header=0.25, footer=0.3)
    ws.print_options.horizontalCentered = True
    ws.oddFooter.left.text = "센트럴세븐호텔 객실팀·시설팀"
    ws.oddFooter.center.text = "&A  -  &P / &N 쪽"
    ws.oddFooter.right.text = "출력일 &D"
    for part in (ws.oddFooter.left, ws.oddFooter.center, ws.oddFooter.right):
        part.size = 9
        part.font = FN + ",Regular"


# ─────────────────────────────────────────────────────────────
# 4. 시트 이름 / 층 정보
# ─────────────────────────────────────────────────────────────
S_DASH = "① 대시보드"
S_FAN = "③ 환풍기 집중관리"
S_REP = "④ 보수요청·조치관리"
S_PRT = "⑤ 현장점검용(인쇄)"
S_CARD = "⑥ 카드키 점멸 통보"
S_STD = "점검기준·범례"
S_DB = "DB"
FIRST = 6
INFO = {}
for f in FLOORS:
    n = len(ROOMS[f])
    INFO[f] = dict(sheet=f"② {f}", first=FIRST, last=FIRST + n - 1, n=n)

# 층 시트 보조(숨김) 열
H_BAD, H_REP, H_UNC, H_APP, H_ISS, H_FAN, H_CARD, H_START, H_DONE, H_TXT, H_TXT2, H_FUNC, H_FBAD = (
    "AG", "AH", "AI", "AJ", "AK", "AL", "AM", "AN", "AO", "AQ", "AR", "AS", "AT")
DB_FIRST = 6
DB_LAST = DB_FIRST + TOTAL - 1

wb = Workbook()
wb.properties.title = "센트럴세븐호텔 객실 시설 전수점검 체크리스트"
wb.properties.creator = "객실팀"
ws_dash = wb.active
ws_dash.title = S_DASH
ws_floor = {f: wb.create_sheet(INFO[f]["sheet"]) for f in FLOORS}
ws_fan = wb.create_sheet(S_FAN)
ws_rep = wb.create_sheet(S_REP)
ws_prt = wb.create_sheet(S_PRT)
ws_card = wb.create_sheet(S_CARD)
ws_std = wb.create_sheet(S_STD)
ws_db = wb.create_sheet(S_DB)

# 점검기준 시트의 기준색 입력 셀(아래 build_std 에서 고정)
STD_GEN_CELL = f"{q(S_STD)}!$C$48"
STD_D2A_CELL = f"{q(S_STD)}!$C$49"


# ─────────────────────────────────────────────────────────────
# 5. ② 층별 점검표
# ─────────────────────────────────────────────────────────────
def build_floor(ws, floor):
    info = INFO[floor]
    first, last = info["first"], info["last"]
    R = lambda col: f"${col}${first}:${col}${last}"
    ws.sheet_properties.tabColor = "8EA9DB"
    ws.sheet_view.zoomScale = 90

    put(ws, "A1", f"센트럴세븐호텔 객실 시설 전수점검표 — {floor}", F(16, True))
    ws.row_dimensions[1].height = 28
    ws.merge_cells("A2:C3")
    put(ws, "A2", "층 점검 현황\n(자동 계산)", F(10, True), NAVY2, CENTER, BORDER)
    for r in (2, 3):
        for c in "ABC":
            ws[f"{c}{r}"].border = BORDER
    kpis = [  # (열, 라벨, 수식, 서식)
        ("D", "객실수", f"=COUNTA({R('B')})", "0"),
        ("E", "점검 착수\n객실", f"=SUM({R(H_START)})", "0"),
        ("F", "점검 완료\n객실", f"=SUM({R(H_DONE)})", "0"),
        ("G", "점검률", "=IF(D3=0,0,F3/D3)", "0.0%"),
        ("H", "불량 객실", f'=COUNTIF({R(H_BAD)},">0")', "0"),
        ("I", "불량률", "=IF(E3=0,0,H3/E3)", "0.0%"),
        ("J", "보수 필요\n객실", f'=COUNTIFS({R(H_BAD)},0,{R(H_REP)},">0")', "0"),
        ("K", "조치 대상\n객실", f"=SUM({R(H_ISS)})", "0"),
        ("L", "조치 완료\n객실", f'=COUNTIF({R("AC")},{s("조치 완료")})', "0"),
        ("M", "미조치\n객실", "=K3-L3", "0"),
        ("N", "보수 완료율", f'=IF(K3=0,"-",L3/K3)', "0.0%"),
        ("O", "★환풍기\n이상 객실", f"=SUM({R(H_FAN)})", "0"),
        ("P", "카드키 점멸\n객실", f"=SUM({R(H_CARD)})", "0"),
    ]
    ws.row_dimensions[2].height = 30
    ws.row_dimensions[3].height = 24
    for col, lab, fm, nf in kpis:
        fan = col == "O"
        put(ws, f"{col}2", lab, F(9, True, "FFFFFF" if fan else "000000"), AMB_HDR if fan else NAVY2, CENTER, BORDER)
        put(ws, f"{col}3", fm, F(12, True), None, CENTER, BORDER, nf)
    ws.conditional_formatting.add("H3", CellIsRule(operator="greaterThan", formula=["0"], font=Font(color="C00000", bold=True)))
    ws.conditional_formatting.add("M3", CellIsRule(operator="greaterThan", formula=["0"], font=Font(color="C00000", bold=True)))

    # 그룹 헤더(4행)
    groups = [("A", "C", "객실 정보", NAVY), ("D", "G", "전기·조명", NAVY), ("H", "J", "가구·집기", NAVY),
              ("K", "N", "가전·금고·안전", NAVY), ("O", "P", "욕실", NAVY),
              ("Q", "S", "★ 환풍기 (최우선)", AMB_HDR),
              ("T", "W", "객실타입별 추가 점검", "595959"), ("X", "X", "판정", NAVY),
              ("Y", "AC", "불량 · 조치 관리", NAVY), ("AD", "AE", "점검 확인", NAVY)]
    for a, b, txt, colr in groups:
        if a != b:
            ws.merge_cells(f"{a}4:{b}4")
        put(ws, f"{a}4", txt, F(10, True, "FFFFFF"), colr, CENTER)
        for ci in range(ws[f"{a}4"].column, ws[f"{b}4"].column + 1):
            ws.cell(4, ci).fill = FILL(colr)
            ws.cell(4, ci).border = BORDER
    ws.row_dimensions[4].height = 20

    # 컬럼 헤더(5행)
    heads = {"A": "층", "B": "객실번호", "C": "객실타입"}
    for c in CHECKS:
        heads[c[0]] = c[1]
    heads.update({"X": "종합 판정\n(자동)", "Y": "불량 및 특이사항", "Z": "보수 요청일", "AA": "조치 완료일",
                  "AB": "재점검 결과", "AC": "조치 상태\n(자동)", "AD": "점검자", "AE": "점검일"})
    for col, txt in heads.items():
        fan = col in FAN_COLS
        put(ws, f"{col}5", txt, F(9, True, "FFFFFF"), AMB_HDR if fan else NAVY, CENTER, BORDER)
    ws.row_dimensions[5].height = 48
    for c in CHECKS:  # 점검 기준 메모
        cm = Comment(f"[점검 기준]\n{c[3]}\n\n적용: {c[4]}", "객실팀")
        cm.width, cm.height = 320, 150
        ws[f"{c[0]}5"].comment = cm
    for col, txt in (("Z", "시설팀에 보수를 요청(통보)한 날짜"), ("AA", "시설팀이 조치를 마친 날짜"),
                     ("AB", "조치 후 객실팀 재점검 결과 (정상이면 조치 완료로 집계)")):
        cm = Comment(txt, "객실팀")
        cm.width, cm.height = 220, 70
        ws[f"{col}5"].comment = cm

    # 보조 열 헤더(숨김)
    for col, txt in ((H_BAD, "불량건수"), (H_REP, "보수필요건수"), (H_UNC, "미점검건수"), (H_APP, "적용항목수"),
                     (H_ISS, "조치대상(1)"), (H_FAN, "환풍기이상(1)"), (H_CARD, "카드키이상(1)"),
                     (H_START, "점검착수(1)"), (H_DONE, "점검완료(1)"), (H_TXT, "문제항목(원)"),
                     (H_TXT2, "문제항목"), (H_FUNC, "환풍기미점검(1)"), (H_FBAD, "환풍기불량(1)")):
        put(ws, f"{col}5", txt, F(9, True), "EDEDED", CENTER)

    # 데이터 행
    for i, (room, typ) in enumerate(ROOMS[floor]):
        r = first + i
        ws.row_dimensions[r].height = 21
        put(ws, f"A{r}", floor, F(10), None, CENTER, BORDER)
        put(ws, f"B{r}", room, F(11, True), None, CENTER, BORDER, "@")
        put(ws, f"C{r}", typ, F(10, typ in ("D2A", "DBA"), "C00000" if typ in ("D2A", "DBA") else "000000"), None, CENTER, BORDER)
        scan = SCAN.get(room, {})
        if scan.get("note"):  # 메모 길이에 맞춰 행 높이 확대 (Y열 한 줄 약 16자)
            ws.row_dimensions[r].height = max(21, 14 * -(-len(scan["note"]) // 16) + 4)
        for col in CHECK_COLS:
            val = "미점검" if applicable(col, typ) else "해당 없음"
            if col in scan.get("cells", {}):
                assert val != "해당 없음", f"{room} {col}: 해당 없음 칸에 결과 입력"
                assert scan["cells"][col] in STATES, (room, col)
                val = scan["cells"][col]
            put(ws, f"{col}{r}", val, F(9, col in FAN_COLS), None, CENTER, BORDER)
        rng = f"{FIRST_CHECK}{r}:{LAST_CHECK}{r}"
        put(ws, f"X{r}", f'=IF({H_BAD}{r}>0,"불량",IF({H_REP}{r}>0,"보수 필요",IF({H_UNC}{r}>0,"미점검","정상")))',
            F(10, True), None, CENTER, BORDER)
        put(ws, f"Y{r}", scan.get("note"), F(10), None, LEFT, BORDER)
        put(ws, f"Z{r}", None, F(10), INPUT_FILL, CENTER, BORDER, "yyyy-mm-dd")
        put(ws, f"AA{r}", None, F(10), INPUT_FILL, CENTER, BORDER, "yyyy-mm-dd")
        put(ws, f"AB{r}", None, F(10), None, CENTER, BORDER)
        put(ws, f"AC{r}",
            f'=IF({H_ISS}{r}=0,"-",IF(Z{r}="","요청 필요",IF(AA{r}="","미조치",IF(AB{r}="정상","조치 완료","재점검 필요"))))',
            F(10, True), None, CENTER, BORDER)
        put(ws, f"AD{r}", None, F(10), INPUT_FILL, CENTER, BORDER)
        put(ws, f"AE{r}", None, F(10), INPUT_FILL, CENTER, BORDER, "yyyy-mm-dd")
        # 보조 수식
        ws[f"{H_BAD}{r}"] = f'=COUNTIF({rng},"불량")'
        ws[f"{H_REP}{r}"] = f'=COUNTIF({rng},"보수 필요")'
        # 환풍기 작동이 '불량'이면 흡입력·소음은 측정 불가 → 미점검이어도 미점검 건수에서 제외(현장 기록 관행 반영)
        ws[f"{H_UNC}{r}"] = (f'=COUNTIF({rng},"미점검")+COUNTBLANK({rng})'
                             f'-IF(Q{r}="불량",COUNTIF(R{r}:S{r},"미점검")+COUNTBLANK(R{r}:S{r}),0)')
        ws[f"{H_APP}{r}"] = f'=COLUMNS({rng})-COUNTIF({rng},"해당 없음")'
        ws[f"{H_ISS}{r}"] = f'=IF(OR({H_BAD}{r}+{H_REP}{r}>0,Z{r}<>""),1,0)'
        ws[f"{H_FAN}{r}"] = f'=IF(COUNTIF(Q{r}:S{r},"불량")+COUNTIF(Q{r}:S{r},"보수 필요")>0,1,0)'
        ws[f"{H_CARD}{r}"] = f'=IF(OR(D{r}="불량",D{r}="보수 필요"),1,0)'
        ws[f"{H_START}{r}"] = f"=IF({H_APP}{r}-{H_UNC}{r}>0,1,0)"
        ws[f"{H_DONE}{r}"] = f"=IF({H_UNC}{r}=0,1,0)"
        parts = "&".join(
            f'IF({c}{r}="불량",{s(NAME[c] + "(불량), ")},IF({c}{r}="보수 필요",{s(NAME[c] + "(보수), ")},""))'
            for c in CHECK_COLS)
        ws[f"{H_TXT}{r}"] = "=" + parts
        ws[f"{H_TXT2}{r}"] = f'=IF({H_TXT}{r}="","",LEFT({H_TXT}{r},LEN({H_TXT}{r})-2))'
        ws[f"{H_FUNC}{r}"] = f'=IF(Q{r}="불량",0,IF(COUNTIF(Q{r}:S{r},"미점검")+COUNTBLANK(Q{r}:S{r})>0,1,0))'
        ws[f"{H_FBAD}{r}"] = f'=IF(COUNTIF(Q{r}:S{r},"불량")>0,1,0)'
        # 환풍기 블록 외곽선(굵은 주황)
        for col in FAN_COLS:
            side_l = Side(style="medium", color=AMB_BORDER) if col == "Q" else thin
            side_r = Side(style="medium", color=AMB_BORDER) if col == "S" else thin
            ws[f"{col}{r}"].border = Border(left=side_l, right=side_r, top=thin, bottom=thin)

    # 조건부 서식
    add_status_cf(ws, f"D{first}:W{last} X{first}:X{last} AB{first}:AB{last}")
    add_status_cf(ws, f"AC{first}:AC{last}", ACTION_ST)
    ws.conditional_formatting.add(f"B{first}:C{last}", FormulaRule(
        formula=[f"${H_BAD}{first}>0"], fill=PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid"),
        font=Font(color="9C0006", bold=True)))
    ws.conditional_formatting.add(f"B{first}:C{last}", FormulaRule(
        formula=[f"${H_REP}{first}>0"], fill=PatternFill(start_color="FFE5CC", end_color="FFE5CC", fill_type="solid")))
    # 데이터 검증
    dv = status_dv()
    dv.add(f"D{first}:W{last}")
    dv.add(f"AB{first}:AB{last}")
    ws.add_data_validation(dv)
    dd = date_dv()
    dd.add(f"Z{first}:AA{last}")
    dd.add(f"AE{first}:AE{last}")
    ws.add_data_validation(dd)

    # 열 너비 / 틀 고정 / 필터 / 숨김
    widths = {"A": 5, "B": 8, "C": 7, "X": 10, "Y": 34, "Z": 11, "AA": 11, "AB": 10, "AC": 11, "AD": 9, "AE": 11}
    for col in CHECK_COLS:
        widths[col] = 10
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    for col in (H_BAD, H_REP, H_UNC, H_APP, H_ISS, H_FAN, H_CARD, H_START, H_DONE, H_TXT, H_TXT2, H_FUNC, H_FBAD):
        ws.column_dimensions[col].hidden = True
    ws.freeze_panes = f"D{first}"
    ws.auto_filter.ref = f"A5:AE{last}"
    setup_print(ws, f"A1:AE{last}", "4:5")


for f in FLOORS:
    build_floor(ws_floor[f], f)


# ─────────────────────────────────────────────────────────────
# 6. DB (숨김) — 전 층 객실을 한 줄씩 이어 붙여 대장 시트가 참조
# ─────────────────────────────────────────────────────────────
def build_db(ws):
    heads = ["순번", "층", "객실번호", "객실타입", "불량건수", "보수필요건수", "환풍기이상", "카드키이상", "조치대상",
             "환풍기순번", "카드키순번", "조치순번", "환풍기 작동", "환풍기 흡입력", "환풍기 소음", "카드키·전원",
             "전등 작동", "종합판정", "불량 및 특이사항", "보수 요청일", "조치 완료일", "재점검 결과", "조치 상태",
             "점검자", "점검일", "문제 항목", "환풍기불량", "환풍기미점검"]
    put(ws, "A1", "내부 계산용 시트 — 층별 점검표 입력값을 한 줄씩 모아 대장 시트에 공급합니다. 수정·삭제하지 마세요.",
        F(11, True, "C00000"))
    for i, h in enumerate(heads, 1):
        put(ws, f"{ws.cell(5, i).coordinate}", h, F(9, True), "EDEDED", CENTER, BORDER)
    r = DB_FIRST
    seq = 0
    for f in FLOORS:
        info = INFO[f]
        sh = q(info["sheet"])
        for k in range(info["n"]):
            fr = info["first"] + k
            seq += 1
            ref = lambda col: f"{sh}!{col}{fr}"
            blank = lambda col: f'=IF({ref(col)}="","",{ref(col)})'
            row = {
                "A": seq, "B": f"={ref('A')}", "C": f"={ref('B')}", "D": f"={ref('C')}",
                "E": f"={ref(H_BAD)}", "F": f"={ref(H_REP)}", "G": f"={ref(H_FAN)}", "H": f"={ref(H_CARD)}",
                "I": f"={ref(H_ISS)}",
                "J": f'=IF(G{r}=1,COUNTIF(G${DB_FIRST}:G{r},1),"")',
                "K": f'=IF(H{r}=1,COUNTIF(H${DB_FIRST}:H{r},1),"")',
                "L": f'=IF(I{r}=1,COUNTIF(I${DB_FIRST}:I{r},1),"")',
                "M": blank("Q"), "N": blank("R"), "O": blank("S"), "P": blank("D"), "Q": blank("E"),
                "R": blank("X"), "S": blank("Y"), "T": blank("Z"), "U": blank("AA"), "V": blank("AB"),
                "W": blank("AC"), "X": blank("AD"), "Y": blank("AE"), "Z": blank(H_TXT2),
                "AA": f"={ref(H_FBAD)}", "AB": f"={ref(H_FUNC)}",
            }
            for col, v in row.items():
                ws[f"{col}{r}"] = v
                ws[f"{col}{r}"].font = F(9)
            for col in ("T", "U", "Y"):
                ws[f"{col}{r}"].number_format = "yyyy-mm-dd"
            r += 1
    assert r - 1 == DB_LAST
    ws.sheet_state = "hidden"


build_db(ws_db)
DBR = lambda col: f"DB!${col}${DB_FIRST}:${col}${DB_LAST}"


# ─────────────────────────────────────────────────────────────
# 7. 대장류 공통 빌더 (③ 환풍기 / ④ 보수관리 / ⑥ 카드키)
# ─────────────────────────────────────────────────────────────
def build_ledger(ws, title, tab, cap, key_col, kpis, cols, note, extra=None, fan_cols=(), note_last=None):
    """cols: [(헤더, 폭, DB열 or None, 종류('t','d','n'), 정렬)] — 첫 열은 순번(자동)."""
    ws.sheet_properties.tabColor = tab
    ws.sheet_view.zoomScale = 90
    ncol = len(cols)
    lastc = ws.cell(1, ncol).column_letter
    first, last = 6, 5 + cap
    put(ws, "A1", title, F(16, True))
    ws.row_dimensions[1].height = 28
    ws.merge_cells("A2:C3")
    put(ws, "A2", "집계 현황\n(자동 계산)", F(10, True), NAVY2, CENTER, BORDER)
    for r in (2, 3):
        for c in "ABC":
            ws[f"{c}{r}"].border = BORDER
    ws.row_dimensions[2].height = 30
    ws.row_dimensions[3].height = 24
    for idx, (col, lab, fm, nf) in enumerate(kpis):
        put(ws, f"{col}2", lab, F(9, True), NAVY2, CENTER, BORDER)
        put(ws, f"{col}3", fm, F(12, True), None, CENTER, BORDER, nf)
    # 4행: 안내 / 초과 경고
    ws.merge_cells(f"A4:{note_last or lastc}4")
    ws.row_dimensions[4].height = 30
    put(ws, "A4", f'=IF($D$3>{cap},"※ 표시 한도({cap}건)를 초과했습니다. 초과분은 숨김 DB 시트에서 확인하세요.",{s(note)})',
        F(9, False, "595959", True), None, LEFT)
    ws.conditional_formatting.add("A4", FormulaRule(formula=[f"$D$3>{cap}"], font=Font(color="C00000", bold=True)))
    if extra:
        extra(ws)
    for i, (h, w, dbcol, kind, al) in enumerate(cols, 1):
        col = ws.cell(5, i).column_letter
        fan = col in fan_cols
        put(ws, f"{col}5", h, F(10, True, "FFFFFF"), AMB_HDR if fan else NAVY, CENTER, BORDER)
        ws.column_dimensions[col].width = w
    ws.row_dimensions[5].height = 36
    for r in range(first, last + 1):
        ws.row_dimensions[r].height = 21
        put(ws, f"A{r}", f'=IF(ROWS(A${first}:A{r})<=$D$3,ROWS(A${first}:A{r}),"")', F(10), None, CENTER)
        for i, (h, w, dbcol, kind, al) in enumerate(cols[1:], 2):
            col = ws.cell(5, i).column_letter
            if dbcol is None:
                continue
            fm = f'=IF($A{r}="","",INDEX({DBR(dbcol)},MATCH($A{r},{DBR(key_col)},0)))'
            put(ws, f"{col}{r}", fm, F(10, col in fan_cols or h in ("객실번호",)),
                None, LEFT if al == "l" else CENTER, None, "yyyy-mm-dd" if kind == "d" else None)
    return first, last, lastc


def finish_ledger(ws, first, last, lastc, status_cols, action_col, area_last=None):
    for c in status_cols:
        add_status_cf(ws, f"{c}{first}:{c}{last}", ST, border=True)
    add_status_cf(ws, f"{action_col}{first}:{action_col}{last}", ACTION_ST, border=True)
    # 데이터가 있는 행에만 테두리(빈 행은 투명) — 판정 규칙 뒤에 추가
    ws.conditional_formatting.add(f"A{first}:{lastc}{last}", FormulaRule(
        formula=[f'$A{first}<>""'], border=Border(left=thin, right=thin, top=thin, bottom=thin)))
    ws.freeze_panes = f"D{first}"
    ws.auto_filter.ref = f"A5:{lastc}{last}"
    setup_print(ws, f"A1:{lastc}{last}", "5:5")


# ③ 환풍기 집중관리대장 --------------------------------------------------
fan_kpis = [
    ("D", "환풍기 이상\n객실(합계)", f"=SUM({DBR('G')})", "0"),
    ("E", "불량(●)\n객실", f"=SUM({DBR('AA')})", "0"),
    ("F", "보수 필요\n객실", f"=COUNTIFS({DBR('G')},1,{DBR('AA')},0)", "0"),
    ("G", "환풍기 미점검\n객실", f"=SUM({DBR('AB')})", "0"),
    ("I", "조치 완료", f'=COUNTIFS({DBR("G")},1,{DBR("W")},{s("조치 완료")})', "0"),
    ("J", "미조치", "=D3-I3", "0"),
    ("K", "조치 완료율", '=IF(D3=0,"-",I3/D3)', "0.0%"),
]
fan_cols_def = [
    ("순번", 6, None, "n", "c"), ("층", 6, "B", "t", "c"), ("객실번호", 10, "C", "t", "c"), ("객실타입", 9, "D", "t", "c"),
    ("환풍기\n작동", 10, "M", "t", "c"), ("환풍기\n흡입력", 10, "N", "t", "c"), ("환풍기\n소음·진동", 11, "O", "t", "c"),
    ("불량 및 특이사항", 40, "S", "t", "l"), ("보수 요청일", 12, "T", "d", "c"), ("조치 완료일", 12, "U", "d", "c"),
    ("재점검 결과", 11, "V", "t", "c"), ("조치 상태", 12, "W", "t", "c"), ("점검자", 10, "X", "t", "c"),
    ("점검일", 12, "Y", "d", "c"),
]
fr_, lr_, lc_ = build_ledger(
    ws_fan, "③ 환풍기 불량 집중관리대장 (★최우선 점검 항목)", "C55A11", TOTAL, "J", fan_kpis, fan_cols_def,
    "※ 환풍기 작동·흡입력·소음 중 '불량' 또는 '보수 필요'가 있는 객실을 ② 층별 점검표에서 자동 집계합니다. 입력·수정은 ② 층별 점검표에서 하세요.",
    fan_cols=("E", "F", "G"))
finish_ledger(ws_fan, fr_, lr_, lc_, ["E", "F", "G", "K"], "L")

# ④ 보수 요청 및 조치 관리대장 --------------------------------------------
rep_kpis = [
    ("D", "조치 대상\n객실", f"=SUM({DBR('I')})", "0"),
    ("F", "조치 완료", f'=COUNTIF({DBR("W")},{s("조치 완료")})', "0"),
    ("H", "요청 필요\n(미통보)", f'=COUNTIF({DBR("W")},{s("요청 필요")})', "0"),
    ("I", "미조치\n(요청 후)", f'=COUNTIF({DBR("W")},{s("미조치")})', "0"),
    ("J", "재점검\n필요", f'=COUNTIF({DBR("W")},{s("재점검 필요")})', "0"),
    ("K", "미조치 합계", "=D3-F3", "0"),
    ("L", "보수 완료율", '=IF(D3=0,"-",F3/D3)', "0.0%"),
]
rep_cols = [
    ("순번", 6, None, "n", "c"), ("층", 6, "B", "t", "c"), ("객실번호", 10, "C", "t", "c"), ("객실타입", 9, "D", "t", "c"),
    ("불량·보수 필요 항목 (자동)", 44, "Z", "t", "l"), ("종합 판정", 11, "R", "t", "c"),
    ("불량 및 특이사항", 36, "S", "t", "l"), ("보수 요청일", 12, "T", "d", "c"), ("조치 완료일", 12, "U", "d", "c"),
    ("재점검 결과", 11, "V", "t", "c"), ("조치 상태", 12, "W", "t", "c"), ("경과일", 8, None, "n", "c"),
    ("점검자", 10, "X", "t", "c"), ("점검일", 12, "Y", "d", "c"),
]
fr2, lr2, lc2 = build_ledger(
    ws_rep, "④ 시설 보수 요청 및 조치 관리대장", "2F5597", TOTAL, "L", rep_kpis, rep_cols,
    "※ 불량·보수 필요 항목이 있거나 보수 요청일이 입력된 객실을 ② 층별 점검표에서 자동 집계합니다. 입력·수정은 ② 층별 점검표에서 하세요.")
for r in range(fr2, lr2 + 1):  # 경과일 (요청일~조치완료일, 미완료는 오늘까지)
    put(ws_rep, f"L{r}", f'=IF($A{r}="","",IF(H{r}="","",IF(I{r}<>"",MAX(0,I{r}-H{r}),MAX(0,TODAY()-H{r}))))', F(10), None, CENTER, None, "0")
finish_ledger(ws_rep, fr2, lr2, lc2, ["F", "J"], "K")

# ⑥ 카드키 점멸 통보 --------------------------------------------------------
card_kpis = [("D", "카드키 점멸\n객실(합계)", f"=SUM({DBR('H')})", "0")]
for k, fl in enumerate(FLOORS):
    card_kpis.append((chr(ord("E") + k), f"{fl} 점멸", f"=COUNTIFS({DBR('B')},{s(fl)},{DBR('H')},1)", "0"))
card_kpis.append(("L", "미조치", f'=D3-COUNTIFS({DBR("H")},1,{DBR("W")},{s("조치 완료")})', "0"))
card_cols = [
    ("순번", 6, None, "n", "c"), ("층", 6, "B", "t", "c"), ("객실번호", 10, "C", "t", "c"), ("객실타입", 9, "D", "t", "c"),
    ("카드키 투입 시\n전원·점멸", 14, "P", "t", "c"), ("전등 작동", 11, "Q", "t", "c"),
    ("시설팀 통보일\n(=보수 요청일)", 14, "T", "d", "c"),
    ("조치 완료일", 12, "U", "d", "c"), ("재점검 결과", 11, "V", "t", "c"), ("조치 상태", 12, "W", "t", "c"),
    ("점검자", 10, "X", "t", "c"), ("점검일", 12, "Y", "d", "c"), ("불량 및 특이사항", 40, "S", "t", "l"),
]


def card_extra(ws):
    put(ws, "J4", "통보일", F(9, True), NAVY2, CENTER, BORDER)
    put(ws, "K4", None, F(10), INPUT_FILL, CENTER, BORDER, "yyyy-mm-dd")
    put(ws, "L4", "통보자", F(9, True), NAVY2, CENTER, BORDER)
    put(ws, "M4", None, F(10), INPUT_FILL, LEFT, BORDER)
    cm = Comment("시설팀에 이 목록을 전달한 날짜(통보일)와 통보자를 직접 입력하는 칸입니다.", "객실팀")
    cm.width, cm.height = 220, 60
    ws["J4"].comment = cm


fr3, lr3, lc3 = build_ledger(
    ws_card, "⑥ 카드키 점멸 객실 — 시설팀 통보 목록", "7030A0", 60, "K", card_kpis, card_cols,
    "※ 카드키를 댔을 때 전등이 깜박이는 객실(② 층별 점검표 '카드키 및 전원·점멸'이 불량/보수 필요)을 자동 집계합니다. 층별 객실 수는 위 9F~16F 칸에서 확인.",
    extra=card_extra, note_last="I")
finish_ledger(ws_card, fr3, lr3, lc3, ["E", "F", "I"], "J")


# ─────────────────────────────────────────────────────────────
# 8. ① 대시보드
# ─────────────────────────────────────────────────────────────
def build_dash(ws):
    ws.sheet_properties.tabColor = NAVY
    ws.sheet_view.zoomScale = 90
    ws.sheet_view.showGridLines = False
    put(ws, "A1", "센트럴세븐호텔 객실 시설 전수점검 현황", F(18, True))
    ws.row_dimensions[1].height = 32
    put(ws, "A2", "점검 기준일", F(10, True), NAVY2, CENTER, BORDER)
    put(ws, "B2", None, F(10), INPUT_FILL, CENTER, BORDER, "yyyy-mm-dd")
    put(ws, "C2", "작성자", F(10, True), NAVY2, CENTER, BORDER)
    put(ws, "D2", None, F(10), INPUT_FILL, CENTER, BORDER)
    ws.merge_cells("E2:N2")
    put(ws, "E2", "※ 노란색 칸만 직접 입력합니다. 모든 수치는 ② 층별 점검표 입력값에서 자동 계산됩니다.",
        F(9, False, "595959", True), None, LEFT)
    dd = date_dv()
    dd.add("B2")
    ws.add_data_validation(dd)

    # 층별 현황 표
    put(ws, "A4", "■ 층별 점검 현황", F(12, True))
    heads = ["층", "객실수", "점검 착수\n객실", "점검 완료\n객실", "점검률", "불량\n객실", "불량률",
             "보수 필요\n객실", "조치 대상\n객실", "조치 완료\n객실", "미조치\n객실", "보수\n완료율",
             "★환풍기\n이상 객실", "카드키\n점멸 객실"]
    for i, h in enumerate(heads, 1):
        c = ws.cell(5, i)
        fan = i == 13
        put(ws, c.coordinate, h, F(10, True, "FFFFFF"), AMB_HDR if fan else NAVY, CENTER, BORDER)
    ws.row_dimensions[5].height = 38
    # 층 시트 KPI 셀 → 대시보드 열 (floor KPI: D..P)
    src = {"B": "D", "C": "E", "D": "F", "E": "G", "F": "H", "G": "I", "H": "J", "I": "K", "J": "L", "K": "M",
           "L": "N", "M": "O", "N": "P"}
    nf = {"E": "0.0%", "G": "0.0%", "L": "0.0%"}
    r0 = 7
    for k, fl in enumerate(FLOORS):
        r = r0 + k
        sh = q(INFO[fl]["sheet"])
        put(ws, f"A{r}", fl, F(11, True, "0563C1"), None, CENTER, BORDER)
        ws[f"A{r}"].hyperlink = Hyperlink(ref=f"A{r}", location=f"{sh}!A1", tooltip=f"{fl} 점검표로 이동")
        for dc, sc in src.items():
            put(ws, f"{dc}{r}", f"={sh}!{sc}3", F(10, dc == "M"), None, CENTER, BORDER, nf.get(dc))
    rl = r0 + len(FLOORS) - 1
    put(ws, "A6", "전체", F(11, True), "F2F2F2", CENTER, BORDER)
    for dc in src:
        if dc in ("B", "C", "D", "F", "H", "I", "J", "K", "M", "N"):
            fm = f"=SUM({dc}{r0}:{dc}{rl})"
        elif dc == "E":
            fm = "=IF(B6=0,0,D6/B6)"
        elif dc == "G":
            fm = "=IF(C6=0,0,F6/C6)"
        else:  # L 보수 완료율
            fm = '=IF(I6=0,"-",J6/I6)'
        put(ws, f"{dc}6", fm, F(11, True), "F2F2F2", CENTER, BORDER, nf.get(dc))
    for ci in range(1, 15):
        ws.row_dimensions[6].height = 24
    for r in range(r0, rl + 1):
        ws.row_dimensions[r].height = 21
    ws.conditional_formatting.add(f"F6:F{rl}", CellIsRule(operator="greaterThan", formula=["0"], font=Font(color="C00000", bold=True)))
    ws.conditional_formatting.add(f"K6:K{rl}", CellIsRule(operator="greaterThan", formula=["0"], font=Font(color="C00000", bold=True)))
    ws.conditional_formatting.add(f"M6:N{rl}", CellIsRule(operator="greaterThan", formula=["0"], font=Font(color="C00000", bold=True)))
    put(ws, f"A{rl + 1}",
        "점검률 = 점검 완료 객실 ÷ 객실수  |  불량률 = 불량 객실 ÷ 점검 착수 객실  |  보수 완료율 = 조치 완료 객실 ÷ 조치 대상 객실  (층 이름을 누르면 해당 점검표로 이동)",
        F(9, False, "595959", True))

    # 항목별 현황
    t0 = rl + 3
    put(ws, f"A{t0}", "■ 항목별 점검 현황 (전 층 합계)", F(12, True))
    ih = ["점검 항목", "정상", "불량", "보수 필요", "미점검", "해당 없음", "합계", "이상률"]
    for i, h in enumerate(ih, 1):
        put(ws, ws.cell(t0 + 1, i).coordinate, h, F(10, True, "FFFFFF"), NAVY, CENTER, BORDER)
    ws.row_dimensions[t0 + 1].height = 32
    for k, ck in enumerate(CHECKS):
        r = t0 + 2 + k
        col, name = ck[0], ck[2]
        fan = col in FAN_COLS
        put(ws, f"A{r}", name, F(10, True if fan else False), AMB_LT if fan else None, LEFT, BORDER)
        for i, stt in enumerate(["정상", "불량", "보수 필요", "미점검", "해당 없음"], 2):
            fm = "=" + "+".join(
                f"COUNTIF({q(INFO[fl]['sheet'])}!${col}${INFO[fl]['first']}:${col}${INFO[fl]['last']},{s(stt)})"
                for fl in FLOORS)
            put(ws, ws.cell(r, i).coordinate, fm, F(10, fan), AMB_LT if fan else None, CENTER, BORDER)
        put(ws, f"G{r}", f"=SUM(B{r}:F{r})", F(10, fan), AMB_LT if fan else None, CENTER, BORDER)
        put(ws, f"H{r}", f'=IF(B{r}+C{r}+D{r}=0,"-",(C{r}+D{r})/(B{r}+C{r}+D{r}))', F(10, fan),
            AMB_LT if fan else None, CENTER, BORDER, "0.0%")
        ws.row_dimensions[r].height = 20
    ie = t0 + 1 + len(CHECKS)
    ws.conditional_formatting.add(f"C{t0 + 2}:C{ie}", CellIsRule(operator="greaterThan", formula=["0"], font=Font(color="C00000", bold=True)))
    ws.conditional_formatting.add(f"D{t0 + 2}:D{ie}", CellIsRule(operator="greaterThan", formula=["0"], font=Font(color="C55A11", bold=True)))
    put(ws, f"A{ie + 1}", "이상률 = (불량 + 보수 필요) ÷ 점검된 건수(정상 + 불량 + 보수 필요). 미점검·해당 없음은 제외.", F(9, False, "595959", True))
    # 범례
    lg = ie + 3
    put(ws, f"A{lg}", "범례", F(10, True))
    for k, st_ in enumerate(STATES):
        bg, fg = ST[st_]
        put(ws, ws.cell(lg, 2 + k).coordinate, st_, F(10, True, fg), bg, CENTER, BORDER)
    put(ws, f"G{lg}", "★ 환풍기 항목은 굵은 글씨·주황 헤더로 별도 표시", F(9, False, "C55A11", True))
    widths = [22, 11, 11, 11, 10, 10, 10, 11, 11, 11, 10, 10, 12, 12]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = w
    ws.freeze_panes = "A6"
    setup_print(ws, f"A1:N{lg}", one_page=True)


build_dash(ws_dash)


# ─────────────────────────────────────────────────────────────
# 9. ⑤ 현장 점검용 (인쇄)
# ─────────────────────────────────────────────────────────────
def build_print(ws):
    ws.sheet_properties.tabColor = "548235"
    ws.sheet_view.zoomScale = 85
    short = {
        "D": "카드키\n전원·점멸\n(점멸 시 ×)", "E": "전등\n작동", "F": "전등\n겉면\n파손", "G": "전등\n색상\n일치",
        "H": "테이블", "I": "의자", "J": "소파\n헤짐\n(D2A:개수)", "K": "냉장고", "L": "금고",
        "M": "드라이기\n작동", "N": "드라이기\n날카로움\n·전선", "O": "화장실\n유리", "P": "샤워기\n헤드",
        "Q": "환풍기\n작동", "R": "환풍기\n흡입력\n(휴지)", "S": "환풍기\n소음·\n진동", "T": "욕조\nD2A·DBA",
        "U": "욕실커튼\nD2A", "V": "커튼봉\nDBA", "W": "마스터\n스위치\nD2A",
    }
    lastc = "Y"
    ws.merge_cells(f"A1:{lastc}1")
    put(ws, "A1", "센트럴세븐호텔 객실 시설 전수점검 체크리스트 (현장용)", F(16, True), None, CENTER)
    ws.row_dimensions[1].height = 28
    ws.merge_cells(f"A2:{lastc}2")
    put(ws, "A2", "점검일 : 20      년       월       일          점검자 : ____________________          "
                  "확인자(객실팀장) : ____________________          시설팀 인계 : ____________________",
        F(11, True), None, LEFT)
    ws.row_dimensions[2].height = 24
    ws.merge_cells(f"A3:{lastc}3")
    put(ws, "A3", "기록 방법 :  ○ 정상    △ 보수 필요    × 불량    ( 회색 '-' 칸 = 해당 없음 )    "
                  "※ 카드키를 댔을 때 전등이 깜박이면 카드키 칸에 × 표시 후 시설팀 통보",
        F(10, True), "F2F2F2", LEFT, BORDER)
    ws.merge_cells(f"A4:{lastc}4")
    put(ws, "A4",
        f'="★ 환풍기 : 작동 소리만 확인하지 말고 환풍구에 휴지를 대어 실제 흡입 여부까지 확인 / 기준 전등색 — 일반 객실: "'
        f'&IF({STD_GEN_CELL}="","(미지정)",{STD_GEN_CELL})&" , D2A: "&IF({STD_D2A_CELL}="","(미지정)",{STD_D2A_CELL})',
        F(10, True, AMB_HDR), AMB_LT, LEFT, BORDER)
    for r in (3, 4):
        ws.row_dimensions[r].height = 22
    # 그룹/컬럼 헤더 (5,6행)
    groups = [("A", "C", "객실", NAVY), ("D", "G", "전기·조명", NAVY), ("H", "J", "가구·집기", NAVY),
              ("K", "N", "가전·금고·안전", NAVY), ("O", "P", "욕실", NAVY),
              ("Q", "S", "★ 환풍기 (최우선)", AMB_HDR), ("T", "W", "객실타입별 추가", "595959"),
              ("X", "X", "기록", NAVY), ("Y", "Y", "확인", NAVY)]
    for a, b, txt, colr in groups:
        if a != b:
            ws.merge_cells(f"{a}5:{b}5")
        put(ws, f"{a}5", txt, F(10, True, "FFFFFF"), colr, CENTER)
        for ci in range(ws[f"{a}5"].column, ws[f"{b}5"].column + 1):
            ws.cell(5, ci).fill = FILL(colr)
            ws.cell(5, ci).border = BORDER
    ws.row_dimensions[5].height = 20
    heads = {"A": "층", "B": "객실\n번호", "C": "타입", "X": "불량 및 특이사항 (현장 기록)", "Y": "점검자\n서명"}
    heads.update(short)
    for col, txt in heads.items():
        put(ws, f"{col}6", txt, F(9, True, "FFFFFF"), AMB_HDR if col in FAN_COLS else NAVY, CENTER, BORDER)
    ws.row_dimensions[6].height = 52
    widths = {"A": 5, "B": 8, "C": 7, "X": 34, "Y": 9}
    for col in CHECK_COLS:
        widths[col] = 9
    for col, w in widths.items():
        ws.column_dimensions[col].width = w

    r = 7
    breaks = []
    gray = FILL("D9D9D9")
    for fl in FLOORS:
        ws.merge_cells(f"A{r}:{lastc}{r}")
        put(ws, f"A{r}", f"▶ {fl}    ( {len(ROOMS[fl])}실 )", F(12, True), "BDD7EE", LEFT, BORDER)
        for ci in range(1, 26):
            ws.cell(r, ci).border = BORDER
            ws.cell(r, ci).fill = FILL("BDD7EE")
        ws.row_dimensions[r].height = 22
        if fl != FLOORS[0]:
            breaks.append(r - 1)
        r += 1
        for room, typ in ROOMS[fl]:
            ws.row_dimensions[r].height = 25
            put(ws, f"A{r}", fl, F(10), None, CENTER, BORDER)
            put(ws, f"B{r}", room, F(12, True), None, CENTER, BORDER, "@")
            sp = typ in ("D2A", "DBA")
            put(ws, f"C{r}", typ, F(10, sp, "C00000" if sp else "000000"), "FCE4D6" if sp else None, CENTER, BORDER)
            for col in CHECK_COLS:
                fan = col in FAN_COLS
                if applicable(col, typ):
                    c = put(ws, f"{col}{r}", None, F(14, True), AMB_LT if fan else None, CENTER, BORDER)
                else:
                    c = put(ws, f"{col}{r}", "-", F(10, False, "7F7F7F"), None, CENTER, BORDER)
                    c.fill = gray
                if fan:
                    sl = Side(style="medium", color=AMB_BORDER) if col == "Q" else thin
                    sr = Side(style="medium", color=AMB_BORDER) if col == "S" else thin
                    c.border = Border(left=sl, right=sr, top=thin, bottom=thin)
            hint = {"D2A": "※ D2A 전용: 욕실커튼·소파 개수·욕조·마스터스위치·전등색(별도 기준)",
                    "DBA": "※ DBA 전용: 욕조·커튼봉"}.get(typ)
            put(ws, f"X{r}", hint, F(8, False, "7F7F7F", True), None, LEFT, BORDER)
            put(ws, f"Y{r}", None, F(10), None, CENTER, BORDER)
            r += 1
    last = r - 1
    for b in breaks:
        ws.row_breaks.append(Break(id=b))
    ws.freeze_panes = "D7"
    setup_print(ws, f"A1:{lastc}{last}", "1:6")


build_print(ws_prt)


# ─────────────────────────────────────────────────────────────
# 10. 점검기준·범례
# ─────────────────────────────────────────────────────────────
def build_std(ws):
    ws.sheet_properties.tabColor = "7F7F7F"
    ws.sheet_view.showGridLines = False
    for col, w in zip("ABCD", (18, 22, 78, 34)):
        ws.column_dimensions[col].width = w
    put(ws, "A1", "점검 기준 및 범례", F(16, True))
    ws.row_dimensions[1].height = 28
    # 1. 판정 기준
    put(ws, "A3", "1. 판정 기준 (드롭다운 선택값)", F(12, True))
    for i, h in enumerate(["판정", "색상", "적용 기준"], 1):
        put(ws, ws.cell(4, i).coordinate, h, F(10, True, "FFFFFF"), NAVY, CENTER, BORDER)
    defs = {
        "정상": "기능·외관 모두 이상 없음.",
        "불량": "고장·파손·안전 위험 등 즉시 조치가 필요한 상태 (예: 환풍기 흡입 안 됨, 카드키 투입 시 전등 점멸, 유리·전등 파손, 드라이기 날카로운 부분).",
        "보수 필요": "사용은 가능하나 정비·교체가 필요한 상태 (예: 소파 헤짐·변색, 물때, 약한 소음, 전등 색상 불일치).",
        "미점검": "아직 점검하지 않음 (초기값). 점검 완료 판정에서 제외되어 점검률에 반영되지 않습니다.",
        "해당 없음": "해당 객실 타입에 없는 항목 (예: 일반 객실의 욕조·커튼봉). 집계에서 제외됩니다.",
    }
    for k, st_ in enumerate(STATES):
        r = 5 + k
        bg, fg = ST[st_]
        put(ws, f"A{r}", st_, F(10, True), None, CENTER, BORDER)
        put(ws, f"B{r}", st_, F(10, True, fg), bg, CENTER, BORDER)
        put(ws, f"C{r}", defs[st_], F(10), None, LEFT, BORDER)
        ws.row_dimensions[r].height = 32
    # 2. 항목별 점검 방법
    put(ws, "A11", "2. 항목별 점검 방법 · 판정 기준", F(12, True))
    for i, h in enumerate(["구분", "점검 항목", "점검 방법 · 판정 기준", "적용 객실"], 1):
        put(ws, ws.cell(12, i).coordinate, h, F(10, True, "FFFFFF"), NAVY, CENTER, BORDER)
    grp = {"D": "전기·조명", "E": "전기·조명", "F": "전기·조명", "G": "전기·조명", "H": "가구·집기", "I": "가구·집기",
           "J": "가구·집기", "K": "가전·금고·안전", "L": "가전·금고·안전", "M": "가전·금고·안전", "N": "가전·금고·안전",
           "O": "욕실", "P": "욕실", "Q": "★ 환풍기", "R": "★ 환풍기", "S": "★ 환풍기", "T": "타입별 추가",
           "U": "타입별 추가", "V": "타입별 추가", "W": "타입별 추가"}
    for k, ck in enumerate(CHECKS):
        r = 13 + k
        fan = ck[0] in FAN_COLS
        fl_ = AMB_LT if fan else None
        put(ws, f"A{r}", grp[ck[0]], F(10, fan), fl_, CENTER, BORDER)
        put(ws, f"B{r}", ck[2], F(10, True), fl_, LEFT, BORDER)
        put(ws, f"C{r}", ck[3], F(10, fan), fl_, LEFT, BORDER)
        put(ws, f"D{r}", ck[4], F(10, fan), fl_, LEFT, BORDER)
        ws.row_dimensions[r].height = 44 if "\n" in ck[3] or len(ck[3]) > 70 else 22
    # 3. 타입별
    put(ws, "A34", "3. 객실 타입별 점검 구분 (PMS 객실상황표 기준)", F(12, True))
    for i, h in enumerate(["객실타입", "객실 수", "점검 구분", "비고"], 1):
        put(ws, ws.cell(35, i).coordinate, h, F(10, True, "FFFFFF"), NAVY, CENTER, BORDER)
    types = [
        ("TWC", "일반형 — 공통 항목 + 소파 색상·헤짐 점검", ""),
        ("DBC", "일반형 — 공통 항목 + 소파 색상·헤짐 점검", ""),
        ("DBB", "일반형 — 공통 항목 + 소파 색상·헤짐 점검", ""),
        ("SPF", "일반형 — 공통 항목 + 소파 색상·헤짐 점검", ""),
        ("STP", "일반형 — 공통 항목 + 소파 색상·헤짐 점검", ""),
        ("DSA", "일반형 — 공통 항목 + 소파 색상·헤짐 점검", ""),
        ("D2A", "공통 항목 + 화장실 커튼 · 소파 개수/상태 · 욕조 · 마스터 스위치 위치 · 전등 색상(별도 기준)", "9F 0901 등 — 전등 색상이 일반 객실과 다름"),
        ("DBA", "공통 항목 + 소파 + 욕조 · 커튼봉", "소파 점검 적용 여부는 현장 확인 후 '해당 없음'으로 변경 가능"),
    ]
    for k, (t, desc, memo) in enumerate(types):
        r = 36 + k
        put(ws, f"A{r}", t, F(10, True, "C00000" if t in ("D2A", "DBA") else "000000"), None, CENTER, BORDER)
        fm = "=" + "+".join(f"COUNTIF({q(INFO[fl]['sheet'])}!$C${INFO[fl]['first']}:$C${INFO[fl]['last']},$A{r})" for fl in FLOORS)
        put(ws, f"B{r}", fm, F(10), None, CENTER, BORDER, "0")
        put(ws, f"C{r}", desc, F(10), None, LEFT, BORDER)
        put(ws, f"D{r}", memo, F(10), None, LEFT, BORDER)
        ws.row_dimensions[r].height = 30 if len(desc) > 60 or len(memo) > 20 else 20
    put(ws, "A44", "합계", F(10, True), "F2F2F2", CENTER, BORDER)
    put(ws, "B44", "=SUM(B36:B43)", F(10, True), "F2F2F2", CENTER, BORDER, "0")
    put(ws, "C44", f'=IF(B44={TOTAL},"객실 리스트와 일치 ({TOTAL}실)","※ 객실 수 불일치 — 확인 필요")', F(10, True), "F2F2F2", LEFT, BORDER)
    put(ws, "D44", None, F(10), "F2F2F2", LEFT, BORDER)
    # 4. 기준 전등색
    put(ws, "A46", "4. 기준 전등 색상 (현장 확정 후 선택 — ⑤ 인쇄용 체크리스트 상단에 자동 표시)", F(12, True))
    put(ws, "A47", "구분", F(10, True, "FFFFFF"), NAVY, CENTER, BORDER)
    put(ws, "B47", "객실", F(10, True, "FFFFFF"), NAVY, CENTER, BORDER)
    put(ws, "C47", "기준 색상 (선택)", F(10, True, "FFFFFF"), NAVY, CENTER, BORDER)
    put(ws, "A48", "일반 객실", F(10, True), None, CENTER, BORDER)
    put(ws, "B48", "D2A 제외 전 객실", F(10), None, CENTER, BORDER)
    put(ws, "A49", "D2A 객실", F(10, True), None, CENTER, BORDER)
    put(ws, "B49", "D2A 타입", F(10), None, CENTER, BORDER)
    for r in (48, 49):
        put(ws, f"C{r}", None, F(11, True), INPUT_FILL, LEFT, BORDER)
    dv = DataValidation(type="list", formula1=s("주광색,전구색,혼합(확인 필요)"), allow_blank=True)
    dv.add("C48:C49")
    ws.add_data_validation(dv)
    # 5. 산식
    put(ws, "A51", "5. 자동 집계 산식", F(12, True))
    formulas = [
        ("점검 완료 객실", "해당 객실의 모든 적용 항목이 '미점검'이 아닌 객실 (해당 없음 제외). 단, 환풍기 작동이 '불량'이면 흡입력·소음은 측정할 수 없으므로 비워 두어도 완료로 봅니다."),
        ("점검률", "점검 완료 객실 ÷ 객실 수."),
        ("불량 객실 / 불량률", "불량 항목이 1개 이상인 객실 / 불량 객실 ÷ 점검 착수 객실(1개 항목이라도 점검된 객실)."),
        ("조치 대상 객실", "불량·보수 필요 항목이 있거나 '보수 요청일'이 입력된 객실 (조치 후 항목을 정상으로 바꿔도 이력 유지)."),
        ("조치 상태 (자동)", "요청 필요(요청일 없음) → 미조치(요청일만 있음) → 재점검 필요(조치 완료일 입력, 재점검이 '정상' 아님) → 조치 완료(재점검 '정상')."),
        ("보수 완료율 / 미조치 객실", "조치 완료 객실 ÷ 조치 대상 객실 / 조치 대상 − 조치 완료."),
    ]
    for k, (a, b) in enumerate(formulas):
        r = 52 + k
        put(ws, f"A{r}", a, F(10, True), None, LEFT, BORDER)
        ws.merge_cells(f"B{r}:D{r}")
        put(ws, f"B{r}", b, F(10), None, LEFT, BORDER)
        for c in "CD":
            ws[f"{c}{r}"].border = BORDER
        ws.row_dimensions[r].height = 22
    # 6. 입력 방법
    put(ws, "A59", "6. 입력 방법 (노란색 칸만 직접 입력)", F(12, True))
    for i, h in enumerate(["입력 칸", "입력 방식", "입력 예 (형식 참고용 · 실제 데이터 아님)"], 1):
        put(ws, ws.cell(60, i).coordinate, h, F(10, True, "FFFFFF"), NAVY, CENTER, BORDER)
    ex = [
        ("점검 결과(D~W열)", "드롭다운 선택", "환풍기 흡입력 → 불량"),
        ("불량 및 특이사항", "자유 기재", "휴지가 흡입되지 않음, 풍량 약함 / 카드키 투입 시 전등 3회 점멸"),
        ("보수 요청일", "날짜 (yyyy-mm-dd)", "2026-12-11  (시설팀에 통보한 날)"),
        ("조치 완료일", "날짜 (yyyy-mm-dd)", "2026-12-13  (시설팀이 조치한 날)"),
        ("재점검 결과", "드롭다운 선택", "정상  → 조치 상태가 '조치 완료'로 바뀜"),
        ("점검자 / 점검일", "이름 / 날짜", "홍길동 / 2026-12-11"),
    ]
    for k, (a, b, c) in enumerate(ex):
        r = 61 + k
        put(ws, f"A{r}", a, F(10, True), INPUT_FILL, LEFT, BORDER)
        put(ws, f"B{r}", b, F(10), None, LEFT, BORDER)
        put(ws, f"C{r}", c, F(10, False, "595959", True), None, LEFT, BORDER)
        ws.row_dimensions[r].height = 20
    setup_print(ws, "A1:D66", None)


build_std(ws_std)

wb.active = 0
wb.save(OUT)
print("saved", OUT, "rooms:", TOTAL)
