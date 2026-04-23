import os, warnings
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, html, dcc, Input, Output
from influxdb_client import InfluxDBClient
from influxdb_client.client.warnings import MissingPivotFunction
from datetime import datetime

warnings.simplefilter("ignore", MissingPivotFunction)
warnings.filterwarnings("ignore", category=FutureWarning)

INFLUX_URL    = os.getenv("INFLUX_URL",    "http://influxdb:8086")
INFLUX_TOKEN  = os.getenv("INFLUX_TOKEN",  "ravens-super-secret-token")
INFLUX_ORG    = os.getenv("INFLUX_ORG",    "ravens-analytics")
INFLUX_BUCKET = os.getenv("INFLUX_BUCKET", "gameday-stats")
DASH_PORT     = int(os.getenv("DASH_PORT", "8050"))

client    = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
query_api = client.query_api()

def query_global(minutes=1):
    q = f'''
    from(bucket: "{INFLUX_BUCKET}")
      |> range(start: -{minutes}m)
      |> filter(fn: (r) => r._measurement == "nfl_global_stats")
      |> filter(fn: (r) => r._field == "sales" or r._field == "mentions")
      |> sum()
      |> pivot(rowKey:["team", "player", "region"], columnKey: ["_field"], valueColumn: "_value")
    '''
    try:
        df = query_api.query_data_frame(q)
        if type(df) is list: df = pd.concat(df)
        return df if not df.empty else pd.DataFrame()
    except Exception:
        return pd.DataFrame()

def query_noise(minutes=2):
    q = f'''
    from(bucket: "{INFLUX_BUCKET}")
      |> range(start: -{minutes}m)
      |> filter(fn: (r) => r._measurement == "nfl_global_stats")
      |> filter(fn: (r) => r._field == "noise_db")
      |> last()
    '''
    try:
        df = query_api.query_data_frame(q)
        if type(df) is list: df = pd.concat(df)
        return df if not df.empty else pd.DataFrame()
    except Exception:
        return pd.DataFrame()

def make_kpi(title, value, color="#000000"):
    return html.Div(style={'flex': '1', 'backgroundColor': '#FFFFFF', 'border': '1px solid #E0E0E0', 'borderRadius': '8px', 'padding': '20px', 'textAlign': 'center', 'boxShadow': '0 2px 4px rgba(0,0,0,0.05)'}, children=[
        html.Div(title, style={'color': '#666666', 'fontSize': '14px', 'marginBottom': '10px', 'fontWeight': '600', 'textTransform': 'uppercase'}),
        html.Div(value, style={'color': color, 'fontSize': '36px', 'fontWeight': '800'})
    ])


app = Dash(__name__, title="NFL Global Analytics")
app.layout = html.Div(style={'backgroundColor': '#F4F7F9', 'color': '#000000', 'fontFamily': 'Segoe UI, Roboto, sans-serif', 'padding': '30px'}, children=[
    
    html.Div([
        html.H1("Monitor de Operaciones — NFL Global", style={'margin': '0', 'fontWeight': '800', 'color': '#1A1A1A'}),
        html.Div(id="last-updated", style={'color': '#666666', 'fontSize': '14px', 'marginTop': '5px'}),
    ], style={'marginBottom': '30px', 'borderLeft': '5px solid #C9A84C', 'paddingLeft': '20px'}),

    html.Div(id="kpis-container", style={'display': 'flex', 'gap': '20px', 'marginBottom': '30px'}),

    html.Div(style={'display': 'flex', 'gap': '20px', 'marginBottom': '30px'}, children=[
        
        html.Div(style={'flex': '7', 'backgroundColor': '#FFFFFF', 'border': '1px solid #E0E0E0', 'borderRadius': '8px', 'padding': '20px', 'boxShadow': '0 2px 4px rgba(0,0,0,0.05)'}, children=[
            html.H3("Mapa de Ruido en Estadios (dB)", style={'margin': '0 0 15px 0', 'fontSize': '18px', 'fontWeight': '700'}),
            dcc.Graph(id="chart-noise", style={"height": "480px"})
        ]),
        
        html.Div(style={'flex': '3', 'backgroundColor': '#FFFFFF', 'border': '1px solid #E0E0E0', 'borderRadius': '8px', 'padding': '20px', 'overflowY': 'auto', 'height': '520px', 'boxShadow': '0 2px 4px rgba(0,0,0,0.05)'}, children=[
            html.H3("Alertas Activas", style={'margin': '0 0 20px 0', 'fontSize': '18px', 'fontWeight': '700', 'color': '#D32F2F'}),
            html.Div(id="alerts-list")
        ])
    ]),

    html.Div(style={'backgroundColor': '#FFFFFF', 'border': '1px solid #E0E0E0', 'borderRadius': '8px', 'padding': '25px', 'boxShadow': '0 2px 4px rgba(0,0,0,0.05)'}, children=[
        html.Div(style={'display': 'flex', 'alignItems': 'center', 'gap': '20px', 'borderBottom': '2px solid #F4F7F9', 'paddingBottom': '20px', 'marginBottom': '25px'}, children=[
            html.Span("Filtro por Región:", style={'fontSize': '16px', 'fontWeight': '700'}),
            dcc.Dropdown(
                id="region-dropdown",
                options=[
                    {"label": "Global (Todas)", "value": "ALL"},
                    {"label": "North America", "value": "North America"},
                    {"label": "Latin America", "value": "Latin America"},
                    {"label": "Europe", "value": "Europe"},
                    {"label": "Asia", "value": "Asia"}
                ],
                value="ALL",
                style={"width": "300px"}
            )
        ]),
        dcc.Graph(id="chart-popularity", style={"height": "650px", "marginBottom": "40px"}),
        dcc.Graph(id="chart-sales", style={"height": "450px"})
    ]),

    dcc.Interval(id="tick", interval=10_000, n_intervals=0),
])

@app.callback(
    Output("chart-popularity", "figure"),
    Output("chart-sales", "figure"),
    Output("chart-noise", "figure"),
    Output("kpis-container", "children"),
    Output("alerts-list", "children"),
    Output("last-updated", "children"),
    Input("region-dropdown", "value"),
    Input("tick", "n_intervals")
)
def update_dashboard(selected_region, n):
    df_global = query_global()
    df_noise = query_noise()
    
    timestamp = f"Última sincronización: {datetime.now().strftime('%H:%M:%S')}"
    
    val_mentions = f"{int(df_global['mentions'].sum()):,}" if not df_global.empty else "0"
    val_sales = f"{int(df_global['sales'].sum()):,}" if not df_global.empty else "0"
    val_noise = f"{df_noise['_value'].max()} dB" if not df_noise.empty else "0 dB"
    
    alert_df = df_noise[df_noise['_value'] > 115] if not df_noise.empty else pd.DataFrame()
    val_alerts = str(len(alert_df))
    
    kpis = [
        make_kpi("Menciones Sociales", val_mentions),
        make_kpi("Ventas Totales", val_sales, color="#378ADD"),
        make_kpi("Pico Acústico", val_noise, color="#D32F2F" if not alert_df.empty else "#2E7D32"),
        make_kpi("Violaciones Detectadas", val_alerts, color="#D32F2F" if len(alert_df) > 0 else "#2E7D32")
    ]

    alerts_html = []
    if not alert_df.empty:
        alert_df = alert_df.sort_values('_value', ascending=False)
        for _, row in alert_df.iterrows():
            alerts_html.append(html.Div([
                html.Strong(row['stadium'], style={'display': 'block', 'color': '#1A1A1A', 'fontSize': '14px'}),
                html.Span(f"{row['_value']} dB — EXTREMO", style={'color': '#D32F2F', 'fontSize': '12px', 'fontWeight': 'bold'})
            ], style={'borderBottom': '1px solid #EEEEEE', 'padding': '12px 0'}))
    else:
        alerts_html = [html.Div("Sistemas operativos — Sin alertas", style={'color': '#2E7D32', 'padding': '15px 0', 'fontWeight': '600'})]

    fig_pop, fig_sales, fig_noise = go.Figure(), go.Figure(), go.Figure()

    if not df_global.empty:
        df_p = df_global[df_global["region"] == selected_region] if selected_region != "ALL" else df_global
        df_p = df_p.groupby("team", as_index=False)["mentions"].sum()
        
        fig_pop = px.bar(df_p, x="mentions", y="team", orientation='h', title=f"Menciones en Vivo - {selected_region}",
                         color="mentions", color_continuous_scale="Blues", text_auto=True)
        fig_pop.update_traces(textfont_color="black")
        fig_pop.update_layout(template="plotly_white", font=dict(color="black"), yaxis={'categoryorder':'total ascending'},
                              plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", coloraxis_showscale=False, margin=dict(l=160, t=40, b=20))

        df_s = df_global.groupby(["player", "region"], as_index=False)["sales"].sum()
        top_8 = df_s.groupby("player")["sales"].sum().nlargest(8).index
        df_s = df_s[df_s["player"].isin(top_8)]
        
        fig_sales = px.bar(df_s, x="player", y="sales", color="region", barmode="group", title="Jersey Sales por Región — Top 8 Jugadores",
                           color_discrete_map={"North America": "#378ADD", "Latin America": "#1D9E75", "Europe": "#D85A30", "Asia": "#7F77DD"},
                           text_auto=True)
        fig_sales.update_traces(textfont_color="black")
        fig_sales.update_layout(template="plotly_white", font=dict(color="black"), plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                                xaxis_tickangle=-30, legend=dict(title="", yanchor="top", y=1.1, xanchor="right", x=1, orientation="h"))

    if not df_noise.empty:
        fig_noise = px.scatter(df_noise.sort_values("_value"), x="_value", y="stadium", color="alert",
                               color_discrete_map={"Seguro": "#2E7D32", "EXTREMO": "#D32F2F"}, labels={"_value": "Decibeles (dB)"})
        fig_noise.update_traces(marker=dict(size=10))
        fig_noise.add_vrect(x0=90, x1=115, fillcolor="rgba(46,125,50,0.1)", line_width=0)
        fig_noise.add_vrect(x0=115, x1=130, fillcolor="rgba(211,47,47,0.1)", line_width=0)
        fig_noise.add_vline(x=115, line_dash="dash", line_color="red")
        fig_noise.update_layout(template="plotly_white", font=dict(color="black"), plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")

    return fig_pop, fig_sales, fig_noise, kpis, alerts_html, timestamp

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=DASH_PORT, debug=False)