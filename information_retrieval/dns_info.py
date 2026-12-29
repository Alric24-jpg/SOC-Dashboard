"""Module 19: DNS client configuration, cache, hosts and proxy settings."""
import argparse
from common import ps_json, collect, save_or_print
SCRIPT = r"""
$dns=@(Get-DnsClientServerAddress -ErrorAction SilentlyContinue | Select-Object InterfaceAlias,AddressFamily,ServerAddresses)
$cache=@(Get-DnsClientCache -ErrorAction SilentlyContinue | Select-Object -First 1000 Entry,Name,Type,Data,Status,TimeToLive)
$hostsPath="$env:SystemRoot\System32\drivers\etc\hosts"
$hosts=@(); if(Test-Path $hostsPath){$hosts=Get-Content $hostsPath | Where-Object {$_ -notmatch '^\s*#|^\s*$'}}
$proxy=Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings' -ErrorAction SilentlyContinue |
 Select-Object ProxyEnable,ProxyServer,AutoConfigURL
[pscustomobject]@{dns_servers=$dns; cache=$cache; hosts_entries=$hosts; proxy=$proxy} | ConvertTo-Json -Depth 6
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("19_dns_info",ps_json(SCRIPT,60)),a.output)
if __name__=="__main__": main()
