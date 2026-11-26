# Loads the Windows DPAPI encrypted vault into Process-level environment variables (never echoed).
$vaultPath = Join-Path $env:USERPROFILE ".agents-secrets\bg_vault.clixml"
if (Test-Path $vaultPath) {
    $v = Import-Clixml -Path $vaultPath
    if ($v.BG_MT5_LOGIN)         { $env:BG_MT5_LOGIN = $v.BG_MT5_LOGIN }
    if ($v.BG_MT5_SERVER)        { $env:BG_MT5_SERVER = $v.BG_MT5_SERVER }
    if ($v.BG_MT5_TERMINAL_PATH) { $env:BG_MT5_TERMINAL_PATH = $v.BG_MT5_TERMINAL_PATH }
    if ($v.BG_MT5_PORTABLE)      { $env:BG_MT5_PORTABLE = $v.BG_MT5_PORTABLE }
    if ($v.BG_MT5_PASSWORD_SEC) {
        $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($v.BG_MT5_PASSWORD_SEC)
        try {
            $env:BG_MT5_PASSWORD = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
        } finally {
            [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
        }
    }
}
