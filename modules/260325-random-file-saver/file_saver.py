from __future__ import annotations

import os
from typing import List

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

from .lottery_logic import LotteryResult, WinnerRow


def _unique_path(target_path: str) -> str:
    """
    target_path가 이미 존재하면 파일명을 `_1`, `_2` ... 형태로 바꿔가며 중복을 피합니다.
    """

    target_path = os.path.abspath(target_path)
    root, ext = os.path.splitext(target_path)
    if ext.lower() != ".xlsx":
        ext = ".xlsx"
        target_path = root + ext
        root = os.path.splitext(target_path)[0]

    if not os.path.exists(target_path):
        return target_path

    i = 1
    while True:
        candidate = f"{root}_{i}{ext}"
        if not os.path.exists(candidate):
            return candidate
        i += 1


def _default_output_path_from_input(original_excel_path: str, suffix: str = "_result") -> str:
    base, _ext = os.path.splitext(original_excel_path)
    return _unique_path(f"{base}{suffix}.xlsx")


def save_results_xlsx(
    input_excel_path: str,
    rows: List[WinnerRow],
    result: LotteryResult,
    output_path: str | None = None,
) -> str:
    """
    결과를 엑셀(.xlsx)로 저장하고, 생성된 파일 경로를 반환합니다.
    - `output_path`가 주어지면 그 경로/파일명을 기본으로 사용
    - 중복 시 `_1`, `_2` 방식으로 자동 보정
    """

    if output_path is None or str(output_path).strip() == "":
        output_path = _default_output_path_from_input(input_excel_path)
    else:
        output_path = _unique_path(output_path)

    wb = openpyxl.Workbook()

    # 결과 시트
    ws_result = wb.active
    ws_result.title = "결과"

    headers = [
        "원본 No 목록",
        "핸드폰번호",
        "주문자명",
        "생년월일",
        "합산 수량",
        "선택 여부",
    ]
    ws_result.append(headers)

    for r in rows:
        ws_result.append(
            [
                r.original_nos,
                r.phone,
                r.name,
                r.dob,
                r.total_amount,
                "당첨" if r.selected else "미당첨",
            ]
        )

    # 서식
    header_font = Font(bold=True)
    for c in range(1, len(headers) + 1):
        cell = ws_result.cell(row=1, column=c)
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # 당첨/미당첨 시각 구분(선택 여부 컬럼)
    winner_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")  # 연한 초록
    loser_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")  # 연한 빨강
    winner_font = Font(bold=True, color="006100")
    loser_font = Font(bold=True, color="9C0006")

    selection_col_idx = 6
    for i, r in enumerate(rows, start=2):  # 1행 헤더 이후
        sel_cell = ws_result.cell(row=i, column=selection_col_idx)
        sel_cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        if r.selected:
            sel_cell.fill = winner_fill
            sel_cell.font = winner_font
        else:
            sel_cell.fill = loser_fill
            sel_cell.font = loser_font

    # 열 너비(대략적인 UI 품질용)
    col_widths = [24, 14, 12, 12, 8, 8]
    for i, w in enumerate(col_widths, start=1):
        ws_result.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w

    # 요약 시트
    ws_summary = wb.create_sheet("요약")
    summary_font = Font(bold=True)
    summary = [
        ("전체 당첨자 수", result.total_selected_count),
        ("전체 당첨 수량 합", result.total_selected_amount),
        ("목표 추첨 인원수", result.target_max_draw),
        ("목표와의 차이", result.diff),
    ]

    ws_summary.append(["항목", "값"])
    ws_summary["A1"].font = summary_font
    ws_summary["B1"].font = summary_font
    ws_summary["A1"].alignment = Alignment(horizontal="center")
    ws_summary["B1"].alignment = Alignment(horizontal="center")

    for item, value in summary:
        ws_summary.append([item, value])

    ws_summary.column_dimensions["A"].width = 22
    ws_summary.column_dimensions["B"].width = 18

    wb.save(output_path)
    return output_path

