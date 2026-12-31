$folder=Split-Path $PSScriptRoot -Parent
$folder=Join-Path $folder 'bin'
$old=[Environment]::GetEnvironmentVariable('Path','User')
if (($old -split ';') -notcontains $folder) {
 [Environment]::SetEnvironmentVariable('Path',($old.TrimEnd(';')+';'+$folder),'User')
}
