"""
add_aerosol_handover_tabs.py
============================
Safely upgrades D:\\Aerosol\\Alpha Aerosols - Planning & MRP.xlsx by:
1. Preserving all 7 existing sheets, tables, validations, conditional formatting,
   formulas, and portable relative hyperlinks untouched.
2. Adding hidden _Aero_Lists + Defined Names (AERO_CUST, AP_*) for 2-level
   cascading Customer -> Product dropdowns.
3. Updating Monthly_Plan (side-by-side layout modeled on November_Plan.xlsx,
   freeze_panes=A3) and AI_Context (Live Health Check + Month-End Rollover +
   AI Emergency Repair Blueprint).
"""

import datetime
import os
import re
import shutil
from collections import defaultdict
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import FormulaRule

MASTER_PATH = r"D:\Aerosol\Alpha Aerosols - Planning & MRP.xlsx"
BACKUP_PATH = r"D:\Aerosol\backups\Alpha Aerosols - Planning & MRP_backup_20261204.xlsx"

FONT_FAMILY = "Calibri"
NAVY_DARK = "1B2A4A"
STEEL_MED = "2C3E66"
STEEL_LIGHT = "DCE6F1"
ZEBRA_LIGHT = "F8FAFC"
YELLOW_INPUT = "FFF9C4"
AMBER_BORDER = "D97706"
GREY_OFF = "E5E7EB"
AMBER_CO = "FEF3C7"
RED_WARN_BG = "FEE2E2"
RED_WARN_FG = "991B1B"
GREEN_OK_BG = "DCFCE7"
TEAL_BANNER = "0F766E"

THIN_GREY = Side(style="thin", color="CBD5E1")
THIN_AMBER = Side(style="thin", color=AMBER_BORDER)
MED_NAVY = Side(style="medium", color=NAVY_DARK)

BORDER_DATA = Border(left=THIN_GREY, right=THIN_GREY, top=THIN_GREY, bottom=THIN_GREY)
BORDER_INPUT = Border(left=THIN_AMBER, right=THIN_AMBER, top=THIN_AMBER, bottom=THIN_AMBER)
BORDER_TOTAL = Border(top=MED_NAVY, bottom=MED_NAVY, left=THIN_GREY, right=THIN_GREY)

FILL_TITLE = PatternFill("solid", fgColor=NAVY_DARK)
FILL_SUBHEADER = PatternFill("solid", fgColor=STEEL_MED)
FILL_SEC_BANNER = PatternFill("solid", fgColor=TEAL_BANNER)
FILL_KPI_BG = PatternFill("solid", fgColor=STEEL_LIGHT)
FILL_ZEBRA = PatternFill("solid", fgColor=ZEBRA_LIGHT)
FILL_WHITE = PatternFill("solid", fgColor="FFFFFF")
FILL_INPUT = PatternFill("solid", fgColor=YELLOW_INPUT)
FILL_TOTAL = PatternFill("solid", fgColor="E2E8F0")
FILL_OK = PatternFill("solid", fgColor=GREEN_OK_BG)
FILL_WARN = PatternFill("solid", fgColor=RED_WARN_BG)

FONT_TITLE = Font(name=FONT_FAMILY, size=13, bold=True, color="FFFFFF")
FONT_HDR = Font(name=FONT_FAMILY, size=10, bold=True, color="FFFFFF")
FONT_SEC = Font(name=FONT_FAMILY, size=10, bold=True, color="FFFFFF")
FONT_DATA = Font(name=FONT_FAMILY, size=10, color="0F172A")
FONT_DATA_BOLD = Font(name=FONT_FAMILY, size=10, bold=True, color="0F172A")
FONT_INPUT = Font(name=FONT_FAMILY, size=10, bold=True, color="1E293B")
FONT_KPI_LBL = Font(name=FONT_FAMILY, size=9, bold=True, color=NAVY_DARK)

ALIGN_LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
ALIGN_CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
ALIGN_RIGHT = Alignment(horizontal="right", vertical="center", wrap_text=True)
ALIGN_TOP_LEFT = Alignment(horizontal="left", vertical="top", wrap_text=True)


def san_aero_cust(c):
    s = str(c).strip()
    for ch in [" ", "&", "(", ")", ".", "-"]:
        s = s.replace(ch, "_")
    return s


def style_single_banner(ws, max_col, title):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    c1 = ws.cell(1, 1, title)
    c1.font = FONT_TITLE
    c1.fill = FILL_TITLE
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 26


def style_input(cell, num_format=None, align=ALIGN_CENTER):
    cell.fill = FILL_INPUT
    cell.font = FONT_INPUT
    cell.border = BORDER_INPUT
    cell.alignment = align
    cell.protection = openpyxl.styles.Protection(locked=False)
    if num_format:
        cell.number_format = num_format


def style_auto(cell, fill=FILL_WHITE, font=FONT_DATA, num_format=None, align=ALIGN_LEFT, border=BORDER_DATA):
    cell.fill = fill
    cell.font = font
    cell.border = border
    cell.alignment = align
    cell.protection = openpyxl.styles.Protection(locked=True)
    if num_format:
        cell.number_format = num_format


def protect_sheet(ws):
    ws.protection.sheet = True
    ws.protection.formatColumns = False
    ws.protection.formatRows = False
    ws.protection.sort = False
    ws.protection.autoFilter = False


def register_defined_name(wb, name, sheet_title, col_idx, row_start, row_end):
    assert re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", name), f"Invalid Defined Name: {name}"
    assert not re.match(r"^[A-Za-z]{1,3}[0-9]+$", name), f"Defined Name looks like cell ref: {name}"
    col_ltr = get_column_letter(col_idx)
    ref = f"'{sheet_title}'!${col_ltr}${row_start}:${col_ltr}${row_end}"
    if name in wb.defined_names:
        del wb.defined_names[name]
    wb.defined_names.add(DefinedName(name, attr_text=ref))


def build_aero_lists(wb):
    if "_Aero_Lists" in wb.sheetnames:
        del wb["_Aero_Lists"]
    ws_db = wb["Products_DB"]
    cust_prods = defaultdict(list)
    for r in range(2, ws_db.max_row + 1):
        pname = ws_db.cell(r, 1).value
        cust = ws_db.cell(r, 3).value
        if pname and cust:
            cust_prods[str(cust).strip()].append(str(pname).strip())

    ws = wb.create_sheet("_Aero_Lists")
    ws.sheet_state = "hidden"

    custs = sorted(cust_prods.keys())
    ws.cell(1, 1, "AERO_CUST").font = FONT_DATA_BOLD
    for i, c in enumerate(custs, start=2):
        ws.cell(i, 1, c)
    register_defined_name(wb, "AERO_CUST", "_Aero_Lists", 1, 2, 1 + len(custs))

    col = 2
    for c in custs:
        dname = f"AP_{san_aero_cust(c)}"
        prods = sorted(cust_prods[c])
        ws.cell(1, col, dname).font = FONT_DATA_BOLD
        for i, p in enumerate(prods, start=2):
            ws.cell(i, col, p)
        register_defined_name(wb, dname, "_Aero_Lists", col, 2, 1 + len(prods))
        col += 1

    print(f"Created _Aero_Lists with {len(custs)} customers ({custs}).")
    return len(custs)


def build_monthly_plan(wb):
    if "Monthly_Plan" in wb.sheetnames:
        del wb["Monthly_Plan"]
    ws = wb.create_sheet("Monthly_Plan")
    ws.views.sheetView[0].showGridLines = True
    style_single_banner(ws, 17, "ALPHA AEROSOLS — DAILY PRODUCTION PLAN (1. CUSTOMER -> 2. PRODUCT ON THE RIGHT)")

    # LEFT SIDE: Row 2 Headers (A2:H2)
    ws.row_dimensions[2].height = 24
    left_hdrs = ["Week", "Date", "Day", "POF #", "Customer", "Product Name", "Planned Cans", "Day Override\n(Qty or OFF)"]
    for col, h in enumerate(left_hdrs, 1):
        c = ws.cell(2, col, h)
        c.font = FONT_HDR
        c.fill = FILL_SUBHEADER
        c.alignment = ALIGN_CENTER
        c.border = BORDER_DATA
        c.protection = openpyxl.styles.Protection(locked=True)

    # RIGHT SIDE: Settings (J2:Q3)
    ws.merge_cells("J2:Q2")
    c_set = ws["J2"]
    c_set.value = "PLAN SETTINGS (EDIT YELLOW CELLS)"
    c_set.font = FONT_SEC
    c_set.fill = FILL_SEC_BANNER
    c_set.alignment = Alignment(horizontal="left", vertical="center", indent=1)

    ws.row_dimensions[3].height = 22
    style_auto(ws.cell(3, 10, "Plan Start Date:"), fill=FILL_KPI_BG, font=FONT_KPI_LBL, align=ALIGN_RIGHT)
    style_input(ws.cell(3, 11, datetime.date(2026, 12, 4)), num_format="yyyy-mm-dd", align=ALIGN_CENTER)
    ws.merge_cells("L3:M3")
    style_auto(ws.cell(3, 12, "Default Daily Cans:"), fill=FILL_KPI_BG, font=FONT_KPI_LBL, align=ALIGN_RIGHT)
    style_auto(ws.cell(3, 13), fill=FILL_KPI_BG, font=FONT_KPI_LBL, align=ALIGN_RIGHT)
    style_input(ws.cell(3, 14, 15000), num_format="#,##0", align=ALIGN_CENTER)
    style_auto(ws.cell(3, 15, "All Done:"), fill=FILL_KPI_BG, font=FONT_KPI_LBL, align=ALIGN_RIGHT)
    ws.merge_cells("P3:Q3")
    style_auto(ws.cell(3, 16, '=IF(COUNTIF(Q8:Q19,"Over 90 Days")>0,"Over 90 Days",IF(COUNT(Q8:Q19)=0,"",MAX(Q8:Q19)))'), fill=FILL_WHITE, font=FONT_DATA_BOLD, align=ALIGN_CENTER, num_format="dd-mmm-yyyy")
    style_auto(ws.cell(3, 17), fill=FILL_WHITE)

    # Orders to Run (J6:Q20)
    ws.merge_cells("J6:Q6")
    c_ord = ws["J6"]
    c_ord.value = "ORDERS TO RUN (Priority # 1,2,3... or HOLD | Pick Customer -> Product)"
    c_ord.font = FONT_SEC
    c_ord.fill = FILL_SEC_BANNER
    c_ord.alignment = Alignment(horizontal="left", vertical="center", indent=1)

    q_hdrs = ["Priority #", "1. Customer", "2. Product", "Order Qty", "Daily Qty\n(Optional)", "Swap Day\n(0 or 1)", "Start", "Finish"]
    for idx, h in enumerate(q_hdrs, 10):
        c = ws.cell(7, idx, h)
        c.font = FONT_HDR
        c.fill = FILL_SUBHEADER
        c.alignment = ALIGN_CENTER
        c.border = BORDER_DATA
        c.protection = openpyxl.styles.Protection(locked=True)

    dv_cust = DataValidation(type="list", formula1="=AERO_CUST", allow_blank=True)
    ws.add_data_validation(dv_cust)
    dv_cust.add("K8:K19")

    for r in range(8, 20):
        f_prod = (
            f'=INDIRECT("AP_"&SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE('
            f'K{r}," ","_"),"&","_"),"(","_"),")","_"),".","_"),"-","_"))'
        )
        dv_p = DataValidation(type="list", formula1=f_prod, allow_blank=True, errorStyle="warning")
        dv_p.errorTitle = "Pick Product"
        dv_p.error = "Please re-select Product for the chosen Customer."
        ws.add_data_validation(dv_p)
        dv_p.add(f"L{r}")

    # Live active Aerosol MRP order (AER-POF-03)
    samples = {
        8: (1, "Sarwana & Sohzsihm", "Markhor Blanc 120ml", 100000, None, 0),
    }

    # Hidden Queue Sort Block in Cols T..AE (20..31), Rows 3..14
    hq_hdrs = ["RawRow", "IsActive", "SortKey", "SeqRank", "Slot", "QueueRow", "Product", "OrderQty", "DailyRate", "SwapDays", "POF", "Customer"]
    for idx, h in enumerate(hq_hdrs, 20):
        ws.cell(2, idx, h)
        ws.column_dimensions[get_column_letter(idx)].hidden = True

    for i in range(12):
        q = 8 + i
        hr = 3 + i
        slot = i + 1
        fill = FILL_ZEBRA if q % 2 == 1 else FILL_WHITE
        samp = samples.get(q)

        # Hidden Queue Sort (T..AE, cols 20..31, rows 3..14)
        ws.cell(hr, 20, q)
        ws.cell(hr, 21, f'=AND(ISNUMBER(J{q}), J{q}>0, K{q}<>"", L{q}<>"", IFERROR(INDEX(Products_DB!$C$2:$C$7, MATCH(L{q}, Products_DB!$A$2:$A$7, 0)), "")=K{q}, ISNUMBER(M{q}), M{q}>0)')
        ws.cell(hr, 22, f'=IF(U{hr}, J{q} + T{hr}/10000, "")')
        ws.cell(hr, 23, f'=IF(U{hr}, COUNTIFS($V$3:$V$14, "<"&V{hr}, $U$3:$U$14, TRUE) + 1, "")')
        ws.cell(hr, 24, slot)
        ws.cell(hr, 25, f"=IFERROR(INDEX($T$3:$T$14, MATCH(X{hr}, $W$3:$W$14, 0)), 0)")
        ws.cell(hr, 26, f'=IF(Y{hr}=0, "", INDEX($L$8:$L$19, Y{hr}-7))')
        ws.cell(hr, 27, f"=IF(Y{hr}=0, 0, INDEX($M$8:$M$19, Y{hr}-7))")
        ws.cell(hr, 28, f"=IF(Y{hr}=0, 0, IF(ISNUMBER(INDEX($N$8:$N$19, Y{hr}-7)), INDEX($N$8:$N$19, Y{hr}-7), $N$3))")
        ws.cell(hr, 29, f"=IF(Y{hr}=0, 0, IF(ISNUMBER(INDEX($O$8:$O$19, Y{hr}-7)), MAX(0, INT(INDEX($O$8:$O$19, Y{hr}-7))), 0))")
        ws.cell(hr, 30, f'=IF(Z{hr}="", "", IFERROR(INDEX(MRP!$E$3:$E$8, MATCH(Z{hr}, MRP!$C$3:$C$8, 0)), ""))')
        ws.cell(hr, 31, f'=IF(Y{hr}=0, "", INDEX($K$8:$K$19, Y{hr}-7))')

        # Visible Order Queue (J..Q, cols 10..17, rows 8..19)
        style_input(ws.cell(q, 10, samp[0] if samp else None), align=ALIGN_CENTER)
        style_input(ws.cell(q, 11, samp[1] if samp else None), align=ALIGN_LEFT)
        style_input(ws.cell(q, 12, samp[2] if samp else None), align=ALIGN_LEFT)
        style_input(ws.cell(q, 13, samp[3] if samp else None), num_format="#,##0", align=ALIGN_RIGHT)
        style_input(ws.cell(q, 14, samp[4] if samp else None), num_format="#,##0", align=ALIGN_RIGHT)
        style_input(ws.cell(q, 15, samp[5] if samp else None), num_format="0", align=ALIGN_CENTER)

        valid_check = f'IFERROR(INDEX(Products_DB!$C$2:$C$7,MATCH(L{q},Products_DB!$A$2:$A$7,0)),"")=K{q}'
        style_auto(
            ws.cell(q, 16, f'=IF(OR(K{q}="",M{q}=""),"",IF(UPPER(TRIM(J{q}))="HOLD","ON HOLD",IF(NOT({valid_check}),"⚠️ Re-pick",IF(NOT(ISNUMBER(W{hr})),"",IFERROR(INDEX($B$3:$B$92,MATCH(W{hr},$AP$3:$AP$92,0)),"Over 90 Days")))))'),
            fill=fill, align=ALIGN_CENTER, num_format="dd-mmm"
        )
        style_auto(
            ws.cell(q, 17, f'=IF(OR(K{q}="",M{q}=""),"",IF(UPPER(TRIM(J{q}))="HOLD","ON HOLD",IF(NOT({valid_check}),"⚠️ Re-pick",IF(NOT(ISNUMBER(W{hr})),"",IF(SUMIF($AP$3:$AP$92,W{hr},$G$3:$G$92)<M{q},"Over 90 Days",IFERROR(LOOKUP(2,1/($AP$3:$AP$92=W{hr}),$B$3:$B$92),""))))))'),
            fill=fill, align=ALIGN_CENTER, num_format="dd-mmm"
        )

    q_tots = {
        10: ("TOTAL", ALIGN_CENTER, None),
        11: ('=COUNTIFS(J8:J19,">0",L8:L19,"<>")&" Active / "&COUNTIF(J8:J19,"HOLD")&" Hold"', ALIGN_LEFT, None),
        13: ('=SUMIFS(M8:M19,J8:J19,">0",L8:L19,"<>")', ALIGN_RIGHT, "#,##0"),
    }
    for col in range(10, 18):
        v, al, nf = q_tots.get(col, ("", ALIGN_CENTER, None))
        style_auto(ws.cell(20, col, v), fill=FILL_TOTAL, font=FONT_DATA_BOLD, align=al, num_format=nf, border=BORDER_TOTAL)

    # Public Holidays (J22:L28)
    ws.merge_cells("J22:L22")
    c_hol = ws["J22"]
    c_hol.value = "PUBLIC HOLIDAYS (AUTO-SKIPPED)"
    c_hol.font = FONT_SEC
    c_hol.fill = FILL_SEC_BANNER
    c_hol.alignment = Alignment(horizontal="left", vertical="center", indent=1)

    for idx, h in enumerate(["Holiday Name", "Date", "Status"], 10):
        c = ws.cell(23, idx, h)
        c.font = FONT_HDR
        c.fill = FILL_SUBHEADER
        c.alignment = ALIGN_CENTER
        c.border = BORDER_DATA
        c.protection = openpyxl.styles.Protection(locked=True)

    holidays_default = [("Quaid-e-Azam Day", datetime.date(2026, 12, 25)), (None, None), (None, None), (None, None), (None, None)]
    for i, (hname, hdate) in enumerate(holidays_default):
        hr = 24 + i
        style_input(ws.cell(hr, 10, hname), align=ALIGN_LEFT)
        style_input(ws.cell(hr, 11, hdate), num_format="yyyy-mm-dd", align=ALIGN_CENTER)
        style_auto(ws.cell(hr, 12, f'=IF(ISNUMBER(K{hr}),"OFF","")'), fill=FILL_ZEBRA, align=ALIGN_CENTER)

    # Weekly Summary (J30:N37)
    ws.merge_cells("J30:N30")
    c_wk = ws["J30"]
    c_wk.value = "WEEKLY SUMMARY (START MONTH)"
    c_wk.font = FONT_SEC
    c_wk.fill = FILL_SEC_BANNER
    c_wk.alignment = Alignment(horizontal="left", vertical="center", indent=1)

    for idx, h in enumerate(["Period", "Run Days", "Off Days", "Planned Cans", "Status"], 10):
        c = ws.cell(31, idx, h)
        c.font = FONT_HDR
        c.fill = FILL_SUBHEADER
        c.alignment = ALIGN_CENTER
        c.border = BORDER_DATA
        c.protection = openpyxl.styles.Protection(locked=True)

    for w_idx in range(1, 6):
        r = 31 + w_idx
        fill = FILL_ZEBRA if r % 2 == 1 else FILL_WHITE
        wname = f"Week {w_idx}"
        style_auto(ws.cell(r, 10, wname), fill=fill, font=FONT_DATA_BOLD, align=ALIGN_CENTER)
        style_auto(ws.cell(r, 11, f'=COUNTIFS($A$3:$A$92,J{r},$AQ$3:$AQ$92,TEXT($K$3,"yyyy-mm"),$AL$3:$AL$92,"RUN")'), fill=fill, align=ALIGN_CENTER)
        style_auto(ws.cell(r, 12, f'=COUNTIFS($A$3:$A$92,J{r},$AQ$3:$AQ$92,TEXT($K$3,"yyyy-mm"),$AJ$3:$AJ$92,TRUE)'), fill=fill, align=ALIGN_CENTER)
        style_auto(ws.cell(r, 13, f'=SUMIFS($G$3:$G$92,$A$3:$A$92,J{r},$AQ$3:$AQ$92,TEXT($K$3,"yyyy-mm"))'), fill=fill, align=ALIGN_RIGHT, num_format="#,##0")
        style_auto(ws.cell(r, 14, f'=IF(M{r}=0,"Idle / Off","Active")'), fill=fill, align=ALIGN_CENTER)

    style_auto(ws.cell(37, 10, "Later Months"), fill=FILL_TOTAL, font=FONT_DATA_BOLD, align=ALIGN_CENTER, border=BORDER_TOTAL)
    style_auto(ws.cell(37, 11, '=COUNTIFS($AQ$3:$AQ$92,"<>"&TEXT($K$3,"yyyy-mm"),$AL$3:$AL$92,"RUN")'), fill=FILL_TOTAL, font=FONT_DATA_BOLD, align=ALIGN_CENTER, border=BORDER_TOTAL)
    style_auto(ws.cell(37, 12, '=COUNTIFS($AQ$3:$AQ$92,"<>"&TEXT($K$3,"yyyy-mm"),$AJ$3:$AJ$92,TRUE)'), fill=FILL_TOTAL, font=FONT_DATA_BOLD, align=ALIGN_CENTER, border=BORDER_TOTAL)
    style_auto(ws.cell(37, 13, '=SUMIFS($G$3:$G$92,$AQ$3:$AQ$92,"<>"&TEXT($K$3,"yyyy-mm"))'), fill=FILL_TOTAL, font=FONT_DATA_BOLD, align=ALIGN_RIGHT, num_format="#,##0", border=BORDER_TOTAL)
    style_auto(ws.cell(37, 14, '=IF(M37>0,"Continues After Start Month","Finishes in Start Month")'), fill=FILL_TOTAL, font=FONT_DATA_BOLD, align=ALIGN_CENTER, border=BORDER_TOTAL)

    # Compact On-Sheet Quick Guide (J39:Q45)
    ws.merge_cells("J39:Q39")
    c_qg = ws["J39"]
    c_qg.value = "QUICK GUIDE (NO PLANNING EXPERIENCE NEEDED)"
    c_qg.font = FONT_SEC
    c_qg.fill = FILL_SUBHEADER
    c_qg.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    qg_rows = [
        ("1. Yellow = Edit Only", "White and grey cells are locked automatic formulas — nothing can break."),
        ("2. Add an Order", "Pick 1. Customer -> 2. Product -> type Order Qty."),
        ("3. Rush or Pause", "Change Priority # to 1 to run earlier, or type HOLD to pause an order."),
        ("4. Swap & Daily Qty", "Put Swap Day = 0 if changed on Sunday, 1 if it takes a workday. Edit Daily Qty anytime."),
        ("5. Breakdown / Holiday", "Type 0 or OFF in Day Override (Col H) for a breakdown, or add holiday dates above."),
        ("6. New Month / New SKU", "Change Plan Start Date (K3) to start fresh. Need help? Send file + voice note to AI."),
    ]
    for idx, (qk, qv) in enumerate(qg_rows, 40):
        ws.row_dimensions[idx].height = 24
        ws.merge_cells(start_row=idx, start_column=12, end_row=idx, end_column=17)
        ws.merge_cells(start_row=idx, start_column=10, end_row=idx, end_column=11)
        style_auto(ws.cell(idx, 10, qk), fill=FILL_KPI_BG, font=FONT_DATA_BOLD, align=ALIGN_LEFT)
        style_auto(ws.cell(idx, 11), fill=FILL_KPI_BG)
        style_auto(ws.cell(idx, 12, qv), fill=FILL_WHITE, font=FONT_DATA, align=ALIGN_LEFT)
        for col in range(13, 18):
            style_auto(ws.cell(idx, col), fill=FILL_WHITE)

    # Hidden State Machine in Cols AG..AQ (33..43), Rows 3..92
    # AG(33):Start_Slot, AH(34):Start_CO, AI(35):Start_Rem, AJ(36):IsOff, AK(37):OffReason, AL(38):Mode, AM(39):DayCap, AN(40):End_CO, AO(41):End_Rem, AP(42):RunSlot, AQ(43):YearMonth
    sm_hdrs = ["Start_Slot", "Start_CO", "Start_Rem", "IsOff", "OffReason", "Mode", "DayCap", "End_CO", "End_Rem", "RunSlot", "YearMonth"]
    for idx, h in enumerate(sm_hdrs, 33):
        ws.cell(2, idx, h)
        ws.column_dimensions[get_column_letter(idx)].hidden = True
    ws.column_dimensions[get_column_letter(32)].hidden = True

    for d_idx in range(90):
        r = 3 + d_idx
        fill = FILL_ZEBRA if r % 2 == 1 else FILL_WHITE
        ws.row_dimensions[r].height = 20

        if d_idx == 0:
            ws.cell(r, 33, "=IF($AA$3>0, 1, 0)")
            ws.cell(r, 34, f"=IF(AG{r}=0, 0, $AC$3)")
            ws.cell(r, 35, f"=IF(AG{r}=0, 0, $AA$3)")
        else:
            pr = r - 1
            ws.cell(r, 33, f"=IF(AG{pr}=0, 0, IF(AO{pr}<=0, IF(IFERROR(INDEX($AA$3:$AA$14, AG{pr}+1), 0)>0, AG{pr}+1, 0), AG{pr}))")
            ws.cell(r, 34, f"=IF(AG{r}=0, 0, IF(AO{pr}<=0, IFERROR(INDEX($AC$3:$AC$14, AG{r}), 0), AN{pr}))")
            ws.cell(r, 35, f"=IF(AG{r}=0, 0, IF(AO{pr}<=0, IFERROR(INDEX($AA$3:$AA$14, AG{r}), 0), AO{pr}))")

        ws.cell(r, 36, f'=OR(UPPER(TRIM(H{r}))="OFF", AND(ISNUMBER(H{r}), H{r}=0), COUNTIF($K$24:$K$28, B{r})>0, WEEKDAY(B{r},2)=7)')
        ws.cell(r, 37, f'=IF(COUNTIF($K$24:$K$28,B{r})>0, IFERROR(INDEX($J$24:$J$28,MATCH(B{r},$K$24:$K$28,0)),"Public Holiday"), IF(WEEKDAY(B{r},2)=7,"Sunday - Weekly Off", IF(OR(UPPER(TRIM(H{r}))="OFF",AND(ISNUMBER(H{r}),H{r}=0)),"Manual Off / Breakdown","")))')
        ws.cell(r, 38, f'=IF(AG{r}=0, "IDLE", IF(AJ{r}, "OFF", IF(AH{r}>0, "CHANGEOVER", "RUN")))')
        ws.cell(r, 39, f'=IF(AL{r}<>"RUN", 0, IF(ISNUMBER(H{r}), H{r}, IFERROR(INDEX($AB$3:$AB$14, AG{r}), $N$3)))')
        ws.cell(r, 40, f'=IF(AL{r}="CHANGEOVER", MAX(0, AH{r}-1), AH{r})')
        ws.cell(r, 41, f'=IF(AL{r}="RUN", MAX(0, AI{r}-G{r}), AI{r})')
        ws.cell(r, 42, f'=IF(AL{r}="RUN", AG{r}, 0)')
        ws.cell(r, 43, f'=TEXT(B{r},"yyyy-mm")')

        style_auto(ws.cell(r, 1, f'="Week "&MIN(5,INT((DAY(B{r})-1)/7)+1)'), fill=fill, align=ALIGN_CENTER)
        style_auto(ws.cell(r, 2, "=$K$3" if d_idx == 0 else f"=B{r-1}+1"), fill=fill, align=ALIGN_CENTER, num_format="dd-mmm-yyyy")
        style_auto(ws.cell(r, 3, f'=TEXT(B{r},"ddd")'), fill=fill, align=ALIGN_CENTER)
        style_auto(ws.cell(r, 4, f'=IF(AL{r}="RUN", IFERROR(INDEX($AD$3:$AD$14, AG{r}),""), "-")'), fill=fill, align=ALIGN_CENTER)
        style_auto(ws.cell(r, 5, f'=IF(AL{r}="OFF",IF(COUNTIF($K$24:$K$28,B{r})>0,"HOLIDAY","WEEKLY OFF"),IF(AL{r}="CHANGEOVER","CHANGEOVER",IF(AL{r}="RUN",IFERROR(INDEX($AE$3:$AE$14,AG{r}),""),"IDLE")))'), fill=fill, align=ALIGN_LEFT)
        style_auto(ws.cell(r, 6, f'=IF(AL{r}="OFF", AK{r}, IF(AL{r}="CHANGEOVER", "Line Swap -> "&IFERROR(INDEX($Z$3:$Z$14,AG{r}),""), IF(AL{r}="RUN", IFERROR(INDEX($Z$3:$Z$14,AG{r}),""), "No Orders Queued")))'), fill=fill, align=ALIGN_LEFT)
        style_auto(ws.cell(r, 7, f'=IF(AL{r}<>"RUN", 0, MIN(AI{r}, AM{r}))'), fill=fill, font=FONT_DATA_BOLD, align=ALIGN_RIGHT, num_format="#,##0")
        style_input(ws.cell(r, 8, None), num_format="#,##0", align=ALIGN_RIGHT)

    ws.row_dimensions[93].height = 22
    for col in range(1, 9):
        val = "90-DAY TOTAL" if col == 6 else ("=SUM(G3:G92)" if col == 7 else "")
        al = ALIGN_RIGHT if col in (6, 7) else ALIGN_CENTER
        nf = "#,##0" if col == 7 else None
        style_auto(ws.cell(93, col, val), fill=FILL_TOTAL, font=FONT_DATA_BOLD, align=al, num_format=nf, border=BORDER_TOTAL)

    ws.conditional_formatting.add("A3:H92", FormulaRule(formula=['$AL3="OFF"'], fill=PatternFill("solid", fgColor=GREY_OFF), font=Font(name=FONT_FAMILY, color="4B5563")))
    ws.conditional_formatting.add("A3:H92", FormulaRule(formula=['$AL3="CHANGEOVER"'], fill=PatternFill("solid", fgColor=AMBER_CO), font=Font(name=FONT_FAMILY, bold=True, color="92400E")))
    ws.conditional_formatting.add("P8:Q19", FormulaRule(formula=['OR(P8="Over 90 Days",P8="⚠️ Re-pick")'], fill=FILL_WARN, font=Font(name=FONT_FAMILY, bold=True, color=RED_WARN_FG)))

    widths = [9, 13, 6, 12, 20, 32, 12, 13, 3, 12, 22, 30, 12, 11, 10, 10, 11]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A3"
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    protect_sheet(ws)
    return ws


def build_aerosol_ai_context(wb, cust_count):
    if "AI_Context" in wb.sheetnames:
        del wb["AI_Context"]
    ws = wb.create_sheet("AI_Context")
    ws.views.sheetView[0].showGridLines = True
    style_single_banner(ws, 5, "ALPHA AEROSOLS — LIVE HEALTH CHECK, SIMPLE GUIDE & AI EMERGENCY REPAIR BLUEPRINT")
    ws.row_dimensions[2].height = 20

    # Section 0: Live System Health Check
    ws.merge_cells("A3:E3")
    c0 = ws["A3"]
    c0.value = "0. LIVE SYSTEM HEALTH CHECK (IF ANY CELL SHOWS ❌ OR ⚠️, SEND THIS FILE TO AI)"
    c0.font = FONT_SEC
    c0.fill = FILL_SEC_BANNER
    c0.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[3].height = 22

    health_checks = [
        ("MRP Sheet Formula Check", '=IF(ISERROR(SUM(MRP!G12:G39)),"❌ Formula Error in MRP — Send File to AI","✅ OK")'),
        ("Monthly_Plan Check", '=IF(ISERROR(SUM(Monthly_Plan!G3:G92)),"❌ Formula Error in Monthly_Plan",IF(COUNTIF(Monthly_Plan!Q8:Q19,"Over 90 Days")>0,"⚠️ Orders Exceed 90-Day Sheet (Increase Daily Qty or Split)","✅ OK"))'),
        ("Job Card Lookup Check", '=IF(ISERROR(\'Job Card\'!H5),"❌ Job Card Error — Send File to AI","✅ OK")'),
        ("Dropdown Lists Check", f'=IF(COUNTA(_Aero_Lists!A2:A{1+cust_count})={cust_count},"✅ {cust_count} Customers / All AP_* Lists Active","⚠️ _Aero_Lists Modified")'),
    ]
    r = 4
    for lbl, formula in health_checks:
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=5)
        style_auto(ws.cell(r, 1, lbl), fill=FILL_KPI_BG, font=FONT_DATA_BOLD, align=ALIGN_LEFT)
        style_auto(ws.cell(r, 2, formula), fill=FILL_OK, font=FONT_DATA_BOLD, align=ALIGN_LEFT)
        for col in range(3, 6):
            style_auto(ws.cell(r, col), fill=FILL_OK)
        ws.row_dimensions[r].height = 22
        r += 1
    ws.conditional_formatting.add("B4:E7", FormulaRule(formula=['OR(ISNUMBER(SEARCH("❌",B4)),ISNUMBER(SEARCH("⚠️",B4)))'], fill=FILL_WARN, font=Font(name=FONT_FAMILY, bold=True, color=RED_WARN_FG)))
    r += 1

    blocks = [
        ("1. QUICK START FOR PRODUCTION MANAGER (BOSS GUIDE)", [
            ("Daily / Order Material Check (MRP Tab)", "Enter Required Qty in MRP!F3:F8 next to any product (leave unused products at 0). MRP!C12:L39 immediately calculates gross material required, current stock surplus/deficit, and pieces producible."),
            ("Daily Scheduling (Monthly_Plan Tab)", "Left side (A3:H92): Day-by-Day Aerosol plan starts at Row 3! Right side: Edit ONLY YELLOW cells: Start Date (K3), Default Daily Cans (N3=15000), Priority #/HOLD (J8:J19), 1. Customer (=AERO_CUST in K8:K19), 2. Product (=INDIRECT AP_ in L8:L19), Qty (M8:M19), Holidays (J24:K28). Use H3:H92 (Day Override) for breakdowns (0/OFF) or custom daily qty."),
            ("Issuing Job Cards & Voice Notes", "Select Product in Job Card!H5. When sending this file + voice clip (English/Urdu) to AI, AI reads Sections 4 & 5 to fix errors or adjust schedules cleanly."),
        ]),
        ("2. LOCKED ENGINEERING & BOM PHYSICS (SINGLE SOURCE OF TRUTH)", [
            ("Container Standards", "Primary: 45 x 160 mm (0.40 mm wall); Alternate: 45 x 150 mm (0.35 mm wall). Current products: 45 x 140 mm trimmed / 130–131 mm finished. Coating areas calculated at 140 mm trimmed height: Outside = 0.019792 m², Inside = 0.020975 m²."),
            ("Yield-Inverse Mass Balance", "ALL coating consumption calculations enforce yield-inverse physics: Req = Net / (1 - Scrap). Lacquer scrap = 10% -> 1/(1-0.10) = 1.1111x Net. Base Coat / OPV scrap = 15% -> 1/(1-0.15) = 1.1765x Net."),
            ("Slugs, Washer, Ink & Thinners", "Slugs: 38 pcs/kg (26.316 kg/1,000 cans), 15% line waste. Washer (SAPILUB ALULIQUID 13): 5.0 kg/1,000 cans (bath 0.7–1.4% @ 70±5°C). Ink: 0.245 kg net / station / 1,000 + 12.5% waste = 0.280 kg gross. Thinners: 20% waste; lacquer thinner 1.5% + purge; coating thinner 3% of BC+OPV."),
            ("Chemical Shelf-Life & Tracking", "Schekosol base coats/varnishes: 6-month shelf life, 20–25°C AC storage (120d amber / 150d red alerts). Single-stage finished saleable cans tracking only; consolidated line scrap."),
        ]),
        ("3. COMPLETE SHEET ARCHITECTURE & ONEDRIVE SYNC", [
            ("Core 7 Sheets (Untouched)", "Job Card, MRP, Inventory (TableInventory), Products_DB (Table_Products), Aerosol_BOM (Table_BOM), BOM calculations, Issued_Job_Cards (Table_Job_Cards with portable relative hyperlinks to Record Keeping of Old Job Cards\\YYYY-MM\\...)."),
            ("New Handover Tabs", "Monthly_Plan (YELLOW: K3, N3, J8:O19, J24:K28, H3:H92; hidden Queue Sort T3:AE14; hidden State Machine AG3:AQ92), _Aero_Lists (hidden), and AI_Context."),
            ("OneDrive Sync Rule", "Shared folder: C:\\Users\\HP\\OneDrive\\Aerosol Shared Files\\QMS Documentation\\AER-SORs\\Planing SORs. Sync after edits via `python D:\\Aerosol\\sync_shared_mrp.py --push`."),
        ]),
        ("4. STARTING A NEW MONTH & AI EMERGENCY REPAIR BLUEPRINT", [
            ("Starting a Fresh Month (4 Steps)", "1) Change Monthly_Plan!K3 to the new start date. 2) Remove completed orders in J8:O19 and type remaining or new quantities. 3) Clear old Day Overrides in H3:H92. 4) Update Public Holidays in J24:K28."),
            ("Cascading INDIRECT Formula", "Product DV on Monthly_Plan L{r}: =INDIRECT(\"AP_\"&SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(K{r},\" \",\"_\"),\"&\",\"_\"),\"(\",\"_\"),\")\",\"_\"),\".\",\"_\"),\"-\",\"_\"))."),
            ("If Broken / Over 90 Days / New SKU", "To extend beyond 90 days, expand rows 3..92 to 3..152 and update $92 in Weekly Summary & Start/Finish lookups. To add a SKU: append to Products_DB & Aerosol_BOM, then rebuild Monthly_Plan + _Aero_Lists via `python D:\\Aerosol\\add_aerosol_handover_tabs.py`."),
        ]),
    ]

    for sec_title, rows in blocks:
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
        c = ws.cell(r, 1, sec_title)
        c.font = FONT_SEC
        c.fill = FILL_SEC_BANNER
        c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        ws.row_dimensions[r].height = 22
        r += 1
        for k, v in rows:
            ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=5)
            style_auto(ws.cell(r, 1, k), fill=FILL_KPI_BG, font=FONT_DATA_BOLD, align=ALIGN_TOP_LEFT)
            style_auto(ws.cell(r, 2, v), fill=FILL_WHITE, font=FONT_DATA, align=ALIGN_TOP_LEFT)
            for col in range(3, 6):
                style_auto(ws.cell(r, col), fill=FILL_WHITE)
            lines = max(2, (len(v) // 105) + 1)
            ws.row_dimensions[r].height = max(26, lines * 15 + 6)
            r += 1
        ws.row_dimensions[r].height = 8
        r += 1

    for i, w in enumerate([30, 32, 32, 32, 32], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    protect_sheet(ws)
    return ws


def main():
    os.makedirs(os.path.dirname(BACKUP_PATH), exist_ok=True)
    if not os.path.exists(BACKUP_PATH):
        shutil.copy2(MASTER_PATH, BACKUP_PATH)
        print(f"Created backup: {BACKUP_PATH}")

    wb = openpyxl.load_workbook(MASTER_PATH)
    cust_count = build_aero_lists(wb)
    build_monthly_plan(wb)
    build_aerosol_ai_context(wb, cust_count)
    wb.save(MASTER_PATH)
    print(f"Updated master workbook: {MASTER_PATH}")
    print("Sheets:", wb.sheetnames)


if __name__ == "__main__":
    main()
