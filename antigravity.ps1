param([Parameter(Mandatory)][guid]$Id, [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$condition = [System.Windows.Automation.PropertyCondition]::new(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
    [System.Windows.Automation.ControlType]::Hyperlink)
$want = '/c/' + $Id.ToString()
foreach ($round in 1..6) {
    foreach ($proc in (Get-Process -Name Antigravity -ErrorAction SilentlyContinue)) {
        if (($proc.MainWindowHandle -eq [IntPtr]::Zero) -or $proc.Path -ne "$env:LOCALAPPDATA\Programs\antigravity\Antigravity.exe") { continue }
        $root=[System.Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
        $links=$root.FindAll([System.Windows.Automation.TreeScope]::Descendants,$condition)
        foreach ($link in $links) {
            try {
                $uri=[uri]$link.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).Current.Value
                if ($uri.Host -ne '127.0.0.1' -or $uri.AbsolutePath -ne $want) { continue }
                $action=$link.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
                if (!$CheckOnly) { $action.Invoke() }
                exit 0
            } catch { continue }
        }
    }
    Start-Sleep -Milliseconds 420
}
exit 2
