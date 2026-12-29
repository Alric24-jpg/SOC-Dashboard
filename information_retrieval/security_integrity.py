"""Module 24: Windows security posture and selected integrity checks (read-only)."""
import argparse
from common import ps_json, collect, save_or_print
SCRIPT = r"""
$uac=Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' -ErrorAction SilentlyContinue |
 Select-Object EnableLUA,ConsentPromptBehaviorAdmin,PromptOnSecureDesktop
$secureboot=try{Confirm-SecureBootUEFI -ErrorAction Stop}catch{$_.Exception.Message}
$tpm=Get-Tpm -ErrorAction SilentlyContinue
$bitlocker=@(Get-BitLockerVolume -ErrorAction SilentlyContinue | Select-Object MountPoint,VolumeStatus,ProtectionStatus,EncryptionMethod,EncryptionPercentage)
$ci=Get-CimInstance Win32_DeviceGuard -Namespace root\Microsoft\Windows\DeviceGuard -ErrorAction SilentlyContinue
$sfc='Not run (integrity scan can be disruptive/slow; run sfc /verifyonly manually if needed).'
[pscustomobject]@{uac=$uac; secure_boot=$secureboot; tpm=$tpm; bitlocker=$bitlocker
 device_guard=$ci; system_file_integrity=$sfc
 note='Driver-signature enforcement and policy details vary by Windows edition/build.'} | ConvertTo-Json -Depth 7
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("24_security_integrity",ps_json(SCRIPT,60)),a.output)
if __name__=="__main__": main()
