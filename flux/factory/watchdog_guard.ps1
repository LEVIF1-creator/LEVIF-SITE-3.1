# Guard and narrowly repair the existing FLUX watchdog. Never execute its old command.
function Test-FluxWatchdogBody([string]$body) {
    $tokens=$null; $errors=$null
    $ast=[System.Management.Automation.Language.Parser]::ParseInput($body,[ref]$tokens,[ref]$errors)
    if (@($errors).Count) {return $false}
    $unsafe=$ast.FindAll({param($n)
        $n -is [System.Management.Automation.Language.InvokeMemberExpressionAst] -or
        $n -is [System.Management.Automation.Language.TypeExpressionAst] -or
        $n -is [System.Management.Automation.Language.RedirectionAst] -or
        $n -is [System.Management.Automation.Language.UsingExpressionAst]
    },$true)
    if ($unsafe.Count) {return $false}
    $commands=$ast.FindAll({param($n) $n -is [System.Management.Automation.Language.CommandAst]},$true)
    if ($commands.Count -lt 1 -or $commands.Count -gt 4) {return $false}
    $assigned=$null
    $assignments=$ast.FindAll({param($n) $n -is [System.Management.Automation.Language.AssignmentStatementAst]},$true)
    if ($assignments.Count -gt 1) {return $false}
    if ($assignments.Count -eq 1) {
        $assignment=$assignments[0]
        if ($assignment.Left -isnot [System.Management.Automation.Language.VariableExpressionAst] -or
            $assignment.Left.VariablePath.UserPath -notmatch '^(t|task|fluxTask)$' -or
            $assignment.Operator -ne 'Equals') {return $false}
        $sourceCommands=$assignment.Right.FindAll({param($n) $n -is [System.Management.Automation.Language.CommandAst]},$true)
        if ($sourceCommands.Count -ne 1 -or $sourceCommands[0].GetCommandName() -ine 'Get-ScheduledTask') {return $false}
        $assigned=$assignment.Left.VariablePath.UserPath
    }
    $start=$false
    foreach($cmd in $commands) {
        $name=$cmd.GetCommandName()
        if ($name -notin @('Get-ScheduledTask','Start-ScheduledTask')) {return $false}
        if ($name -ieq 'Start-ScheduledTask') {$start=$true}
        $elements=$cmd.CommandElements; $taskNames=0;$inputObjects=0
        for($i=1;$i -lt $elements.Count;$i++){
            $param=$elements[$i]
            if ($param -isnot [System.Management.Automation.Language.CommandParameterAst]) {return $false}
            $arg=$param.Argument
            if ($null -eq $arg) {$i++;if ($i -ge $elements.Count) {return $false};$arg=$elements[$i]}
            if ($param.ParameterName -ieq 'InputObject') {
                if ($name -ine 'Start-ScheduledTask' -or !$assigned -or $arg -isnot [System.Management.Automation.Language.VariableExpressionAst] -or $arg.VariablePath.UserPath -ine $assigned) {return $false}
                $inputObjects++;continue
            }
            if ($arg -isnot [System.Management.Automation.Language.StringConstantExpressionAst] -and
                ($arg -isnot [System.Management.Automation.Language.ExpandableStringExpressionAst] -or $arg.NestedExpressions.Count -ne 0)) {return $false}
            switch($param.ParameterName) {
                'TaskName' {if ($arg.Value -ine 'LEVIF FLUX TITAN') {return $false};$taskNames++}
                'TaskPath' {if ($arg.Value -cne '\') {return $false}}
                'ErrorAction' {if ($arg.Value -notin @('Stop','SilentlyContinue','Continue')) {return $false}}
                default {return $false}
            }
        }
        if ($taskNames+$inputObjects -ne 1) {return $false}
    }
    return $start
}

function Ensure-FluxWatchdogCommand($watch,[string]$state,[bool]$allowRepair) {
    $script:guard='deferred_watchdog_command'
    $canonical='-NoProfile -NonInteractive -Command "if ((Get-ScheduledTask -TaskName ''LEVIF FLUX TITAN'' -ErrorAction Stop).State -eq ''Ready'') { Start-ScheduledTask -TaskName ''LEVIF FLUX TITAN'' }"'
    $arguments=([string]$watch.Actions[0].Arguments).Trim()
    if ($arguments -ieq $canonical) {return $true}
    $script:guard='deferred_watchdog_flags'
    if ($arguments -notmatch '^(?<flags>(?:(?:-NoProfile|-NonInteractive|-NoLogo|-WindowStyle\s+Hidden|-ExecutionPolicy\s+Bypass)\s+)*)-(?<mode>Command|EncodedCommand|File)\s+(?<payload>.+)$') {return $false}
    $flags=$Matches.flags;$mode=$Matches.mode;$body=$Matches.payload.Trim()
    $noProfile=$flags -match '(?i)(^|\s)-NoProfile(\s|$)'
    $script:guard='deferred_watchdog_command'
    if ($body.StartsWith('"') -and $body.EndsWith('"')) {$body=$body.Substring(1,$body.Length-2)}
    if ($mode -ieq 'EncodedCommand') {
        try {$raw=[Convert]::FromBase64String($body);if($raw.Length -gt 16384){return $false};$body=[Text.Encoding]::Unicode.GetString($raw)}catch{return $false}
    } elseif ($mode -ieq 'File') {
        try{
            $file=Get-Item -LiteralPath $body -ErrorAction Stop
            if ($file.PSIsContainer -or $file.Length -gt 16384 -or ($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                $file.Directory.FullName -ine $state -or $file.Name -notin @('watchdog.ps1','run-flux-watchdog.ps1')) {return $false}
            $body=Get-Content -LiteralPath $file.FullName -Raw
        }catch{return $false}
    }
    if ($body.Length -gt 8192) {return $false}
    # The canonical guarded FLUX command may differ only in formatting/switches.
    if ($mode -ieq 'Command' -and $noProfile -and $body -match "^if\s*\(\s*\(\s*Get-ScheduledTask\s+-TaskName\s+'LEVIF FLUX TITAN'\s+-ErrorAction\s+Stop\s*\)\s*\.State\s+-eq\s+'Ready'\s*\)\s*\{\s*Start-ScheduledTask\s+-TaskName\s+'LEVIF FLUX TITAN'\s*;?\s*\}\s*$") {return $true}
    # Legacy action is replaceable only when statically proven to target the
    # exact FLUX task and no other task or command. Ambiguity is a refusal.
    if (!(Test-FluxWatchdogBody $body) -or !$allowRepair) {return $false}
    $script:guard='deferred_watchdog_repair'
    $old=$watch.Actions[0]
    try {
        $current=Get-ScheduledTask -TaskName 'LEVIF FLUX TITAN Watchdog' -TaskPath '\' -ErrorAction Stop
        if (@($current.Actions).Count -ne 1 -or ([string]$current.Actions[0].Arguments).Trim() -cne $arguments -or
            $current.Actions[0].Execute -cne $old.Execute -or $current.Principal.UserId -ne $watch.Principal.UserId -or
            [string]$current.Settings.MultipleInstances -ne 'IgnoreNew') {return $false}
        $backup=Join-Path $state ('flux-watchdog-action-backup-'+[Guid]::NewGuid().ToString('N')+'.xml')
        $xml=Export-ScheduledTask -TaskName 'LEVIF FLUX TITAN Watchdog' -TaskPath '\' -ErrorAction Stop
        if ([string]::IsNullOrWhiteSpace($xml)) {return $false}
        [IO.File]::WriteAllText($backup,$xml)
        $action=New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $canonical
        Set-ScheduledTask -TaskName 'LEVIF FLUX TITAN Watchdog' -TaskPath '\' -Action $action -ErrorAction Stop | Out-Null
        $after=Get-ScheduledTask -TaskName 'LEVIF FLUX TITAN Watchdog' -TaskPath '\' -ErrorAction Stop
        if (@($after.Actions).Count -eq 1 -and ([string]$after.Actions[0].Arguments).Trim() -ceq $canonical -and
            $after.Principal.UserId -eq $watch.Principal.UserId -and [string]$after.Settings.MultipleInstances -eq 'IgnoreNew') {return $true}
        # Only restore if our replacement is still present.
        if (@($after.Actions).Count -eq 1 -and ([string]$after.Actions[0].Arguments).Trim() -ceq $canonical) {
            Set-ScheduledTask -TaskName 'LEVIF FLUX TITAN Watchdog' -TaskPath '\' -Action $old -ErrorAction Stop | Out-Null
        }
    } catch {return $false}
    return $false
}
