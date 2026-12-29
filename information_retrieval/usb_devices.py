"""Module 10: Current USB/PnP devices and mounted volume metadata.
Historical first/last-seen values are maintained only if the SOC event store records them.
"""
import argparse
from common import ps_json, collect, save_or_print
SCRIPT = r"""
$devices = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
 Where-Object {$_.InstanceId -match 'USB|USBSTOR'} | ForEach-Object {
  $d=$_; $p=Get-PnpDeviceProperty -InstanceId $d.InstanceId -ErrorAction SilentlyContinue
  $map=@{}; foreach($x in $p){$map[$x.KeyName]=$x.Data}
  [pscustomobject]@{name=$d.FriendlyName; manufacturer=$d.Manufacturer; status=$d.Status
   hardware_id=$map['DEVPKEY_Device_HardwareIds']; instance_id=$d.InstanceId
   vendor_id=([regex]::Match($d.InstanceId,'VID_([0-9A-F]{4})')).Groups[1].Value
   product_id=([regex]::Match($d.InstanceId,'PID_([0-9A-F]{4})')).Groups[1].Value
   serial_number=$null; device_type=$d.Class; driver_version=$map['DEVPKEY_Device_DriverVersion']}
 })
$volumes=@(Get-Volume -ErrorAction SilentlyContinue | Select-Object DriveLetter,FileSystemLabel,FileSystem,Size,SizeRemaining,DriveType,HealthStatus)
[pscustomobject]@{devices=$devices; volumes=$volumes; history_note='First/last observed timestamps require persistent event-based tracking.'} | ConvertTo-Json -Depth 8
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("10_usb_devices", ps_json(SCRIPT)), a.output)
if __name__ == "__main__": main()
