"""
Operations analyst queries against TMW_Test.
All public functions return structured dicts ready for English formatting or export.
"""
import sys
sys.path.insert(0, 'c:/Claud_AI_Test')
import db
from datetime import datetime


def active_loads_summary() -> dict:
    """Returns a summary of current active orders by status."""
    # Status counts
    status_result = db.run_query('tmw', """
        SELECT
            ord_status,
            COUNT(*) AS cnt
        FROM dbo.orderheader
        WHERE ord_status NOT IN ('CMP','CAN','C','V','X')
        GROUP BY ord_status
        ORDER BY cnt DESC
    """)

    STATUS_LABELS = {
        'A': 'Available',
        'D': 'Dispatched',
        'P': 'Planned',
        'Q': 'Quoted',
        'R': 'Ready to Bill',
        'I': 'In Progress',
        'H': 'On Hold',
        'N': 'New',
    }

    statuses = {}
    total = 0
    for row in status_result['rows']:
        code, cnt = row
        label = STATUS_LABELS.get(code, code)
        statuses[label] = cnt
        total += cnt

    # Late loads: dispatched but past expected delivery
    late_result = db.run_query('tmw', """
        SELECT COUNT(*) AS late_count
        FROM dbo.orderheader o
        JOIN dbo.stops s ON o.ord_hdrnumber = s.ord_hdrnumber
        WHERE o.ord_status IN ('D','I','A')
          AND s.stp_type = 'D'
          AND s.stp_schdtlatest < GETDATE()
          AND s.stp_status NOT IN ('A','X')
    """)
    late_count = late_result['rows'][0][0] if late_result['rows'] else 0

    # Unassigned loads (no tractor)
    unassigned_result = db.run_query('tmw', """
        SELECT COUNT(*) FROM dbo.orderheader
        WHERE ord_status IN ('A','P','N')
          AND ord_hdrnumber NOT IN (
              SELECT DISTINCT ord_hdrnumber FROM dbo.legheader
              WHERE lgh_tractor IS NOT NULL AND lgh_tractor NOT IN ('UNKNOWN','')
          )
    """)
    unassigned = unassigned_result['rows'][0][0] if unassigned_result['rows'] else 0

    # Top 5 customers with active loads
    cust_result = db.run_query('tmw', """
        SELECT TOP 5
            c.cmp_name,
            COUNT(*) AS load_count
        FROM dbo.orderheader o
        JOIN dbo.company c ON o.ord_customer = c.cmp_id
        WHERE o.ord_status NOT IN ('C','V','X')
        GROUP BY c.cmp_name
        ORDER BY load_count DESC
    """)
    top_customers = [{'customer': r[0], 'loads': r[1]} for r in cust_result['rows']]

    return {
        'as_of': str(datetime.now()),
        'total_active': total,
        'by_status': statuses,
        'late_loads': late_count,
        'unassigned_loads': unassigned,
        'top_customers': top_customers,
    }


def driver_status() -> dict:
    """Returns driver availability and assignment summary."""
    result = db.run_query('tmw', """
        SELECT
            mpp_type,
            mpp_status,
            COUNT(*) AS cnt
        FROM dbo.manpowerprofile
        WHERE mpp_status NOT IN ('X','I')
        GROUP BY mpp_type, mpp_status
        ORDER BY cnt DESC
    """)

    STATUS_LABELS = {
        'AVL': 'Available',
        'HLD': 'On Hold',
        'OUT': 'Out of Service',
        'LAY': 'Layover',
        'DRV': 'Driving',
        'STP': 'At Stop',
        'DSP': 'Dispatched',
    }

    summary = {}
    total = 0
    for row in result['rows']:
        mpp_type, status, cnt = row
        label = STATUS_LABELS.get(status, status)
        key = f"{mpp_type} - {label}"
        summary[key] = cnt
        total += cnt

    available = sum(v for k, v in summary.items() if 'Available' in k)

    return {
        'as_of': str(datetime.now()),
        'total_drivers': total,
        'available': available,
        'by_type_status': summary,
    }


def revenue_summary(days_back: int = 7) -> dict:
    """Revenue and cost summary from legheader for the last N days."""
    result = db.run_query('tmw', """
        SELECT
            CAST(lgh_startdate AS DATE)     AS run_date,
            COUNT(*)                        AS leg_count,
            SUM(lgh_revenue)                AS total_revenue,
            SUM(lgh_cost)                   AS total_cost,
            SUM(lgh_odometerend - lgh_odometerstart) AS total_miles,
            SUM(CASE WHEN lgh_revenue > 0
                THEN lgh_odometerend - lgh_odometerstart ELSE 0 END) AS loaded_miles
        FROM dbo.legheader
        WHERE lgh_startdate >= DATEADD(DAY, ?, GETDATE())
          AND lgh_startdate IS NOT NULL
        GROUP BY CAST(lgh_startdate AS DATE)
        ORDER BY run_date DESC
    """, [-days_back])

    daily = []
    total_rev = 0
    total_cost = 0
    total_miles = 0
    total_loaded = 0

    for row in result['rows']:
        run_date, legs, rev, cost, miles, loaded = row
        rev = float(rev) if rev else 0
        cost = float(cost) if cost else 0
        miles = float(miles) if miles else 0
        loaded = float(loaded) if loaded else 0
        total_rev += rev
        total_cost += cost
        total_miles += miles
        total_loaded += loaded
        rev_per_mile = round(rev / miles, 2) if miles > 0 else 0
        daily.append({
            'date': str(run_date),
            'legs': legs,
            'revenue': round(rev, 2),
            'cost': round(cost, 2),
            'miles': round(miles),
            'loaded_miles': round(loaded),
            'revenue_per_mile': rev_per_mile,
        })

    loaded_pct = round((total_loaded / total_miles * 100), 1) if total_miles > 0 else 0
    rev_per_mile = round(total_rev / total_miles, 2) if total_miles > 0 else 0

    return {
        'period_days': days_back,
        'total_revenue': round(total_rev, 2),
        'total_cost': round(total_cost, 2),
        'total_miles': round(total_miles),
        'loaded_mile_pct': loaded_pct,
        'revenue_per_mile': rev_per_mile,
        'daily': daily,
    }


def on_time_performance(days_back: int = 30) -> dict:
    """On-time pickup and delivery performance for the last N days."""
    result = db.run_query('tmw', """
        SELECT
            stp_type,
            COUNT(*)                                        AS total_stops,
            SUM(CASE WHEN stp_status = 'A'
                AND stp_arrivaldate <= stp_schdtlatest
                THEN 1 ELSE 0 END)                          AS on_time,
            SUM(CASE WHEN stp_status = 'A'
                AND stp_arrivaldate > stp_schdtlatest
                THEN 1 ELSE 0 END)                          AS late,
            AVG(DATEDIFF(MINUTE, stp_schdtlatest, stp_arrivaldate)) AS avg_late_mins
        FROM dbo.stops
        WHERE stp_type IN ('P','D')
          AND stp_status = 'A'
          AND stp_arrivaldate >= DATEADD(DAY, ?, GETDATE())
          AND stp_schdtlatest IS NOT NULL
        GROUP BY stp_type
    """, [-days_back])

    TYPE_LABELS = {'P': 'Pickup', 'D': 'Delivery'}
    performance = {}
    for row in result['rows']:
        stp_type, total, on_time, late, avg_late = row
        on_time = on_time or 0
        late = late or 0
        pct = round(on_time / total * 100, 1) if total > 0 else 0
        performance[TYPE_LABELS.get(stp_type, stp_type)] = {
            'total': total,
            'on_time': on_time,
            'late': late,
            'on_time_pct': pct,
            'avg_late_minutes': int(avg_late) if avg_late else 0,
        }

    return {
        'period_days': days_back,
        'performance': performance,
    }


def fleet_utilization() -> dict:
    """Tractor count vs active assignments."""
    total_tractors = db.run_query('tmw', """
        SELECT COUNT(*) FROM dbo.tractorprofile
        WHERE trc_status NOT IN ('X','I')
    """)

    assigned = db.run_query('tmw', """
        SELECT COUNT(DISTINCT lgh_tractor)
        FROM dbo.legheader
        WHERE lgh_outstatus NOT IN ('CMP','CAN')
          AND lgh_tractor IS NOT NULL
          AND lgh_tractor NOT IN ('UNKNOWN','')
    """)

    total = total_tractors['rows'][0][0]
    active = assigned['rows'][0][0]
    idle = total - active
    utilization_pct = round(active / total * 100, 1) if total > 0 else 0

    return {
        'as_of': str(datetime.now()),
        'total_tractors': total,
        'active': active,
        'idle': idle,
        'utilization_pct': utilization_pct,
    }
