"""Module 11: Local Windows accounts, groups and interactive sessions."""
import argparse
from common import ps_json, collect, save_or_print
SCRIPT = r"""
$users=@(Get-LocalUser -ErrorAction SilentlyContinue | ForEach-Object {
 $u=$_; $groups=@(Get-LocalGroup | Where-Object {
  (Get-LocalGroupMember $_.Name -ErrorAction SilentlyContinue | Where-Object {$_.SID -eq $u.SID}).Count -gt 0
 } | Select-Object -ExpandProperty Name)
 [pscustomobject]@{username=$u.Name; sid=$u.SID.Value; enabled=$u.Enabled
  account_type='Local'; last_login=$u.LastLogon; password_last_set=$u.PasswordLastSet
  password_never_expires=$u.PasswordNeverExpires; groups=$groups
  administrator_member=($groups -contains 'Administrators')}
})
$sessions=@(quser 2>$null | Select-Object -Skip 1)
[pscustomobject]@{accounts=$users; active_sessions=$sessions; account_creation_date='Not reliably exposed by Get-LocalUser'}
| ConvertTo-Json -Depth 7
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("11_user_accounts", ps_json(SCRIPT)), a.output)
if __name__ == "__main__": main()
