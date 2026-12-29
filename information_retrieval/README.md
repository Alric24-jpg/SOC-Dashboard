# AI SOC Dashboard — Windows collectors (Modules 09–25)

This archive contains separate Python files for modules 09 through 25, plus `common.py`
for shared PowerShell execution, JSON output, timestamps and error handling.

## Requirements
- Windows 10/11
- Python 3.10+
- Windows PowerShell 5.1 or PowerShell 7
- Some fields/logs require an elevated PowerShell session or enabled Windows audit policies.

## Run
Open PowerShell in this folder. Each module can be run independently:

```powershell
python bluetooth_info.py
python usb_devices.py --output reports\usb_devices.json
python user_accounts.py
python windows_services.py
python scheduled_tasks.py
python installed_applications.py
python defender_firewall.py
python event_logs.py --limit 100
python file_system.py --root "$env:USERPROFILE\Downloads" --max-files 200
python registry_inventory.py
python dns_info.py
python browser_inventory.py
python remote_access.py
python backup_recovery.py
python windows_updates.py
python security_integrity.py
python activity_monitor.py --event-limit 100
```

All modules print JSON to the terminal unless `--output` is supplied. Output files are
created at the specified path. Run from this directory so `common.py` can be imported.

## Important limitations
- These collectors are read-only: they do not disable protections, change firewall rules,
  delete files, terminate processes, or alter registry settings.
- A field may be unavailable due to Windows edition, permissions, missing hardware,
  disabled auditing, or API limitations. Missing values are not evidence of compromise.
- Bluetooth device MAC/connection details are not consistently exposed by built-in
  PowerShell cmdlets on every Windows build.
- USB first/last-seen history must be persisted by an event collector; a one-time
  inventory cannot reconstruct it reliably.
- Windows Security logs may require Administrator rights and suitable audit policy.
- Event log collection is bounded (default 100 events per selected log).
- File scanning requires an explicit root and has a configurable file cap. It computes
  SHA-256 only for returned files. Run on a narrow folder first.
- Browser inventory deliberately avoids browsing history, cookies, passwords,
  authentication tokens and private browsing data.
- Scheduled task, Defender, firewall, registry, DNS, and backup fields are best-effort
  inventories. Validate them against the target Windows version before using them
  for automated security decisions.
- `activity_monitor.py` currently produces a snapshot plus selected recent events. It is
  not yet a complete real-time event subscription engine. For dependable monitoring,
  configure Windows Advanced Audit Policy and consider Sysmon/ETW integration.

## Suggested integration
Have each module return its JSON to your SOC ingestion layer. Normalize timestamps to
UTC, preserve the raw event record, attach a host identifier, and write an append-only
audit record. Keep AI analysis separate from collection and do not grant the AI process
permission to execute remediation commands.
