"""Module 16: Selected Windows event logs. Default collection is capped for safety."""
import argparse
from common import ps_json, collect, save_or_print
SCRIPT_TEMPLATE = r"""
$logs=@('Security','System','Application','Microsoft-Windows-Windows Defender/Operational',
'Microsoft-Windows-PowerShell/Operational','Microsoft-Windows-TaskScheduler/Operational',
'Microsoft-Windows-Windows Firewall With Advanced Security/Firewall',
'Microsoft-Windows-TerminalServices-LocalSessionManager/Operational','Microsoft-Windows-WMI-Activity/Operational')
$out=@{}
foreach($log in $logs){
 try{
  $events=@(Get-WinEvent -LogName $log -MaxEvents LIMIT -ErrorAction Stop | ForEach-Object {
   [xml]$x=$_.ToXml(); $data=@{}
   foreach($d in $x.Event.EventData.Data){if($d.Name){$data[$d.Name]=$d.'#text'}}
   [pscustomobject]@{log_name=$log; event_id=$_.Id; provider=$_.ProviderName
    timestamp=$_.TimeCreated; severity=$_.LevelDisplayName; message=$_.Message
    record_id=$_.RecordId; user_sid=$_.UserId; event_data=$data}
  }); $out[$log]=$events
 }catch{$out[$log]=@{error=$_.Exception.Message}}
}
$out | ConvertTo-Json -Depth 8
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); p.add_argument("--limit",type=int,default=100)
    a=p.parse_args(); limit=max(1,min(a.limit,1000))
    save_or_print(collect("16_event_logs", ps_json(SCRIPT_TEMPLATE.replace("LIMIT",str(limit)), 90)), a.output)
if __name__ == "__main__": main()
