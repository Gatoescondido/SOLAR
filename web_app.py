import streamlit as st
import time
import tempfile
import os
from ssh_client import SSHClient
from log_processor import LogProcessor
import csv
import io

st.set_page_config(page_title="Sicharge D Log Analyzer", page_icon="⚡", layout="wide")

st.title("⚡ Sicharge D Log Analyzer")

# Sidebar for connection details
with st.sidebar:
    # Add Branding Image
    if os.path.exists("sicharge_d.png"):
        st.image("sicharge_d.png", use_container_width=True)
        
    st.header("Connection Details")
    
    # Log Source Selection
    log_source = st.radio("Log Source", ["SSH Remote", "Upload File"])
    
    # SSH Settings (only show if SSH Remote is selected)
    if log_source == "SSH Remote":
        host = st.text_input("Host", value="127.0.0.1")
        port = st.number_input("Port", value=2200, min_value=1, max_value=65535)
        user = st.text_input("Username", value="test")
        password = st.text_input("Password", type="password", value="test")
        
        uploaded_key = st.file_uploader("SSH Key (Optional)")
        key_filename = None
        if uploaded_key:
            # Create a temp file to store the key because paramiko needs a filename
            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                tmp.write(uploaded_key.getvalue())
                key_filename = tmp.name
    else:
        host = user = password = key_filename = None
        port = None
    
    # File Upload (only show if Upload File is selected)
    uploaded_log_file = None
    if log_source == "Upload File":
        uploaded_log_file = st.file_uploader("Upload Log File", type=["log", "txt"])
    
    st.header("Filters")
    default_filters = ["OCPP", "Error", "Exception", "VDV-261"]
    filters = st.multiselect("Log Filters", options=default_filters + ["Warning", "Info", "Debug"], default=default_filters)

    start_btn = st.button("Start Monitoring", type="primary")
    stop_btn = st.button("Stop")

# Main area
col1, col2 = st.columns([3, 1])
with col1:
    log_container = st.empty()
with col2:
    status_dashboard = st.empty()

if "collected_logs" not in st.session_state:
    st.session_state["collected_logs"] = []

if start_btn:
    # Clear previous logs on new start
    st.session_state["collected_logs"] = []
    processor = LogProcessor(filters=filters)
    
    status_msg = st.empty()
    
    # Handle Upload File mode
    if log_source == "Upload File":
        if not uploaded_log_file:
            status_msg.error("Please upload a log file first!")
        else:
            status_msg.info("Processing uploaded log file...")
            logs = []
            structured_logs = []
            max_logs = 50
            
            try:
                # Read file content
                file_content = uploaded_log_file.getvalue().decode('utf-8')
                lines = file_content.split('\\n')
                
                for line in lines:
                    if not line.strip():
                        continue
                        
                    is_relevant, formatted_line, category, extra_data = processor.process_line(line)
                    
                    if is_relevant:
                        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
                        
                        # Enhanced styling
                        styled_line = f"[{timestamp}]"
                        if category:
                            styled_line += f" [{category}]"
                        styled_line += f" {formatted_line}"
                        
                        if extra_data:
                            if "action" in extra_data:
                                styled_line += f" | Action: {extra_data['action']}"
                            if "transactionId" in extra_data:
                                styled_line += f" | TxID: {extra_data['transactionId']}"
                            if "power" in extra_data:
                                styled_line += f" | ⚡ {extra_data['power']} W"
                            if "energy" in extra_data:
                                styled_line += f" | 🔋 {extra_data['energy']} Wh"
                            if "total_energy_consumed" in extra_data:
                                styled_line += f" | 🏁 Energy Sent: {extra_data['total_energy_consumed']} Wh"
                            if "soc_increase" in extra_data:
                                styled_line += f" | 📈 SoC +{extra_data['soc_increase']}%"
                            if "running_cost" in extra_data:
                                styled_line += f" | 💰 Cost: {extra_data['running_cost']} EUR"
                            if "cost_description" in extra_data:
                                styled_line += f" | {extra_data['cost_description']}"
                            if "final_cost" in extra_data:
                                styled_line += f" | 🏁 Final Cost: {extra_data['final_cost']} EUR"
                            if "receipt_number" in extra_data:
                                styled_line += f" | Receipt: {extra_data['receipt_number']}"
                            if "energy_quantity" in extra_data:
                                styled_line += f" | Energy: {extra_data['energy_quantity']} {extra_data.get('energy_unit', 'kWh')}"
                            if "energy_price_per_unit" in extra_data:
                                styled_line += f" | Price: {extra_data['energy_price_per_unit']} EUR/{extra_data.get('energy_unit', 'kWh')}"
                            if "total_price" in extra_data:
                                styled_line += f" | Total: {extra_data['total_price']} {extra_data.get('currency', 'EUR')}"
                        
                        logs.append(styled_line)
                        if len(logs) > max_logs:
                            logs.pop(0)
                        
                        # Add to structured logs for CSV
                        structured_logs.append({
                            "Timestamp": timestamp,
                            "Category": category if category else "Uncategorized",
                            "Message": formatted_line,
                            "ExtraData": str(extra_data) if extra_data else ""
                        })
                
                # Update the container with all logs
                with log_container.container():
                    for log in reversed(logs):
                        st.text(log)
                
                # Update stats in sidebar
                with st.sidebar:
                    st.divider()
                    st.subheader("📊 Statistics")
                    st.metric("Total Lines", processor.stats["total_lines"])
                    col_a, col_b = st.columns(2)
                    with col_a:
                        st.metric("Errors", processor.stats["error_count"])
                        st.metric("OCPP", processor.stats["ocpp_count"])
                    with col_b:
                        st.metric("Exceptions", processor.stats["exception_count"])
                        st.metric("VDV", processor.stats["vdv_count"])
                
                # Update dashboard with transaction info
                with status_dashboard.container():
                    if processor.transactions:
                        tid = max(processor.transactions.keys())
                        tdata = processor.transactions[tid]
                        
                        status = tdata.get("status", "Active")
                        if status == "Active":
                            if tdata.get("current_power", 0) > 0:
                                status = "Charging ⚡"
                            else:
                                status = "Idle 💤"
                        elif status == "Finished":
                            status = "Finished 🏁"
                            
                        st.metric("Status", status)
                        st.metric("Power", f"{tdata.get('current_power', 0)} W")
                        
                        if status == "Finished 🏁":
                            st.metric("Energy Sent", f"{tdata.get('total_energy_consumed', 0)} Wh")
                        else:
                            st.metric("Energy", f"{tdata.get('last_energy', 0)} Wh")
                        
                        soc = tdata.get("last_soc", 0)
                        if soc is None: soc = 0
                        st.metric("SoC", f"{soc}%")
                        st.progress(int(soc) if soc < 100 else 100)
                    else:
                        st.info("No transactions found")
                
                # Save logs to session state for download
                if structured_logs:
                    st.session_state["collected_logs"] = structured_logs
                    
                status_msg.success(f"Processed {len(lines)} lines, found {len(structured_logs)} relevant entries.")
                
            except Exception as e:
                status_msg.error(f"Error processing file: {e}")
    
    # Handle SSH Remote mode
    elif log_source == "SSH Remote":
        client = SSHClient(host, user, password=password, key_filename=key_filename, port=port)
        status_msg.info(f"Connecting to {host}:{port}...")
        
        if client.connect():
            logs = []
            structured_logs = []
            max_logs = 50
            
            try:
                log_path = "/var/log/syslog"
                log_stream = client.tail_log(log_path)
                status_msg.success(f"Connected! Tailing {log_path}...")
                
                for line in log_stream:
                    if stop_btn:
                        break
                    
                    is_relevant, formatted_line, category, extra_data = processor.process_line(line)
                    
                    if is_relevant:
                        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
                        
                        styled_line = f"[{timestamp}]"
                        if category:
                            styled_line += f" [{category}]"
                        styled_line += f" {formatted_line}"
                        
                        if extra_data:
                            if "action" in extra_data:
                                styled_line += f" | Action: {extra_data['action']}"
                            if "transactionId" in extra_data:
                                styled_line += f" | TxID: {extra_data['transactionId']}"
                            if "power" in extra_data:
                                styled_line += f" | ⚡ {extra_data['power']} W"
                            if "energy" in extra_data:
                                styled_line += f" | 🔋 {extra_data['energy']} Wh"
                            if "total_energy_consumed" in extra_data:
                                styled_line += f" | 🏁 Energy Sent: {extra_data['total_energy_consumed']} Wh"
                            if "soc_increase" in extra_data:
                                styled_line += f" | 📈 SoC +{extra_data['soc_increase']}%"
                            if "running_cost" in extra_data:
                                styled_line += f" | 💰 Cost: {extra_data['running_cost']} EUR"
                            if "cost_description" in extra_data:
                                styled_line += f" | {extra_data['cost_description']}"
                            if "final_cost" in extra_data:
                                styled_line += f" | 🏁 Final Cost: {extra_data['final_cost']} EUR"
                            if "receipt_number" in extra_data:
                                styled_line += f" | Receipt: {extra_data['receipt_number']}"
                            if "energy_quantity" in extra_data:
                                styled_line += f" | Energy: {extra_data['energy_quantity']} {extra_data.get('energy_unit', 'kWh')}"
                            if "energy_price_per_unit" in extra_data:
                                styled_line += f" | Price: {extra_data['energy_price_per_unit']} EUR/{extra_data.get('energy_unit', 'kWh')}"
                            if "total_price" in extra_data:
                                styled_line += f" | Total: {extra_data['total_price']} {extra_data.get('currency', 'EUR')}"
                        
                        logs.append(styled_line)
                        if len(logs) > max_logs:
                            logs.pop(0)
                        
                        structured_logs.append({
                            "Timestamp": timestamp,
                            "Category": category if category else "Uncategorized",
                            "Message": formatted_line,
                            "ExtraData": str(extra_data) if extra_data else ""
                        })
                        
                        with log_container.container():
                            for log in reversed(logs):
                                st.text(log)
                        
                        with st.sidebar:
                            st.divider()
                            st.subheader("📊 Statistics")
                            st.metric("Total Lines", processor.stats["total_lines"])
                            col_a, col_b = st.columns(2)
                            with col_a:
                                st.metric("Errors", processor.stats["error_count"])
                                st.metric("OCPP", processor.stats["ocpp_count"])
                            with col_b:
                                st.metric("Exceptions", processor.stats["exception_count"])
                                st.metric("VDV", processor.stats["vdv_count"])
                        
                        with status_dashboard.container():
                            if processor.transactions:
                                tid = max(processor.transactions.keys())
                                tdata = processor.transactions[tid]
                                
                                status = tdata.get("status", "Active")
                                if status == "Active":
                                    if tdata.get("current_power", 0) > 0:
                                        status = "Charging ⚡"
                                    else:
                                        status = "Idle 💤"
                                elif status == "Finished":
                                    status = "Finished 🏁"
                                    
                                st.metric("Status", status)
                                st.metric("Power", f"{tdata.get('current_power', 0)} W")
                                
                                if status == "Finished 🏁":
                                    st.metric("Energy Sent", f"{tdata.get('total_energy_consumed', 0)} Wh")
                                else:
                                    st.metric("Energy", f"{tdata.get('last_energy', 0)} Wh")
                                
                                soc = tdata.get("last_soc", 0)
                                if soc is None: soc = 0
                                st.metric("SoC", f"{soc}%")
                                st.progress(int(soc) if soc < 100 else 100)
                            else:
                                st.info("Waiting for transaction...")
                        
                        time.sleep(0.1)
                        
            except Exception as e:
                st.error(f"Connection Error: {e}")
            finally:
                client.close()
                status_msg.warning("Connection closed.")
                
                if structured_logs:
                    st.session_state["collected_logs"] = structured_logs
                    
        else:
            status_msg.error("Failed to connect.")

# Download Button Area
if st.session_state["collected_logs"]:
    st.divider()
    st.header("Download Logs")
    
    csv_buffer = io.StringIO()
    fieldnames = ["Timestamp", "Category", "Message", "ExtraData"]
    writer = csv.DictWriter(csv_buffer, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(st.session_state["collected_logs"])
    
    st.download_button(
        label="Download Logs as CSV",
        data=csv_buffer.getvalue(),
        file_name=f"evse_logs_{int(time.time())}.csv",
        mime="text/csv"
    )
