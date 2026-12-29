"""Module 20: Browser installation/process/extension inventory.
Does not read browsing history, cookies, passwords, tokens or private-session data.
"""
import argparse
from common import ps_json, collect, save_or_print
SCRIPT = r"""
$known=@(
 @{name='Chrome'; exe='chrome.exe'; roots=@("$env:LOCALAPPDATA\Google\Chrome\User Data")},
 @{name='Edge'; exe='msedge.exe'; roots=@("$env:LOCALAPPDATA\Microsoft\Edge\User Data")},
 @{name='Firefox'; exe='firefox.exe'; roots=@("$env:APPDATA\Mozilla\Firefox\Profiles")}
)
$browsers=@()
foreach($b in $known){
 $proc=Get-Process -Name ($b.exe -replace '\.exe$') -ErrorAction SilentlyContinue
 $extensions=@()
 foreach($root in $b.roots){if(Test-Path $root){
  Get-ChildItem $root -Directory -ErrorAction SilentlyContinue | ForEach-Object {
   $extdir=Join-Path $_.FullName 'Extensions'
   if(Test-Path $extdir){Get-ChildItem $extdir -Directory -ErrorAction SilentlyContinue | ForEach-Object {
    $extensions += [pscustomobject]@{profile=$_.Parent.Name; extension_id=$_.Name; path=$_.FullName}
   }}
  }
 }}
 $browsers += [pscustomobject]@{name=$b.name; processes=@($proc | Select-Object Id,ProcessName,Path)
  extensions=$extensions; install_path=(Get-Command $b.exe -ErrorAction SilentlyContinue).Source}
}
$browsers | ConvertTo-Json -Depth 7
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("20_browser_inventory",ps_json(SCRIPT,60)),a.output)
if __name__=="__main__": main()
