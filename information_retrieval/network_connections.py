
import psutil
import socket
import subprocess
import json
import datetime
from pathlib import Path


REPORT_FILE = Path(__file__).resolve().parent / "network_connections_report.txt"


# --------------------------------------------------
# DNS CACHE
# --------------------------------------------------

def get_dns_cache():

    powershell_script = r"""
    try {
        $entries = @(
            Get-DnsClientCache -ErrorAction Stop |
            Select-Object Entry, RecordName, Data
        )

        $entries | ConvertTo-Json -Depth 3 -Compress
    }
    catch {
        Write-Output "[]"
    }
    """

    try:
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                powershell_script
            ],
            capture_output=True,
            text=True,
            timeout=15
        )

        if result.returncode != 0 or not result.stdout.strip():
            return {}

        entries = json.loads(result.stdout)

        if isinstance(entries, dict):
            entries = [entries]

        dns_map = {}

        for entry in entries:

            record_data = entry.get("Data")
            record_name = entry.get("RecordName")

            if not record_data or not record_name:
                continue

            record_data = str(record_data).strip()

            try:
                socket.inet_pton(socket.AF_INET, record_data)
            except OSError:
                try:
                    socket.inet_pton(socket.AF_INET6, record_data)
                except OSError:
                    continue

            dns_map.setdefault(record_data, set()).add(record_name)

        return dns_map

    except Exception:
        return {}


# --------------------------------------------------
# PROCESS INFORMATION
# --------------------------------------------------

def get_process_info(pid, process_cache, errors):

    if pid is None:
        return {
            "process_name": None,
            "executable_path": None
        }

    if pid in process_cache:
        return process_cache[pid]

    try:
        process = psutil.Process(pid)

        process_info = {
            "process_name": process.name(),
            "executable_path": process.exe()
        }

    except psutil.NoSuchProcess:
        process_info = {
            "process_name": None,
            "executable_path": None
        }

    except (psutil.AccessDenied, psutil.ZombieProcess):
        process_info = {
            "process_name": None,
            "executable_path": None
        }

    except Exception as error:
        errors.append(f"PID {pid}: {error}")

        process_info = {
            "process_name": None,
            "executable_path": None
        }

    process_cache[pid] = process_info

    return process_info


# --------------------------------------------------
# CONNECTION COLLECTION
# --------------------------------------------------

def collect_connections():

    connections = []
    listening_ports = []
    errors = []

    process_cache = {}
    dns_cache = get_dns_cache()

    try:
        raw_connections = psutil.net_connections(kind="inet")

    except psutil.AccessDenied:
        return {
            "connections": [],
            "listening_ports": [],
            "errors": [
                "Access denied while retrieving network connections. "
                "Try running as administrator."
            ]
        }

    except Exception as error:
        return {
            "connections": [],
            "listening_ports": [],
            "errors": [f"Connection collection failed: {error}"]
        }

    for connection in raw_connections:

        try:
            # ----------------------------------
            # Protocol
            # ----------------------------------

            if connection.type == socket.SOCK_STREAM:
                protocol = "TCP"

            elif connection.type == socket.SOCK_DGRAM:
                protocol = "UDP"

            else:
                protocol = "UNKNOWN"

            # ----------------------------------
            # Local endpoint
            # ----------------------------------

            if connection.laddr:

                local_ip = connection.laddr.ip
                local_port = connection.laddr.port

            else:
                local_ip = None
                local_port = None

            # ----------------------------------
            # Remote endpoint
            # ----------------------------------

            if connection.raddr:

                remote_ip = connection.raddr.ip
                remote_port = connection.raddr.port

            else:
                remote_ip = None
                remote_port = None

            # ----------------------------------
            # Connection state
            # ----------------------------------

            state = connection.status or "NONE"

            # ----------------------------------
            # Process information
            # ----------------------------------

            pid = connection.pid

            process_info = get_process_info(
                pid,
                process_cache,
                errors
            )

            # ----------------------------------
            # DNS association
            # ----------------------------------

            dns_names = []

            if remote_ip:
                dns_names = sorted(
                    dns_cache.get(remote_ip, set())
                )

            # ----------------------------------
            # Connection record
            # ----------------------------------

            record = {
                "local_ip": local_ip,
                "local_port": local_port,

                "remote_ip": remote_ip,
                "remote_port": remote_port,

                "protocol": protocol,
                "connection_state": state,

                "pid": pid,
                "process_name": process_info["process_name"],
                "executable_path": process_info["executable_path"],

                # Not reliably exposed by psutil on Windows.
                "creation_time": None,

                # Per-connection byte counters are unavailable here.
                "bytes_sent": None,
                "bytes_received": None,

                # Names from the local Windows DNS cache, if matched.
                "dns_lookup": dns_names
            }

            connections.append(record)

            # ----------------------------------
            # Listening ports
            # ----------------------------------

            if protocol == "TCP" and state == "LISTEN":

                listening_ports.append({
                    "local_ip": local_ip,
                    "local_port": local_port,
                    "protocol": protocol,
                    "pid": pid,
                    "process_name": process_info["process_name"],
                    "executable_path": process_info["executable_path"]
                })

        except Exception as error:
            errors.append(f"Connection processing error: {error}")

    return {
        "connections": connections,
        "listening_ports": listening_ports,
        "errors": errors
    }


# --------------------------------------------------
# REPORT FORMATTING
# --------------------------------------------------

def display(value):

    if value is None or value == "":
        return "N/A"

    return str(value)


def generate_report(data):

    timestamp = datetime.datetime.now().astimezone().strftime(
        "%Y-%m-%d %H:%M:%S %Z"
    )

    report = []

    connections = data.get("connections", [])
    listening_ports = data.get("listening_ports", [])
    errors = data.get("errors", [])

    report.append("=" * 70)
    report.append("AI SOC DASHBOARD - NETWORK CONNECTION REPORT")
    report.append(f"Collection Time: {timestamp}")
    report.append("=" * 70)

    # --------------------------------------------------
    # SUMMARY
    # --------------------------------------------------

    report.append("\n[ CONNECTION SUMMARY ]")

    tcp_count = sum(
        1 for item in connections if item["protocol"] == "TCP"
    )

    udp_count = sum(
        1 for item in connections if item["protocol"] == "UDP"
    )

    report.append(f"Total connections: {len(connections)}")
    report.append(f"TCP connections: {tcp_count}")
    report.append(f"UDP endpoints: {udp_count}")
    report.append(f"Listening TCP ports: {len(listening_ports)}")

    # --------------------------------------------------
    # ALL CONNECTIONS
    # --------------------------------------------------

    report.append("\n\n[ NETWORK CONNECTIONS ]")

    if not connections:
        report.append("No connections found or information unavailable.")

    for index, connection in enumerate(connections, start=1):

        report.append("\n" + "-" * 60)
        report.append(f"Connection #{index}")

        report.append(
            f"Protocol: {display(connection.get('protocol'))}"
        )

        report.append(
            f"State: {display(connection.get('connection_state'))}"
        )

        report.append(
            f"Local IP: {display(connection.get('local_ip'))}"
        )

        report.append(
            f"Local Port: {display(connection.get('local_port'))}"
        )

        report.append(
            f"Remote IP: {display(connection.get('remote_ip'))}"
        )

        report.append(
            f"Remote Port: {display(connection.get('remote_port'))}"
        )

        report.append(
            f"PID: {display(connection.get('pid'))}"
        )

        report.append(
            f"Process: {display(connection.get('process_name'))}"
        )

        report.append(
            f"Executable: {display(connection.get('executable_path'))}"
        )

        report.append(
            f"Creation Time: {display(connection.get('creation_time'))}"
        )

        report.append(
            f"Bytes Sent: {display(connection.get('bytes_sent'))}"
        )

        report.append(
            f"Bytes Received: {display(connection.get('bytes_received'))}"
        )

        dns_names = connection.get("dns_lookup", [])

        report.append(
            f"DNS Cache Match: {', '.join(dns_names) if dns_names else 'N/A'}"
        )

    # --------------------------------------------------
    # LISTENING PORTS
    # --------------------------------------------------

    report.append("\n\n[ LISTENING PORTS ]")

    if not listening_ports:
        report.append("No listening TCP ports found or information unavailable.")

    for index, port in enumerate(listening_ports, start=1):

        report.append("\n" + "-" * 50)
        report.append(f"Listening Port #{index}")

        report.append(
            f"Protocol: {display(port.get('protocol'))}"
        )

        report.append(
            f"Local IP: {display(port.get('local_ip'))}"
        )

        report.append(
            f"Port: {display(port.get('local_port'))}"
        )

        report.append(
            f"PID: {display(port.get('pid'))}"
        )

        report.append(
            f"Process: {display(port.get('process_name'))}"
        )

        report.append(
            f"Executable: {display(port.get('executable_path'))}"
        )

    # --------------------------------------------------
    # COLLECTION ERRORS
    # --------------------------------------------------

    report.append("\n\n[ COLLECTION ERRORS ]")

    if errors:
        for error in errors:
            report.append(f"- {error}")
    else:
        report.append("No collection errors.")

    report.append("\n" + "=" * 70)
    report.append("END OF NETWORK CONNECTION REPORT")
    report.append("=" * 70)

    return "\n".join(report)


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main():

    print("Collecting network connection information...")

    data = collect_connections()

    report = generate_report(data)

    try:

        if REPORT_FILE.exists():

            with open(REPORT_FILE, "a", encoding="utf-8") as file:
                file.write("\n\n" + report)

        else:

            with open(REPORT_FILE, "w", encoding="utf-8") as file:
                file.write(report)

        print("\nNetwork snapshot collected successfully.")
        print(f"Total connections: {len(data['connections'])}")
        print(f"Listening ports: {len(data['listening_ports'])}")
        print(f"Report saved to: {REPORT_FILE}")

    except OSError as error:
        print(f"Could not save report: {error}")


if __name__ == "__main__":
    main()
