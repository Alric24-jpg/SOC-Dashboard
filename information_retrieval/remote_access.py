"""Module 21: Remote access posture, sessions, shares and management services."""
import argparse
from common import ps_json, collect, save_or_print
SCRIPT = r"""
$rdp=Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server' -Name fDenyTSConnections -ErrorAction SilentlyContinue
$sessions=@(quser 2>$null | Select-Object -Skip 1)
$shares=@(Get-SmbShare -ErrorAction SilentlyContinue | Select-Object Name,Path,Description,ShareType,FolderEnumerationMode)
$services=@(Get-Service TermService,WinRM,sshd -ErrorAction SilentlyContinue | Select-Object Name,Status,StartType)
$connections=@(Get-SmbConnection -ErrorAction SilentlyContinue | Select-Object ServerName,ShareName,UserName,Dialect)
[pscustomobject]@{rdp_enabled=($rdp.fDenyTSConnections -eq 0); active_rdp_sessions=$sessions
 shares=$shares; remote_services=$services; smb_connections=$connections} | ConvertTo-Json -Depth 7
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("21_remote_access",ps_json(SCRIPT,60)),a.output)
if __name__=="__main__": main()
