param([string]$Name='Drive27',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 3 1440p Phase 6 (Drive27) Garage & Showcase verification views:
# 1: JDM Twin-Turbo Coupe (-Vehicle=1) on Burrard Bridge at Golden Hour (-StartHour=19.2)
# 2: PNW Electric Touring SUV (-Vehicle=2) on Stanley Park Second Beach coastal curve
# 3: Flagship German Sports Sedan on Mainland 1100 heritage brick with active Checkpoint Gate (-TestEvent)
$views=@(
    @{ Id=1; Tag='JdmCoupe_Burrard_Sunset'; Extra=@('-Vehicle=1', '-StartHour=19.2', '-ExecCmds="BugItGo -122040 -3170 2640 -4 -30 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=2; Tag='EvSuv_StanleyPark';       Extra=@('-Vehicle=2', '-ExecCmds="BugItGo -250590 -298270 1550 -5 110 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=3; Tag='Sedan_Mainland_Gate';     Extra=@('-TestEvent', '-ExecCmds="Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='EVENT_TEST' }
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
