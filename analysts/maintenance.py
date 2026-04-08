"""
Fleet Maintenance analyst queries against TFW_TEST2.
All public functions return structured dicts ready for English formatting or export.
"""
import sys
sys.path.insert(0, 'c:/Claud_AI_Test')
import db
from datetime import datetime, date


def pm_status() -> dict:
    """
    Returns PM due status across the fleet.
    Classifies each PM item as: CRITICAL (overdue >90 days or >10k miles),
    OVERDUE (past due date or positive miles overdue), or UPCOMING (due within 30 days).
    """
    result = db.run_query('tfw', """
        SELECT
            UNITNUMBER,
            RTRIM(DESCRIPTION)      AS PM_TYPE,
            DUEDATE,
            DUEPERCENT              AS METERS_OVERDUE,
            SCHEDTYPE,
            RTRIM(MAKE)             AS MAKE,
            RTRIM(MODEL)            AS MODEL,
            RTRIM(DOMICILE)         AS DOMICILE,
            RTRIM(DIVISIONCD)       AS DIVISION,
            ACTIVCODE
        FROM dbo.INTEGRATION_PMDUE
        WHERE RTRIM(ACTIVCODE) = 'ACTIVITY'
        ORDER BY DUEDATE ASC
    """)

    today = datetime.now().date()
    critical, overdue, upcoming, ok = [], [], [], []

    for row in result['rows']:
        unit, pm_type, due_date, meters_over, sched_type, make, model, domicile, division, activ = row
        due_date = due_date.date() if hasattr(due_date, 'date') else due_date
        days_overdue = (today - due_date).days if due_date else 0
        meters_over = float(meters_over) if meters_over else 0

        item = {
            'unit': unit,
            'pm_type': pm_type,
            'due_date': str(due_date),
            'days_overdue': days_overdue,
            'meters_overdue': int(meters_over),
            'sched_type': sched_type,
            'make': make,
            'model': model,
            'domicile': domicile,
            'division': division,
        }

        if days_overdue > 90 or meters_over > 10000:
            critical.append(item)
        elif days_overdue > 0 or meters_over > 0:
            overdue.append(item)
        elif 0 >= days_overdue > -30:
            upcoming.append(item)
        else:
            ok.append(item)

    return {
        'as_of': str(today),
        'critical': critical,
        'overdue': overdue,
        'upcoming': upcoming,
        'ok_count': len(ok),
        'total': len(result['rows']),
    }


def open_repair_orders() -> dict:
    """Returns all open repair orders with unit, status, age, and cost."""
    result = db.run_query('tfw', """
        SELECT
            UNITNUMBER,
            ROORDERNUMBER,
            RTRIM(ORDERSTATUS)      AS STATUS,
            OPENED,
            RTRIM(VENDOR)           AS VENDOR,
            RTRIM(MAKE)             AS MAKE,
            RTRIM(MODEL)            AS MODEL,
            RTRIM(DOMICILE)         AS DOMICILE,
            RTRIM(DIVISIONCD)       AS DIVISION,
            LINETOTAL,
            RTRIM(ROTYPE)           AS REPAIR_TYPE,
            PRIORITY
        FROM dbo.VIEW_REPAIR_ORDER
        WHERE ORDERSTATUS IN ('O','P','A','H')
        ORDER BY OPENED ASC
    """)

    today = datetime.now()
    orders = []
    for row in result['rows']:
        unit, ro_num, status, opened, vendor, make, model, domicile, division, cost, ro_type, priority = row
        age_days = (today - opened).days if opened else 0
        orders.append({
            'unit': unit,
            'ro_number': ro_num,
            'status': status,
            'opened': str(opened.date()) if opened else None,
            'age_days': age_days,
            'vendor': vendor,
            'make': make,
            'model': model,
            'domicile': domicile,
            'division': division,
            'cost': float(cost) if cost else 0.0,
            'repair_type': ro_type,
            'priority': priority,
        })

    total_cost = sum(o['cost'] for o in orders)
    avg_age = sum(o['age_days'] for o in orders) / len(orders) if orders else 0

    return {
        'as_of': str(today.date()),
        'open_orders': orders,
        'count': len(orders),
        'total_cost': round(total_cost, 2),
        'avg_age_days': round(avg_age, 1),
    }


def repair_cost_summary(days_back: int = 30) -> dict:
    """Returns repair cost breakdown for the last N days."""
    result = db.run_query('tfw', """
        SELECT
            RTRIM(DIVISIONCD)       AS DIVISION,
            RTRIM(ROTYPE)           AS REPAIR_TYPE,
            COUNT(*)                AS ORDER_COUNT,
            SUM(LINETOTAL)          AS TOTAL_COST,
            AVG(LINETOTAL)          AS AVG_COST,
            MAX(LINETOTAL)          AS MAX_COST
        FROM dbo.VIEW_REPAIR_ORDER
        WHERE CLOSED >= DATEADD(DAY, ?, GETDATE())
          AND ORDERSTATUS = 'C'
        GROUP BY DIVISIONCD, ROTYPE
        ORDER BY TOTAL_COST DESC
    """, [-days_back])

    rows = []
    grand_total = 0
    for row in result['rows']:
        division, ro_type, count, total, avg, max_cost = row
        total = float(total) if total else 0
        grand_total += total
        rows.append({
            'division': division,
            'repair_type': ro_type,
            'order_count': count,
            'total_cost': round(total, 2),
            'avg_cost': round(float(avg), 2) if avg else 0,
            'max_cost': round(float(max_cost), 2) if max_cost else 0,
        })

    return {
        'period_days': days_back,
        'grand_total': round(grand_total, 2),
        'breakdown': rows,
    }


def unit_maintenance_history(unit_number: str, days_back: int = 365) -> dict:
    """Full repair history for a single unit."""
    result = db.run_query('tfw', """
        SELECT
            ROORDERNUMBER,
            RTRIM(ORDERSTATUS)      AS STATUS,
            OPENED,
            CLOSED,
            RTRIM(VENDOR)           AS VENDOR,
            LINETOTAL,
            RTRIM(ROTYPE)           AS REPAIR_TYPE,
            RTRIM(MAKE)             AS MAKE,
            RTRIM(MODEL)            AS MODEL
        FROM dbo.VIEW_REPAIR_ORDER
        WHERE UNITNUMBER = ?
          AND OPENED >= DATEADD(DAY, ?, GETDATE())
        ORDER BY OPENED DESC
    """, [unit_number, -days_back])

    orders = []
    for row in result['rows']:
        ro_num, status, opened, closed, vendor, cost, ro_type, make, model = row
        orders.append({
            'ro_number': ro_num,
            'status': status,
            'opened': str(opened.date()) if opened else None,
            'closed': str(closed.date()) if closed else None,
            'vendor': vendor,
            'cost': round(float(cost), 2) if cost else 0.0,
            'repair_type': ro_type,
            'make': make,
            'model': model,
        })

    total_cost = sum(o['cost'] for o in orders)

    # Also get PM due for this unit
    pm = db.run_query('tfw', """
        SELECT RTRIM(DESCRIPTION), DUEDATE, DUEPERCENT, SCHEDTYPE
        FROM dbo.INTEGRATION_PMDUE
        WHERE UNITNUMBER = ?
        ORDER BY DUEDATE
    """, [unit_number])

    pm_items = [
        {'pm_type': r[0], 'due_date': str(r[1].date()) if r[1] else None,
         'meters_overdue': int(float(r[2])) if r[2] else 0, 'sched_type': r[3]}
        for r in pm['rows']
    ]

    return {
        'unit': unit_number,
        'period_days': days_back,
        'repair_count': len(orders),
        'total_cost': round(total_cost, 2),
        'repairs': orders,
        'pm_items': pm_items,
    }
