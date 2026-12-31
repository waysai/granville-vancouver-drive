param([string]$Name='Drive42',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 5 matched 1440p Phase 2 + 3A verification views:
# 1: Robson St Morning (-Weather=4 — dry asphalt, balanced daytime storefront & sign luminance, zero washout!)
# 2: Burrard Street Bridge Morning (-Weather=4 — smooth Coast Mountains w/ alpine snowline, dry road, sleek cobra lamps!)
# 3: Lions Gate Bridge Crest Morning (-Weather=4 — clean sky above bridge, sleek 0.55 m necklace globes, zero deck overlap!)
# 4: Water St Gastown Morning (-Weather=4 — dry heritage brick, refined Victorian lanterns, balanced daylight shops!)
# 5: Mainland St Rainy Night (-Weather=0 — iconic wet reflections & warm/cool night contrast 100% preserved!)
$views=@(
    @{ Id=1; Tag='Robson_Morning';      Extra=@('-Weather=4','-ExecCmds="BugItGo -12078 -104735 2510 0 -135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=2; Tag='Burrard_Morning';     Extra=@('-Weather=4','-ExecCmds="BugItGo -122040 -3170 2640 0 -115 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=3; Tag='LionsGate_Morning';   Extra=@('-Weather=4','-ExecCmds="BugItGo -116360 -455590 6620 0 -80 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=4; Tag='WaterSt_Morning';     Extra=@('-Weather=4','-ExecCmds="BugItGo 89500 -106400 720 0 135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=5; Tag='Mainland_NightCtrl';  Extra=@('-Weather=0','-ExecCmds="Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='YaletownVehicleRigComponent:' }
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
