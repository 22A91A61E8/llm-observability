import os
import json
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
import numpy as np

# Set page configuration
st.set_page_config(
    page_title="LLM Observability Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom premium CSS styling (Dark theme enhancements)
st.markdown("""
<style>
    /* Metric styling */
    div[data-testid="stMetricValue"] {
        font-size: 2.2rem;
        font-weight: 700;
        color: #00F2FE;
        text-shadow: 0 0 10px rgba(0, 242, 254, 0.3);
    }
    div[data-testid="stMetricLabel"] {
        font-size: 0.95rem;
        font-weight: 500;
        color: #A3AED0;
    }
    div[data-testid="stMetric"] {
        background-color: #111C44;
        padding: 15px;
        border-radius: 12px;
        border: 1px solid #1B2559;
    }
    /* Main layout headers */
    h1, h2, h3 {
        font-family: 'Inter', sans-serif;
    }
    .main-header {
        font-size: 2.5rem;
        font-weight: 800;
        background: linear-gradient(135deg, #00F2FE 0%, #4FACFE 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 20px;
    }
    .section-card {
        background-color: #0B1437;
        padding: 20px;
        border-radius: 16px;
        border: 1px solid #111C44;
        margin-bottom: 20px;
    }
</style>
""", unsafe_allow_html=True)

# Path to the log file
LOG_FILE_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), 
    "logs", 
    "llm_logs.jsonl"
)

def load_data(file_path: str) -> pd.DataFrame:
    """Loads and parses the JSONL log file into a Pandas DataFrame."""
    if not os.path.exists(file_path):
        return pd.DataFrame()
        
    data = []
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try:
                    data.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
                    
    if not data:
        return pd.DataFrame()
        
    df = pd.DataFrame(data)
    # Parse timestamp
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    return df

st.markdown('<div class="main-header">LLM Production Monitoring & Observability</div>', unsafe_allow_html=True)

# Check if log file exists
if not os.path.exists(LOG_FILE_PATH) or os.path.getsize(LOG_FILE_PATH) == 0:
    st.warning("⚠️ No logs detected or logs/llm_logs.jsonl is empty.")
    st.info("Please run the load simulator to generate test metrics and populate the database.")
    
    if st.button("🚀 Run Load Simulator Now"):
        with st.spinner("Generating simulation load (80 requests)..."):
            import subprocess
            # Run simulation using python
            result = subprocess.run([ "python", "simulate_load.py" ], capture_output=True, text=True)
            st.success("Load simulation complete!")
            st.code(result.stdout)
            st.rerun()
else:
    # Load raw logs
    df_raw = load_data(LOG_FILE_PATH)
    
    # Sidebar control panel
    st.sidebar.image("https://img.icons8.com/nolan/128/combo-chart.png", width=70)
    st.sidebar.header("Telemetry Filters")
    
    # Refresh button
    if st.sidebar.button("🔄 Refresh Telemetry"):
        st.rerun()
        
    # Filters
    models = ["All"] + sorted(list(df_raw['model'].unique()))
    selected_model = st.sidebar.selectbox("Filter by Model", models)
    
    users = ["All"] + sorted(list(df_raw['user_id'].unique()))
    selected_user = st.sidebar.selectbox("Filter by User ID", users)
    
    routes = ["All"] + sorted(list(df_raw['route'].unique()))
    selected_route = st.sidebar.selectbox("Filter by Route", routes)
    
    # Apply filters
    df = df_raw.copy()
    if selected_model != "All":
        df = df[df['model'] == selected_model]
    if selected_user != "All":
        df = df[df['user_id'] == selected_user]
    if selected_route != "All":
        df = df[df['route'] == selected_route]
        
    # Filter Date Range
    min_date = df['timestamp'].min().date() if not df.empty else datetime.today().date()
    max_date = df['timestamp'].max().date() if not df.empty else datetime.today().date()
    
    selected_date_range = st.sidebar.date_input(
        "Date Range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date
    )
    
    if len(selected_date_range) == 2:
        start_date, end_date = selected_date_range
        # Set boundaries including full end date
        df = df[(df['timestamp'].dt.date >= start_date) & (df['timestamp'].dt.date <= end_date)]

    # Handle empty filtered dataframe
    if df.empty:
        st.warning("No logs match the selected filters. Please adjust the filters in the sidebar.")
    else:
        # Calculate KPI metrics
        total_requests = len(df)
        total_cost = df['estimated_cost_usd'].sum()
        
        errors = df['error'].notna().sum()
        error_rate = (errors / total_requests) * 100 if total_requests > 0 else 0.0
        
        success_df = df[df['error'].isna()]
        avg_latency = success_df['latency_ms'].mean() if not success_df.empty else 0.0
        
        # Display KPI cards
        kpi1, kpi2, kpi3, kpi4 = st.columns(4)
        with kpi1:
            st.metric(label="Total Requests", value=f"{total_requests:,}")
        with kpi2:
            st.metric(label="Total Cost (USD)", value=f"${total_cost:.4f}")
        with kpi3:
            st.metric(label="Overall Error Rate", value=f"{error_rate:.1f}%")
        with kpi4:
            st.metric(label="Avg Latency (Success)", value=f"{avg_latency:.0f} ms" if avg_latency > 0 else "N/A")

        st.markdown("<br>", unsafe_allow_html=True)
        
        # Grid layout for charts
        row1_col1, row1_col2 = st.columns(2)
        row2_col1, row2_col2 = st.columns(2)
        row3_col1, row3_col2 = st.columns([1, 1])

        # -------------------------------------------------------------
        # CHART 1: Request Volume (Bar chart, requests per hour)
        # -------------------------------------------------------------
        with row1_col1:
            st.subheader("📈 Request Volume (per Hour)")
            # Floor to hour for grouping
            df_vol = df.copy()
            df_vol['hour'] = df_vol['timestamp'].dt.floor('h')
            volume_by_hour = df_vol.groupby('hour').size().reset_index(name='Requests')
            volume_by_hour = volume_by_hour.set_index('hour')
            st.bar_chart(volume_by_hour, color="#00F2FE")

        # -------------------------------------------------------------
        # CHART 3: Daily Cost (Line chart, cost per day)
        # -------------------------------------------------------------
        with row1_col2:
            st.subheader("💵 Daily Cumulative Cost (USD)")
            df_cost = df.copy()
            df_cost['date'] = df_cost['timestamp'].dt.date
            cost_by_day = df_cost.groupby('date')['estimated_cost_usd'].sum().reset_index(name='Cost ($)')
            cost_by_day = cost_by_day.set_index('date')
            st.line_chart(cost_by_day, color="#FF007F")

        # -------------------------------------------------------------
        # CHART 2: Latency Percentiles (P50, P95, P99 per day)
        # -------------------------------------------------------------
        with row2_col1:
            st.subheader("⏱️ Latency Percentiles (per Day)")
            df_lat = df[df['error'].isna()].copy()
            if df_lat.empty:
                st.info("No successful requests to show latency distribution.")
            else:
                df_lat['date'] = df_lat['timestamp'].dt.date
                percentiles = df_lat.groupby('date')['latency_ms'].agg(
                    P50=lambda x: np.percentile(x, 50),
                    P95=lambda x: np.percentile(x, 95),
                    P99=lambda x: np.percentile(x, 99)
                ).reset_index()
                percentiles = percentiles.set_index('date')
                st.line_chart(percentiles, color=["#4FACFE", "#FFB800", "#FF4B4B"])

        # -------------------------------------------------------------
        # CHART 4: Error Rate Trend (Rolling 1-hour error rate)
        # -------------------------------------------------------------
        with row2_col2:
            st.subheader("🚨 Error Rate Trend (Rolling 1-Hour)")
            df_err = df.copy().sort_values('timestamp')
            df_err['error_bin'] = df_err['error'].notna().astype(int)
            
            # Use rolling 1-hour window. Requires timestamp to be set as index
            df_err = df_err.set_index('timestamp')
            # Calculate rolling average error rate over 1 hour window, with min_periods=1
            rolling_errors = df_err['error_bin'].rolling('1h', min_periods=1).mean() * 100
            rolling_df = pd.DataFrame(rolling_errors).rename(columns={'error_bin': 'Error Rate (%)'})
            st.line_chart(rolling_df, color="#FF4B4B")

        # -------------------------------------------------------------
        # CHART 5: Quality Flag Distribution (Pie Chart)
        # -------------------------------------------------------------
        with row3_col1:
            st.subheader("🎯 Quality Flag Distribution")
            # Explode quality flags list
            df_flags = df.copy()
            exploded_flags = df_flags['quality_flags'].explode()
            
            # Remove NaN, None, or empty entries
            exploded_flags = exploded_flags.dropna()
            exploded_flags = exploded_flags[exploded_flags != ""]
            
            if exploded_flags.empty:
                st.info("🎉 Perfect Quality! No quality flags triggered in this dataset.")
            else:
                flag_counts = exploded_flags.value_counts()
                
                # Render using matplotlib for a beautiful clean dark-themed donut chart
                fig, ax = plt.subplots(figsize=(6, 4))
                fig.patch.set_facecolor('#0B1437')
                ax.set_facecolor('#0B1437')
                
                # Curated aesthetic color palette
                colors = ['#FF4B4B', '#FFB800', '#00F2FE', '#4FACFE', '#A3AED0', '#FF007F']
                
                wedges, texts, autotexts = ax.pie(
                    flag_counts,
                    labels=flag_counts.index,
                    autopct='%1.1f%%',
                    startangle=90,
                    colors=colors[:len(flag_counts)],
                    textprops={'color': '#A3AED0', 'fontsize': 10},
                    wedgeprops=dict(width=0.4, edgecolor='#111C44')  # Donut chart style
                )
                
                # Style inner texts
                for autotext in autotexts:
                    autotext.set_color('white')
                    autotext.set_weight('bold')
                    
                ax.set_title("Distribution of Issues", color='#FFFFFF', fontsize=12, pad=15)
                st.pyplot(fig)
                
        # -------------------------------------------------------------
        # METRIC 6 (Extra details): Recent Anomalies / Logs
        # -------------------------------------------------------------
        with row3_col2:
            st.subheader("📋 Recent Anomalous Requests")
            # Display requests that have either errors or quality flags
            anoms = df[(df['error'].notna()) | (df['quality_flags'].apply(lambda x: len(x) > 0 if isinstance(x, list) else False))].copy()
            
            if anoms.empty:
                st.success("No anomalies detected in the selected time range!")
            else:
                anoms = anoms.sort_values('timestamp', ascending=False)
                # Select clean display columns
                display_cols = ['timestamp', 'model', 'latency_ms', 'error', 'quality_flags', 'user_id']
                st.dataframe(
                    anoms[display_cols].head(10), 
                    use_container_width=True,
                    hide_index=True
                )
                
        # Display the Raw Telemetry Data at the bottom
        with st.expander("👁️ View Complete Raw Logs Table"):
            st.dataframe(df.sort_values('timestamp', ascending=False), use_container_width=True)
