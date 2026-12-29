
import subprocess
import json
import datetime
from pathlib import Path


# ==========================================
# CONFIGURATION
# ==========================================

REPORT_FILE = Path(__file__).resolve().parent / "ethernet_info_report.txt"


# ==========================================
# ETHERNET INFORMATION RETRIEVAL
# ==========================================

def get_ethernet_info():

    powershell_script = r"""
    $ErrorActionPreference = 'Stop'

    $adapters = @(
        Get-NetAdapter -Physical |
        Where-Object {
            $_.NdisPhysicalMedium -eq 14 -or
            $_.InterfaceDescription -match 'Ethernet|Gigabit|LAN'
        }
    )

    $results = @(
        foreach ($adapter in $adapters) {

            $index = $adapter.ifIndex

            $cimAdapter = Get-CimInstance Win32_NetworkAdapter |
                Where-Object {
                    $_.InterfaceIndex -eq $index
                } |
                Select-Object -First 1

            $ipv4 = @(
                Get-NetIPAddress `
                    -InterfaceIndex $index `
                    -AddressFamily IPv4 `
                    -ErrorAction SilentlyContinue |
                Where-Object {
                    $_.IPAddress -notlike '169.254.*' -and
                    $_.IPAddress -ne '127.0.0.1'
                } |
                ForEach-Object {
                    [ordered]@{
                        address = $_.IPAddress
                        prefix_length = $_.PrefixLength
                    }
                }
            )

            $ipv6 = @(
                Get-NetIPAddress `
                    -InterfaceIndex $index `
                    -AddressFamily IPv6 `
                    -ErrorAction SilentlyContinue |
                Where-Object {
                    $_.IPAddress -ne '::1' -and
                    $_.IPAddress -notlike 'fe80:*'
                } |
                ForEach-Object {
                    [ordered]@{
                        address = $_.IPAddress
                        prefix_length = $_.PrefixLength
                    }
                }
            )

            $gateways = @(
                Get-NetRoute `
                    -InterfaceIndex $index `
                    -DestinationPrefix '0.0.0.0/0' `
                    -ErrorAction SilentlyContinue |
                ForEach-Object {
                    $_.NextHop
                } |
                Where-Object { $_ }
            )

            $dns = @(
                Get-DnsClientServerAddress `
                    -InterfaceIndex $index `
                    -ErrorAction SilentlyContinue |
                ForEach-Object {
                    $_.ServerAddresses
                } |
                Where-Object { $_ }
            )

            $dhcp = Get-NetIPInterface `
                -InterfaceIndex $index `
                -AddressFamily IPv4 `
                -ErrorAction SilentlyContinue

            $profile = Get-NetConnectionProfile `
                -InterfaceIndex $index `
                -ErrorAction SilentlyContinue

            [ordered]@{
                adapter_name = $adapter.Name
                manufacturer = $cimAdapter.Manufacturer
                description = $adapter.InterfaceDescription
                mac_address = $adapter.MacAddress
                connection_status = [string]$adapter.Status
                link_speed = [string]$adapter.LinkSpeed

                ipv4_addresses = $ipv4
                ipv6_addresses = $ipv6

                default_gateway = $gateways
                dns_servers = $dns

                dhcp_status = [string]$dhcp.Dhcp

                network_profile = [string]$profile.NetworkCategory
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
            return [], []

        data = json.loads(result.stdout)

        if isinstance(data, dict):
            data = [data]

        return data, []

    except Exception as error:

        return [], [
            f"Ethernet retrieval failed: {error}"
        ]


# ==========================================
# REPORT GENERATOR
# ==========================================

def generate_report(info, errors):

    timestamp = datetime.datetime.now().astimezone().isoformat()

    lines = [
        "",
        "=" * 65,
        "ETHERNET INFORMATION REPORT",
        "=" * 65,
        f"Collection timestamp: {timestamp}",
        ""
    ]

    if not info:
        lines.append("No Ethernet adapters detected.")

    for index, adapter in enumerate(info, start=1):

        lines.extend([
            f"[ETHERNET ADAPTER {index}]",
            f"Adapter name: {adapter.get('adapter_name')}",
            f"Manufacturer: {adapter.get('manufacturer')}",
            f"Description: {adapter.get('description')}",
            f"MAC address: {adapter.get('mac_address')}",
            f"Connection status: {adapter.get('connection_status')}",
            f"Link speed: {adapter.get('link_speed')}",
            "",
            "[IP CONFIGURATION]"
        ])

        ipv4 = adapter.get("ipv4_addresses", [])
        ipv6 = adapter.get("ipv6_addresses", [])

        lines.append("IPv4 addresses:")

        for address in ipv4:
            lines.append(
                f"  {address['address']}/{address['prefix_length']}"
            )

        if not ipv4:
            lines.append("  None")

        lines.append("IPv6 addresses:")

        for address in ipv6:
            lines.append(
                f"  {address['address']}/{address['prefix_length']}"
            )

        if not ipv6:
            lines.append("  None")

        lines.extend([
            "",
            f"Default gateway: {adapter.get('default_gateway')}",
            f"DNS servers: {adapter.get('dns_servers')}",
            f"DHCP status: {adapter.get('dhcp_status')}",
            f"Network profile: {adapter.get('network_profile')}",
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

    print("Collecting Ethernet information...")

    info, errors = get_ethernet_info()

    report = generate_report(info, errors)

    if REPORT_FILE.exists():

        print("Existing report found. Appending information.")

        with open(REPORT_FILE, "a", encoding="utf-8") as file:
            file.write(report)

    else:

        print("Report not found. Creating new report.")

        with open(REPORT_FILE, "w", encoding="utf-8") as file:
            file.write(report)

    print("Ethernet information collection completed.")
    print(f"Report saved at: {REPORT_FILE}")

    if errors:
        print(f"Warnings/errors: {len(errors)}")


if __name__ == "__main__":
    main()
