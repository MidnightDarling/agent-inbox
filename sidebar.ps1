param([Parameter(Mandatory)][ValidateSet('ZCode','Kimi')][string]$App, [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$title = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String([Console]::ReadLine()))
if ([string]::IsNullOrWhiteSpace($title)) {exit 2}
$paths = @("$env:ProgramFiles\ZCode\ZCode.exe","$env:LOCALAPPDATA\Programs\ZCode\ZCode.exe")
$kind = [System.Windows.Automation.ControlType]::ListItem
if ($App -eq 'Kimi') {
    $paths = @("$env:LOCALAPPDATA\Programs\kimi-desktop\Kimi.exe","$env:ProgramFiles\Kimi\Kimi.exe")
    $kind = [System.Windows.Automation.ControlType]::Button
}
$kindFilter = [System.Windows.Automation.PropertyCondition]::new(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty, $kind)
$byTitle = [System.Windows.Automation.PropertyCondition]::new(
    [System.Windows.Automation.AutomationElement]::NameProperty, $title)
$scope = [System.Windows.Automation.TreeScope]::Descendants
foreach ($round in 1..6) {
    $candidates = @()
    foreach ($proc in (Get-Process -Name $App -ErrorAction SilentlyContinue)) {
        if ($proc.MainWindowHandle -eq [IntPtr]::Zero -or $proc.Path -notin $paths) {continue}
        $root = [System.Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
        $bounds = $root.Current.BoundingRectangle
        foreach ($node in $root.FindAll($scope,$kindFilter)) {
            try {
                $box = $node.Current.BoundingRectangle
                if ($box.Width -lt 80 -or $box.X -lt $bounds.X -or $box.X -gt $bounds.X+240) {continue}
                if ($App -eq 'Kimi') {
                    if ($node.Current.Name -cne $title) {continue}
                } elseif ($null -eq $node.FindFirst($scope,$byTitle)) {continue}
                $candidates += $node.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
            } catch {continue}
        }
    }
    if ($candidates.Count -eq 1) {
        if (!$CheckOnly) {$candidates[0].Invoke()}
        exit 0
    }
    if ($candidates.Count -gt 1) {exit 3}
    Start-Sleep -Milliseconds 380
}
exit 2
