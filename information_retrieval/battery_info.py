
import subprocess
import json
import psutil
import datetime
import re
from pathlib import Path


# ==========================================
# CONFIGURATION
# ==========================================

REPORT_FILE = Path(__file__).resolve().parent / "battery_info_report.txt"


# ==========================================
# POWERSHELL BATTERY RETRIEVAL
# ==========================================

def get_battery_hardware_info():

    powershell_script = r"""
    $ErrorActionPreference = 'Stop'

    $batteries = @(Get-CimInstance Win32_Battery)

    $static = @()
    $full = @()
    $status = @()
    $cycles = @()

    try {
        $static = @(Get-CimInstance `
            -Namespace root\wmi `
            -ClassName BatteryStaticData `
            -ErrorAction Stop)
    } catch {}

    try {
        $full = @(Get-CimInstance `
            -Namespace root\wmi `
            -ClassName BatteryFullChargedCapacity `
            -ErrorAction Stop)
    } catch {}

    try {
        $status = @(Get-CimInstance `
            -Namespace root\wmi `
            -ClassName BatteryStatus `
            -ErrorAction Stop)
    } catch {}

    try {
        $cycles = @(Get-CimInstance `
            -Namespace root\wmi `
            -ClassName BatteryCycleCount `
            -ErrorAction Stop)
    } catch {}

    $results = @(
        foreach ($battery in $batteries) {

            $staticData = $static |
                Select-Object -First 1

            $fullData = $full |
                Select-Object -First 1

            $batteryStatus = $status |
                Select-Object -First 1

            $cycleData = $cycles |
                Select-Object -First 1

            $chemistryMap = @{
                1 = 'Other'
                2 = 'Unknown'
                3 = 'Lead Acid'
                4 = 'Nickel Cadmium'
                5 = 'Nickel Metal Hydride'
                6 = 'Lithium Ion'
                7 = 'Zinc Air'
                8 = 'Lithium Polymer'
            }

            $chemistryCode = $staticData.Chemistry

            $chemistry = if ($chemistryMap.ContainsKey(
                [int]$chemistryCode
            )) {
                $chemistryMap[[int]$chemistryCode]
            } else {
                $null
            }

            $designCapacity = if (
                $staticData.DesignedCapacity
            ) {
                $staticData.DesignedCapacity
            } else {
                $battery.DesignCapacity
            }

            $fullCapacity = if (
                $fullData.FullChargedCapacity
            ) {
                $fullData.FullChargedCapacity
            } else {
                $battery.FullChargeCapacity
            }

            [ordered]@{
                name = $battery.Name
                manufacturer = $battery.Manufacturer
                model = $staticData.DeviceName
                serial_number = $staticData.SerialNumber
                chemistry = $chemistry

                design_capacity = $designCapacity
                full_charge_capacity = $fullCapacity

                current_capacity = $batteryStatus.RemainingCapacity

                charging = $batteryStatus.Charging
                discharging = $batteryStatus.Discharging
                power_online = $batteryStatus.PowerOnline

                charging_rate_mw = $batteryStatus.ChargeRate
                discharging_rate_mw = $batteryStatus.DischargeRate

                cycle_count = $cycleData.CycleCount
            }
        }
    )

    ConvertTo-Json -InputObject $results -Depth 5 -Compress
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

        return [], [f"Battery hardware retrieval failed: {error}"]


# ==========================================
# BATTERY STATUS USING PSUTIL
# ==========================================

def get_battery_status():

    try:

        battery = psutil.sensors_battery()

        if battery is None:
            return {
                "present": False,
                "error": None
            }

        remaining_time = battery.secsleft

        if remaining_time == psutil.POWER_TIME_UNKNOWN:
            remaining_time = None

        elif remaining_time == psutil.POWER_TIME_UNLIMITED:
            remaining_time = None

        return {
            "present": True,
            "percentage": battery.percent,
            "plugged_in": battery.power_plugged,
            "remaining_seconds": remaining_time,
            "error": None
        }

    except Exception as error:

        return {
            "present": None,
            "error": str(error)
        }


# ==========================================
# POWER CONFIGURATION RETRIEVAL
# ==========================================

def run_powercfg(arguments):

    try:

        result = subprocess.run(
            ["powercfg.exe"] + arguments,
            capture_output=True,
            text=True,
            timeout=15
        )

        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip())

        return result.stdout

    except Exception:
        return None


def get_timeout_values(subgroup, setting):

    output = run_powercfg([
        "/query",
        "SCHEME_CURRENT",
        subgroup,
        setting
    ])

    if not output:
        return {
            "ac_seconds": None,
            "dc_seconds": None
        }

    ac_match = re.search(
        r"Current AC Power Setting Index:\s*0x([0-9a-f]+)",
        output,
        re.IGNORECASE
    )

    dc_match = re.search(
        r"Current DC Power Setting Index:\s*0x([0-9a-f]+)",
        output,
        re.IGNORECASE
    )

    return {
        "ac_seconds": int(ac_match.group(1), 16) if ac_match else None,
        "dc_seconds": int(dc_match.group(1), 16) if dc_match else None
    }


def get_power_plan():

    output = run_powercfg(["/getactivescheme"])

    if not output:
        return None

    match = re.search(
        r"Power Scheme GUID:\s*([a-f0-9-]+)\s*\((.*?)\)",
        output,
        re.IGNORECASE
    )

    if match:
        return {
            "guid": match.group(1),
            "name": match.group(2)
        }

    return {
        "raw": output.strip()
    }


def get_hibernate_status():

    powershell_script = r"""
    $ErrorActionPreference = 'Stop'

    $path = 'HKLM:\SYSTEM\CurrentControlSet\Control\Power'

    $power = Get-ItemProperty -Path $path

    [ordered]@{
        hibernate_enabled = ($power.HibernateEnabled -eq 1)
        hibernate_type = $power.HiberFileType
    } | ConvertTo-Json -Compress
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

        if result.returncode != 0:
            return None

        return json.loads(result.stdout)

    except Exception:
        return None


# ==========================================
# BATTERY INFORMATION COLLECTION
# ==========================================

def get_battery_info():

    errors = []

    hardware, hardware_errors = get_battery_hardware_info()
    errors.extend(hardware_errors)

    status = get_battery_status()

    if status["error"]:
        errors.append(
            "Battery status retrieval failed: " + status["error"]
        )

    power_plan = get_power_plan()

    screen_timeout = get_timeout_values(
        "SUB_VIDEO",
        "VIDEOIDLE"
    )

    sleep_timeout = get_timeout_values(
        "SUB_SLEEP",
        "STANDBYIDLE"
    )

    hibernate_timeout = get_timeout_values(
        "SUB_SLEEP",
        "HIBERNATEIDLE"
    )

    hibernate = get_hibernate_status()

    results = []

    for battery in hardware:

        design = battery.get("design_capacity")
        full = battery.get("full_charge_capacity")

        health = None

        if design and full and design > 0:
            health = round((full / design) * 100, 2)

        # WMI battery rates are reported in milliwatts.
        charging_rate = battery.get("charging_rate_mw")
        discharging_rate = battery.get("discharging_rate_mw")

        results.append({

            "battery_present": True,

            "manufacturer": battery.get("manufacturer"),
            "model": battery.get("model"),
            "serial_number": battery.get("serial_number"),
            "chemistry": battery.get("chemistry"),

            "design_capacity_mwh": design,
            "full_charge_capacity_mwh": full,
            "current_capacity_mwh": battery.get("current_capacity"),

            "charge_percentage": status.get("percentage"),

            "charging": battery.get("charging"),
            "discharging": battery.get("discharging"),

            "charging_rate_w": (
                charging_rate / 1000
                if charging_rate is not None else None
            ),

            "discharging_rate_w": (
                discharging_rate / 1000
                if discharging_rate is not None else None
            ),

            "remaining_runtime_seconds": status.get(
                "remaining_seconds"
            ),

            "battery_health_percent": health,

            "cycle_count": battery.get("cycle_count"),

            "ac_power_connected": status.get("plugged_in")
        })

    # Handle systems without a detected battery.

    if not hardware and not status.get("present"):

        results.append({
            "battery_present": False
        })

    power_information = {

        "active_power_plan": power_plan,

        "screen_timeout": screen_timeout,

        "sleep_timeout": sleep_timeout,

        "hibernate_timeout": hibernate_timeout,

        "hibernate_status": hibernate
    }

    return results, power_information, errors


# ==========================================
# REPORT GENERATOR
# ==========================================

def format_timeout(seconds):

    if seconds is None:
        return "Unavailable"

    if seconds == 0:
        return "Never"

    return str(datetime.timedelta(seconds=seconds))


def generate_report(batteries, power, errors):

    timestamp = datetime.datetime.now().astimezone().isoformat()

    lines = [
        "",
        "=" * 65,
        "BATTERY AND POWER INFORMATION REPORT",
        "=" * 65,
        f"Collection timestamp: {timestamp}",
        ""
    ]

    for index, battery in enumerate(batteries, start=1):

        lines.extend([
            f"[BATTERY {index}]",
            f"Battery present: {battery.get('battery_present')}"
        ])

        if battery.get("battery_present"):

            lines.extend([
                f"Manufacturer: {battery.get('manufacturer')}",
                f"Model: {battery.get('model')}",
                f"Serial number: {battery.get('serial_number')}",
                f"Chemistry: {battery.get('chemistry')}",
                "",
                "[CAPACITY]",
                f"Design capacity: {battery.get('design_capacity_mwh')} mWh",
                f"Full charge capacity: {battery.get('full_charge_capacity_mwh')} mWh",
                f"Current capacity: {battery.get('current_capacity_mwh')} mWh",
                f"Charge percentage: {battery.get('charge_percentage')}%",
                f"Battery health: {battery.get('battery_health_percent')}%",
                "",
                "[BATTERY STATUS]",
                f"Charging: {battery.get('charging')}",
                f"Discharging: {battery.get('discharging')}",
                f"Charging rate: {battery.get('charging_rate_w')} W",
                f"Discharging rate: {battery.get('discharging_rate_w')} W",
                f"Remaining runtime: {format_timeout(battery.get('remaining_runtime_seconds'))}",
                f"Cycle count: {battery.get('cycle_count')}",
                f"AC power connected: {battery.get('ac_power_connected')}",
                ""
            ])

    lines.extend([
        "[POWER CONFIGURATION]"
    ])

    plan = power.get("active_power_plan")

    if plan:
        lines.append(
            f"Active power plan: {plan.get('name', plan.get('raw'))}"
        )
        if plan.get("guid"):
            lines.append(f"Power plan GUID: {plan['guid']}")
    else:
        lines.append("Active power plan: Unavailable")

    lines.extend([
        "",
        "[SCREEN TIMEOUT]",
        f"AC: {format_timeout(power['screen_timeout']['ac_seconds'])}",
        f"Battery: {format_timeout(power['screen_timeout']['dc_seconds'])}",
        "",
        "[SLEEP TIMEOUT]",
        f"AC: {format_timeout(power['sleep_timeout']['ac_seconds'])}",
        f"Battery: {format_timeout(power['sleep_timeout']['dc_seconds'])}",
        "",
        "[HIBERNATE TIMEOUT]",
        f"AC: {format_timeout(power['hibernate_timeout']['ac_seconds'])}",
        f"Battery: {format_timeout(power['hibernate_timeout']['dc_seconds'])}",
        "",
        "[HIBERNATION STATUS]"
    ])

    hibernate = power.get("hibernate_status")

    if hibernate:
        lines.append(
            f"Hibernation enabled: {hibernate.get('hibernate_enabled')}"
        )
        lines.append(
            f"Hibernation file type: {hibernate.get('hibernate_type')}"
        )
    else:
        lines.append("Hibernation status: Unavailable")

    lines.extend([
        "",
        "[ERRORS]"
    ])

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

    print("Collecting battery and power information...")

    batteries, power, errors = get_battery_info()

    report = generate_report(batteries, power, errors)

    if REPORT_FILE.exists():

        print("Existing report found. Appending information.")

        with open(REPORT_FILE, "a", encoding="utf-8") as file:
            file.write(report)

    else:

        print("Report not found. Creating new report.")

        with open(REPORT_FILE, "w", encoding="utf-8") as file:
            file.write(report)

    print("Battery and power collection completed.")
    print(f"Report saved at: {REPORT_FILE}")

    if errors:
        print(f"Warnings/errors: {len(errors)}")


if __name__ == "__main__":
    main()
