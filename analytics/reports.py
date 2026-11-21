"""MEMBER 5 - Dashboard statistics, Pandas analysis and Plotly charts (all from MySQL data)."""
import pandas as pd
import plotly.graph_objects as go

from models.db import fetch_all, fetch_one

GREEN, BLUE, GREY = "#1D9E75", "#2563EB", "#94A3B8"
OPERATING_HOURS_PER_DAY = 12  # assumption used for charger utilization


def _df(sql, args=None):
    return pd.DataFrame(fetch_all(sql, args))


def _html(fig, height=320):
    fig.update_layout(height=height, margin=dict(l=40, r=10, t=10, b=40), plot_bgcolor="white",
                      paper_bgcolor="white", font=dict(family="Inter, system-ui, sans-serif", size=12, color="#334155"),
                      showlegend=False)
    fig.update_xaxes(showgrid=False, linecolor="#CBD5E1")
    fig.update_yaxes(gridcolor="#E2E8F0", zeroline=False)
    return fig.to_html(full_html=False, include_plotlyjs=False, config={"displayModeBar": False, "responsive": True})


def _empty(msg="No data yet"):
    fig = go.Figure()
    fig.add_annotation(text=msg, showarrow=False, font=dict(size=14, color=GREY))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _html(fig, 240)


def _bar(df, x, y, color, ytitle, horizontal=False):
    if df.empty:
        return _empty()
    if horizontal:
        fig = go.Figure(go.Bar(x=df[y], y=df[x], orientation="h", marker_color=color))
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(title=ytitle)
    else:
        fig = go.Figure(go.Bar(x=df[x], y=df[y], marker_color=color))
        fig.update_yaxes(title=ytitle)
    return _html(fig)


def _line(df, x, y, color, ytitle):
    if df.empty:
        return _empty()
    fig = go.Figure(go.Scatter(x=df[x], y=df[y], mode="lines+markers", line=dict(color=color, width=2),
                               marker=dict(size=7)))
    fig.update_yaxes(title=ytitle)
    return _html(fig)


# ---------- admin dashboard ----------
def dashboard_stats():
    return fetch_one("""SELECT
        (SELECT COUNT(*) FROM Users WHERE role='USER') AS users,
        (SELECT COUNT(*) FROM Stations) AS stations,
        (SELECT COUNT(*) FROM Chargers) AS chargers,
        (SELECT COUNT(*) FROM Chargers WHERE status='Available') AS available,
        (SELECT COUNT(*) FROM Chargers WHERE status='Occupied') AS occupied,
        (SELECT COUNT(*) FROM Chargers WHERE status='Maintenance') AS maintenance,
        (SELECT COUNT(*) FROM Reservations) AS reservations,
        (SELECT COUNT(*) FROM Charging_Sessions) AS sessions,
        (SELECT COALESCE(SUM(amount),0) FROM Payments WHERE payment_status='Success') AS revenue""")


def daily_sessions(days=30):
    return _df("""SELECT DATE(start_time) AS day, COUNT(*) AS sessions FROM Charging_Sessions
                   WHERE start_time >= DATE_SUB(CURDATE(), INTERVAL %s DAY) GROUP BY DATE(start_time) ORDER BY day""", (days,))


def monthly_energy():
    return _df("""SELECT DATE_FORMAT(start_time,'%%Y-%%m') AS month, ROUND(SUM(energy_kwh),2) AS kwh
                    FROM Charging_Sessions WHERE status='Completed' GROUP BY month ORDER BY month""")


def monthly_revenue():
    return _df("""SELECT DATE_FORMAT(paid_at,'%%Y-%%m') AS month, ROUND(SUM(amount),2) AS revenue
                    FROM Payments WHERE payment_status='Success' GROUP BY month ORDER BY month""")


def station_activity():
    return _df("""SELECT s.station_name, COUNT(cs.session_id) AS sessions, COALESCE(ROUND(SUM(cs.energy_kwh),2),0) AS kwh
                    FROM Stations s LEFT JOIN Chargers c ON c.station_id=s.station_id
                    LEFT JOIN Reservations r ON r.charger_id=c.charger_id
                    LEFT JOIN Charging_Sessions cs ON cs.reservation_id=r.reservation_id
                   GROUP BY s.station_id, s.station_name ORDER BY sessions DESC""")


def charger_utilization(days=30):
    df = _df("""SELECT c.charger_id, CONCAT(s.station_name, ' / ', c.charger_code) AS charger,
                       COUNT(cs.session_id) AS sessions,
                       COALESCE(SUM(TIMESTAMPDIFF(MINUTE, cs.start_time, cs.end_time)),0)/60 AS hours
                  FROM Chargers c JOIN Stations s ON s.station_id=c.station_id
                  LEFT JOIN Reservations r ON r.charger_id=c.charger_id
                  LEFT JOIN Charging_Sessions cs ON cs.reservation_id=r.reservation_id
                       AND cs.status='Completed' AND cs.start_time >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
                 GROUP BY c.charger_id, charger""", (days,))
    if not df.empty:
        df["hours"] = df["hours"].astype(float).round(2)
        df["utilization_pct"] = (df["hours"] / (days * OPERATING_HOURS_PER_DAY) * 100).round(1)
        df = df.sort_values("utilization_pct", ascending=False)
    return df


def admin_dashboard_charts():
    d = daily_sessions()
    return {
        "daily": _bar(d.assign(day=d["day"].astype(str)) if not d.empty else d, "day", "sessions", GREEN, "Sessions"),
        "energy": _bar(monthly_energy(), "month", "kwh", BLUE, "kWh"),
        "revenue": _bar(monthly_revenue(), "month", "revenue", GREEN, "Revenue (₹)"),
        "stations": _bar(station_activity(), "station_name", "sessions", BLUE, "Sessions", horizontal=True),
    }


# ---------- reports page ----------
def reports_page():
    totals = fetch_one("""SELECT COUNT(*) AS sessions, COALESCE(SUM(energy_kwh),0) AS kwh
                            FROM Charging_Sessions WHERE status='Completed'""")
    st = station_activity()
    util = charger_utilization()
    mrev = monthly_revenue()
    return {
        "totals": totals,
        "top_station": st.iloc[0].to_dict() if not st.empty and st.iloc[0]["sessions"] > 0 else None,
        "chart_stations": _bar(st, "station_name", "sessions", BLUE, "Sessions", horizontal=True),
        "chart_energy": _bar(monthly_energy(), "month", "kwh", BLUE, "kWh"),
        "chart_revenue": _line(mrev, "month", "revenue", GREEN, "Revenue (₹)"),
        "chart_util": _bar(util.head(12), "charger", "utilization_pct", GREEN, "Utilization (%)", horizontal=True),
        "util_rows": util.to_dict("records"),
        "station_rows": st.to_dict("records"),
        "window_hours": OPERATING_HOURS_PER_DAY,
    }


# ---------- user dashboard ----------
def user_history_chart(uid):
    df = _df("""SELECT DATE_FORMAT(cs.start_time,'%%d %%b') AS day, cs.energy_kwh AS kwh
                  FROM Charging_Sessions cs JOIN Reservations r ON r.reservation_id=cs.reservation_id
                 WHERE r.user_id=%s AND cs.status='Completed' ORDER BY cs.start_time DESC LIMIT 10""", (uid,))
    if df.empty:
        return _empty("Complete a charging session to see your history")
    df["kwh"] = df["kwh"].astype(float)
    return _bar(df.iloc[::-1], "day", "kwh", GREEN, "Energy (kWh)")
