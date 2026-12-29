"""Module 15: Microsoft Defender and Windows Firewall posture/rules.
This is read-only; it does not change protection settings or exclusions.
"""
import argparse
from common import ps_json, collect, save_or_print
SCRIPT = r"""
$mp=Get-MpComputerStatus -ErrorAction SilentlyContinue
$pref=Get-MpPreference -ErrorAction SilentlyContinue
$profiles=@(Get-NetFirewallProfile -ErrorAction SilentlyContinue | Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction,NotifyOnListen)
$rules=@(Get-NetFirewallRule -ErrorAction SilentlyContinue | Select-Object -First 500 DisplayName,Name,Enabled,Direction,Action,Profile,PolicyStoreSource)
$threats=@(Get-MpThreatDetection -ErrorAction SilentlyContinue | Select-Object ThreatID,ThreatStatusID,InitialDetectionTime,LastThreatStatusChangeTime,Resources,ActionSuccess)
[pscustomobject]@{defender_status=$mp; exclusions=@{paths=$pref.ExclusionPath; processes=$pref.ExclusionProcess; extensions=$pref.ExclusionExtension}
 firewall_profiles=$profiles; firewall_rules_sample=$rules; detected_threats=$threats
 firewall_rule_limit=500; note='Blocked-connection events are collected by the event-log module when auditing/logging is enabled.'}
| ConvertTo-Json -Depth 8
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("15_defender_firewall", ps_json(SCRIPT, 60)), a.output)
if __name__ == "__main__": main()
