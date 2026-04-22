import os, warnings
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, html, dcc, Input, Output
from influxdb_client import InfluxDBClient
from influxdb_client.client.warnings import MissingPivotFunction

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

app = Dash(__name__, title="NFL Global Analytics")
app.layout = html.Div(style={'backgroundColor': '#0A0A0A', 'color': '#F5F4F0', 'fontFamily': 'sans-serif', 'padding': '20px'}, children=[
    html.H1("NFL Business & Stadium Operations", style={"color": "#C9A84C", "textAlign": "center"}),

    html.Div([
        html.H3("1. Popularidad Regional (Social Mentions)", style={"color": "#F5F4F0"}),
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
            style={"color": "#000", "width": "50%", "marginBottom": "15px"}
        ),
        dcc.Graph(id="chart-popularity", style={"height": "700px"}), 
    ], style={"padding": "10px", "borderBottom": "1px solid #333"}),

    html.Div([
        html.H3("2. Live Jersey Sales (Revenue)", style={"color": "#F5F4F0", "textAlign": "center"}),
        dcc.Graph(id="chart-sales", style={"height": "700px"}),
    ], style={"padding": "10px", "borderBottom": "1px solid #333", "marginTop": "20px"}),

    html.Div([
        html.H3("3. Stadium Noise Monitor (Decibels)", style={"color": "#F5F4F0", "textAlign": "center"}),
        dcc.Graph(id="chart-noise", style={"height": "700px"}),
    ], style={"padding": "10px", "marginTop": "20px"}),

    dcc.Interval(id="tick", interval=10_000, n_intervals=0),
])

@app.callback(
    Output("chart-popularity", "figure"),
    Output("chart-sales", "figure"),
    Output("chart-noise", "figure"),
    Input("region-dropdown", "value"),
    Input("tick", "n_intervals")
)
def update_dashboard(selected_region, n):
    df_global = query_global()
    df_noise = query_noise()
    
    fig_pop, fig_sales, fig_noise = go.Figure(), go.Figure(), go.Figure()

    if not df_global.empty:
        if selected_region != "ALL":
            df_pop = df_global[df_global["region"] == selected_region]
        else:
            df_pop = df_global
            
        df_pop = df_pop.groupby("team", as_index=False)["mentions"].sum()
        
        fig_pop = px.bar(df_pop, x="mentions", y="team", orientation='h', 
                         title=f"Menciones en Vivo - {selected_region}",
                         color="mentions", color_continuous_scale="Blues", text_auto=True)
        
        fig_pop.update_traces(textfont_color="white")
        fig_pop.update_layout(
            yaxis={'categoryorder':'total ascending', 'tickfont': {'size': 12}},
            template="plotly_dark", 
            plot_bgcolor="rgba(255,255,255,0.05)", 
            paper_bgcolor="rgba(255,255,255,0.05)", 
            font=dict(color="white"),
            showlegend=False,
            coloraxis_showscale=False,
            bargap=0.2,                  
            margin=dict(l=160, t=40, b=20) 
        )

        df_sales = df_global.groupby(["player", "region"], as_index=False)["sales"].sum()
        top_players = df_sales.groupby("player")["sales"].sum().nlargest(8).index
        df_sales = df_sales[df_sales["player"].isin(top_players)]

        fig_sales = px.bar(df_sales, x="player", y="sales", color="region", barmode="group",
                           title="Jersey Sales por Región — Top 8 Jugadores",
                           color_discrete_map={
                               "North America": "#378ADD",
                               "Latin America": "#1D9E75",
                               "Europe": "#D85A30",
                               "Asia": "#7F77DD"
                           },
                           text_auto=True)
        
        fig_sales.update_traces(textfont_color="white")
        fig_sales.update_layout(
            template="plotly_dark",
            plot_bgcolor="rgba(255,255,255,0.05)",
            paper_bgcolor="rgba(0,0,0,0)",
            font=dict(color="white"),
            bargap=0.25,
            bargroupgap=0.05,
            xaxis_tickangle=-30,
            xaxis_title="", 
            yaxis_title="Jerseys vendidos",
            legend=dict(
                title="",
                yanchor="top",
                y=1.1,
                xanchor="right",
                x=1,
                orientation="h"
            )
        )

    if not df_noise.empty:
        df_noise = df_noise.sort_values("_value", ascending=True)
        
        fig_noise = px.scatter(df_noise, x="_value", y="stadium", size_max=16, color="alert",
                               color_discrete_map={"Seguro": "#1D9E75", "EXTREMO": "#E63946"},
                               labels={"_value": "Decibeles (dB)"})
        
        fig_noise.update_traces(marker=dict(size=8))
        
        fig_noise.add_vrect(x0=90, x1=115, fillcolor="rgba(29, 158, 117, 0.08)", line_width=0)
        fig_noise.add_vrect(x0=115, x1=130, fillcolor="rgba(230, 57, 70, 0.10)", line_width=0)
        
        fig_noise.add_vline(x=115, line_dash="dash", line_color="red", annotation_text="Límite Legal (115 dB)")
        
        fig_noise.update_layout(
            template="plotly_dark", 
            plot_bgcolor="rgba(0,0,0,0)", 
            paper_bgcolor="rgba(0,0,0,0)",
            font=dict(color="white")
        )

    return fig_pop, fig_sales, fig_noise

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=DASH_PORT, debug=False)