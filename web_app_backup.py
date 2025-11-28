import streamlit as st
import time
from ssh_client import SSHClient
from log_processor import LogProcessor

st.set_page_config(page_title="EVSE Log Monitor", page_icon="⚡", layout="wide")

st.title("⚡ EVSE Log Monitor")

# Sidebar for connection details
with st.sidebar:
    st.header("Connection Details")
    host = st.text_input("Host", value="127.0.0.1")
    port = st.number_input("Port", value=2200, min_value=1, max_value=65535)
    user = st.text_input("Username", value="test")
    password = st.text_input("Password", type="password", value="test")
    key_filename = st.text_input("SSH Key Path (Optional)", value="")
    log_path = st.text_input("Log Path", value="/var/log/syslog")
    
    st.header("Filters")
    filters_str = st.text_input("Filters (comma separated)", value="OCPP,Error,Exception,VDV-261")
    filters = [f.strip() for f in filters_str.split(",")]

    start_btn = st.button("Start Monitoring", type="primary")
    stop_btn = st.button("Stop")

# Main area
log_container = st.empty()

if start_btn:
    client = SSHClient(host, user, password=password, key_filename=key_filename if key_filename else None, port=port)
    processor = LogProcessor(filters=filters)
    
    status_msg = st.empty()
    status_msg.info(f"Connecting to {host}:{port}...")
    
    if client.connect():
        status_msg.success(f"Connected! Tailing {log_path}...")
        
        logs = []
        max_logs = 50
        
        try:
            # We use a placeholder to update the logs
            # Note: This loop blocks the script, so other interactions might be limited
            # until the user stops the script or we break.
            
            # Create placeholders for stats
            stats_container = st.sidebar.empty()
            
            for line in client.tail_log(log_path):
                is_relevant, formatted_line, category, extra_data = processor.process_line(line)
                
                # Update Stats in Sidebar
                with stats_container.container():
                    st.header("Log Statistics")
                    col1, col2 = st.columns(2)
                    with col1:
                        st.metric("Total Lines", processor.stats["total_lines"])
                        st.metric("OCPP Msgs", processor.stats["ocpp_count"])
                    with col2:
                        st.metric("Errors", processor.stats["error_count"])
                        st.metric("Exceptions", processor.stats["exception_count"])
                    st.metric("VDV Msgs", processor.stats["vdv_count"])
                    
                    st.divider()
                    
                    st.header("Active Transactions")
                    if not processor.transactions:
                        st.info("No transactions detected yet.")
                    for tid, tdata in processor.transactions.items():
                        st.metric(label=f"Transaction {tid}", value=f"{tdata['energy_wh']} Wh", delta=f"{tdata['max_power_w']} W Max")
                        st.caption(f"MeterValues: {tdata['meter_values']}")
                        st.divider()

                if is_relevant:
                    # Add some styling based on category for the web view
                    # We can use markdown or HTML
                    timestamp = time.strftime("%H:%M:%S")
                    styled_line = f"`{timestamp}` "
                    
                    if category:
                        if "error" in category.lower() or "exception" in category.lower():
                            styled_line += f"🔴 **[{category}]** {formatted_line}"
                        elif "ocpp" in category.lower():
                            styled_line += f"🔵 **[{category}]** "
                            
                            if extra_data:
                                if "action" in extra_data:
                                    styled_line += f"**{extra_data['action']}** "
                                if "status" in extra_data:
                                    status = extra_data['status']
                                    color = "green" if status == "Accepted" else "orange"
                                    styled_line += f":{color}[{status}] "
                                if "idTag" in extra_data:
                                    styled_line += f"💳 `{extra_data['idTag']}` "
                                if "errorCode" in extra_data and extra_data["errorCode"] != "NoError":
                                    styled_line += f"⚠️ **{extra_data['errorCode']}** "

                                if "power" in extra_data:
                                     styled_line += f" | ⚡ {extra_data['power']} W"
                                if "energy" in extra_data:
                                     styled_line += f" | 🔋 {extra_data['energy']} Wh"
                            
                            styled_line += f"  \n_{formatted_line}_" # Show raw line below in italics
                        elif "vdv" in category.lower():
                            styled_line += f"🟣 **[{category}]** {formatted_line}"
                        else:
                            styled_line += f"🟢 **[{category}]** {formatted_line}"
                    else:
                        styled_line += formatted_line
                        
                    logs.append(styled_line)
                    if len(logs) > max_logs:
                        logs.pop(0)
                    
                    # Update the container
                    with log_container.container():
                        for log in reversed(logs): # Show newest on top
                            st.markdown(log)
                            
        except Exception as e:
            st.error(f"Connection Error: {e}")
        finally:
            client.close()
            status_msg.warning("Connection closed.")
    else:
        status_msg.error("Failed to connect.")
