import threading
import socket
import paramiko
import time
import sys

host_key = paramiko.RSAKey.generate(2048)

class Server(paramiko.ServerInterface):
    def __init__(self):
        self.event = threading.Event()

    def check_channel_request(self, kind, chanid):
        if kind == 'session':
            return paramiko.OPEN_SUCCEEDED
        return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def check_auth_password(self, username, password):
        if (username == 'test') and (password == 'test'):
            return paramiko.AUTH_SUCCESSFUL
        return paramiko.AUTH_FAILED

    def get_allowed_auths(self, username):
        return 'password'

    def check_channel_exec_request(self, channel, command):
        self.event.set()
        return True

def start_server():
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(('127.0.0.1', 2200))
        sock.listen(100)
        print('Listening for connection ...')
        client, addr = sock.accept()
    except Exception as e:
        print('*** Listen/accept failed: ' + str(e))
        sys.exit(1)

    print('Got a connection!')
    try:
        t = paramiko.Transport(client)
        t.add_server_key(host_key)
        server = Server()
        try:
            t.start_server(server=server)
        except paramiko.SSHException:
            print('*** SSH negotiation failed.')
            sys.exit(1)

        chan = t.accept(20)
        if chan is None:
            print('*** No channel.')
            sys.exit(1)
        print('Authenticated!')

        server.event.wait(10)
        if not server.event.is_set():
            print('*** Client never asked for a shell.')
            sys.exit(1)

        chan.send("Starting log stream...\r\n")
        time.sleep(1)
        chan.send("2023-10-27 10:00:00 [INFO] System started\r\n")
        time.sleep(1)
        chan.send("2023-10-27 10:00:02 [OCPP] Sending BootNotification\r\n")
        time.sleep(1)
        chan.send("2023-10-27 10:00:04 [OCPP] Received BootNotificationResponse\r\n")
        time.sleep(1)
        chan.send('2023-10-27 10:00:06 [OCPP] Sending StatusNotification {"connectorId": 1, "errorCode": "NoError", "status": "Available"}\r\n')
        time.sleep(1)
        chan.send('2023-10-27 10:00:08 [OCPP] Sending Authorize {"idTag": "TAG001"}\r\n')
        time.sleep(1)
        chan.send('2023-10-27 10:00:09 [OCPP] Received AuthorizeResponse {"idTagInfo": {"status": "Accepted"}}\r\n')
        time.sleep(1)
        chan.send('2023-10-27 10:00:10 [OCPP] Sending StartTransaction {"connectorId": 1, "idTag": "TAG001", "meterStart": 0, "timestamp": "2023-10-27T10:00:10Z"}\r\n')
        time.sleep(2)
        chan.send('2023-10-27 10:00:12 [OCPP] Received StartTransactionResponse {"transactionId": 12345, "idTagInfo": {"status": "Accepted"}}\r\n')
        time.sleep(2)
        
        # Simulate MeterValues
        for i in range(1, 6):
            energy = i * 100
            power = 3500 + (i * 10)
            chan.send(f'2023-10-27 10:00:{12+i*2} [OCPP] Sending MeterValues {{"transactionId": 12345, "meterValue": [{{"timestamp": "2023-10-27T10:00:{12+i*2}Z", "sampledValue": [{{"value": "{energy}", "measurand": "Energy.Active.Import.Register", "unit": "Wh"}}, {{"value": "{power}", "measurand": "Power.Active.Import", "unit": "W"}}]}}]}}\r\n')
            time.sleep(1)

        chan.send('2023-10-27 10:00:30 [OCPP] Sending StopTransaction {"transactionId": 12345, "meterStop": 500, "timestamp": "2023-10-27T10:00:30Z", "reason": "Local"}\r\n')
        time.sleep(1)
        chan.send('2023-10-27 10:00:31 [OCPP] Received StopTransactionResponse\r\n')
        time.sleep(5)
        chan.close()

    except Exception as e:
        print('*** Caught exception: ' + str(e))
        try:
            t.close()
        except:
            pass
        sys.exit(1)

if __name__ == "__main__":
    start_server()
