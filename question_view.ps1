param([Parameter(Mandatory)][long]$Window)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
[string[]]$questions = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String([Console]::ReadLine())) | ConvertFrom-Json
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]::new($Window))
$bounds = $root.Current.BoundingRectangle
$scope = [System.Windows.Automation.TreeScope]::Descendants
for ($i = 0; $i -lt $questions.Count; $i++) {
    $filter = [System.Windows.Automation.PropertyCondition]::new(
        [System.Windows.Automation.AutomationElement]::NameProperty, [string]$questions[$i])
    $matchesForLabel = $root.FindAll($scope, $filter)
    if ($matchesForLabel.Count -ne 1) {continue}
    $item = $matchesForLabel[0].Current
    $box = $item.BoundingRectangle
    if (!$item.IsOffscreen -and $box.Width -gt 0 -and $box.Height -gt 0 -and $bounds.IntersectsWith($box)) {
        [Console]::WriteLine($i)
    }
}
