param(
    [Parameter(Mandatory=$true)][string]$InputDoc,
    [Parameter(Mandatory=$true)][string]$OutputDirectory
)
$ErrorActionPreference = 'Stop'
$sourcePath = (Resolve-Path -LiteralPath $InputDoc).Path
$outputPath = [System.IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $outputPath) { throw 'Inspection output already exists' }
New-Item -ItemType Directory -Path $outputPath | Out-Null
$sourceHash = (Get-FileHash -LiteralPath $sourcePath -Algorithm SHA256).Hash.ToLowerInvariant()
$utf8 = [System.Text.UTF8Encoding]::new($false)
function Write-InspectionJson([string]$name, $value) {
    [System.IO.File]::WriteAllText((Join-Path $outputPath $name), ($value | ConvertTo-Json -Depth 15), $utf8)
}
$previousWordIds = @(Get-Process wps -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
$wordApp = $null
$sourceDocument = $null
$ownsWord = $false
$originalOptions = $null
$cleanupErrors = @()
$primaryFailure = $null
$stage = 'create_word_instance'
try {
    $wordApp = New-Object -ComObject Word.Application
    $ownsWord = ($wordApp.Documents.Count -eq 0)
    if (-not $ownsWord) { throw 'Unexpected existing documents; leave that COM instance unchanged' }
    $wordApp.Visible = $false
    $createdWordIds = @(Get-Process wps -ErrorAction SilentlyContinue | Where-Object { $_.Id -notin $previousWordIds } | ForEach-Object { $_.Id })
    $originalOptions = @{ security = [int]$wordApp.AutomationSecurity; update_links = [bool]$wordApp.Options.UpdateLinksAtOpen; alerts = [int]$wordApp.DisplayAlerts }
    $runtime = @{ version = $wordApp.Version; path = $wordApp.Path; created_word_process_ids = $createdWordIds; original_options = $originalOptions; source_sha256 = $sourceHash }
    Write-InspectionJson 'runtime-before.json' $runtime
    $wordApp.AutomationSecurity = 3
    $wordApp.Options.UpdateLinksAtOpen = $false
    $wordApp.DisplayAlerts = 0
    $stage = 'open_read_only'
    $sourceDocument = $wordApp.Documents.Open($sourcePath, $false, $true, $false)
    if (-not $sourceDocument.ReadOnly) { throw 'Source was not opened read-only' }
    $stage = 'read_body'
    $body = $sourceDocument.Content.Text
    Write-InspectionJson 'body.json' @{ text = $body; read_only = [bool]$sourceDocument.ReadOnly; macros_forced_disabled = ($wordApp.AutomationSecurity -eq 3); update_links_at_open = [bool]$wordApp.Options.UpdateLinksAtOpen }
    $stage = 'read_tables'
    $tableData = @()
    for ($tableIndex = 1; $tableIndex -le $sourceDocument.Tables.Count; $tableIndex++) {
        $table = $sourceDocument.Tables.Item($tableIndex)
        $cells = @()
        for ($cellIndex = 1; $cellIndex -le $table.Range.Cells.Count; $cellIndex++) {
            $cell = $table.Range.Cells.Item($cellIndex)
            $cells += @{ row = $cell.RowIndex; column = $cell.ColumnIndex; text = $cell.Range.Text }
        }
        $tableData += @{ table = $tableIndex; cells = $cells }
    }
    Write-InspectionJson 'tables.json' @{ tables = $tableData }
    $stage = 'read_sections_and_notes'
    $sections = @()
    foreach ($section in $sourceDocument.Sections) {
        $sections += @{ headers = @($section.Headers | ForEach-Object { $_.Range.Text }); footers = @($section.Footers | ForEach-Object { $_.Range.Text }) }
    }
    Write-InspectionJson 'sections-and-notes.json' @{ sections = $sections; footnotes = @($sourceDocument.Footnotes | ForEach-Object { $_.Range.Text }); endnotes = @($sourceDocument.Endnotes | ForEach-Object { $_.Range.Text }) }
    $stage = 'read_runtime_file'
    $wordExecutable = Join-Path $runtime.path 'wps.exe'
    Write-InspectionJson 'runtime-file.json' @{ executable_path = $wordExecutable; sha256 = (Get-FileHash -LiteralPath $wordExecutable -Algorithm SHA256).Hash.ToLowerInvariant() }
    $stage = 'export_pdf'
    $pdfPath = Join-Path $outputPath 'shfe-2026-method.pdf'
    $sourceDocument.ExportAsFixedFormat($pdfPath, 17)
    Write-InspectionJson 'render.json' @{ path = $pdfPath; sha256 = (Get-FileHash -LiteralPath $pdfPath -Algorithm SHA256).Hash.ToLowerInvariant(); native_backend = 'WPS'; automation_progid = 'Word.Application' }
    $stage = 'reading_completed'
} catch {
    $primaryFailure = @{ stage = $stage; exception = $_.Exception.ToString(); script_stack_trace = $_.ScriptStackTrace }
    Write-InspectionJson 'primary-failure.json' $primaryFailure
} finally {
    if ($null -ne $wordApp -and $ownsWord) {
        if ($null -ne $originalOptions) {
            try {
                $wordApp.AutomationSecurity = $originalOptions.security
                $wordApp.Options.UpdateLinksAtOpen = $originalOptions.update_links
                $wordApp.DisplayAlerts = $originalOptions.alerts
                $restored = @{ security = [int]$wordApp.AutomationSecurity; update_links = [bool]$wordApp.Options.UpdateLinksAtOpen; alerts = [int]$wordApp.DisplayAlerts }
                Write-InspectionJson 'options-restored.json' $restored
            } catch { $cleanupErrors += @{ stage = 'restore_options'; error = $_.Exception.ToString() } }
        }
        try { $wordApp.Quit(0) } catch { $cleanupErrors += @{ stage = 'quit_own_word'; error = $_.Exception.ToString() } }
    }
    if ($null -ne $sourceDocument) { try { [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($sourceDocument) } catch { $cleanupErrors += @{ stage = 'release_document'; error = $_.Exception.ToString() } } }
    if ($null -ne $wordApp) { try { [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($wordApp) } catch { $cleanupErrors += @{ stage = 'release_application'; error = $_.Exception.ToString() } } }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
$finalHash = (Get-FileHash -LiteralPath $sourcePath -Algorithm SHA256).Hash.ToLowerInvariant()
$remainingCreatedIds = @(Get-Process wps -ErrorAction SilentlyContinue | Where-Object { $_.Id -in $createdWordIds } | ForEach-Object { $_.Id })
$completion = @{ source_sha256_before = $sourceHash; source_sha256_after = $finalHash; input_unchanged = ($finalHash -eq $sourceHash); read_completed = ($null -eq $primaryFailure); cleanup_errors = $cleanupErrors; remaining_created_word_process_ids = $remainingCreatedIds; final_stage = $stage }
Write-InspectionJson 'completion.json' $completion
$completion | ConvertTo-Json -Depth 8 -Compress
if ($finalHash -ne $sourceHash -or $null -ne $primaryFailure -or $cleanupErrors.Count -gt 0 -or $remainingCreatedIds.Count -gt 0) { throw 'Read-only inspection or cleanup did not fully pass; consult preserved diagnostics' }
