"""Module 25: Event-oriented activity collector.
This initial version polls process/network/USB snapshots and reads recent event logs.
For reliable file/registry/process auditing, enable the relevant Windows audit policies first.
"""
import argparse, time
from common import ps_json, collect, save_or_print

SCRIPT = r"""
$processes=@(Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,Name,ExecutablePath,CreationDate,CommandLine)
$connections=@(Get-NetTCPConnection -ErrorAction SilentlyContinue | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess)
$usb=@(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object {$_.InstanceId -match 'USB|USBSTOR'} |
 Select-Object FriendlyName,InstanceId,Status)
$interesting=@{}
$logs=@('Security','System','Microsoft-Windows-TaskScheduler/Operational',
'Microsoft-Windows-Windows Defender/Operational','Microsoft-Windows-Windows Firewall With Advanced Security/Firewall')
foreach($log in $logs){try{$interesting[$log]=@(Get-WinEvent -LogName $log -MaxEvents LIMIT -ErrorAction Stop |
 Where-Object {$_.Id -in 4624,4625,4720,4726,4672,4697,4698,4702,1102,7045,5007,2004,2005} |
 Select-Object TimeCreated,Id,ProviderName,LevelDisplayName,Message,RecordId)}catch{$interesting[$log]=@{error=$_.Exception.Message}}}
[pscustomobject]@{process_snapshot=$processes; tcp_connections=$connections; usb_snapshot=$usb
 security_events=$interesting; mode='snapshot'; note='Polling snapshots cannot guarantee every short-lived event. Configure Windows auditing/ETW/Sysmon for full event coverage.'}
| ConvertTo-Json -Depth 8
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); p.add_argument("--event-limit",type=int,default=100)
    a=p.parse_args(); n=max(1,min(a.event_limit,1000))
    save_or_print(collect("25_activity_monitor",ps_json(SCRIPT.replace("LIMIT",str(n)),90)),a.output)
if __name__=="__main__": main()
