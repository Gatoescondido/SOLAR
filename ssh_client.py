import paramiko
import time
import socket

class SSHClient:
    def __init__(self, hostname, username, password=None, key_filename=None, port=22):
        self.hostname = hostname
        self.username = username
        self.password = password
        self.key_filename = key_filename
        self.port = port
        self.client = None
        self.channel = None

    def connect(self):
        try:
            self.client = paramiko.SSHClient()
            self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self.client.connect(
                hostname=self.hostname,
                port=self.port,
                username=self.username,
                password=self.password,
                key_filename=self.key_filename,
                timeout=10
            )
            return True
        except Exception as e:
            print(f"Error connecting to {self.hostname}: {e}")
            return False

    def monitor_command(self, command):
        """
        Executes a command on the remote server and yields lines.
        """
        if not self.client:
            raise Exception("Client not connected")

        stdin, stdout, stderr = self.client.exec_command(command)
        
        # We use an iterator to yield lines as they come in
        for line in iter(stdout.readline, ""):
            print(f"DEBUG: SSH Raw: {line!r}")
            yield line

    def tail_log(self, log_path):
        """
        Executes 'tail -f' on the remote server and yields lines.
        """
        return self.monitor_command(f"tail -f {log_path}")

    def close(self):
        if self.client:
            self.client.close()
