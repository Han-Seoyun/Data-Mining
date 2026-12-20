# Windows PowerShell 5.1 or PowerShell 7. The default mode never installs or writes a report.
[CmdletBinding()]
param(
    [ValidateSet('Check','Install','Prepare','Verify','Run','Generate')]
    [string]$Mode = 'Check',
    [string]$WorkRoot = $env:SOLAR_WORK_ROOT
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
$runner = Join-Path $PSScriptRoot 'reproduce.py'
$refs = Join-Path $root 'skill\references'
$lock = Join-Path $refs 'windows-py312.lock'
if (-not $WorkRoot) { $WorkRoot = Join-Path $env:LOCALAPPDATA 'DataMining-Solar' }
$work = [IO.Path]::GetFullPath($WorkRoot).TrimEnd('\')
if (($work + '\').StartsWith($root + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Choose a work directory outside the submission.'
}
if ($Mode -ne 'Check') {
    [IO.Directory]::CreateDirectory($work) | Out-Null
    $env:TEMP = $env:TMP = $env:TMPDIR = $env:SOLAR_WORK_ROOT = $work
    $env:MPLCONFIGDIR = Join-Path $work 'matplotlib'
    $env:MPLBACKEND = 'Agg'
}
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$venv = Join-Path $work 'venv312'
$isolated = Join-Path $venv 'Scripts\python.exe'
function Find-Application([string[]]$Names) {
    foreach ($name in $Names) {
        $cmd = Get-Command -Name $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($cmd) { return $cmd.Source }
    }
}
function Find-Python312 {
    $choices = @($isolated, $env:DATAMINING_PYTHON312)
    $launcher = Find-Application 'py.exe'
    if ($launcher) {
        try {
            $found = & $launcher -3.12 -c 'import sys;print(sys.executable)' 2>$null
            if ($LASTEXITCODE -eq 0) { $choices += $found }
        } catch { }
    }
    $choices += @(Find-Application @('python3.12.exe','python.exe'))
    $choices += (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe')
    foreach ($path in $choices) {
        if (-not $path -or $path -match '\\WindowsApps\\python(3\.12)?\.exe$' -or
            -not (Test-Path -LiteralPath $path -PathType Leaf)) { continue }
        & $path -B -c 'import sys,struct;sys.exit(0 if sys.version_info[:2]==(3,12) and struct.calcsize(chr(80))==8 else 1)'
        if ($LASTEXITCODE -eq 0) { return $path }
    }
}
function Update-ToolPath {
    $env:Path = @($env:Path, [Environment]::GetEnvironmentVariable('Path','Machine'),
                  [Environment]::GetEnvironmentVariable('Path','User'), (Join-Path $env:APPDATA 'npm')) -join ';'
}
function Install-WindowsTool([string]$Id) {
    if (-not (Find-Application 'winget.exe')) { throw "Install Microsoft App Installer or install $Id manually." }
    & winget.exe install --exact --id $Id --source winget
    if ($LASTEXITCODE -ne 0) { throw "WinGet failed for $Id. Check the installer and restart PowerShell if needed." }
    Update-ToolPath
}
function Test-NodeRuntime {
    $node = Find-Application 'node.exe'
    if (-not $node) { return $false }
    & $node -e 'process.exit(parseInt(process.versions.node)>=20?0:1)'
    return $LASTEXITCODE -eq 0
}
function Install-Toolchain {
    if (-not (Find-Application 'git.exe')) { Install-WindowsTool 'Git.Git' }
    if (-not (Test-NodeRuntime) -or -not (Find-Application 'npm.cmd')) { Install-WindowsTool 'OpenJS.NodeJS.LTS' }
    if (-not (Find-Python312)) { Install-WindowsTool 'Python.Python.3.12' }
    if (-not (Test-NodeRuntime) -or -not (Find-Application 'npm.cmd')) { throw 'Reopen PowerShell with Node.js 20+ and npm on PATH.' }
    if (-not (Find-Application @('codex.exe','codex.cmd'))) {
        & npm.cmd install -g '@openai/codex@0.179.0'
        if ($LASTEXITCODE) { throw 'Codex CLI installation failed.' }
        Update-ToolPath
    }
    if (-not (Find-Application @('omx.cmd','omx.exe'))) {
        & npm.cmd install -g 'oh-my-codex@0.21.3'
        if ($LASTEXITCODE) { throw 'OMX installation failed.' }
        Update-ToolPath
        # Never initialize or replace the submission's AGENTS.md.
        $configWork = Join-Path $work 'omx-setup'
        [IO.Directory]::CreateDirectory($configWork) | Out-Null
        Push-Location -LiteralPath $configWork
        try {
            & omx.cmd setup --scope user
            if ($LASTEXITCODE) { throw 'OMX setup failed. See the Windows guide.' }
        } finally { Pop-Location }
    }
}
function Test-ReportEnvironment([string]$Interpreter) {
    if (-not $Interpreter) { return $false }
    try {
        & $Interpreter -B -X utf8 -c 'import matplotlib,numpy,pandas,PIL,networkx,scipy,requests,docx,pymupdf,win32com.client' 2>$null
        return $LASTEXITCODE -eq 0
    } catch { return $false }
}
function Show-Environment {
    $git = Find-Application 'git.exe'
    $omx = Find-Application @('omx.cmd','omx.exe')
    $codex = Find-Application @('codex.exe','codex.cmd')
    $loggedIn = $false
    if ($codex) {
        # Windows PowerShell 5.1 treats a successful status message on stderr as an error.
        $before = $ErrorActionPreference
        try {
            $ErrorActionPreference = 'Continue'
            & $codex login status *> $null
            $loggedIn = $LASTEXITCODE -eq 0
        } finally { $ErrorActionPreference = $before }
    }
    $fonts = Join-Path $env:WINDIR 'Fonts'
    $word = [bool][type]::GetTypeFromProgID('Word.Application')
    $hasKey = -not [string]::IsNullOrWhiteSpace($env:UPSTAGE_API_KEY)
    $ready = Test-ReportEnvironment $python
    $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($work))
    [pscustomobject]@{
        Git = $git; Node20OrLater = Test-NodeRuntime; npm = Find-Application 'npm.cmd'
        Codex = $codex; CodexLoggedIn = $loggedIn; OMX = $omx
        Python312 = $python; ReportImports = $ready; ExternalWork = $work
        WorkFreeGiB = [math]::Round($drive.AvailableFreeSpace / 1GB, 1)
        UpstageKeyPresent = $hasKey; WordRegistered = $word
        Calibri = (Test-Path (Join-Path $fonts 'calibri.ttf')) -and (Test-Path (Join-Path $fonts 'calibrib.ttf'))
        MalgunGothic = Test-Path (Join-Path $fonts 'malgun.ttf')
    } | Format-List
    if (-not $loggedIn) { Write-Host 'Run codex login before launching OMX.' }
    if (-not $hasKey) { Write-Host 'Run mode prompts privately for the Upstage key.' }
    if (-not $word) { Write-Host 'Desktop Word is required for page approval. Review delivery remains available.' }
}
function Start-ProfessorPrompt {
    $omx = Find-Application @('omx.cmd','omx.exe')
    if (-not $omx) { throw 'OMX missing. Use -Mode Install.' }
    $request = (Get-Content -LiteralPath (Join-Path $refs 'contract\generation_record.json') -Encoding UTF8 -Raw | ConvertFrom-Json).user_prompt
    if (-not $request) { throw 'Missing course prompt.' }
    if ([string]::IsNullOrWhiteSpace($env:UPSTAGE_API_KEY)) {
        $key = Read-Host 'Upstage API key (this process only)' -AsSecureString
        $env:UPSTAGE_API_KEY = [Net.NetworkCredential]::new('', $key).Password
        $key.Dispose()
        if ([string]::IsNullOrWhiteSpace($env:UPSTAGE_API_KEY)) { throw 'Upstage key missing.' }
    }
    # Codex normally filters names containing KEY. Pass a narrow allowlist only.
    $allowed = "shell_environment_policy.include_only=['PATH','Path','PATHEXT','SystemRoot','WINDIR','COMSPEC','USERPROFILE','HOME','APPDATA','LOCALAPPDATA','ProgramFiles*','ProgramData','SystemDrive','USERNAME','USERDOMAIN','TEMP','TMP','TMPDIR','PSModulePath','PROCESSOR_ARCHITECTURE','NUMBER_OF_PROCESSORS','SOLAR_WORK_ROOT','DATAMINING_PYTHON312','PYTHONUTF8','PYTHONDONTWRITEBYTECODE','MPLCONFIGDIR','MPLBACKEND','UPSTAGE_API_KEY','HTTPS_PROXY','HTTP_PROXY','NO_PROXY','REQUESTS_CA_BUNDLE']"
    $reports = Join-Path $root 'report'
    $before = @(Get-ChildItem -LiteralPath $reports -Filter '*.docx' -File -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })
    $beforeJobs = @(Get-ChildItem -LiteralPath $work -Directory -Filter 'solar-reproduction-*' -ErrorAction SilentlyContinue |
                    ForEach-Object { $_.Name })
    Push-Location -LiteralPath $root
    try {
        & $omx exec --ephemeral --no-subagents -s workspace-write --add-dir $work -c sandbox_workspace_write.network_access=true -c shell_environment_policy.ignore_default_excludes=true -c $allowed $request
        $omxExit = $LASTEXITCODE
    } finally { Pop-Location }
    $created = @(Get-ChildItem -LiteralPath $reports -Filter '*.docx' -File -ErrorAction SilentlyContinue |
                 Where-Object { $_.Name -notin $before -and $_.Name -notlike '~$*' -and $_.Length -gt 0 })
    # Word COM is unavailable inside some OMX sandbox logon sessions.  When that
    # is the only recorded blocker, replay the existing Solar job once from this
    # desktop caller.  The helper never calls the model and preserves the review
    # copy unless a digest-verified approved document is ready.
    if ($omxExit -in @(0, 2) -and $created.Count -eq 1 -and $created[0].Name -match '_Review\.docx$') {
        $newJobs = @(Get-ChildItem -LiteralPath $work -Directory -Filter 'solar-reproduction-*' -ErrorAction SilentlyContinue |
                     Where-Object { $_.Name -notin $beforeJobs })
        if ($newJobs.Count -eq 1) {
            $replay = Join-Path $PSScriptRoot 'external_word_replay.py'
            $pipeline = Join-Path $PSScriptRoot 'pipeline.py'
            # Run may have selected an already provisioned interpreter without
            # creating the optional external venv. Use the same validated Python.
            $replayExit = 2
            try {
                & $python -B -X utf8 $replay --job $newJobs[0].FullName --delivered $created[0].FullName --pipeline $pipeline
                $replayExit = $LASTEXITCODE
            } catch {
                Write-Warning "Could not start desktop inspection."
            }
            if ($replayExit -eq 0) {
                $omxExit = 0
                $created = @(Get-ChildItem -LiteralPath $reports -Filter '*.docx' -File -ErrorAction SilentlyContinue |
                             Where-Object { $_.Name -notin $before -and $_.Name -notlike '~$*' -and $_.Length -gt 0 })
            } else {
                Write-Warning "Desktop Word replay was unavailable. The original review document was retained."
            }
        }
    }
    if ($created.Count -ne 1) {
        Write-Warning "Expected one new DOCX. Found $($created.Count). Check the OMX and harness status before retrying."
        if ($omxExit) { exit $omxExit }
        exit 3
    }
    Write-Host "Delivered file: $($created[0].FullName)"
    if ($created[0].Name -match '_(Review|Partial|Error)\.docx$') { exit 2 }
    exit $omxExit
}
if ($Mode -in @('Install','Prepare','Verify')) {
    # A dedicated PowerShell process isolates this change from the parent shell.
    Remove-Item Env:UPSTAGE_API_KEY -ErrorAction SilentlyContinue
}
if ($Mode -eq 'Install') { Install-Toolchain }
$python = Find-Python312
if ($Mode -eq 'Check') { Show-Environment; exit 0 }
if (-not $python) { throw '64-bit Python 3.12 missing. Use -Mode Install or set DATAMINING_PYTHON312.' }
if ($Mode -in @('Install','Prepare')) {
    if (-not (Test-Path -LiteralPath $isolated)) {
        & $python -B -m venv $venv
        if ($LASTEXITCODE) { throw 'Creating the external Python environment failed.' }
    }
    & $isolated -B -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: -r (Join-Path $refs 'requirements.txt') -c $lock
    if ($LASTEXITCODE) { throw 'Installing Python packages failed.' }
    & $isolated -B -m pip check --disable-pip-version-check
    if ($LASTEXITCODE -or -not (Test-ReportEnvironment $isolated)) { throw 'Verify the installed Python packages.' }
    Write-Host "Python environment ready: $isolated"
    exit 0
}
if ($Mode -eq 'Verify') {
    & $python -B -X utf8 $runner
    exit $LASTEXITCODE
}
if ($Mode -eq 'Run') {
    Start-ProfessorPrompt
    exit $LASTEXITCODE
}
# Only the agent that is already running in the cloned repository enters this branch.
& $python -B -X utf8 $runner --generate
exit $LASTEXITCODE
