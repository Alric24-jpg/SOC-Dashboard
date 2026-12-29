
import subprocess
import json
import psutil
import re
import datetime
import ipaddress
from pathlib import Path


# ==========================================
# CONFIGURATION
# ==========================================

REPORT_FILE = Path(__file__).resolve().parent / "wifi_info_report.txt"


# ==========================================
# POWERSHELL DATA RETRIEVAL
# ==========================================

def get_wifi_adapter_info():

    powershell_script = r"""
    $ErrorActionPreference = 'Stop'

    $adapters = @(
        Get-NetAdapter | Where-Object {
            $_.NdisPhysicalMedium -eq 9 -or
            $_.Name -match 'Wi-Fi|Wireless'
        }
    )

    $results = @(
        foreach ($adapter in $adapters) {

            $index = $adapter.ifIndex

            $cimAdapter = Get-CimInstance Win32_NetworkAdapter |
                Where-Object { $_.InterfaceIndex -eq $index } |
                Select-Object -First 1

            $ipConfig = Get-NetIPConfiguration `
                -InterfaceIndex $index -ErrorAction SilentlyContinue

            $ipInterface = Get-NetIPInterface `
                -InterfaceIndex $index `
                -AddressFamily IPv4 `
                -ErrorAction SilentlyContinue

            $dhcp = Get-DhcpClientServerAddress `
                -InterfaceIndex $index `
                -AddressFamily IPv4 `
                -ErrorAction SilentlyContinue

            $profile = Get-NetConnectionProfile `
                -InterfaceIndex $index `
                -ErrorAction SilentlyContinue

            [ordered]@{
                name = $adapter.Name
                manufacturer = $cimAdapter.Manufacturer
                description = $adapter.InterfaceDescription
                mac_address = $adapter.MacAddress
                status = [string]$adapter.Status
                admin_status = [string]$adapter.AdminStatus
                interface_index = $index

                ipv4 = @(
                    $ipConfig.IPv4Address |
                    ForEach-Object { $_.IPAddress }
                )

                ipv6 = @(
                    $ipConfig.IPv6Address |
                    ForEach-Object { $_.IPAddress }
                )

                subnet_prefix = @(
                    $ipConfig.IPv4Address |
                    ForEach-Object { $_.PrefixLength }
                )

                gateway = @(
                    $ipConfig.IPv4DefaultGateway |
                    ForEach-Object { $_.NextHop }
                )

                dns_servers = @(
                    $ipConfig.DNSServer.ServerAddresses
                )

                dhcp_enabled = [string]$ipInterface.Dhcp
                dhcp_server = @($dhcp.DhcpServerAddresses)

                network_profile = [string]$profile.NetworkCategory
                link_speed = [string]$adapter.LinkSpeed
            }
        }
    )

    ConvertTo-Json -InputObject $results -Depth 6 -Compress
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
            timeout=25
        )

        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip())

        if not result.stdout.strip():
            return []

        data = json.loads(result.stdout)

        if isinstance(data, dict):
            return [data]

        return data

    except Exception as error:
        return {"error": str(error)}


# ==========================================
# NETSH WIFI INFORMATION
# ==========================================

def get_netsh_wifi_info():

    try:
        result = subprocess.run(
            [
                "netsh",
                "wlan",
                "show",
                "interfaces"
            ],
            capture_output=True,
            text=True,
            timeout=15
        )

        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip())

        interfaces = []
        current = {}

        for line in result.stdout.splitlines():

            if ":" not in line:
                continue

            key, value = line.split(":", 1)

            key = key.strip().lower()
            value = value.strip()

            if key == "name":

                if current:
                    interfaces.append(current)

                current = {}

            if current or key == "name":
                current[key] = value

        if current:
            interfaces.append(current)

        return interfaces

    except Exception as error:
        return {"error": str(error)}


# ==========================================
# WIFI BAND DETECTION
# ==========================================

def detect_wifi_band(channel):

    if channel is None:
        return None

    try:
        channel = int(channel)
    except (ValueError, TypeError):
        return None

    if 1 <= channel <= 14:
        return "2.4 GHz"

    if 32 <= channel <= 177:
        return "5 GHz"

    if 181 <= channel <= 233:
        return "6 GHz"

    return None


# ==========================================
# SUBNET MASK CONVERSION
# ==========================================

def get_subnet_mask(prefix):

    try:
        return str(
            ipaddress.IPv4Network(
                f"0.0.0.0/{int(prefix)}"
            ).netmask
        )

    except (ValueError, TypeError):
        return None


# ==========================================
# WIFI INFORMATION COLLECTION
# ==========================================

def get_wifi_info():

    info = []
    errors = []

    adapters = get_wifi_adapter_info()
    connections = get_netsh_wifi_info()

    if isinstance(adapters, dict) and "error" in adapters:
        errors.append(
            "Adapter retrieval failed: " + adapters["error"]
        )
        adapters = []

    if isinstance(connections, dict) and "error" in connections:
        errors.append(
            "Wi-Fi connection retrieval failed: " +
            connections["error"]
        )
        connections = []

    connection_map = {
        item.get("name", "").lower(): item
        for item in connections
    }

    for adapter in adapters:

        name = adapter.get("name", "")
        connection = connection_map.get(name.lower(), {})

        channel = connection.get("channel")

        try:
            channel = int(channel) if channel else None
        except ValueError:
            channel = None

        # Adapter status

        admin_status = adapter.get("admin_status")

        wifi_enabled = (
            admin_status.lower() == "up"
            if admin_status else None
        )

        # Signal strength

        signal = connection.get("signal", "").replace("%", "")

        try:
            signal = int(signal)
        except (ValueError, TypeError):
            signal = None

        # Link speed

        try:
            receive_rate = float(
                connection.get("receive rate (mbps)", "")
            )
        except ValueError:
            receive_rate = None

        try:
            transmit_rate = float(
                connection.get("transmit rate (mbps)", "")
            )
        except ValueError:
            transmit_rate = None

        # Connection duration is not provided consistently
        # by netsh wlan show interfaces.

        # Subnet masks

        subnet_masks = [
            get_subnet_mask(prefix)
            for prefix in adapter.get("subnet_prefix", [])
        ]

        # Network information

        network_data = {
            "adapter_name": name,

            "adapter_manufacturer": adapter.get("manufacturer"),
            "adapter_description": adapter.get("description"),
            "adapter_mac_address": adapter.get("mac_address"),
            "adapter_status": adapter.get("status"),

            "wifi_enabled": wifi_enabled,

            "connection_state": connection.get("state"),
            "connected_ssid": connection.get("ssid"),
            "bssid": connection.get("bssid"),

            "connection_frequency": None,
            "wifi_band": detect_wifi_band(channel),
            "channel_number": channel,

            "signal_strength_percent": signal,

            "link_speed": {
                "upload_mbps": transmit_rate,
                "download_mbps": receive_rate
            },

            "authentication_type": connection.get("authentication"),
            "encryption_type": connection.get("cipher"),

            "connection_duration_seconds": None,

            "ipv4_addresses": adapter.get("ipv4", []),
            "ipv6_addresses": adapter.get("ipv6", []),
            "subnet_masks": subnet_masks,

            "default_gateway": adapter.get("gateway", []),
            "dns_servers": adapter.get("dns_servers", []),

            "dhcp_enabled": adapter.get("dhcp_enabled"),
            "dhcp_server": adapter.get("dhcp_server"),

            "network_profile": adapter.get("network_profile")
        }

        info.append(network_data)

    return info, errors


# ==========================================
# REPORT GENERATOR
# ==========================================

def generate_report(info, errors):

    timestamp = datetime.datetime.now().astimezone().isoformat()

    lines = [
        "",
        "=" * 65,
        "WI-FI INFORMATION REPORT",
        "=" * 65,
        f"Collection timestamp: {timestamp}",
        ""
    ]

    if not info:
        lines.append("No Wi-Fi adapters detected.")

    for index, wifi in enumerate(info, start=1):

        lines.extend([
            f"[WI-FI ADAPTER {index}]",
            f"Adapter name: {wifi['adapter_name']}",
            f"Manufacturer: {wifi['adapter_manufacturer']}",
            f"Description: {wifi['adapter_description']}",
            f"MAC address: {wifi['adapter_mac_address']}",
            f"Adapter status: {wifi['adapter_status']}",
            f"Wi-Fi enabled: {wifi['wifi_enabled']}",
            "",
            "[CONNECTION INFORMATION]",
            f"Connection state: {wifi['connection_state']}",
            f"SSID: {wifi['connected_ssid']}",
            f"BSSID: {wifi['bssid']}",
            f"Frequency: {wifi['connection_frequency']}",
            f"Wi-Fi band: {wifi['wifi_band']}",
            f"Channel: {wifi['channel_number']}",
            f"Signal strength: {wifi['signal_strength_percent']}%",
            "",
            "[LINK SPEED]",
            f"Upload: {wifi['link_speed']['upload_mbps']} Mbps",
            f"Download: {wifi['link_speed']['download_mbps']} Mbps",
            "",
            "[SECURITY]",
            f"Authentication: {wifi['authentication_type']}",
            f"Encryption: {wifi['encryption_type']}",
            "",
            "[NETWORK CONFIGURATION]",
            f"IPv4: {wifi['ipv4_addresses']}",
            f"IPv6: {wifi['ipv6_addresses']}",
            f"Subnet masks: {wifi['subnet_masks']}",
            f"Default gateway: {wifi['default_gateway']}",
            f"DNS servers: {wifi['dns_servers']}",
            f"DHCP enabled: {wifi['dhcp_enabled']}",
            f"DHCP server: {wifi['dhcp_server']}",
            f"Network profile: {wifi['network_profile']}",
            "",
            f"Connection duration: {wifi['connection_duration_seconds']}",
            ""
        ])

    lines.append("[ERRORS]")

    if errors:
        lines.extend([f"- {error}" for error in errors])
    else:
        lines.append("No errors.")

    lines.extend([
        "",
        "=" * 65,
        "END OF REPORT",
        "=" * 65,
        ""
    ])

    return "\n".join(lines)


# ==========================================
# MAIN EXECUTION
# ==========================================

def main():

    print("Collecting Wi-Fi information...")

    info, errors = get_wifi_info()

    report = generate_report(info, errors)

    if REPORT_FILE.exists():

        print("Existing report found. Appending information.")

        with open(REPORT_FILE, "a", encoding="utf-8") as file:
            file.write(report)

    else:

        print("Report not found. Creating new report.")

        with open(REPORT_FILE, "w", encoding="utf-8") as file:
            file.write(report)

    print("Wi-Fi information collection completed.")
    print(f"Report saved at: {REPORT_FILE}")

    if errors:
        print(f"Warnings/errors: {len(errors)}")


if __name__ == "__main__":
    main()
