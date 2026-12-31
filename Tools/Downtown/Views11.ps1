param([string]$Name='Drive11',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 5 1440p visual verification views for Drive11:
# 1: Mainland 1100 heritage brick + fixed 1144 MAINLAND plaque + mist halos (built-in MainlandView=1)
# 2: Hamilton 1100/1000 expanded heritage brick + dock lighting + wet reflections
# 3: Robson / Granville parallax interior rooms + Vancouverism glass balconies + trolleybus wires + mist halos
# 4: Pacific Blvd / False Creek waterfront (Cambie Bridge, BC Place Northern Lights, Rogers Arena, Science World dome, water reflections)
# 5: Beach Cres / Pacific St waterfront (Vancouver House twisting tower, Granville Bridge, False Creek)
$views=@(
    @{ Id=1; Tag='Mainland1100';          Extra=@('-MainlandView=1');                                                                                        Verify='Mainland inspection view 1' }
    @{ Id=2; Tag='Hamilton_BCPlace';      Extra=@('-ExecCmds="BugItGo -200 -8200 250 4 -38 0, Input.+key Space, FOV 88, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=3; Tag='Robson_Granville';      Extra=@('-ExecCmds="BugItGo 7500 -66400 2050 10 -45.3 0, Input.+key Space, FOV 88, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=4; Tag='FalseCreek_Waterfront'; Extra=@('-ExecCmds="BugItGo 45310 5736 -330 6 -22 0, Input.+key Space, FOV 96, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=5; Tag='VancouverHouse_Bridge'; Extra=@('-ExecCmds="BugItGo -45043 15304 350 12 -138 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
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
