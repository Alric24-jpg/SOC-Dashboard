
import subprocess
import json
import datetime
from pathlib import Path


REPORT_FILE = Path(__file__).resolve().parent / "storage_info_report.txt"


def run_powershell():

    powershell_script = r"""
    $ErrorActionPreference = 'Stop'

    function Get-SafeValue {
        param($Value)

        if ($null -eq $Value) {
            return $null
        }

        return $Value
    }

    $disks = @()
    $volumes = @()
    $bitlocker = @()
    $diskErrors = @()
    $activity = @()

    # ----------------------------------
    # Physical disks
    # ----------------------------------

    try {
        $physicalDisks = @(Get-PhysicalDisk -ErrorAction Stop)
    }
    catch {
        $physicalDisks = @()
    }

    try {
        $windowsDisks = @(Get-Disk -ErrorAction Stop)
    }
    catch {
        $windowsDisks = @()
    }

    try {
        $cimDisks = @(Get-CimInstance Win32_DiskDrive -ErrorAction Stop)
    }
    catch {
        $cimDisks = @()
    }

    foreach ($disk in $windowsDisks) {

        $number = $disk.Number

        $cim = $cimDisks |
            Where-Object { $_.Index -eq $number } |
            Select-Object -First 1

        $physical = $physicalDisks |
            Where-Object {
                $_.DeviceId -eq "$number"
            } |
            Select-Object -First 1

        if (-not $physical -and $cim) {
            $physical = $physicalDisks |
                Where-Object {
                    $_.FriendlyName -eq $cim.Model
                } |
                Select-Object -First 1
        }

        $partitions = @()

        try {
            $partitions = @(
                Get-Partition -DiskNumber $number -ErrorAction Stop |
                ForEach-Object {

                    $partition = $_

                    $partitionVolumes = @(
                        Get-Volume -Partition $partition -ErrorAction SilentlyContinue
                    )

                    [ordered]@{
                        partition_number = $partition.PartitionNumber
                        drive_letter = $partition.DriveLetter
                        type = $partition.Type
                        size_bytes = $partition.Size
                        offset_bytes = $partition.Offset

                        volumes = @(
                            foreach ($volume in $partitionVolumes) {
                                [ordered]@{
                                    drive_letter = $volume.DriveLetter
                                    label = $volume.FileSystemLabel
                                    filesystem = $volume.FileSystem
                                }
                            }
                        )
                    }
                }
            )
        }
        catch {
            $partitions = @()
        }

        $reliability = $null

        if ($physical) {
            try {
                $reliability = Get-StorageReliabilityCounter `
                    -PhysicalDisk $physical `
                    -ErrorAction Stop
            }
            catch {
                $reliability = $null
            }
        }

        $disks += [ordered]@{
            disk_number = $number
            name = $disk.FriendlyName
            manufacturer = if ($cim) { $cim.Manufacturer } else { $null }
            model = if ($cim) { $cim.Model } else { $disk.FriendlyName }
            serial_number = if ($cim) {
                $cim.SerialNumber.Trim()
            } else {
                $disk.SerialNumber
            }

            disk_type = if ($physical -and $physical.MediaType -ne 'Unspecified') {
                "$($physical.MediaType)"
            } else {
                "$($disk.BusType)"
            }

            bus_type = "$($disk.BusType)"
            total_capacity_bytes = $disk.Size
            operational_status = "$($disk.OperationalStatus)"
            partition_style = "$($disk.PartitionStyle)"
            is_system_disk = $disk.IsSystem
            is_boot_disk = $disk.IsBoot

            health_status = if ($physical) {
                "$($physical.HealthStatus)"
            } else {
                $null
            }

            temperature_celsius = if ($reliability) {
                $reliability.Temperature
            } else {
                $null
            }

            read_errors = if ($reliability) {
                $reliability.ReadErrorsTotal
            } else {
                $null
            }

            write_errors = if ($reliability) {
                $reliability.WriteErrorsTotal
            } else {
                $null
            }

            wear = if ($reliability) {
                $reliability.Wear
            } else {
                $null
            }

            partitions = $partitions
        }
    }

    # ----------------------------------
    # Volumes and capacity
    # ----------------------------------

    try {
        $volumeList = @(Get-Volume -ErrorAction Stop)

        foreach ($volume in $volumeList) {

            if ($null -eq $volume.Size -or $volume.Size -le 0) {
                continue
            }

            $used = $volume.Size - $volume.SizeRemaining

            $volumes += [ordered]@{
                drive_letter = $volume.DriveLetter
                label = $volume.FileSystemLabel
                filesystem = $volume.FileSystem
                drive_type = "$($volume.DriveType)"
                total_bytes = $volume.Size
                used_bytes = $used
                free_bytes = $volume.SizeRemaining
                usage_percentage = [math]::Round(
                    ($used / $volume.Size) * 100, 2
                )
                health_status = "$($volume.HealthStatus)"
            }
        }
    }
    catch {
        $volumes = @()
    }

    # ----------------------------------
    # BitLocker
    # ----------------------------------

    try {
        $bitlockerVolumes = @(Get-BitLockerVolume -ErrorAction Stop)

        foreach ($volume in $bitlockerVolumes) {

            $bitlocker += [ordered]@{
                mount_point = $volume.MountPoint
                volume_type = "$($volume.VolumeType)"
                volume_status = "$($volume.VolumeStatus)"
                protection_status = "$($volume.ProtectionStatus)"
                encryption_method = "$($volume.EncryptionMethod)"
                encryption_percentage = $volume.EncryptionPercentage
                lock_status = "$($volume.LockStatus)"
            }
        }
    }
    catch {
        $bitlocker = @()
    }

    # ----------------------------------
    # Disk read/write activity
    # ----------------------------------

    try {
        $counter = Get-Counter `
            -Counter @(
                '\PhysicalDisk(*)\Disk Read Bytes/sec',
                '\PhysicalDisk(*)\Disk Write Bytes/sec'
            ) `
            -SampleInterval 1 `
            -MaxSamples 2 `
            -ErrorAction Stop

        $latestSample = $counter.CounterSamples |
            Where-Object { $_.Status -eq 0 }

        foreach ($sample in $latestSample) {

            $activity += [ordered]@{
                instance = $sample.InstanceName
                counter = $sample.Path
                bytes_per_second = [math]::Round($sample.CookedValue, 2)
            }
        }
    }
    catch {
        $activity = @()
    }

    # ----------------------------------
    # Recent disk-related Windows events
    # ----------------------------------

    try {
        $eventIds = @(7, 11, 15, 51, 55, 57, 98, 129, 153, 157)

        $events = @(
            Get-WinEvent -FilterHashtable @{
                LogName = 'System'
                StartTime = (Get-Date).AddDays(-7)
                Id = $eventIds
            } -MaxEvents 30 -ErrorAction Stop
        )

        foreach ($event in $events) {

            $diskErrors += [ordered]@{
                timestamp = $event.TimeCreated.ToString('o')
                event_id = $event.Id
                source = $event.ProviderName
                level = "$($event.LevelDisplayName)"
                message = $event.Message
            }
        }
    }
    catch {
        $diskErrors = @()
    }

    # ----------------------------------
    # Final result
    # ----------------------------------

    $result = [ordered]@{
        disks = $disks
        volumes = $volumes
        bitlocker = $bitlocker
        activity = $activity
        disk_errors = $diskErrors
    }

    $result | ConvertTo-Json -Depth 10 -Compress
    """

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
        timeout=60
    )

    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())

    return json.loads(result.stdout)


def format_bytes(value):

    if value is None:
        return "N/A"

    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    size = float(value)

    for unit in units:
        if size < 1024 or unit == "PB":
            return f"{size:.2f} {unit}"
        size /= 1024

    return "N/A"


def display(value):

    if value is None or value == "":
        return "N/A"

    return str(value)


def generate_report(data, errors):

    timestamp = datetime.datetime.now().astimezone().strftime(
        "%Y-%m-%d %H:%M:%S %Z"
    )

    report = []

    report.append("=" * 65)
    report.append("AI SOC DASHBOARD - STORAGE AND DISK REPORT")
    report.append(f"Collection Time: {timestamp}")
    report.append("=" * 65)

    # ----------------------------------
    # Physical disks
    # ----------------------------------

    report.append("\n[ PHYSICAL DISKS ]")

    disks = data.get("disks", [])

    if not disks:
        report.append("No physical disks detected or information unavailable.")

    for disk in disks:

        report.append("\n" + "-" * 55)
        report.append(f"Disk Number: {display(disk.get('disk_number'))}")
        report.append(f"Name: {display(disk.get('name'))}")
        report.append(f"Manufacturer: {display(disk.get('manufacturer'))}")
        report.append(f"Model: {display(disk.get('model'))}")
        report.append(f"Serial Number: {display(disk.get('serial_number'))}")
        report.append(f"Disk Type: {display(disk.get('disk_type'))}")
        report.append(f"Bus Type: {display(disk.get('bus_type'))}")

        report.append(
            f"Capacity: {format_bytes(disk.get('total_capacity_bytes'))}"
        )

        report.append(
            f"Operational Status: {display(disk.get('operational_status'))}"
        )

        report.append(
            f"Partition Style: {display(disk.get('partition_style'))}"
        )

        report.append(
            f"System Disk: {display(disk.get('is_system_disk'))}"
        )

        report.append(
            f"Boot Disk: {display(disk.get('is_boot_disk'))}"
        )

        report.append(
            f"Health: {display(disk.get('health_status'))}"
        )

        temperature = disk.get("temperature_celsius")

        report.append(
            f"Temperature: {temperature} °C"
            if temperature is not None else
            "Temperature: N/A"
        )

        report.append(
            f"Read Errors: {display(disk.get('read_errors'))}"
        )

        report.append(
            f"Write Errors: {display(disk.get('write_errors'))}"
        )

        report.append(
            f"Wear: {display(disk.get('wear'))}"
        )

        report.append("\nPartitions:")

        for partition in disk.get("partitions", []):

            report.append(
                f"  Partition {display(partition.get('partition_number'))}"
            )

            report.append(
                f"    Drive Letter: {display(partition.get('drive_letter'))}"
            )

            report.append(
                f"    Type: {display(partition.get('type'))}"
            )

            report.append(
                f"    Size: {format_bytes(partition.get('size_bytes'))}"
            )

    # ----------------------------------
    # Volumes
    # ----------------------------------

    report.append("\n\n[ VOLUMES AND CAPACITY ]")

    for volume in data.get("volumes", []):

        drive = volume.get("drive_letter")
        drive_name = f"{drive}:" if drive else "No drive letter"

        report.append(f"\nVolume: {drive_name}")
        report.append(f"Label: {display(volume.get('label'))}")
        report.append(f"Filesystem: {display(volume.get('filesystem'))}")

        report.append(
            f"Total: {format_bytes(volume.get('total_bytes'))}"
        )

        report.append(
            f"Used: {format_bytes(volume.get('used_bytes'))}"
        )

        report.append(
            f"Free: {format_bytes(volume.get('free_bytes'))}"
        )

        report.append(
            f"Usage: {display(volume.get('usage_percentage'))}%"
        )

        report.append(
            f"Health: {display(volume.get('health_status'))}"
        )

    # ----------------------------------
    # BitLocker
    # ----------------------------------

    report.append("\n\n[ BITLOCKER AND ENCRYPTION ]")

    bitlocker = data.get("bitlocker", [])

    if not bitlocker:
        report.append("BitLocker information unavailable.")

    for volume in bitlocker:

        report.append(
            f"\nMount Point: {display(volume.get('mount_point'))}"
        )

        report.append(
            f"Volume Status: {display(volume.get('volume_status'))}"
        )

        report.append(
            f"Protection Status: {display(volume.get('protection_status'))}"
        )

        report.append(
            f"Encryption Method: {display(volume.get('encryption_method'))}"
        )

        report.append(
            f"Encryption Percentage: "
            f"{display(volume.get('encryption_percentage'))}%"
        )

        report.append(
            f"Lock Status: {display(volume.get('lock_status'))}"
        )

    # ----------------------------------
    # Disk activity
    # ----------------------------------

    report.append("\n\n[ DISK ACTIVITY ]")

    activity = data.get("activity", [])

    if not activity:
        report.append("Disk activity information unavailable.")

    for item in activity:

        report.append(
            f"\nInstance: {display(item.get('instance'))}"
        )

        report.append(
            f"Counter: {display(item.get('counter'))}"
        )

        report.append(
            f"Activity: {display(item.get('bytes_per_second'))} bytes/sec"
        )

    # ----------------------------------
    # Disk errors
    # ----------------------------------

    report.append("\n\n[ RECENT DISK EVENTS - LAST 7 DAYS ]")

    disk_errors = data.get("disk_errors", [])

    if not disk_errors:
        report.append("No matching events found or event information unavailable.")

    for event in disk_errors:

        report.append(f"\nTimestamp: {display(event.get('timestamp'))}")
        report.append(f"Event ID: {display(event.get('event_id'))}")
        report.append(f"Source: {display(event.get('source'))}")
        report.append(f"Level: {display(event.get('level'))}")
        report.append(f"Message: {display(event.get('message'))}")

    # ----------------------------------
    # Collection errors
    # ----------------------------------

    report.append("\n\n[ COLLECTION ERRORS ]")

    if errors:
        for error in errors:
            report.append(f"- {error}")
    else:
        report.append("No Python-level collection errors.")

    report.append("\n" + "=" * 65)
    report.append("END OF STORAGE REPORT")
    report.append("=" * 65)

    return "\n".join(report)


def main():

    print("Collecting storage and disk information...")

    errors = []

    try:
        data = run_powershell()

    except Exception as error:
        data = {}
        errors.append(f"PowerShell collection failed: {error}")

    report = generate_report(data, errors)

    try:
        if REPORT_FILE.exists():
            with open(REPORT_FILE, "a", encoding="utf-8") as file:
                file.write("\n\n" + report)
        else:
            with open(REPORT_FILE, "w", encoding="utf-8") as file:
                file.write(report)

        print("\nStorage information collected.")
        print(f"Report saved to: {REPORT_FILE}")

    except OSError as error:
        print(f"Could not save report: {error}")


if __name__ == "__main__":
    main()
