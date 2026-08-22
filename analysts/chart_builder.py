"""
Builds matplotlib charts from analyst data dicts.
Returns the file path of the saved PNG.
"""
import matplotlib
matplotlib.use('Agg')  # non-interactive backend for server use
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from datetime import datetime
import os

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "outputs", "charts")


def _filename(label: str) -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    return os.path.join(OUTPUT_DIR, f"{label}_{ts}.png")


def pm_status_chart(data: dict) -> str:
    """Bar chart: PM status breakdown — Critical / Overdue / Upcoming / OK."""
    labels = ['Critical', 'Overdue', 'Upcoming\n(30 days)', 'OK']
    counts = [len(data['critical']), len(data['overdue']), len(data['upcoming']), data['ok_count']]
    colors = ['#FF4444', '#FF8800', '#FFD700', '#44BB44']

    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.bar(labels, counts, color=colors, edgecolor='white', linewidth=1.2)

    for bar, count in zip(bars, counts):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.3,
                str(count), ha='center', va='bottom', fontweight='bold', fontsize=12)

    ax.set_title(f"Fleet PM Status  |  As of {data['as_of']}", fontsize=14, fontweight='bold', pad=15)
    ax.set_ylabel("Number of PM Items")
    ax.set_ylim(0, max(counts) * 1.2 + 1)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    fig.tight_layout()

    path = _filename("PM_Status")
    fig.savefig(path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    return path


def open_ro_age_chart(data: dict) -> str:
    """Horizontal bar chart: open ROs by age bucket."""
    buckets = {'0–2 days': 0, '3–5 days': 0, '6–10 days': 0, '11–20 days': 0, '21+ days': 0}
    for o in data['open_orders']:
        age = o['age_days']
        if age <= 2:
            buckets['0–2 days'] += 1
        elif age <= 5:
            buckets['3–5 days'] += 1
        elif age <= 10:
            buckets['6–10 days'] += 1
        elif age <= 20:
            buckets['11–20 days'] += 1
        else:
            buckets['21+ days'] += 1

    colors = ['#44BB44', '#88CC44', '#FFD700', '#FF8800', '#FF4444']
    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.barh(list(buckets.keys()), list(buckets.values()), color=colors)

    for bar, val in zip(bars, buckets.values()):
        ax.text(bar.get_width() + 0.1, bar.get_y() + bar.get_height() / 2,
                str(val), va='center', fontweight='bold')

    ax.set_title(f"Open Repair Orders by Age  |  {data['count']} total  |  ${data['total_cost']:,.0f} total cost",
                 fontsize=13, fontweight='bold', pad=12)
    ax.set_xlabel("Number of Work Orders")
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    fig.tight_layout()

    path = _filename("Open_RO_Age")
    fig.savefig(path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    return path


def revenue_trend_chart(data: dict) -> str:
    """Line chart: daily revenue and cost over the period."""
    daily = sorted(data['daily'], key=lambda x: x['date'])
    dates = [d['date'] for d in daily]
    revenue = [d['revenue'] for d in daily]
    costs = [d['cost'] for d in daily]
    rpm = [d['revenue_per_mile'] for d in daily]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)

    ax1.plot(dates, revenue, color='#1F77B4', marker='o', linewidth=2, label='Revenue')
    ax1.plot(dates, costs, color='#FF4444', marker='s', linewidth=2, linestyle='--', label='Cost')
    ax1.fill_between(dates, revenue, costs, alpha=0.1, color='#1F77B4')
    ax1.set_ylabel("Dollars ($)")
    ax1.set_title(f"Revenue & Cost — Last {data['period_days']} Days  |  Total: ${data['total_revenue']:,.0f}",
                  fontsize=13, fontweight='bold')
    ax1.legend()
    ax1.spines['top'].set_visible(False)
    ax1.spines['right'].set_visible(False)
    ax1.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f'${x:,.0f}'))

    ax2.bar(dates, rpm, color='#2CA02C', alpha=0.8)
    ax2.set_ylabel("Rev / Mile ($)")
    ax2.set_xlabel("Date")
    ax2.set_title(f"Revenue per Mile  |  Avg: ${data['revenue_per_mile']:.2f}  |  Loaded Miles: {data['loaded_mile_pct']}%",
                  fontsize=11)
    ax2.spines['top'].set_visible(False)
    ax2.spines['right'].set_visible(False)
    plt.xticks(rotation=45, ha='right')

    fig.tight_layout()
    path = _filename("Revenue_Trend")
    fig.savefig(path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    return path


def on_time_chart(data: dict) -> str:
    """Grouped bar chart: on-time vs late for pickups and deliveries."""
    categories = list(data['performance'].keys())
    on_time_vals = [data['performance'][c]['on_time'] for c in categories]
    late_vals = [data['performance'][c]['late'] for c in categories]
    pcts = [data['performance'][c]['on_time_pct'] for c in categories]

    x = range(len(categories))
    width = 0.35

    fig, ax = plt.subplots(figsize=(8, 5))
    b1 = ax.bar([i - width/2 for i in x], on_time_vals, width, color='#44BB44', label='On Time')
    b2 = ax.bar([i + width/2 for i in x], late_vals, width, color='#FF4444', label='Late')

    for i, pct in enumerate(pcts):
        ax.text(i, max(on_time_vals[i], late_vals[i]) + 10,
                f"{pct}%", ha='center', fontweight='bold', fontsize=13)

    ax.set_xticks(list(x))
    ax.set_xticklabels(categories, fontsize=12)
    ax.set_ylabel("Stop Count")
    ax.set_title(f"On-Time Performance — Last {data['period_days']} Days", fontsize=13, fontweight='bold')
    ax.legend()
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    fig.tight_layout()

    path = _filename("OnTime_Performance")
    fig.savefig(path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    return path


def fleet_utilization_chart(data: dict) -> str:
    """Donut chart: active vs idle tractors."""
    sizes = [data['active'], data['idle']]
    labels = [f"Active ({data['active']})", f"Idle ({data['idle']})"]
    colors = ['#1F77B4', '#AAAAAA']

    fig, ax = plt.subplots(figsize=(6, 6))
    wedges, texts = ax.pie(sizes, labels=labels, colors=colors, startangle=90,
                           wedgeprops=dict(width=0.5))
    ax.text(0, 0, f"{data['utilization_pct']}%\nUtilized",
            ha='center', va='center', fontsize=18, fontweight='bold')
    ax.set_title(f"Fleet Utilization — {data['total_tractors']} Total Tractors", fontsize=13, fontweight='bold')

    path = _filename("Fleet_Utilization")
    fig.savefig(path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    return path
