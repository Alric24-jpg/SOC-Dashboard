"""Module 13: Scheduled task inventory."""
import argparse
from common import ps_json, collect, save_or_print
SCRIPT = r"""
$tasks=@(Get-ScheduledTask -ErrorAction SilentlyContinue | ForEach-Object {
 $t=$_; $i=Get-ScheduledTaskInfo -TaskName $t.TaskName -TaskPath $t.TaskPath -ErrorAction SilentlyContinue
 [pscustomobject]@{name=$t.TaskName; path=$t.TaskPath; description=$t.Description
  actions=@($t.Actions | ForEach-Object {[pscustomobject]@{execute=$_.Execute; arguments=$_.Arguments; working_directory=$_.WorkingDirectory}})
  triggers=@($t.Triggers | ForEach-Object { $_ | Out-String })
  execution_account=$t.Principal.UserId; privilege_level=$t.Principal.RunLevel
  enabled=($t.State -ne 'Disabled'); state=$t.State; last_execution=$i.LastRunTime
  next_execution=$i.NextRunTime; last_result=$i.LastTaskResult}
})
$tasks | ConvertTo-Json -Depth 8
"""
def main():
    p=argparse.ArgumentParser(); p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("13_scheduled_tasks", ps_json(SCRIPT)), a.output)
if __name__ == "__main__": main()
