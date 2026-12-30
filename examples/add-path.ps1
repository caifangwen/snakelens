$folder=Split-Path $PSScriptRoot -Parent
$old=[Environment]::GetEnvironmentVariable('Path','User')
if (($old -split ';') -notcontains $folder) {
 [Environment]::SetEnvironmentVariable('Path',($old.TrimEnd(';')+';'+$folder),'User')
}
