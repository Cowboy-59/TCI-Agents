"""
Builds Excel workbooks from analyst data dicts.
Returns the file path of the saved workbook.
"""
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from datetime import datetime
import os

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "outputs", "reports")

# ── Helpers ───────────────────────────────────────────────────────────────────

RED    = PatternFill("solid", fgColor="FF4444")
ORANGE = PatternFill("solid", fgColor="FF8800")
YELLOW = PatternFill("solid", fgColor="FFD700")
GREEN  = PatternFill("solid", fgColor="44BB44")
HEADER = PatternFill("solid", fgColor="1F4E79")
BOLD_WHITE = Font(bold=True, color="FFFFFF")
BOLD = Font(bold=True)

thin = Side(style="thin")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)


def _header_row(ws, columns: list, row: int = 1):
    for col, title in enumerate(columns, 1):
        cell = ws.cell(row=row, column=col, value=title)
        cell.font = BOLD_WHITE
        cell.fill = HEADER
        cell.alignment = Alignment(horizontal="center")
        cell.border = BORDER


def _autofit(ws):
    for col in ws.columns:
        max_len = max((len(str(c.value)) if c.value else 0) for c in col)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 4, 50)


def _filename(label: str) -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    return os.path.join(OUTPUT_DIR, f"{label}_{ts}.xlsx")


# ── Reports ───────────────────────────────────────────────────────────────────

def pm_status_excel(data: dict) -> str:
    wb = openpyxl.Workbook()

    # Sheet 1: Critical
    ws = wb.active
    ws.title = "Critical"
    _header_row(ws, ["Unit", "PM Type", "Due Date", "Days Overdue", "Miles Overdue", "Make", "Model", "Domicile", "Division"])
    for i, item in enumerate(data['critical'], 2):
        ws.append([item['unit'], item['pm_type'], item['due_date'], item['days_overdue'],
                   item['meters_overdue'], item['make'], item['model'], item['domicile'], item['division']])
        for col in range(1, 10):
            ws.cell(row=i, column=col).fill = RED
    _autofit(ws)

    # Sheet 2: Overdue
    ws2 = wb.create_sheet("Overdue")
    _header_row(ws2, ["Unit", "PM Type", "Due Date", "Days Overdue", "Miles Overdue", "Make", "Model", "Domicile"])
    for i, item in enumerate(data['overdue'], 2):
        ws2.append([item['unit'], item['pm_type'], item['due_date'], item['days_overdue'],
                    item['meters_overdue'], item['make'], item['model'], item['domicile']])
        for col in range(1, 9):
            ws2.cell(row=i, column=col).fill = ORANGE
    _autofit(ws2)

    # Sheet 3: Upcoming
    ws3 = wb.create_sheet("Upcoming 30 Days")
    _header_row(ws3, ["Unit", "PM Type", "Due Date", "Days Until Due", "Make", "Model", "Domicile"])
    for i, item in enumerate(data['upcoming'], 2):
        ws3.append([item['unit'], item['pm_type'], item['due_date'], abs(item['days_overdue']),
                    item['make'], item['model'], item['domicile']])
        for col in range(1, 8):
            ws3.cell(row=i, column=col).fill = YELLOW
    _autofit(ws3)

    path = _filename("PM_Status")
    wb.save(path)
    return path


def open_ro_excel(data: dict) -> str:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Open Repair Orders"
    _header_row(ws, ["Unit", "RO Number", "Status", "Opened", "Age (Days)", "Vendor", "Repair Type", "Cost", "Make", "Model", "Domicile", "Division"])

    for i, o in enumerate(data['open_orders'], 2):
        ws.append([o['unit'], o['ro_number'], o['status'], o['opened'], o['age_days'],
                   o['vendor'], o['repair_type'], o['cost'], o['make'], o['model'], o['domicile'], o['division']])
        if o['age_days'] > 10:
            for col in range(1, 13):
                ws.cell(row=i, column=col).fill = RED
        elif o['age_days'] > 5:
            for col in range(1, 13):
                ws.cell(row=i, column=col).fill = ORANGE

    _autofit(ws)
    path = _filename("Open_Repair_Orders")
    wb.save(path)
    return path


def revenue_excel(data: dict) -> str:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Daily Revenue"
    _header_row(ws, ["Date", "Legs", "Revenue", "Cost", "Miles", "Loaded Miles", "Rev/Mile"])

    for row in data['daily']:
        ws.append([row['date'], row['legs'], row['revenue'], row['cost'],
                   row['miles'], row['loaded_miles'], row['revenue_per_mile']])

    # Summary row
    ws.append([])
    summary = ws.max_row + 1
    ws.cell(row=summary, column=1, value="TOTAL").font = BOLD
    ws.cell(row=summary, column=3, value=data['total_revenue']).font = BOLD
    ws.cell(row=summary, column=4, value=data['total_cost']).font = BOLD
    ws.cell(row=summary, column=5, value=data['total_miles']).font = BOLD

    _autofit(ws)
    path = _filename("Revenue_Summary")
    wb.save(path)
    return path


def repair_cost_excel(data: dict) -> str:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"Repair Costs {data['period_days']}d"
    _header_row(ws, ["Division", "Repair Type", "Order Count", "Total Cost", "Avg Cost", "Max Cost"])

    for row in data['breakdown']:
        ws.append([row['division'], row['repair_type'], row['order_count'],
                   row['total_cost'], row['avg_cost'], row['max_cost']])

    _autofit(ws)
    path = _filename("Repair_Cost_Summary")
    wb.save(path)
    return path
