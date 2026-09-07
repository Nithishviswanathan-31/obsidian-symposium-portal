# Starts the official emulator for one isolated project, runs real tests, then the
# Firebase CLI stops its own processes. No source or collection cleanup commands.
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$pythonPath = Join-Path $projectRoot '.local/phase0-venv/Scripts/python.exe'
$firebasePath = Join-Path $projectRoot '.local/firebase-tools/node_modules/.bin/firebase.cmd'
$projectJdk = Join-Path $projectRoot 'work/jdk21/jdk-21.0.12.1+1'
if (Test-Path -LiteralPath (Join-Path $projectJdk 'bin/java.exe')) {
    # Keep emulator Java selection scoped to this process; never change the
    # machine-wide Java installation.
    [Environment]::SetEnvironmentVariable('JAVA_HOME', $projectJdk, 'Process')
    $env:JAVA_HOME = $projectJdk
    $env:Path = (Join-Path $projectJdk 'bin') + ';' + $env:Path
}
if (-not (Test-Path -LiteralPath $pythonPath) -or -not (Test-Path -LiteralPath $firebasePath)) {
    throw 'Install the project-local Python environment and Firebase CLI as documented first.'
}
$testProject = 'demo-obsidian-test-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$variables = @{
    'OBSIDIAN_TEST_PROJECT_ID' = $testProject
    'OBSIDIAN_TEST_EMULATOR_HOST' = '127.0.0.1:8080'
    'FIREBASE_EMULATORS_PATH' = (Join-Path $projectRoot '.local/firebase-emulators')
    'XDG_CONFIG_HOME' = (Join-Path $projectRoot '.local/firebase-config')
    'TEMP' = (Join-Path $projectRoot '.local/tmp')
    'TMP' = (Join-Path $projectRoot '.local/tmp')
    'CI' = 'true'
    'APP_ENV' = 'test'
    'FIREBASE_PROJECT_ID' = $testProject
    'FIRESTORE_EMULATOR_HOST' = '127.0.0.1:8080'
}
$originalValues = @{}
Push-Location $projectRoot
try {
    foreach ($name in $variables.Keys) {
        $originalValues[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $variables[$name], 'Process')
    }
    New-Item -ItemType Directory -Force -Path $variables['TEMP'] | Out-Null
    $testCommand = '"' + $pythonPath + '" -m pytest backend/tests -c backend/pyproject.toml -m emulator -p no:cacheprovider'
    & $firebasePath emulators:exec --only firestore --project $testProject $testCommand
    $testExitCode = $LASTEXITCODE
} finally {
    # On Windows Java may outlive the CLI's SIGINT. Stop only this run's emulator,
    # identified by BOTH the exact local JAR path and unique test-project argument.
    $emulatorJar = Join-Path $projectRoot '.local\firebase-emulators\cloud-firestore-emulator-v1.22.0.jar'
    $projectArgument = '--project_id\s+' + [regex]::Escape($testProject) + '(\s|$)'
    $ownedProcesses = @()
    try {
        $ownedProcesses = @(Get-CimInstance Win32_Process -Filter "Name = 'java.exe'" -ErrorAction Stop | Where-Object {
            $_.CommandLine -and $_.CommandLine.Contains($emulatorJar) -and $_.CommandLine -match $projectArgument
        })
    } catch {
        # WMI process inspection is unavailable in some restricted runners;
        # firebase emulators:exec still owns normal shutdown in that case.
    }
    foreach ($ownedProcess in $ownedProcesses) {
        Stop-Process -Id $ownedProcess.ProcessId -Force -ErrorAction SilentlyContinue
    }
    foreach ($name in $originalValues.Keys) {
        [Environment]::SetEnvironmentVariable($name, $originalValues[$name], 'Process')
    }
    Pop-Location
}
exit $testExitCode
