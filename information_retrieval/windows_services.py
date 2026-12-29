"""Module 12: Windows service inventory and executable signature metadata."""
import argparse
from common import ps_json, collect, save_or_print
SCRIPT = r"""
$items=@(Get-CimInstance Win32_Service | ForEach-Object {
 $s=$_; $sig=$null
 if($s.PathName){$exe=([regex]::Match($s.PathName,'^"?([^"]+\.exe)').Groups[1].Value); if($exe -and (Test-Path $exe)){
  $sig=Get-AuthenticodeSignature -FilePath $exe -ErrorAction SilentlyContinue |
   Select-Object Status,StatusMessage,@{n='Signer';e={$_.SignerCertificate.Subject}}
 }}
 [pscustomobject]@{name=$s.Name; display_name=$s.DisplayName; description=$s.Description
  executable_path=$s.PathName; process_id=$s.ProcessId; service_account=$s.StartName
  startup_type=$s.StartMode; status=$s.State; dependencies=@($s.Dependencies)
  signature=$sig}
})
$items | ConvertTo-Json -Depth 7
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("12_windows_services", ps_json(SCRIPT)), a.output)
if __name__ == "__main__": main()
