import argparse
import sys
import getpass
from rich.live import Live
from ssh_client import SSHClient
from log_processor import LogProcessor
from ui import MonitorUI

def main():
    parser = argparse.ArgumentParser(description="EVSE Log Monitor")
    parser.add_argument("--host", help="EVSE Hostname or IP", required=True)
    parser.add_argument("--port", help="SSH Port", type=int, default=22)
    parser.add_argument("--user", help="SSH Username", required=True)
    parser.add_argument("--password", help="SSH Password")
    parser.add_argument("--key", help="Path to SSH Key")
    parser.add_argument("--log", help="Path to log file on remote server", default="/var/log/syslog")
    parser.add_argument("--filters", help="Comma separated list of filters", default="OCPP,Error,Exception,VDV-261")
    
    args = parser.parse_args()

    password = args.password
    if not password and not args.key:
        password = getpass.getpass(f"Password for {args.user}@{args.host}: ")

    filters = [f.strip() for f in args.filters.split(",")]
    
    client = SSHClient(args.host, args.user, password=password, key_filename=args.key, port=args.port)
    processor = LogProcessor(filters=filters)
    ui = MonitorUI()

    print(f"Connecting to {args.host}...")
    if client.connect():
        # print(f"Connected! Tailing {args.log}...") # Removed to not mess up TUI
        # print(f"Filters: {filters}")
        # print("-" * 50)
        
        with Live(ui.get_layout(), refresh_per_second=4, screen=True) as live:
            try:
                for line in client.tail_log(args.log):
                    is_relevant, formatted_line, category, extra_data = processor.process_line(line)
                    if is_relevant:
                        ui.add_log(formatted_line, category)
                        # live.update(ui.get_layout()) # Live auto-updates if we pass the layout object? No, we need to update the layout content which we do in add_log
            except KeyboardInterrupt:
                pass
            except Exception as e:
                # print(f"Error: {e}") # TODO: Show error in TUI
                pass
            finally:
                client.close()
    else:
        print("Failed to connect.")

if __name__ == "__main__":
    main()
