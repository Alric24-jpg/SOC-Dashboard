"""Module 23: Installed updates and update/restart posture."""
import argparse
from common import ps_json, collect, save_or_print
SCRIPT = r"""
$updates=@(Get-HotFix -ErrorAction SilentlyContinue | Select-Object HotFixID,Description,InstalledBy,InstalledOn)
$pending=$false
try{$session=New-Object -ComObject Microsoft.Update.Session; $searcher=$session.CreateUpdateSearcher(); $result=$searcher.Search('IsInstalled=0 and IsHidden=0'); $pending=$result.Updates.Count}catch{$pending_error=$_.Exception.Message}
$au=Get-ItemProperty 'HKLM:\Software\Policies\Microsoft\Windows\WindowsUpdate\AU' -ErrorAction SilentlyContinue
$reboot=(Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending') -or
 (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired')
[pscustomobject]@{installed_updates=$updates; pending_update_count=$pending
 automatic_update_policy=$au; restart_pending=$reboot} | ConvertTo-Json -Depth 6
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("23_windows_updates",ps_json(SCRIPT,90)),a.output)
if __name__=="__main__": main()
