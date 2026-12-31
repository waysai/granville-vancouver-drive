param([string]$Name='Drive34',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 2 1440p Phase 1 Hero Corridor close-up verification views:
# 1: Gastown Water St (3D Victorian 4K Brick & Sandstone Pilasters, Recessed Warm Interiors, Hanging Blades & String Lights)
# 2: Granville Entertainment Core (3D Neon Marquee Canopies, Vertical Neon Blade Signs & Glowing Club/Cinema Bays)
$views=@(
    @{ Id=1; Tag='Gastown_HeroCorridor';   Extra=@('-ExecCmds="BugItGo 105861 -106464 -226 0 -165 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=2; Tag='Granville_HeroCorridor'; Extra=@('-ExecCmds="BugItGo -6212 -52528 1904 0 135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
)

foreach($v in $views){
    if($OnlyView -gt 0 -and $v.Id -ne $OnlyView){continue}
    $id=$v.Id
    $tag=$v.Tag
    $log="$root/Saved/$Name-View$id-$tag.log"
    $start=Get-Date
    $argsUE=@(
        '-unattended','-NoSplash','-NoSound','-RenderOffscreen','-windowed',
        "-ResX=$ResX","-ResY=$ResY",'-benchmark','-fps=30','-benchmarkseconds=2.0','-dumpmovie',
        "-abslog=`"$log`""
    ) + $v.Extra
    $p=Start-Process "$game/Binaries/Win64/Granville.exe" -ArgumentList $argsUE -WindowStyle Hidden -Wait -PassThru
    if($p.ExitCode -ne 0){throw "Failed view $id ($tag): exit $($p.ExitCode), see $log"}
    if(!(Select-String -Path $log -SimpleMatch -Pattern $v.Verify -Quiet)){throw "View $id ($tag) missing expected log marker '$($v.Verify)', see $log"}
    $pic=Get-ChildItem "$game/Saved/Screenshots/Windows/*.png" | Where-Object LastWriteTime -ge $start | Sort-Object Name | Select-Object -Last 1
    if(!$pic){throw "No screenshot captured for view $id ($tag)"}
    $dst="$prev/$Name-View$id-$tag.png"
    Copy-Item $pic.FullName $dst -Force
    Write-Output "View $id ($tag) -> $dst"
}
