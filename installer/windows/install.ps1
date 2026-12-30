param(
    [Parameter(Mandatory=$true)][string]$BaseDirectory,
    [Parameter(Mandatory=$true)][string]$RuntimeCode,
    [Parameter(Mandatory=$true)][string]$StatusFile,
    [string]$GamePath,
    [switch]$Launch
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$utf8 = New-Object System.Text.UTF8Encoding($false)
$lock = $null

function Write-Status([string]$Kind, [string]$Message) {
    [IO.File]::WriteAllText($StatusFile, "$Kind`n$Message", $utf8)
}

function Get-FullPath([string]$Path) {
    return [IO.Path]::GetFullPath($Path)
}

function Assert-Plain([string]$Path) {
    if (Test-Path -LiteralPath $Path) {
        $item = Get-Item -LiteralPath $Path -Force
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "A linked file or directory cannot be used: $Path"
        }
    }
}

function Assert-PlainParents([string]$Path) {
    $parent = $Path
    while ($parent) {
        Assert-Plain $parent
        $parent = Split-Path -Parent $parent
    }
}

function Get-FileDigest([string]$Path) {
    Assert-Plain $Path
    if (![IO.File]::Exists($Path)) { throw "Required file is missing: $Path" }
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Assert-File([string]$Path, [string]$Digest) {
    if ((Get-FileDigest $Path) -cne $Digest) { throw "Checksum mismatch: $Path" }
}

function Get-Tree([string]$Path) {
    Assert-Plain $Path
    if (![IO.Directory]::Exists($Path)) { throw "Required directory is missing: $Path" }
    $rows = [ordered]@{}
    foreach ($item in Get-ChildItem -LiteralPath $Path -Force | Sort-Object Name) {
        Assert-Plain $item.FullName
        if ($item.PSIsContainer) {
            $rows["$($item.Name)/"] = ''
            $children = Get-Tree $item.FullName
            foreach ($name in $children.Keys) { $rows["$($item.Name)/$name"] = $children[$name] }
        } else {
            $rows[$item.Name] = Get-FileDigest $item.FullName
        }
    }
    return $rows
}

function Same-Tree($Actual, $Expected) {
    $names = @($Expected.Keys)
    if ($Actual.Count -ne $names.Count) { return $false }
    foreach ($name in $names) {
        if (!$Actual.Contains($name) -or $Actual[$name] -cne $Expected[$name]) { return $false }
    }
    return $true
}

function As-Map($Object) {
    $result = [ordered]@{}
    foreach ($p in $Object.PSObject.Properties) { $result[$p.Name] = [string]$p.Value }
    return $result
}

function Assert-Tree([string]$Path, $Expected) {
    if (!(Same-Tree (Get-Tree $Path) $Expected)) { throw "File contents differ from the expected version: $Path" }
}

function Copy-PlainTree([string]$Source, [string]$Destination) {
    $files = Get-Tree $Source
    [void][IO.Directory]::CreateDirectory($Destination)
    foreach ($name in $files.Keys) {
        $target = Join-Path $Destination $name
        if ($name.EndsWith('/')) {
            [void][IO.Directory]::CreateDirectory($target)
        } else {
            [IO.File]::Copy((Join-Path $Source $name), $target)
        }
    }
    Assert-Tree $Destination $files
}

function Move-Exact([string]$Source, [string]$Target) {
    Assert-Plain $Source
    if (Test-Path -LiteralPath $Target) { throw "Transaction destination already exists: $Target" }
    if ([IO.Directory]::Exists($Source)) { [IO.Directory]::Move($Source, $Target) }
    else { [IO.File]::Move($Source, $Target) }
}

function Resolve-GameFolder {
    if ($GamePath) { return Get-FullPath $GamePath }
    $candidates = @($BaseDirectory, (Split-Path -Parent $BaseDirectory))
    $steam = Get-ItemPropertyValue -LiteralPath 'HKCU:\Software\Valve\Steam' -Name SteamPath -ErrorAction SilentlyContinue
    if ($steam) {
        $libraries = @($steam)
        $vdf = Join-Path $steam 'steamapps/libraryfolders.vdf'
        if ([IO.File]::Exists($vdf)) {
            foreach ($line in [IO.File]::ReadAllLines($vdf)) {
                if ($line -match '^\s*"path"\s+"([^"]+)"\s*$') { $libraries += $Matches[1].Replace('\\', '\') }
            }
        }
        foreach ($library in $libraries) { $candidates += Join-Path $library 'steamapps/common/Awaria' }
    }
    $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $found = @(foreach ($candidate in $candidates) {
        $path = Get-FullPath $candidate
        if ($seen.Add($path) -and [IO.File]::Exists((Join-Path $path 'Awaria.exe'))) { $path }
    })
    if ($found.Count -ne 1) { throw 'Choose your installed Awaria folder with Game folder.' }
    return $found[0]
}

function Assert-GameClosed([string]$Executable) {
    foreach ($process in Get-Process -Name Awaria -ErrorAction SilentlyContinue) {
        if ($process.Path -and $process.Path -ieq $Executable) {
            throw 'Close Awaria before changing its language.'
        }
    }
}

function Get-Targets {
    return [ordered]@{
        original = Join-Path $state 'original'
        languages = Join-Path $state 'languages'
        local = Join-Path $game 'local'
        assets = Join-Path $game 'Awaria_Data/sharedassets0.assets'
        tmp = Join-Path $game 'Awaria_Data/Managed/Unity.TextMeshPro.dll'
        layout = Join-Path $game 'Awaria_Data/Managed/Awaria.ScriptLayout.dll'
        receipt = Join-Path $state 'installed.json'
    }
}

function Remove-Transaction {
    [void](Get-Tree $transaction)
    Remove-Item -LiteralPath $transaction -Force -Recurse
}

function Recover-Transaction {
    if (![IO.Directory]::Exists($transaction)) { return }
    Assert-Plain $transaction
    $journal = Join-Path $transaction 'plan.json'
    if (![IO.File]::Exists($journal) -or [IO.File]::Exists((Join-Path $transaction 'committed'))) {
        Remove-Transaction
        return
    }
    Assert-Plain $journal
    [object[]]$records = ConvertFrom-Json -InputObject ([IO.File]::ReadAllText($journal))
    $targets = Get-Targets
    $keys = @($records | ForEach-Object { $_.key })
    if (($keys | Select-Object -Unique).Count -ne $keys.Count) { throw 'The recovery journal has duplicate destinations.' }
    foreach ($entry in $records) {
        if (!$targets.Contains([string]$entry.key) -or $entry.had -isnot [bool] -or $entry.put -isnot [bool]) {
            throw 'The recovery journal is invalid. Preserve the backup directory.'
        }
    }
    [array]::Reverse($records)
    foreach ($entry in $records) {
        $target = $targets[$entry.key]
        $previous = Join-Path $transaction "undo/$($entry.key)"
        $next = Join-Path $transaction "new/$($entry.key)"
        Assert-Plain $target
        Assert-Plain $previous
        Assert-Plain $next
        if (Test-Path -LiteralPath $previous) {
            if (Test-Path -LiteralPath $target) { Move-Exact $target $next }
            Move-Exact $previous $target
        } elseif (!$entry.had -and $entry.put -and (Test-Path -LiteralPath $target)) {
            Move-Exact $target $next
        }
    }
    Remove-Transaction
}

function Commit-Install($Plans, [scriptblock]$Verify) {
    $targets = Get-Targets
    $records = @(foreach ($key in $Plans.Keys) {
        $target = $targets[$key]
        Assert-Plain $target
        [pscustomobject]@{ key=$key; had=(Test-Path -LiteralPath $target); put=[bool]$Plans[$key] }
    })
    $journal = Join-Path $transaction 'plan.json'
    [IO.File]::WriteAllText("$journal.partial", (ConvertTo-Json -InputObject $records -Depth 4), $utf8)
    Move-Exact "$journal.partial" $journal
    try {
        foreach ($entry in $records) {
            $target = $targets[$entry.key]
            if ($entry.had) { Move-Exact $target (Join-Path $transaction "undo/$($entry.key)") }
            if ($entry.put) { Move-Exact (Join-Path $transaction "new/$($entry.key)") $target }
        }
        & $Verify
        [IO.File]::WriteAllText((Join-Path $transaction 'committed'), '', $utf8)
    } catch {
        Recover-Transaction
        throw
    }
    Remove-Transaction
}

function Assert-Renderer($Paths, $Expected, [bool]$Patched) {
    foreach ($name in @('assets','tmp')) { Assert-File $Paths[$name] $Expected[$name] }
    if ($Patched) { Assert-File $Paths.layout $Expected.layout }
    elseif (Test-Path -LiteralPath $Paths.layout) { throw 'An unknown Awaria script layout DLL is already installed.' }
}

function Copy-SteamRenderer([string]$Template, [string]$Original, [string]$Destination, $Profile) {
    Assert-File $Original $Profile.stockAssets
    $stock = [IO.File]::ReadAllBytes($Original)
    $output = [IO.File]::ReadAllBytes($Template)
    $range = $Profile.spriteRange
    # Restore the original Steam sprites while preserving the verified fallback fonts.
    [Array]::Copy($stock, [int]$range.stockOffset, $output, [int]$range.templateOffset, [int]$range.length)
    [IO.File]::WriteAllBytes($Destination, $output)
}

try {
    $BaseDirectory = Get-FullPath $BaseDirectory
    Assert-PlainParents $BaseDirectory
    $manifest = [IO.File]::ReadAllText((Join-Path $BaseDirectory 'payload.json')) | ConvertFrom-Json
    if ($manifest.schemaVersion -ne 1 -or $manifest.game -cne 'awaria') { throw 'Unrecognized Awaria package.' }
    $available = @($manifest.locales.PSObject.Properties.Name)
    if ($RuntimeCode -cne 'original' -and $RuntimeCode -cnotin $available) { throw 'Choose a supported language.' }
    $game = Resolve-GameFolder
    Assert-PlainParents $game
    $exe = Join-Path $game 'Awaria.exe'
    if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'The selected folder does not contain Awaria.exe.' }
    Assert-PlainParents (Join-Path $game 'Awaria_Data/Managed')
    foreach ($item in $manifest.gameFiles.PSObject.Properties) {
        if ((Get-FileDigest (Join-Path $game $item.Name)) -cne $item.Value) {
            throw 'This Windows build does not match a supported Awaria 1.0 Steam or itch.io release.'
        }
    }

    $state = Join-Path $game '.vnrevival-awaria'
    Assert-Plain $state
    [void][IO.Directory]::CreateDirectory($state)
    $lockFile = Join-Path $state 'install.lock'
    Assert-Plain $lockFile
    try { $lock = [IO.File]::Open($lockFile, 'OpenOrCreate', 'ReadWrite', 'None') }
    catch { throw 'Another installer is already using this game folder.' }

    $transaction = Join-Path $state 'transaction'
    Assert-GameClosed $exe
    Recover-Transaction
    $targets = Get-Targets
    $originalAssets = As-Map $manifest.stockRenderer
    $templateAssets = As-Map $manifest.renderer
    $updatedAssets = As-Map $manifest.renderer
    $allPacks = As-Map $manifest.languageFiles
    $previous = $null
    if ([IO.File]::Exists($targets.receipt)) {
        Assert-Plain $targets.receipt
        $previous = [IO.File]::ReadAllText($targets.receipt) | ConvertFrom-Json
        if ($previous.schemaVersion -ne 1 -or $previous.active -cnotin ($available + 'original')) {
            throw 'The existing Awaria language receipt is invalid.'
        }
        Assert-Plain $targets.original
        Assert-Tree $targets.local (As-Map $previous.localFiles)
        Assert-Renderer $targets (As-Map $previous.renderer) ($previous.active -cne 'original')
        Assert-Tree $targets.languages (As-Map $previous.languageFiles)
    } else {
        if ((Test-Path -LiteralPath $targets.original) -or (Test-Path -LiteralPath $targets.languages)) {
            throw 'Existing installer data has no receipt. Keep it for recovery.'
        }
        $stockLocal = Get-Tree $targets.local
        if (!(Same-Tree $stockLocal (As-Map $manifest.originals.en)) -and
            !(Same-Tree $stockLocal (As-Map $manifest.originals.pl))) {
            throw 'The local folder contains a different translation or additional files. Keep it backed up and select a clean Awaria installation.'
        }
    }
    $stockAssetPath = if ($previous) { Join-Path $targets.original 'assets' } else { $targets.assets }
    $stockAssetDigest = Get-FileDigest $stockAssetPath
    $steamRenderer = $manifest.steamRenderer
    $isSteam = $stockAssetDigest -ceq $steamRenderer.stockAssets
    if ($isSteam) {
        $originalAssets.assets = $steamRenderer.stockAssets
        $updatedAssets.assets = $steamRenderer.patchedAssets
    } elseif ($stockAssetDigest -cne $originalAssets.assets) {
        throw 'The game assets do not match a supported Awaria 1.0 Steam or itch.io release.'
    }
    if (!$previous) { Assert-Renderer $targets $originalAssets $false }
    $isOriginal = $RuntimeCode -ceq 'original'
    if ($Launch) {
        if (!$previous -or $previous.active -cne $RuntimeCode) { throw 'Install the selected language before launching.' }
        Start-Process -FilePath $exe -WorkingDirectory $game
        Write-Status SUCCESS $game
        exit 0
    }
    if ($isOriginal -and !$previous) {
        throw 'The game already has its original language.'
    }
    $packageLanguages = Join-Path $BaseDirectory 'languages'
    Assert-Tree $packageLanguages $allPacks
    foreach ($name in $templateAssets.Keys) { Assert-File (Join-Path $BaseDirectory "renderer/$($manifest.rendererFiles.$name)") $templateAssets[$name] }
    if ($previous -and $previous.active -ceq $RuntimeCode -and $previous.package -ceq $manifest.revision) {
        Write-Status SUCCESS $game
        exit 0
    }

    [void][IO.Directory]::CreateDirectory((Join-Path $transaction 'new'))
    [void][IO.Directory]::CreateDirectory((Join-Path $transaction 'undo'))
    $staged = Join-Path $transaction 'new'
    $plans = [ordered]@{}
    if (!$previous) {
        $backup = Join-Path $staged 'original'
        Copy-PlainTree $targets.local (Join-Path $backup 'local')
        foreach ($name in $originalAssets.Keys) {
            [IO.File]::Copy($targets[$name], (Join-Path $backup $name))
        }
        $plans.original = $true
    } else {
        $backup = $targets.original
    }
    if (!$previous -or !(Same-Tree $allPacks (As-Map $previous.languageFiles))) {
        Copy-PlainTree $packageLanguages (Join-Path $staged 'languages')
        $plans.languages = $true
    }
    if ($isOriginal) {
        $localSource = Join-Path $backup 'local'
        $localExpected = Get-Tree $localSource
        if (!(Same-Tree $localExpected (As-Map $manifest.originals.en)) -and
            !(Same-Tree $localExpected (As-Map $manifest.originals.pl))) { throw 'The original language backup was modified.' }
        $wantedRenderer = $originalAssets
    } else {
        $localSource = Join-Path $packageLanguages "$RuntimeCode/local"
        $localeProperty = $manifest.locales.PSObject.Properties[$RuntimeCode]
        $localExpected = As-Map $localeProperty.Value
        $wantedRenderer = $updatedAssets
    }
    Copy-PlainTree $localSource (Join-Path $staged 'local')
    $plans.local = $true
    foreach ($name in @('assets','tmp','layout')) {
        if ($isOriginal -and $name -eq 'layout') {
            $plans[$name] = $false
            continue
        }
        $sourceFile = if ($isOriginal) { Join-Path $backup $name }
            else { Join-Path $BaseDirectory "renderer/$($manifest.rendererFiles.$name)" }
        $destination = Join-Path $staged $name
        if ($isSteam -and !$isOriginal -and $name -ceq 'assets') {
            Copy-SteamRenderer $sourceFile (Join-Path $backup 'assets') $destination $steamRenderer
        } else {
            Assert-File $sourceFile $wantedRenderer[$name]
            [IO.File]::Copy($sourceFile, $destination)
        }
        Assert-File $destination $wantedRenderer[$name]
        $plans[$name] = $true
    }
    $newReceipt = [ordered]@{ schemaVersion=1; package=$manifest.revision; active=$RuntimeCode;
        localFiles=$localExpected; renderer=$wantedRenderer; languageFiles=$allPacks }
    [IO.File]::WriteAllText((Join-Path $staged 'receipt'), ($newReceipt | ConvertTo-Json -Depth 8), $utf8)
    $plans.receipt = $true
    Commit-Install $plans {
        Assert-Tree $targets.local $localExpected
        Assert-Tree $targets.languages $allPacks
        Assert-Renderer $targets $wantedRenderer (!$isOriginal)
        if ([IO.File]::ReadAllText($targets.receipt) -cne ($newReceipt | ConvertTo-Json -Depth 8)) {
            throw 'The final installation receipt could not be verified.'
        }
    }
    Write-Status SUCCESS $game
    exit 0
} catch {
    Write-Status ERROR $_.Exception.Message
    exit 1
} finally {
    if ($null -ne $lock) { $lock.Dispose() }
}
