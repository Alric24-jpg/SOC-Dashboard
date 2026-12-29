"""Module 18: Selected security/persistence registry locations (read-only)."""
import argparse
from common import ps_json, collect, save_or_print
SCRIPT = r"""
$paths=@(
'HKLM:\Software\Microsoft\Windows\CurrentVersion\Run',
'HKLM:\Software\Microsoft\Windows\CurrentVersion\RunOnce',
'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run',
'HKCU:\Software\Microsoft\Windows\CurrentVersion\RunOnce',
'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run',
'HKLM:\SYSTEM\CurrentControlSet\Services',
'HKLM:\Software\Policies\Microsoft\Windows Defender',
'HKLM:\Software\Policies\Microsoft\WindowsFirewall')
$out=@()
foreach($p in $paths){if(Test-Path $p){
 Get-ItemProperty $p -ErrorAction SilentlyContinue | ForEach-Object {
  $o=$_; $vals=@(); foreach($prop in $o.PSObject.Properties){if($prop.Name -notmatch '^PS'){$vals += [pscustomobject]@{name=$prop.Name;data=$prop.Value}}}
  $out += [pscustomobject]@{key_path=$p; values=$vals}
 }
}}
$out | ConvertTo-Json -Depth 8
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("18_registry_inventory",ps_json(SCRIPT,60)),a.output)
if __name__=="__main__": main()
