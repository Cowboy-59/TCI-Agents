"""
DBA Analyst MCP Server
Provides plain-English answers, Excel reports, and charts for
TMW Suite (operations) and TFW Fleet Maintenance (maintenance).

Database keys: 'tfw' = TFW_TEST2 (maintenance), 'tmw' = TMW_Test (operations)
Unit numbers: tractors = 3-4 digits, trailers = 3-5 digits, no letters.
"""
import json
import os

from mcp.server.fastmcp import FastMCP
from analysts import maintenance, operations, excel_builder, chart_builder

MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("MCP_PORT", "8767"))

mcp = FastMCP(
    "Fleet DBA Analyst",
    instructions=(
        "Plain-English analyst for TMW Suite (operations) and TFW Fleet Maintenance. "
        "Returns text summaries, Excel spreadsheets, and charts."
    ),
    host=MCP_HOST,
    port=MCP_PORT,
)


# ── Maintenance Tools (TFW) ───────────────────────────────────────────────────

@mcp.tool()
def pm_status_report(output: str = "text") -> str:
    """
    Preventive Maintenance status report across the entire active fleet.
    Classifies each PM item as Critical, Overdue, or Upcoming (within 30 days).

    Args:
        output: 'text' for English summary, 'excel' for spreadsheet file,
                'chart' for PNG bar chart, 'all' for all three.
    """
    data = maintenance.pm_status()
    results = {}

    if output in ('text', 'all'):
        c = len(data['critical'])
        o = len(data['overdue'])
        u = len(data['upcoming'])
        total = data['total']

        lines = [
            f"PM Status Report — {data['as_of']}",
            f"{'='*45}",
            f"Total PM items tracked: {total}",
            f"  CRITICAL  (>90 days or >10k miles overdue): {c}",
            f"  OVERDUE   (past due date): {o}",
            f"  UPCOMING  (due within 30 days): {u}",
            f"  OK: {data['ok_count']}",
            "",
        ]

        if data['critical']:
            lines.append("TOP CRITICAL UNITS:")
            for item in data['critical'][:5]:
                lines.append(
                    f"  Unit {item['unit']} — {item['pm_type']} — "
                    f"Due {item['due_date']} ({item['days_overdue']} days overdue) — "
                    f"{item['make']} {item['model']} @ {item['domicile']}"
                )

        if data['overdue']:
            lines.append("")
            lines.append("OVERDUE (first 5):")
            for item in data['overdue'][:5]:
                lines.append(
                    f"  Unit {item['unit']} — {item['pm_type']} — "
                    f"Due {item['due_date']} ({item['days_overdue']} days overdue)"
                )

        if data['upcoming']:
            lines.append("")
            lines.append("UPCOMING (next 30 days):")
            for item in data['upcoming'][:5]:
                lines.append(
                    f"  Unit {item['unit']} — {item['pm_type']} — "
                    f"Due {item['due_date']}"
                )

        results['text'] = "\n".join(lines)

    if output in ('excel', 'all'):
        path = excel_builder.pm_status_excel(data)
        results['excel'] = f"Excel saved: {path}"

    if output in ('chart', 'all'):
        path = chart_builder.pm_status_chart(data)
        results['chart'] = f"Chart saved: {path}"

    return json.dumps(results if output == 'all' else list(results.values())[0])


@mcp.tool()
def open_repair_orders_report(output: str = "text") -> str:
    """
    All currently open repair/work orders with age, cost, and unit details.

    Args:
        output: 'text', 'excel', 'chart', or 'all'
    """
    data = maintenance.open_repair_orders()
    results = {}

    if output in ('text', 'all'):
        lines = [
            f"Open Repair Orders — {data['as_of']}",
            f"{'='*45}",
            f"Total open orders: {data['count']}",
            f"Total cost exposure: ${data['total_cost']:,.2f}",
            f"Average age: {data['avg_age_days']} days",
            "",
        ]

        aging = {'0-2d': 0, '3-5d': 0, '6-10d': 0, '11-20d': 0, '21+d': 0}
        for o in data['open_orders']:
            age = o['age_days']
            if age <= 2: aging['0-2d'] += 1
            elif age <= 5: aging['3-5d'] += 1
            elif age <= 10: aging['6-10d'] += 1
            elif age <= 20: aging['11-20d'] += 1
            else: aging['21+d'] += 1

        lines.append("AGE BREAKDOWN:")
        for bucket, cnt in aging.items():
            lines.append(f"  {bucket}: {cnt} orders")

        old = [o for o in data['open_orders'] if o['age_days'] > 10]
        if old:
            lines.append("")
            lines.append(f"OLDEST OPEN ORDERS (>{10} days):")
            for o in sorted(old, key=lambda x: -x['age_days'])[:5]:
                lines.append(
                    f"  Unit {o['unit']} — RO#{o['ro_number']} — "
                    f"{o['age_days']} days old — ${o['cost']:,.2f} — {o['repair_type']}"
                )

        results['text'] = "\n".join(lines)

    if output in ('excel', 'all'):
        path = excel_builder.open_ro_excel(data)
        results['excel'] = f"Excel saved: {path}"

    if output in ('chart', 'all'):
        path = chart_builder.open_ro_age_chart(data)
        results['chart'] = f"Chart saved: {path}"

    return json.dumps(results if output == 'all' else list(results.values())[0])


@mcp.tool()
def repair_cost_report(days_back: int = 30, output: str = "text") -> str:
    """
    Repair cost summary by division and repair type for the last N days.

    Args:
        days_back: How many days to look back (default 30)
        output: 'text', 'excel', or 'all'
    """
    data = maintenance.repair_cost_summary(days_back)
    results = {}

    if output in ('text', 'all'):
        lines = [
            f"Repair Cost Report — Last {days_back} Days",
            f"{'='*45}",
            f"Grand total: ${data['grand_total']:,.2f}",
            "",
            "BREAKDOWN BY DIVISION / REPAIR TYPE:",
        ]
        for row in data['breakdown'][:10]:
            lines.append(
                f"  {row['division'] or 'N/A'} | {row['repair_type'] or 'N/A'} — "
                f"{row['order_count']} orders — "
                f"Total: ${row['total_cost']:,.2f} — Avg: ${row['avg_cost']:,.2f}"
            )
        results['text'] = "\n".join(lines)

    if output in ('excel', 'all'):
        path = excel_builder.repair_cost_excel(data)
        results['excel'] = f"Excel saved: {path}"

    return json.dumps(results if output == 'all' else list(results.values())[0])


@mcp.tool()
def unit_history(unit_number: str, days_back: int = 365, output: str = "text") -> str:
    """
    Full maintenance history for a single unit (tractor or trailer).
    Shows all repairs in the period plus current PM due items.

    Args:
        unit_number: The unit number (e.g. '1102' or '10053')
        days_back: How many days of history to return (default 365)
        output: 'text' or 'excel'
    """
    data = maintenance.unit_maintenance_history(unit_number, days_back)
    results = {}

    if output in ('text', 'all'):
        lines = [
            f"Maintenance History — Unit {data['unit']}",
            f"{'='*45}",
            f"Period: Last {days_back} days",
            f"Total repairs: {data['repair_count']}",
            f"Total cost: ${data['total_cost']:,.2f}",
            "",
        ]

        if data['pm_items']:
            lines.append("PM STATUS:")
            for pm in data['pm_items']:
                overdue = f" — {pm['days_overdue']}d overdue" if pm.get('days_overdue', 0) > 0 else ""
                lines.append(f"  {pm['pm_type']} — Due: {pm['due_date']}{overdue}")
            lines.append("")

        if data['repairs']:
            lines.append("REPAIR HISTORY (most recent first):")
            for r in data['repairs'][:10]:
                lines.append(
                    f"  {r['opened']} — {r['repair_type']} — "
                    f"${r['cost']:,.2f} — {r['vendor'] or 'Internal'} — {r['status']}"
                )

        results['text'] = "\n".join(lines)

    return json.dumps(results if output == 'all' else list(results.values())[0])


# ── Operations Tools (TMW) ────────────────────────────────────────────────────

@mcp.tool()
def active_loads_report(output: str = "text") -> str:
    """
    Current active load summary: status counts, late loads, unassigned,
    and top customers.

    Args:
        output: 'text' or 'all'
    """
    data = operations.active_loads_summary()
    results = {}

    if output in ('text', 'all'):
        lines = [
            f"Active Loads Summary — {data['as_of']}",
            f"{'='*45}",
            f"Total active orders: {data['total_active']}",
            f"  Late loads: {data['late_loads']}",
            f"  Unassigned loads: {data['unassigned_loads']}",
            "",
            "BY STATUS:",
        ]
        for status, cnt in data['by_status'].items():
            lines.append(f"  {status}: {cnt}")

        if data['top_customers']:
            lines.append("")
            lines.append("TOP CUSTOMERS (active loads):")
            for c in data['top_customers']:
                lines.append(f"  {c['customer']}: {c['loads']} loads")

        results['text'] = "\n".join(lines)

    return json.dumps(results if output == 'all' else list(results.values())[0])


@mcp.tool()
def driver_status_report(output: str = "text") -> str:
    """
    Driver count and availability summary.

    Args:
        output: 'text' or 'all'
    """
    data = operations.driver_status()
    results = {}

    if output in ('text', 'all'):
        lines = [
            f"Driver Status — {data['as_of']}",
            f"{'='*45}",
            f"Total active drivers: {data['total_drivers']}",
            f"Available now: {data['available']}",
            "",
            "BY TYPE / STATUS:",
        ]
        for key, cnt in data['by_type_status'].items():
            lines.append(f"  {key}: {cnt}")
        results['text'] = "\n".join(lines)

    return json.dumps(results if output == 'all' else list(results.values())[0])


@mcp.tool()
def revenue_report(days_back: int = 7, output: str = "text") -> str:
    """
    Revenue, cost, miles, and revenue-per-mile for the last N days.

    Args:
        days_back: Days to look back (default 7)
        output: 'text', 'excel', 'chart', or 'all'
    """
    data = operations.revenue_summary(days_back)
    results = {}

    if output in ('text', 'all'):
        lines = [
            f"Revenue Report — Last {days_back} Days",
            f"{'='*45}",
            f"Total revenue:   ${data['total_revenue']:>12,.2f}",
            f"Total cost:      ${data['total_cost']:>12,.2f}",
            f"Total miles:      {data['total_miles']:>12,}",
            f"Loaded mile %:    {data['loaded_mile_pct']:>11}%",
            f"Revenue/mile:    ${data['revenue_per_mile']:>12.2f}",
            "",
            "DAILY BREAKDOWN:",
        ]
        for d in data['daily']:
            lines.append(
                f"  {d['date']} — Rev: ${d['revenue']:>10,.2f} — "
                f"Miles: {d['miles']:>7,} — RPM: ${d['revenue_per_mile']:.2f}"
            )
        results['text'] = "\n".join(lines)

    if output in ('excel', 'all'):
        path = excel_builder.revenue_excel(data)
        results['excel'] = f"Excel saved: {path}"

    if output in ('chart', 'all'):
        path = chart_builder.revenue_trend_chart(data)
        results['chart'] = f"Chart saved: {path}"

    return json.dumps(results if output == 'all' else list(results.values())[0])


@mcp.tool()
def on_time_report(days_back: int = 30, output: str = "text") -> str:
    """
    On-time pickup and delivery performance for the last N days.

    Args:
        days_back: Days to look back (default 30)
        output: 'text', 'chart', or 'all'
    """
    data = operations.on_time_performance(days_back)
    results = {}

    if output in ('text', 'all'):
        lines = [
            f"On-Time Performance — Last {days_back} Days",
            f"{'='*45}",
        ]
        for stop_type, perf in data['performance'].items():
            lines.append(
                f"{stop_type}: {perf['on_time_pct']}% on time "
                f"({perf['on_time']:,} on time, {perf['late']:,} late of {perf['total']:,} stops)"
            )
            if perf['avg_late_minutes'] > 0:
                hours = perf['avg_late_minutes'] // 60
                mins = perf['avg_late_minutes'] % 60
                lines.append(f"  Average late time: {hours}h {mins}m")
        results['text'] = "\n".join(lines)

    if output in ('chart', 'all'):
        path = chart_builder.on_time_chart(data)
        results['chart'] = f"Chart saved: {path}"

    return json.dumps(results if output == 'all' else list(results.values())[0])


@mcp.tool()
def fleet_utilization_report(output: str = "text") -> str:
    """
    Fleet utilization: active vs idle tractors right now.

    Args:
        output: 'text', 'chart', or 'all'
    """
    data = operations.fleet_utilization()
    results = {}

    if output in ('text', 'all'):
        results['text'] = (
            f"Fleet Utilization — {data['as_of']}\n"
            f"{'='*45}\n"
            f"Total tractors: {data['total_tractors']}\n"
            f"Active (on load): {data['active']}\n"
            f"Idle: {data['idle']}\n"
            f"Utilization: {data['utilization_pct']}%"
        )

    if output in ('chart', 'all'):
        path = chart_builder.fleet_utilization_chart(data)
        results['chart'] = f"Chart saved: {path}"

    return json.dumps(results if output == 'all' else list(results.values())[0])


# ── Cross-System Tool ─────────────────────────────────────────────────────────

@mcp.tool()
def fleet_health_vs_ops() -> str:
    """
    Cross-system report: identifies tractors that are both on an active load
    AND overdue for preventive maintenance. A critical safety and compliance alert.
    """
    import db

    # Active tractor assignments in TMW
    tmw_result = db.run_query('tmw', """
        SELECT DISTINCT lgh_tractor
        FROM dbo.legheader
        WHERE lgh_status IN ('A','D')
          AND lgh_tractor IS NOT NULL
          AND lgh_tractor NOT IN ('UNKNOWN','')
    """)
    active_tractors = {str(r[0]).strip() for r in tmw_result['rows']}

    # Overdue PMs in TFW
    tfw_result = db.run_query('tfw', """
        SELECT UNITNUMBER, RTRIM(DESCRIPTION), DUEDATE, DUEPERCENT
        FROM dbo.INTEGRATION_PMDUE
        WHERE ACTIVCODE = 'A'
          AND (DUEDATE < GETDATE() OR DUEPERCENT > 0)
    """)

    conflicts = []
    for row in tfw_result['rows']:
        unit, pm_type, due_date, meters_over = row
        if str(unit).strip() in active_tractors:
            conflicts.append({
                'unit': unit,
                'pm_type': pm_type.strip() if pm_type else '',
                'due_date': str(due_date.date()) if due_date else '',
                'meters_overdue': int(float(meters_over)) if meters_over else 0,
            })

    lines = [
        "Fleet Health vs Operations — Conflict Report",
        "=" * 45,
        f"Active tractors on load: {len(active_tractors)}",
        f"Tractors on load WITH overdue PM: {len({c['unit'] for c in conflicts})}",
        "",
    ]

    if conflicts:
        lines.append("UNITS ON ACTIVE LOAD WITH OVERDUE PM:")
        seen = set()
        for c in sorted(conflicts, key=lambda x: x['due_date']):
            tag = c['unit']
            marker = " *** NEW ***" if tag not in seen else ""
            seen.add(tag)
            lines.append(
                f"  Unit {c['unit']}{marker} — {c['pm_type']} — "
                f"Due {c['due_date']}"
            )
    else:
        lines.append("No conflicts found — all active tractors are current on PMs.")

    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
