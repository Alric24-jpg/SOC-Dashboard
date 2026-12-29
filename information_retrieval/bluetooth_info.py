"""Module 09: Bluetooth adapter and paired/connected device inventory."""
import argparse
from common import ps_json, collect, save_or_print

SCRIPT = r"""
$adapters = @(Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue | ForEach-Object {
  $d = $_
  $props = Get-PnpDeviceProperty -InstanceId $d.InstanceId -ErrorAction SilentlyContinue
  [pscustomobject]@{
    name=$d.FriendlyName; manufacturer=$d.Manufacturer; status=$d.Status
    instance_id=$d.InstanceId; mac_address=$null; driver_version=$null
    properties=@($props | Where-Object {$_.KeyName -match 'DriverVersion|Manufacturer|Address'} |
      ForEach-Object {[pscustomobject]@{key=$_.KeyName; value=$_.Data}})
  }
})
$radios = @(Get-Service bthserv -ErrorAction SilentlyContinue | Select-Object Name,Status,StartType)
[pscustomobject]@{adapters=$adapters; bluetooth_service=$radios} | ConvertTo-Json -Depth 7
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("09_bluetooth", ps_json(SCRIPT)), a.output)
if __name__ == "__main__": main()
