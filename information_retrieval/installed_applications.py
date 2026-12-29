"""Module 14: Installed application inventory from uninstall registry keys."""
import argparse
from common import ps_json, collect, save_or_print
SCRIPT = r"""
$paths=@('HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*')
$apps=@(Get-ItemProperty $paths -ErrorAction SilentlyContinue | Where-Object {$_.DisplayName} |
 ForEach-Object {
  $sig=$null; if($_.InstallLocation -and (Test-Path $_.InstallLocation)){
   $f=Get-ChildItem $_.InstallLocation -Filter *.exe -File -ErrorAction SilentlyContinue | Select-Object -First 1
   if($f){$sig=Get-AuthenticodeSignature $f.FullName -ErrorAction SilentlyContinue |
    Select-Object Status,@{n='Publisher';e={$_.SignerCertificate.Subject}}}
  }
  [pscustomobject]@{name=$_.DisplayName; version=$_.DisplayVersion; publisher=$_.Publisher
   install_date=$_.InstallDate; install_directory=$_.InstallLocation
   install_source=$_.InstallSource; uninstall_info=$_.UninstallString
   architecture=$(if($_.PSPath -match 'WOW6432Node'){'32-bit'}else{'Registry view/default'})
   signature=$sig}
 })
$apps | Sort-Object name -Unique | ConvertTo-Json -Depth 6
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("14_installed_applications", ps_json(SCRIPT)), a.output)
if __name__ == "__main__": main()
