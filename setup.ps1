# Sets up MemorAIse! on Windows. On Linux and macOS, use setup.sh.
#
# From https://github.com/andreamoro/MemorAIse. If the other files are beside it, it uses those. Otherwise it downloads them from there.
#
#   powershell -ExecutionPolicy Bypass -File setup.ps1
#       asks what to do: install or update the server, connect a project's folder, or remove the server.
#       Where nobody can answer, it installs the server for this computer only
#   powershell -ExecutionPolicy Bypass -File setup.ps1 -Lan
#       installs or updates the server, and lets other computers on your network reach it. Asks whether to start it at
#       every sign-in, and whether to open its port in Windows Firewall.
#       -AutoStart yes and -Firewall yes, or no, answer the questions beforehand. Where nobody can answer, it starts
#       at every sign-in and the firewall stays as it is
#       -Search says beforehand how search by meaning works: built-in (needs nothing else), none (by words only), llama.cpp (installs it if it is
#       missing, downloads the EmbeddingGemma model and keeps it running), or the address of an embedding server that already runs
#       -TextModel yes, or no, says beforehand whether Ministral 3 3B writes drafts in Reduce topics. It installs llama.cpp if that is
#       missing, and the server downloads the model (2.15 GB). Where nobody can answer, there is none
#   irm http://SERVER:7400/setup.ps1 | iex
#       on another computer, in a project's folder. The script that a running server hands out never installs a server:
#       without options it connects to the one it came from
#   powershell -ExecutionPolicy Bypass -File setup.ps1 -Connect http://SERVER:7400
#       the same with this file. Run in a project's folder: connects agents to that project. It shows a code, and waits until you allow
#       this computer in the dashboard. With a project file in the folder, or once allowed, it doesn't ask for that.
#       It asks which agents, or name them: -Agent claude,qwen,vibe
#   & ([scriptblock]::Create((irm http://SERVER:7400/setup.ps1))) -ChooseAgents
#       in a connected folder: lists the agents, to connect or disconnect them. To name them instead: -Agent qwen, or -Remove qwen
#   powershell -ExecutionPolicy Bypass -File setup.ps1 -Uninstall
#       stops the server and removes the scheduled task and the firewall rule. Your data stays.
#
# Run the first command again to update. It backs up your data first and keeps your settings.
# Without the other files. For options:  & ([scriptblock]::Create((irm ADDRESS))) -Lan
#   irm https://raw.githubusercontent.com/andreamoro/MemorAIse/main/setup.ps1 | iex

param([switch]$Lan, [ValidateSet('', 'yes', 'no')][string]$AutoStart = '', [ValidateSet('', 'yes', 'no')][string]$Firewall = '', [string]$Search = '', [ValidateSet('', 'yes', 'no')][string]$TextModel = '', [string]$Connect, [string[]]$Agent, [switch]$ChooseAgents, [string[]]$Remove, [switch]$Uninstall)

$Server = ''            # a running server writes its address here when it hands out this script
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'                       # the progress bar makes Windows PowerShell downloads crawl

$Repository = if ($env:MEMORAISE_REPOSITORY) { $env:MEMORAISE_REPOSITORY } else { 'andreamoro/MemorAIse' }     # the GitHub repository to install from
$Source = if ($env:MEMORAISE_SOURCE) { $env:MEMORAISE_SOURCE } else { "https://raw.githubusercontent.com/$Repository/main" }
$Folder = if ($env:MEMORAISE_FOLDER) { $env:MEMORAISE_FOLDER } else { Join-Path $HOME 'MemorAIse' }
$Files = 'server.py', 'server.py.lock', 'lance_copy.py', 'lance_copy.py.lock', 'connect.py', 'memories.py', 'agents/claude.py', 'agents/qwen.py', 'agents/vibe.py', 'dashboard/pages.py', 'dashboard/parts.py', 'dashboard/dashboard.js', 'dashboard/editor.js', 'dashboard/style.css', 'dashboard/icons.json', 'docs/install.md', 'docs/connect-agents.md', 'docs/daily-use.md', 'docs/dashboard.md', 'docs/settings.md', 'docs/backup.md', 'docs/faq.md', 'docs/troubleshooting.md', 'docs/add-an-agent.md', 'docs/credits.md', 'docs/how-it-works.md', 'docs/README.md', 'setup.sh', 'setup.ps1', 'README.md', 'comparison.md', 'CHANGELOG.md', 'LICENSE', 'NOTICE'
if (-not $env:MEMORAISE_SOURCE -and $PSScriptRoot -and (Test-Path (Join-Path $PSScriptRoot 'server.py'))) { $Source = $PSScriptRoot }

function Get-Part($Name, $Target) {
    if ($Server) { throw "This script came from the server at $Server, and only connects computers to it. To install another server, use setup.ps1 from https://github.com/andreamoro/MemorAIse" }
    if ($Source -like 'http*') { Invoke-WebRequest -UseBasicParsing "$Source/$Name" -OutFile $Target }
    else { Copy-Item (Join-Path $Source $Name) $Target }
}

# The version of the MemorAIse! in a folder
function Get-Version($Path) {
    $file = Join-Path $Path 'CHANGELOG.md'
    if (Test-Path $file) { [regex]::Match([IO.File]::ReadAllText($file), '(?m)^## \[(\d[^\]]*)\]').Groups[1].Value }
}
function Test-Older($A, $B) { $A -and $B -and [version]$A -lt [version]$B }

# Programs report failure by exit code, which PowerShell ignores. Their messages on stderr are not errors.
function Invoke-Program {
    $program, $arguments = $args
    $ErrorActionPreference = 'Continue'
    & $program @arguments
    if ($LASTEXITCODE -ne 0) { throw "$program failed with code $LASTEXITCODE" }
}

function Stop-Server {
    Stop-ScheduledTask -TaskName MemorAIse -ErrorAction SilentlyContinue
    # Stopping the task can leave the server itself running
    Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($Folder) } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    # And the text model, if it was writing
    Get-CimInstance Win32_Process -Filter "Name = 'llama-server.exe' OR Name = 'llama.exe'" | Where-Object { $_.CommandLine -and $_.CommandLine.Contains((Join-Path $Folder 'models\text')) } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

function Read-Answer($Question, $Default) {
    $answer = ''
    if (-not [Console]::IsInputRedirected) {
        try { $answer = Read-Host "$Question [$(if ($Default -eq 'yes') { 'Y/n' } else { 'y/N' })$(if ($script:Inside) { ', 0 = back' })]" } catch { }        # nobody can answer here
    }
    if ($script:Inside -and "$answer".Trim() -eq '0') { throw $Back }
    if ($answer -match '^y') { 'yes' } elseif ($answer -match '^n') { 'no' } else { $Default }
}

function Test-CanAsk { -not [Console]::IsInputRedirected }

# Returns the number of the chosen answer
$Left = 'Nothing was changed.'           # what 0 = exit throws. Not "exit", which would close the window of someone who pasted the command
$Back = 'Back to the menu.'               # what 0 throws in a question below the first menu, which then shows the menu again
$Inside = $false                         # whether such a question is open
function Read-Choice($Question, $Default, $Answers) {
    Write-Host "`n$Question"
    for ($n = 1; $n -le $Answers.Count; $n++) { Write-Host "  $n  $($Answers[$n - 1])" }
    Write-Host "  0  $(if ($script:Inside) { 'Return to the previous menu' } else { 'Exit' })"
    while ($true) {
        $answer = "$(Read-Host "Number [$Default]")".Trim()
        if (-not $answer) { return $Default }
        if ($answer -eq '0') { throw $(if ($script:Inside) { $Back } else { $Left }) }
        if ($answer -match '^\d{1,3}$' -and [int]$answer -ge 1 -and [int]$answer -le $Answers.Count) { return [int]$answer }
        Write-Host "Type a number from 0 to $($Answers.Count)."
    }
}

# Returns a folder that holds the file. Enter means the current folder
function Read-Folder($Question, $File, $Missing) {
    while ($true) {
        Write-Host "`n$Question"
        $answer = "$(Read-Host "$(if ($script:Inside) { '0 = back ' })[$PWD]")".Trim().Trim('"', "'")
        if ($script:Inside -and $answer -eq '0') { throw $Back }
        if (-not $answer) { $answer = "$PWD" }
        if ($answer -match '^~') { $answer = "$HOME$($answer.Substring(1))" }
        if (-not (Test-Path -LiteralPath $answer -PathType Container)) { Write-Host "There is no folder $answer."; continue }
        if (-not $File -or (Get-ChildItem -LiteralPath $answer -Filter $File -File -ErrorAction SilentlyContinue)) { return (Resolve-Path -LiteralPath $answer).ProviderPath }
        Write-Host "There is no $File in $answer. $Missing"
    }
}

# Changing the firewall needs an administrator. Windows asks for that by itself.
function Invoke-AsAdmin($Command) {
    $me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    if ($me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { Invoke-Expression $Command; return }
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes("`$ErrorActionPreference = 'Stop'; $Command"))
    $run = Start-Process powershell.exe -Verb RunAs -Wait -PassThru -WindowStyle Hidden -ArgumentList '-NoProfile', '-EncodedCommand', $encoded
    if ($run.ExitCode) { throw 'the firewall command failed' }
}

function Get-OurRule { Get-NetFirewallRule -Name MemorAIse -ErrorAction SilentlyContinue }

# If Tailscale runs here: this computer's address in it, and its name there if it has one
function Get-Tailscale {
    $command = Get-Command tailscale -ErrorAction SilentlyContinue
    $command = if ($command) { $command.Source } else { Join-Path "$env:ProgramFiles" 'Tailscale\tailscale.exe' }
    if (-not (Test-Path $command)) { return }
    try {
        $state = (& $command status --json --peers=false 2>$null) -join "`n" | ConvertFrom-Json
        if ($state.BackendState -ne 'Running') { return }
        [pscustomobject]@{ Address = @($state.Self.TailscaleIPs | Where-Object { $_ -match '\.' })[0]; Name = if ($state.CurrentTailnet.MagicDNSEnabled) { $state.Self.DNSName.Trim('.') } else { '' } }
    }
    catch { }
}

function Open-Firewall($Ports) {
    $rule = Get-OurRule
    $from = if (Get-Tailscale) { 'LocalSubnet,100.64.0.0/10' } else { 'LocalSubnet' }
    $lacks = $from -ne 'LocalSubnet' -and $rule -and -not ("$(($rule | Get-NetFirewallAddressFilter).RemoteAddress)" -match '100\.64\.')
    if ($rule -and -not $lacks -and "$(($rule | Get-NetFirewallPortFilter).LocalPort)" -eq $Ports) { return $true }
    $answer = $Firewall
    if (-not $answer) {
        $answer = Read-Answer "Open port $Ports in Windows Firewall, only for your local network$(if ($from -ne 'LocalSubnet') { ' and Tailscale' })?`nWindows then asks for an administrator." 'no'
    }
    if ($answer -ne 'yes') { return $false }
    try {
        # Public networks, such as in a cafe, stay closed
        Invoke-AsAdmin ("Remove-NetFirewallRule -Name MemorAIse -ErrorAction SilentlyContinue; New-NetFirewallRule -Name MemorAIse -DisplayName 'MemorAIse!' " +
            "-Direction Inbound -Action Allow -Protocol TCP -LocalPort $Ports -RemoteAddress $from -Profile Private,Domain | Out-Null")
    }
    catch { Write-Host "The firewall was not changed: $($_.Exception.Message)"; return $false }
    if (Get-NetConnectionProfile -ErrorAction SilentlyContinue | Where-Object { $_.NetworkCategory -eq 'Public' }) {
        Write-Host 'Windows treats your network as public, so other computers still can''t connect. In Settings > Network & internet, set it to private.'
    }
    return $true
}

# Returns the folder for the settings or the data. A second server in another folder must not share them
function Get-Place($Base) {
    if ($Base -and $Folder -eq (Join-Path $HOME 'MemorAIse')) { Join-Path $Base 'MemorAIse' } else { $Folder }
}

# Returns the settings file. Up to 0.23 it was in the program's folder
function Get-Settings {
    $file = Join-Path (Get-Place $env:APPDATA) 'MemorAIse.toml'
    if (Test-Path -LiteralPath $file) { $file } else { Join-Path $Folder 'MemorAIse.toml' }
}

# Returns the whole path of the database in the settings
function Get-Database {
    $settings = Get-Settings
    $found = if (Test-Path $settings) { [regex]::Match([IO.File]::ReadAllText($settings), '(?m)^database\s*=\s*("(?:[^"\\]|\\.)*"|''[^'']*'')').Groups[1].Value }
    if (-not $found) { return Join-Path $Folder 'MemorAIse.db' }
    $value = if ($found[0] -eq '"') { ConvertFrom-Json $found } else { $found.Trim("'") }
    if ($value -match '^~') { $value = "$HOME$($value.Substring(1))" }
    [IO.Path]::GetFullPath([IO.Path]::Combine((Split-Path $settings), $value))
}

# ---- search by meaning, through an embedding server

$Model = 'https://huggingface.co/unsloth/embeddinggemma-300m-GGUF/resolve/6661a6504c30d8304af13455cb4a5d4f5bc6011f/embeddinggemma-300M-BF16.gguf'
$Unasked = 'http://127.0.0.1:8081/v1/embeddings'               # up to 0.32 this was in the settings without anybody choosing it
$Launcher = Join-Path $Folder 'embedding-server.ps1'
$Gguf = Join-Path $Folder "models\$(Split-Path $Model -Leaf)"     # beside it, while it is downloaded: .part, .size (of the whole file) and .problem
$TextGguf = Join-Path $Folder 'models\text\Ministral-3-3B-Instruct-2512-Q4_K_M.gguf'       # the server downloads it, see TEXT_MODEL in server.py

# Whether an embedding server answers there
function Test-Embeddings($Url, $Name, $Text = 'hello') {
    try {
        $body = ConvertTo-Json @{ model = $Name; input = $Text }
        $answer = Invoke-RestMethod -UseBasicParsing -Method Post -Uri $Url -ContentType 'application/json' -Body $body -TimeoutSec 20
        return @($answer.data)[0].embedding.Count -gt 0
    }
    catch { return $false }
}

function Get-Setting($File, $Name) { [regex]::Match([IO.File]::ReadAllText($File), "(?m)^$Name\s*=\s*[`"']([^`"'\r\n]*)").Groups[1].Value }

function Set-Setting($File, $Name, $Value) {
    $text = [IO.File]::ReadAllText($File)
    $line = [regex]"(?m)^($Name\s*=\s*)(`"[^`"\r\n]*`"|'[^'\r\n]*')"
    if (-not $line.IsMatch($text)) { throw "$Name in MemorAIse.toml was changed by hand in a way that can't be updated here. Edit the file" }
    [IO.File]::WriteAllText($File, $line.Replace($text, { param($m) $m.Groups[1].Value + '"' + $Value + '"' }.GetNewClosure(), 1))
}

# Returns the llama.cpp program that is installed here. Packages bring llama-server, its own installer brings only llama
function Find-Llama {
    foreach ($name in 'llama-server', 'llama') {
        foreach ($place in $name, "$env:LOCALAPPDATA\Microsoft\WinGet\Links\$name.exe", "$env:LOCALAPPDATA\Microsoft\WindowsApps\$name.exe") {
            $found = Get-Command $place -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
            if (-not $found) { continue }
            if ($name -eq 'llama') {
                $said = try { & $found.Source service --help 2>$null | Out-String } catch { '' }
                if ($said -notmatch '(?m)^\s*run\s') { continue }
            }
            return $found.Source
        }
    }
}

# Returns the address and the model name of an embedding server that runs already, if it really gives embeddings
function Find-Embeddings($Address) {
    $url = $Address.Trim().TrimEnd('/')
    if ($url -match '["\\\s#]') { return }
    if ($url -notmatch '^https?://') { $url = "http://$url" }
    if ($url -match '/v1$') { $url = "$url/embeddings" } elseif ($url -notmatch '/embeddings$') { $url = "$url/v1/embeddings" }
    $names = @(try { (Invoke-RestMethod -UseBasicParsing -Uri ($url -replace '/embeddings$', '/models') -TimeoutSec 10).data.id } catch { })
    # Models of the same name need the same name here, because the limits for overlaps were measured with it
    $tries = @(if (-not $names -or "$names" -match 'embeddinggemma') { 'embeddinggemma' }) + @($names -match 'embed') + $names | Select-Object -First 3
    foreach ($name in $tries) {
        if ($name -match '["\\]' -or -not (Test-Embeddings $url $name)) { continue }
        if (-not (Test-Embeddings $url $name ('long text ' * 400))) {
            Write-Host "It refuses long texts, so search by meaning would miss long entries.`nFor those, llama-server needs the options -b 2048 -ub 2048."
        }
        return @{ Url = $url; Name = $name }
    }
}

# Whether texts are compared by meaning at all. false means by words only
function Test-Vectors($File) { [IO.File]::ReadAllText($File) -notmatch '(?m)^vectors\s*=\s*false' }

# Writes true or false, which have no quotes
function Set-Switch($File, $Name, $Value) {
    [IO.File]::WriteAllText($File, [regex]::Replace([IO.File]::ReadAllText($File), "(?m)^($Name\s*=\s*)(true|false)\b", "`${1}$Value"))
}

# Asks how search by meaning works. Returns built-in, llama.cpp, none, or an address and a model name
function Read-Search {
    $program = Find-Llama
    $running = foreach ($url in $Unasked, 'http://127.0.0.1:8080/v1/embeddings') { if (Test-Embeddings $url 'embeddinggemma') { $url; break } }
    $default = if ($running) { 3 } elseif ($program) { 2 } else { 1 }
    $state = if ($program) { ', which is here' } else { ', which this installs' }
    if (-not (Test-Path $Gguf)) { $state += '. 612 MB' }
    if ((Test-Path (Get-Settings)) -and -not (Test-Vectors (Get-Settings))) { $default = 4 }
    Write-Host "`nA small AI model on this computer can compare texts by meaning. Search then`nfinds the same thing in other words too, and MemorAIse! points out overlaps`nand duplicates. It's optional."
    while ($true) {
        switch (Read-Choice 'Which model should do that?' $default @('The built-in model. Finds less, but needs nothing else. 135 MB',
                "EmbeddingGemma. Finds more, and needs llama.cpp$state",
                "An embedding server that already runs$(if ($running) { ", such as the one found at $running" })",
                'None. Search goes by words only, and there are no possible overlaps')) {
            1 { return 'built-in' }
            2 { return 'llama.cpp' }
            4 { return 'none' }
            3 {
                $answer = "$(Read-Host "Its address, such as http://192.168.1.20:8081$(if ($running) { " [$running]" })")"
                if ($script:Inside -and $answer -eq '0') { continue }
                $found = if ($answer -or $running) { Find-Embeddings $(if ($answer) { $answer } else { $running }) }
                if ($found) { return $found }
                Write-Host 'No embedding server answers there.'
            }
        }
    }
}

function Stop-Embeddings {
    Stop-ScheduledTask -TaskName MemorAIse-embeddings -ErrorAction SilentlyContinue
    # Its script, and a download it started
    Get-CimInstance Win32_Process -Filter "Name = 'powershell.exe' OR Name = 'curl.exe'" | Where-Object { $_.CommandLine -and ($_.CommandLine.Contains($Launcher) -or $_.CommandLine.Contains($Gguf)) } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Get-CimInstance Win32_Process -Filter "Name = 'llama-server.exe' OR Name = 'llama.exe'" | Where-Object { $_.CommandLine -and $_.CommandLine.Contains((Join-Path $Folder 'models')) } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

function Remove-Embeddings {
    if (-not (Test-Path $Launcher)) { return }
    Stop-Embeddings
    Unregister-ScheduledTask -TaskName MemorAIse-embeddings -Confirm:$false -ErrorAction SilentlyContinue
    Remove-Item -Force -ErrorAction SilentlyContinue $Launcher, "$Gguf.size", "$Gguf.problem"
}

# Returns the llama.cpp program, and installs it first if it is missing
function Get-Llama {
    $program = Find-Llama
    if (-not $program) {
        Write-Host 'Installing llama.cpp...'
        if (Get-Command winget -ErrorAction SilentlyContinue) { try { Invoke-Program winget install llama.cpp --accept-source-agreements --accept-package-agreements | Out-Host } catch { Write-Host $_.Exception.Message } }
        if (-not (Find-Llama)) { Invoke-Program powershell -NoProfile -ExecutionPolicy Bypass -Command 'irm https://llama.app/install.ps1 | iex' | Out-Host }
        $program = Find-Llama
        if (-not $program) { throw 'llama.cpp could not be installed' }
    }
    return $program
}

# Asks whether a text model writes drafts. Returns yes or no
function Read-TextModel($Now) {
    Write-Host "`nA second model, Ministral 3 3B, can suggest clearer wording, and one text for`nseveral topics. You accept, edit or refuse. It runs on this computer too, in`nllama.cpp. It's optional: without it, you write these texts yourself."
    if (-not (Test-Path $TextGguf)) { Write-Host '  Download  2.15 GB, in the background' }
    Write-Host '  Memory    3 GB, only while it writes'
    if (-not (Find-Llama)) { Write-Host '  Also      installs llama.cpp' }
    return Read-Answer 'Use it?' $Now
}

# Writes into the settings whether a text model writes drafts, yes or no. The server downloads the model and runs it itself
function Set-TextModel($File, $Drafts) {
    $program = ''
    if ($Drafts -eq 'yes') {
        try { $program = "$(Get-Llama)"; if (-not (Test-Path $TextGguf)) { Write-Host "Ministral 3 3B is downloaded in the background.`nThe dashboard shows how far it is, on the Projects page and in the Settings." } }
        catch { Write-Host "$($_.Exception.Message). So there are no drafts. Run the setup again to try once more." }
    }
    elseif (-not (Get-Setting $File 'program')) { return }
    $text = [IO.File]::ReadAllText($File)
    if ($text -notmatch '(?m)^program\s*=') {                  # settings from before 0.44
        if ($text -match '(?m)^\[text_model\]') { $text = [regex]::Replace($text, '(?m)^\[text_model\][^\r\n]*', "`$0`nprogram = `"`"") }
        else { $text = $text.TrimEnd() + "`n`n[text_model]`nprogram = `"`"`n" }
        [IO.File]::WriteAllText($File, $text)
    }
    Set-Setting $File 'program' ($program -replace '\\', '/')  # a backslash means something else in TOML
}

# Installs llama.cpp if it is missing, and starts it. It downloads its model first. Returns the address
function Install-Embeddings($Start) {
    $program = Get-Llama
    $models = Join-Path $Folder 'models'
    New-Item -ItemType Directory -Force $models | Out-Null

    Stop-Embeddings
    $port = 0
    foreach ($try in 8081..8099) {
        $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $try)
        try { $listener.Start(); $port = $try; break } catch { } finally { $listener.Stop() }
    }
    if (-not $port) { throw 'no port from 8081 to 8099 is free' }
    # -b and -ub let it take entries of the full length. The program llama would otherwise join the person's own models
    # to this one, so it gets a folder for itself
    $quoted = { param($text) "'" + ($text -replace "'", "''") + "'" }
    if ((Split-Path $program -Leaf) -like 'llama-server*') {
        $run = "& $(& $quoted $program) -m `$model --alias embeddinggemma --embedding -b 2048 -ub 2048 --host 127.0.0.1 --port $port"
    }
    else {
        $list = Join-Path $models 'llama.ini'
        [IO.File]::WriteAllText($list, "[embeddinggemma]`nmodel = $Gguf`nembedding = true`nbatch-size = 2048`nubatch-size = 2048`nload-on-startup = true`n")
        $run = "`$env:LLAMA_HOME = $(& $quoted $models)`r`n& $(& $quoted $program) service run --models-preset $(& $quoted $list) --host 127.0.0.1 --port $port"
    }
    $lines = @'
# Written by the setup of MemorAIse!: downloads the EmbeddingGemma model if it isn't there yet, and runs it.
# A download that stops is tried again after 30 seconds, and goes on from there. The dashboard shows how far it is
$url = URL
$model = MODEL
while (-not (Test-Path -LiteralPath $model)) {
    $size = ''
    foreach ($line in (curl.exe -sIL --max-time 30 $url)) { if ($line -match '^x-linked-size:\s*(\d+)') { $size = $Matches[1]; break } elseif ($line -match '^content-length:\s*(\d+)') { $size = $Matches[1] } }
    if ($size -or -not (Test-Path -LiteralPath "$model.size")) { [IO.File]::WriteAllText("$model.size", $size) }          # kept while there is no connection
    $problem = "$(curl.exe -fsSL --connect-timeout 20 --speed-limit 1000 --speed-time 60 -C - $url -o "$model.part" 2>&1)"
    $good = $LASTEXITCODE -eq 0
    $have = if (Test-Path -LiteralPath "$model.part") { (Get-Item -LiteralPath "$model.part").Length } else { 0 }
    if ($good -or ($size -and $have -eq $size)) {
        $stream = [IO.File]::OpenRead("$model.part"); $first = New-Object byte[] 4; [void]$stream.Read($first, 0, 4); $stream.Dispose()
        if ([Text.Encoding]::ASCII.GetString($first) -eq 'GGUF') {
            Move-Item -LiteralPath "$model.part" $model; Remove-Item -ErrorAction SilentlyContinue "$model.size", "$model.problem"; break
        }
        Remove-Item -LiteralPath "$model.part"; $problem = 'what arrived is not a model'
    }
    [IO.File]::WriteAllText("$model.problem", $problem)
    Start-Sleep 30
}
RUN
'@.Replace('URL', (& $quoted $Model)).Replace('MODEL', (& $quoted $Gguf)).Replace('RUN', $run)
    [IO.File]::WriteAllText($Launcher, $lines, (New-Object Text.UTF8Encoding $true))       # with a byte order mark, or Windows PowerShell misreads letters in paths
    if (-not (Test-Path $Gguf)) { [IO.File]::WriteAllText("$Gguf.size", '') }
    Register-OurTask MemorAIse-embeddings "& '$($Launcher -replace "'", "''")' *> '$((Join-Path $Folder 'embedding-server.log') -replace "'", "''")'" $Start
    $url = "http://127.0.0.1:$port/v1/embeddings"
    if (-not (Test-Path $Gguf)) {
        Write-Host "EmbeddingGemma is downloaded in the background (612 MB).`nSearch uses the built-in model until then.`nThe dashboard shows how far it is, on the Projects page and in the Settings."
        return $url
    }
    foreach ($try in 1..60) {
        if (Test-Embeddings $url 'embeddinggemma') { Write-Host 'The EmbeddingGemma model answers.'; return $url }
        Start-Sleep 1
    }
    throw "llama.cpp doesn't answer with this model. See why in $(Join-Path $Folder 'embedding-server.log')"
}

# Registers a task that runs the command without a window, at every sign-in if $Start is yes, and starts it now
function Register-OurTask($Name, $Command, $Start) {
    $action = New-ScheduledTaskAction -Execute powershell.exe -Argument "-NoProfile -WindowStyle Hidden -Command `"$Command`""
    $trigger = @{}
    if ($Start -eq 'yes') { $trigger.Trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME" }
    $options = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
    Register-ScheduledTask -TaskName $Name -Action $action @trigger -Settings $options -Force | Out-Null
    Start-ScheduledTask -TaskName $Name
}

# This computer's name in the local network, such as office-pc.local, if it leads to this server. Otherwise nothing
function Get-NetworkName($Near, $Port) {
    $name = "$([Net.Dns]::GetHostName().Split('.')[0].ToLower()).local"
    if (Test-Name $name $Near $Port) { $name }
}

function Test-Name($Name, $Near, $Port) {
    try {
        if ([Net.Dns]::GetHostAddresses($name) | Where-Object { [Net.IPAddress]::IsLoopback($_) }) { return $false }     # then others can't use it
        $id = (Invoke-RestMethod -UseBasicParsing "http://${Near}:$Port/server-id" -TimeoutSec 5).id
        return $id -and (Invoke-RestMethod -UseBasicParsing "http://${Name}:$Port/server-id" -TimeoutSec 5).id -eq $id
    }
    catch { return $false }
}

# Every address of the dashboard, and what each is for
function Show-Addresses($Serves, $Near, $Port) {
    Write-Host "Version $(Get-Version $Folder)`n"
    Write-Host "Dashboard. Type the whole address in the browser, also http:// and :$Port"
    $label = 'On other computers'
    $stays = '   (its name, which stays when the IP address changes)'
    if ($Serves -in '127.0.0.1', 'localhost') {
        Write-Host "  On this computer      http://localhost:$Port"
        Write-Host '  On other computers    not possible. To allow it, run the setup again with -Lan'
        return
    }
    if ($Serves -eq '0.0.0.0') { Write-Host "  On this computer      http://localhost:$Port" } else { $label = 'On every computer '; $stays = '' }
    $name = Get-NetworkName $Near $Port
    if ($name) { Write-Host "  $label    http://${name}:$Port$stays"; $label = '  or by IP address' }
    # The domains that the router gives, such as home. Those two are looked for by themselves: local and Tailscale's
    $domains = @(Get-DnsClient -ErrorAction SilentlyContinue | ForEach-Object { $_.ConnectionSpecificSuffix }) + @((Get-DnsClientGlobalSetting -ErrorAction SilentlyContinue).SuffixSearchList)
    foreach ($domain in $domains | Where-Object { $_ -and $_ -ne 'local' -and $_ -notlike '*.ts.net' } | Select-Object -Unique) {
        $name = "$([Net.Dns]::GetHostName().Split('.')[0].ToLower()).$domain"
        if (-not (Test-Name $name $Near $Port)) { continue }
        Write-Host ('  {0,-18}    http://{1}:{2}   (the name that your router gives it)' -f $(if ($label -eq '  or by IP address') { '  or' } else { $label }), $name, $Port)
        $label = '  or by IP address'
    }
    $found = if ($Serves -eq '0.0.0.0') { @(Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway } | ForEach-Object { $_.IPv4Address.IPAddress }) } else { @($Serves) }
    foreach ($address in $found) {
        Write-Host ('  {0,-18}    http://{1}:{2}' -f $label, $address, $Port)
        $label = '  if that fails'
    }
    $far = if ($Serves -eq '0.0.0.0') { Get-Tailscale }
    if ($far) {
        $label = 'On any network'; $stays = '   (through Tailscale, for computers that are in it too)'
        if ($far.Name -and (Test-Name $far.Name $Near $Port)) { Write-Host "  $label        http://$($far.Name):$Port$stays"; $label = '  or by IP address'; $stays = '' }
        Write-Host ('  {0,-18}    http://{1}:{2}{3}' -f $label, $far.Address, $Port, $stays)
    }
}

function Install-Server {
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        $env:Path = "$HOME\.local\bin;$env:Path"
        if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
            Write-Host 'Installing uv, which provides Python...'
            Invoke-Program powershell -NoProfile -ExecutionPolicy Bypass -Command 'irm https://astral.sh/uv/install.ps1 | iex'
        }
    }
    New-Item -ItemType Directory -Force $Folder | Out-Null
    $part = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid())
    New-Item -ItemType Directory $part, (Join-Path $part 'agents'), (Join-Path $part 'dashboard'), (Join-Path $part 'docs/images') | Out-Null      # nothing is replaced until every file has arrived
    New-Item -ItemType Directory -Force (Join-Path $Folder 'agents'), (Join-Path $Folder 'dashboard'), (Join-Path $Folder 'docs/images') | Out-Null
    try {
        foreach ($name in $Files + 'MemorAIse.toml') { Get-Part $name (Join-Path $part $name) }
        $text = (Get-ChildItem (Join-Path $part 'docs') -Filter *.md | ForEach-Object { [IO.File]::ReadAllText($_.FullName) }) -join "`n"
        foreach ($name in [regex]::Matches($text, 'images/[A-Za-z0-9_-]+\.(png|svg)').Value | Sort-Object -Unique) { Get-Part "docs/$name" (Join-Path $part "docs/$name") }      # the pictures in the help
        $python = Join-Path $Folder '.venv\Scripts\python.exe'
        $server = Join-Path $Folder 'server.py'
        $settings = Get-Settings

        # The files can be right in $Folder, so the settings file alone doesn't say that it was installed before
        $new = -not ((Test-Path $settings) -and (Test-Path $python))
        $now, $next = (Get-Version $Folder), (Get-Version $part)
        if (-not $new -and (Test-Older $next $now)) {
            $answer = Read-Answer "This setup is version $next, older than the installed $now.`nIt may not be able to read your data.`nReplace the newer one anyway?" 'no'
            if ($answer -ne 'yes') { throw "Nothing was changed. Version $now stays" }
        }

        $chosen = $Search
        if ($chosen -and $chosen -notin 'built-in', 'llama.cpp', 'none') {
            $chosen = Find-Embeddings $chosen
            if (-not $chosen) { throw "No embedding server answers at $Search, so nothing was changed" }
        }
        elseif (-not $chosen -and (Test-CanAsk)) {
            # Later the question comes back only from the menu, or if nobody ever chose and nothing answers
            if ($new -or $AskSearch -or ((Get-Setting $settings 'embedding_url') -eq $Unasked -and (Test-Vectors $settings) -and -not (Test-Path $Launcher) -and -not (Test-Embeddings $Unasked 'embeddinggemma'))) { $chosen = Read-Search }
        }
        $drafts = $TextModel
        if (-not $drafts -and (Test-CanAsk) -and ($new -or $AskSearch -or (Test-Older $now '0.44.0'))) {
            $drafts = Read-TextModel $(if ((Test-Path $settings) -and (Get-Setting $settings 'program')) { 'yes' } else { 'no' })
        }
        # All questions come before the slow part. An update keeps what was chosen before.
        $start = $AutoStart
        if (-not $start) {
            $task = Get-ScheduledTask -TaskName MemorAIse -ErrorAction SilentlyContinue
            $start = if (-not $task) { Read-Answer 'Start MemorAIse! automatically when you sign in to Windows?' 'yes' }
                                elseif ($task.Triggers) { 'yes' } else { 'no' }
        }
        $ports = [regex]::Match([IO.File]::ReadAllText($(if (Test-Path $settings) { $settings } else { Join-Path $part 'MemorAIse.toml' })), '(?m)^port = "?([\d-]+)').Groups[1].Value
        $open = if ($Lan) { Open-Firewall $ports } else { $true }

        $script:Inside = $false                                # from here on there is no way back to the menu
        # A server that runs keeps its files, libraries and settings until the question below. Windows can't move the libraries
        # into place, so this downloads them, and the same again after the question takes only a moment
        Write-Host 'Installing Python and the libraries...'
        Invoke-Program uv venv --quiet --managed-python --python 3.13 (Join-Path $part '.venv')
        Invoke-Program uv export --quiet --frozen --script (Join-Path $part 'server.py') --output-file (Join-Path $part 'requirements.txt') | Out-Null
        Invoke-Program uv pip sync --quiet --require-hashes --python (Join-Path $part '.venv\Scripts\python.exe') (Join-Path $part 'requirements.txt')
        if ($chosen -eq 'llama.cpp') {
            try { $chosen = @{ Url = "$(Install-Embeddings $start)"; Name = 'embeddinggemma' } }
            catch { Write-Host "$($_.Exception.Message). So search uses the built-in model. Run the setup again to try once more."; $chosen = 'built-in' }
        }
        elseif ($chosen) { Remove-Embeddings }
        elseif (Test-Path $Launcher) { Start-ScheduledTask -TaskName MemorAIse-embeddings -ErrorAction SilentlyContinue }
        if ($chosen -eq 'built-in') { Remove-Embeddings }
        if (-not (Test-Path $settings)) { Copy-Item (Join-Path $part 'MemorAIse.toml') $settings }
        if ($chosen) { Set-Switch $settings 'vectors' $(if ($chosen -eq 'none') { 'false' } else { 'true' }) }
        if ($chosen -eq 'built-in') { Set-Switch $settings 'built_in_model' 'true' }
        if ($chosen -in 'built-in', 'none') { Set-Setting $settings 'embedding_url' '' }
        elseif ($chosen) { Set-Setting $settings 'embedding_url' $chosen.Url; Set-Setting $settings 'embedding_model' $chosen.Name }
        if (-not $new -and (Test-Older $now '0.38.1')) {                      # before that the default was 7 days
            $text = [IO.File]::ReadAllText($settings)
            $changed = [regex]::Replace($text, '(?m)^(keep_days[ \t]*=[ \t]*)7(?![\d_])', '${1}5')
            if ($changed -ne $text) {
                [IO.File]::WriteAllText($settings, $changed)
                Write-Host "Backups are now kept for 5 days, not 7. You can change that on the dashboard's Backups page."
            }
        }
        if (-not $new -and (Get-ScheduledTask -TaskName MemorAIse -ErrorAction SilentlyContinue) -and (Read-Answer 'Everything is ready. Restart the server now, with the new version?' 'yes') -eq 'no') {
            Write-Host 'The server goes on with the version it had. To update it, run the setup again.'; return
        }

        $data = Get-Database
        if (-not $new -and (Test-Path -LiteralPath $data)) {
            $copies = Join-Path (Split-Path $data) 'backups'
            New-Item -ItemType Directory -Force $copies | Out-Null
            $backup = Join-Path $copies "before-update-$(Get-Date -Format yyyyMMdd-HHmmss).db"
            Invoke-Program $python $server --config $settings backup $backup | Out-Null
            Write-Host "Backed up your data to $backup"
        }
        Stop-Server                                            # Windows can't replace files that are in use
        foreach ($name in $Files) { Copy-Item -Force (Join-Path $part $name) (Join-Path $Folder $name) }
        Copy-Item -Force (Join-Path $part 'docs/images/*') (Join-Path $Folder 'docs/images')
        Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $Folder 'dashboard.html')      # up to 0.29 the dashboard was this one file
        if ($Lan) {
            $text = [IO.File]::ReadAllText($settings) -replace '(?m)^host = "[^"]*"', 'host = "0.0.0.0"'
            [IO.File]::WriteAllText($settings, $text)          # Set-Content would add a byte order mark
        }
        elseif ($OnlyHere) {
            [IO.File]::WriteAllText($settings, ([IO.File]::ReadAllText($settings) -replace '(?m)^host = "0\.0\.0\.0"', 'host = "127.0.0.1"'))
            Close-Firewall
        }

        Invoke-Program uv venv --quiet --allow-existing --managed-python --python 3.13 (Join-Path $Folder '.venv')
        Invoke-Program uv pip sync --quiet --require-hashes --python $python (Join-Path $part 'requirements.txt')
    }
    finally { Remove-Item -Recurse -Force $part }

    # Both go to the user's own folders, apart from the program
    $data = Get-Database
    if ($data -eq (Join-Path $Folder 'MemorAIse.db')) { $data = Join-Path (Get-Place $env:LOCALAPPDATA) 'MemorAIse.db' }
    $config = Join-Path (Get-Place $env:APPDATA) 'MemorAIse.toml'
    if ($data -ne (Get-Database) -or $config -ne $settings -or (Test-Path (Join-Path (Split-Path $config) '.moving'))) {
        try { Invoke-Program $python $server --config $settings move-data $data $config }
        catch { Write-Host "So your data stays in $(Split-Path (Get-Database)), and your settings in $settings" }
        $settings = Get-Settings
    }
    if ($new -and $drafts) { Set-TextModel $settings $drafts }
    # A path in the script itself could have letters that cmd misreads
    $written = if ((Get-Place 'x') -ne $Folder) { '%APPDATA%\MemorAIse\MemorAIse.toml' } else { '%~dp0MemorAIse.toml' }
    [IO.File]::WriteAllText((Join-Path $Folder 'memoraise.cmd'), "@`"%~dp0.venv\Scripts\python.exe`" `"%~dp0server.py`" --config `"$written`" %*`r`n")

    if ($new -and (Test-Vectors $settings)) {                  # in an update the server gets it, if it is missing
        Write-Host 'Fetching the built-in search model (135 MB, only the first time)...'
        try { Invoke-Program $python $server --config $settings get-model }
        catch { Write-Host 'Search matches words only for now. The server keeps trying to fetch the model.' }
    }
    if ($new) { $key = Invoke-Program $python $server --config $settings admin-password }

    $log = Join-Path $Folder 'server.log'
    $command = "& '$($python -replace "'", "''")' '$($server -replace "'", "''")' --config '$($config -replace "'", "''")' serve *> '$($log -replace "'", "''")'"
    Register-OurTask MemorAIse $command $start

    $text = [IO.File]::ReadAllText($settings)
    $port = [regex]::Match($text, '(?m)^port = "?(\d+)').Groups[1].Value
    $serves = [regex]::Match($text, '(?m)^host = "([^"]*)"').Groups[1].Value
    $near = if ($serves -in '0.0.0.0', 'localhost') { '127.0.0.1' } else { $serves }
    $up = $false
    foreach ($try in 1..60) {
        try { Invoke-WebRequest -UseBasicParsing "http://${near}:$port/connect.py" -TimeoutSec 2 | Out-Null; $up = $true; break } catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $up) { throw "The server didn't answer on port $port. See why in $log" }
    try { Invoke-Program $python $server --config $config delete-old-backups | Write-Host } catch { Write-Host 'The old backups stay, and MemorAIse! goes on without that.' }

    # In an update this comes last, because versions before 0.44 refuse settings with a text model, and may have to come back
    if (-not $new -and $drafts) {
        Set-TextModel $settings $drafts
        if ([IO.File]::ReadAllText($settings) -ne $text) { Stop-Server; Register-OurTask MemorAIse $command $start }
    }

    if ($start -eq 'yes') { Write-Host "`nMemorAIse! is running, and starts again when you sign in to Windows.`n" }
    else { Write-Host "`nMemorAIse! is running. It doesn't start by itself: run the setup again to start it, or add -AutoStart yes.`n" }
    Show-Addresses $serves $near $port
    if ($serves -eq '0.0.0.0' -and -not $open) { Write-Host "  If other computers can't connect, allow port $ports in Windows Firewall for private networks." }
    if (-not $new) { Update-Connected "http://${near}:$port" }
    if ($key) { Write-Host "`nUsername:       admin`nPassword:       $key   (shown only now; keep it in your password manager)" }
    Write-Host "Settings:       $settings`n`nNext, open the dashboard on the computer you work on, create a project, and follow the steps there."
    if ($new) {
        Write-Host "`nOptional: connect a project to its GitHub repository. Then you also see its open`nissues, what can be built next, and what is blocked by another issue."
        Write-Host "In the dashboard, open the project's Settings, then GitHub.`nA public repository needs no token to be read."
    }
}

# Every start of the setup and the connect command opens with this
function Show-Header($Version, $Where) { Write-Host "`nMemorAIse! ver $(if ($Version) { $Version } else { 'unknown' })`n$Where`n" }

# The server on this computer, or the one that this setup brings
function Show-ProgramHeader {
    if ((Test-Path (Get-Settings)) -and (Test-Path (Join-Path $Folder '.venv\Scripts\python.exe'))) { Show-Header (Get-Version $Folder) "Installed in $Folder" }
    else { Show-Header $(if ($Source -notlike 'http*') { Get-Version $Source }) 'Not installed on this computer yet' }
}

# The header says once which version the server there is
function Show-ServerVersion($Url) {
    if ($script:Greeted) { return }
    try { $version = "$((Invoke-RestMethod -UseBasicParsing "$($Url.TrimEnd('/'))/server-id" -TimeoutSec 5).version)" } catch { return }
    if ($version -notmatch '^\d') { return }
    $script:Greeted = $true
    Show-Header $version "On the server at $Url"
}

# Puts connect.py and memories.py of the server there in the user's folder, and returns the Python for them
function Get-Connector($Url) {
    # "python" can be the shortcut that only opens the Microsoft Store, so each candidate has to prove itself
    $python = $null
    foreach ($name in 'python', 'python3', 'py') {
        if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { continue }
        try { $found = & $name -c 'import sys; print(sys.executable if sys.version_info >= (3, 8) else str())' 2>$null } catch { continue }
        if ($LASTEXITCODE -eq 0 -and $found) { $python = "$found".Trim(); break }
    }
    if (-not $python) { throw 'This needs Python 3.8 or newer.' }
    $to = Join-Path $HOME '.local/share/MemorAIse'
    $bin = Join-Path $HOME '.local/bin'
    New-Item -ItemType Directory -Force $to, $bin | Out-Null
    try { Invoke-WebRequest -UseBasicParsing "$Url/connect.py" -OutFile "$to/connect.py.part" -TimeoutSec 10 }
    catch {
        if ($_.Exception.Response) { throw "No MemorAIse! server answers at $Url" }
        throw ("The server at $Url can't be reached. On the computer it runs on, check that it is running, that it was set up with --lan or -Lan, " +
            'and that the firewall lets your network reach it. Running the setup there again with that option offers to open the firewall.')
    }
    try { Invoke-WebRequest -UseBasicParsing "$Url/memories.py" -OutFile "$to/memories.py.part" } catch { throw "The server at $Url is older than this script. Update it first." }
    foreach ($name in 'connect.py', 'memories.py') { Move-Item -Force "$to/$name.part" "$to/$name" }
    Set-Content -Encoding Default (Join-Path $bin 'memoraise.cmd') "@`"$python`" `"$(Join-Path $to 'memories.py')`" %*"
    $python
}

# After an update of the server: brings the connected folders on this computer up to date, and says what happens on the others
function Update-Connected($Url) {
    try { $others = "$((& (Join-Path $Folder 'memoraise.cmd') computers 2>$null) -join "`n")" } catch { $others = '' }
    $file = Join-Path $HOME '.local/share/MemorAIse/connect.py'
    if (Test-Path $file) {
        $env:MEMORAISE_COMPUTERS = $others
        try { $python = Get-Connector $Url; & $python $file update --from $Url | Out-Host }
        catch { Write-Host "The connected folders on this computer were not updated: $_" }
        finally { Remove-Item Env:MEMORAISE_COMPUTERS -ErrorAction SilentlyContinue }
    }
    elseif ($others) { Write-Host "`nOther computers`n"; foreach ($line in $others -split "`n") { $name, $what = $line -split "`t"; Write-Host ('  {0,-16} {1}' -f $name, $what) } }
}

function Connect-Agents($Url) {
    $Url = $Url.TrimEnd('/')
    if ($Url -notmatch '^https?://') { throw "Give the server's address, such as: -Connect http://192.168.1.20:7400" }
    Show-ServerVersion $Url
    $python = Get-Connector $Url
    $to, $bin = (Join-Path $HOME '.local/share/MemorAIse'), (Join-Path $HOME '.local/bin')
    # Without names it asks. From  powershell -File  a list arrives as one text.
    $names = @($Agent | ForEach-Object { $_ -split '[,\s]+' } | Where-Object { $_ })
    if ($ChooseAgents) { $names = @('--choose') }
    elseif ($Remove) { $names = @('--remove') + @($Remove | ForEach-Object { $_ -split '[,\s]+' } | Where-Object { $_ }) }
    & $python (Join-Path $to 'connect.py') setup --from $Url @names
    $done = $LASTEXITCODE -eq 0
    $allowed = $LASTEXITCODE -eq 3          # the computer is allowed, without a project for this folder
    if (($env:PATH -split [IO.Path]::PathSeparator) -notcontains $bin) { Write-Host "`nTo use the memoraise command, add $bin to your PATH." }
    if (-not $done -and -not $allowed) { throw $Told }
}

function Close-Firewall {
    if (Get-OurRule) {
        try { Invoke-AsAdmin 'Remove-NetFirewallRule -Name MemorAIse' } catch { Write-Host "The firewall rule named MemorAIse! is still there: $($_.Exception.Message)" }
    }
}

function Uninstall-Server {
    Stop-Server
    Remove-Embeddings
    Unregister-ScheduledTask -TaskName MemorAIse -Confirm:$false -ErrorAction SilentlyContinue
    Close-Firewall
    Write-Host "Stopped. What is still there:`n  Program   $Folder`n  Settings  $(Get-Settings)`n  Data      $(Get-Database), and the backups"
}

function Connect-Folder {
    $project = Read-Folder "Which project's folder?" '' ''
    $found = @(Get-ChildItem -LiteralPath $project -Filter 'MemorAIse.project*.toml' -File)
    if ($found.Count -gt 2 -or ($found.Count -eq 2 -and $found.Name -notcontains 'MemorAIse.project.toml')) { throw "$project has more than one project file: $($found.Name -join ', '). Keep the one for this project and this computer, and delete or move the others." }
    $url = if ($found.Count) { [regex]::Match([IO.File]::ReadAllText($found[0].FullName), '(?m)^\s*url\s*=\s*"([^"]*)"').Groups[1].Value }
        elseif ($Server) { $Server }
        else { "$(Read-Host "The server's address, such as http://192.168.1.20:7400$(if ($script:Inside) { '. 0 = back' })")".Trim() }
    if ($script:Inside -and $url -eq '0') { throw $Back }
    Push-Location -LiteralPath $project
    try { Connect-Agents $url } finally { Pop-Location }
}

# The questions, when it is started without options. 0 in one of them comes back here
function Show-Menu {
    while ($true) {
        $script:Inside = $script:OnlyHere = $script:AskSearch = $script:Lan = $false
        try { Show-OneMenu; return } catch { if ("$_" -ne $Back) { throw } }
    }
}

function Show-OneMenu {
    $settings = Get-Settings
    $installed = (Test-Path $settings) -and (Test-Path (Join-Path $Folder '.venv\Scripts\python.exe'))
    $answers = @($(if ($installed) { 'Update the server on this computer' } else { 'Install the server on this computer' }), "Connect the agents in a project's folder to a server")
    $first = 1
    $now, $next = $(if ($installed) { Get-Version $Folder }), $(if ($Source -notlike 'http*') { Get-Version $Source })
    Show-ProgramHeader
    if ($now -and $next) {
        $answers[0] = "Update the server to $next"
        if (Test-Older $next $now) { Write-Host "Careful: this setup is version $next, older than the installed $now.`nIs this the folder of the newest version?"; $answers[0] = "Go back to the older version $next" }
        elseif (Test-Older $now $next) { Write-Host "This setup brings the newer version $next." }
        else { Write-Host "Version $next is installed already, so there is nothing to update."; $first = 2; $answers[0] = "Install $next again" }
    }
    if ($installed) { $answers += 'Choose the models for search and for drafts, and update the server', 'Remove the server from this computer. Your data stays' }
    $choice = Read-Choice 'What do you want to do?' $first $answers
    $script:Inside = $true
    switch ($choice) {
        1 {
            $address = if ($installed) { [regex]::Match([IO.File]::ReadAllText($settings), '(?m)^host = "([^"]*)"').Groups[1].Value } else { '127.0.0.1' }
            if ($address -in '127.0.0.1', '0.0.0.0') {         # another address was set by hand, so it stays
                $default = if ($address -eq '0.0.0.0') { 2 } else { 1 }
                if ((Read-Choice 'Who should reach the server?' $default @('Only this computer', 'Every computer on your local network')) -eq 2) { $script:Lan = $true } else { $script:OnlyHere = $true }
            }
            Install-Server
        }
        2 { Connect-Folder }
        3 { $script:AskSearch = $true; Install-Server }
        4 { Uninstall-Server }
    }
}

$Told = 'connect.py said why'
$OnlyHere = $AskSearch = $Greeted = $false
try {
if ($Connect) { Connect-Agents $Connect }
elseif ($ChooseAgents -or $Remove -or $Agent) {
    $url = $Server
    if (-not $url -and (Test-Path 'MemorAIse.project.toml')) { $url = [regex]::Match([IO.File]::ReadAllText((Join-Path $PWD 'MemorAIse.project.toml')), '(?m)^\s*url\s*=\s*"([^"]*)"').Groups[1].Value }
    Connect-Agents "$url"
}
elseif ($Uninstall) { Show-ProgramHeader; Uninstall-Server }
elseif ($Server -and $PSBoundParameters.Count -eq 0) {
    # Piped into iex it is in the project's folder. If not, connect.py asks. A saved file can be anywhere
    Show-ServerVersion $Server
    if ((Test-CanAsk) -and $PSScriptRoot) { Connect-Folder } else { Connect-Agents $Server }
}
elseif ($PSBoundParameters.Count -eq 0 -and (Test-CanAsk)) { Show-Menu }
else { if (-not $Server) { Show-ProgramHeader }; Install-Server }
}
catch {
    if ("$_" -eq $Left) { Write-Host "`n$Left" }
    else {
        if ("$_" -ne $Told) { Write-Host "`n$([char]0x2717) " -ForegroundColor Red -NoNewline; Write-Host "Setup stopped: $_" }          # connect.py has said it otherwise
        if ($PSScriptRoot) { exit 1 }
        $global:LASTEXITCODE = 1                               # piped into iex, exit would close the window
    }
}
