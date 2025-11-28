from rich.console import Console
from rich.table import Table
from rich.live import Live
from rich.layout import Layout
from rich.panel import Panel
from rich.text import Text
from datetime import datetime

class MonitorUI:
    def __init__(self):
        self.console = Console()
        self.logs = []
        self.max_logs = 20
        self.layout = Layout()
        self.layout.split(
            Layout(name="header", size=3),
            Layout(name="main", ratio=1),
            Layout(name="footer", size=3)
        )
        self.layout["header"].update(Panel(Text("EVSE Log Monitor", justify="center", style="bold white"), style="blue"))
        self.layout["footer"].update(Panel(Text("Press Ctrl+C to exit", justify="center"), style="blue"))

    def add_log(self, line, category=None):
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        style = "white"
        if category:
            if "error" in category.lower() or "exception" in category.lower():
                style = "bold red"
            elif "ocpp" in category.lower():
                style = "bold cyan"
            elif "vdv" in category.lower():
                style = "bold magenta"
            else:
                style = "green"
        
        text = Text()
        text.append(f"[{timestamp}] ", style="dim")
        if category:
             text.append(f"[{category}] ", style="bold yellow")
        text.append(line, style=style)
        
        self.logs.append(text)
        if len(self.logs) > self.max_logs:
            self.logs.pop(0)
        
        self.update_layout()

    def update_layout(self):
        # Create a table or just a list of text for the logs
        log_content = Text()
        for log in self.logs:
            log_content.append(log)
            log_content.append("\n")
            
        self.layout["main"].update(Panel(log_content, title="Live Logs", border_style="green"))

    def get_layout(self):
        return self.layout

    def print_log(self, line, category=None):
        # Fallback for non-live mode or just to keep compatibility if needed
        self.add_log(line, category)

