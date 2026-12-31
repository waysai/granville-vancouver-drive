param([string]$Name='Drive33',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 4 1440p Textures Upgrade (Drive33) close-up PBR verification views:
# 1: Mainland 1100 4K Heritage Brick, 4K Wet Asphalt & 4K Sidewalk Concrete
# 2: Burrard Bridge Cast Formwork Concrete + Carved Ashlar Stone Towers + Animated Bay Water + Craggy Snow-Capped Mountains (Morning 09:30)
# 3: Granville Island Corrugated Metal Public Market + Cast Concrete Bridges (Sunset 19:00)
# 4: Stanley Park Mossy Forest Floor & Textured Conifers + 4K Wet Coastal Road (Golden Hour 19:12)
$views=@(
    @{ Id=1; Tag='Mainland_4K_PBR';         Extra=@('-ExecCmds="Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='HUD ready' }
    @{ Id=2; Tag='Burrard_Ashlar_Snow_4K';  Extra=@('-StartHour=9.5',  '-ExecCmds="BugItGo -122040 -3170 2640 -4 -30 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=3; Tag='GranvilleIsl_Corrugated'; Extra=@('-Vehicle=2', '-StartHour=19.0', '-ExecCmds="BugItGo -94160 31000 -180 0 -18 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=4; Tag='StanleyPark_ForestFloor'; Extra=@('-StartHour=18.8', '-ExecCmds="BugItGo -250590 -298270 1550 -5 110 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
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
