"""Module 22: Backup configuration, shadow copies, restore points and recovery status."""
import argparse
from common import ps_json, collect, save_or_print
SCRIPT = r"""
$wb=Get-WBPolicy -ErrorAction SilentlyContinue
$shadow=@(Get-CimInstance Win32_ShadowCopy -ErrorAction SilentlyContinue | Select-Object ID,InstallDate,DeviceObject,VolumeName)
$restore=@(Get-ComputerRestorePoint -ErrorAction SilentlyContinue | Select-Object SequenceNumber,Description,CreationTime,RestorePointType)
$recovery=@(reagentc /info 2>&1)
$services=@(Get-Service VSS,wbengine -ErrorAction SilentlyContinue | Select-Object Name,Status,StartType)
[pscustomobject]@{backup_policy=$wb; shadow_copies=$shadow; restore_points=$restore
 recovery_environment=$recovery; backup_services=$services} | ConvertTo-Json -Depth 7
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("22_backup_recovery",ps_json(SCRIPT,60)),a.output)
if __name__=="__main__": main()
