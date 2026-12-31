#include "YaletownDriveHUD.h"
#include "YaletownWorldManager.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "Blueprint/UserWidget.h"
#include "Components/InputComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "YaletownDrivingFxComponent.h"
#include "Engine/SkyLight.h"
#include "Components/SkyLightComponent.h"
#include "Engine/GameViewportClient.h"
#include "EngineUtils.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "InputKeyEventArgs.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"

namespace
{
    const FLinearColor Ink(.009f,.022f,.036f,.90f), White(.94f,.98f,1.f), Dim(.55f,.69f,.77f);
    const FLinearColor Mint(.12f,.96f,.72f), Amber(1.f,.56f,.18f), Red(1.f,.16f,.10f);
    const TCHAR* Skies[] = {TEXT("Rainy night"),TEXT("Drizzle"),TEXT("Dusk"),TEXT("Blue hour"),TEXT("Morning")};
    const TCHAR* Presets[] = {TEXT("Low"),TEXT("Medium"),TEXT("High"),TEXT("Epic")};
    const TCHAR* Cameras[] = {TEXT("CHASE"),TEXT("HOOD"),TEXT("COCKPIT")};
}

void AYaletownDriveHUD::AttachToDistrict(AYaletownWorldManager* Manager)
{
    District = Manager;
    APlayerController* PC = GetOwningPlayerController();
    EnableInput(PC);
    auto Bind = [this](FKey Key, void (AYaletownDriveHUD::*Fn)())
    {
        auto& B = InputComponent->BindKey(Key, IE_Pressed, this, Fn);
        B.bExecuteWhenPaused = true;
        B.bConsumeInput = false;
    };
    Bind(EKeys::Escape,&AYaletownDriveHUD::TogglePause);
    Bind(EKeys::F6,&AYaletownDriveHUD::CycleWeather);
    Bind(EKeys::T,&AYaletownDriveHUD::CycleTimeMode);
    Bind(EKeys::Up,&AYaletownDriveHUD::MoveUp);
    Bind(EKeys::Down,&AYaletownDriveHUD::MoveDown);
    Bind(EKeys::Left,&AYaletownDriveHUD::Left);
    Bind(EKeys::Right,&AYaletownDriveHUD::Right);
    TArray<UUserWidget*> Widgets;
    UWidgetBlueprintLibrary::GetAllWidgetsOfClass(this, Widgets,UUserWidget::StaticClass(),true);
    for (auto* Widget:Widgets)
        if (Widget->GetClass()->GetName()==TEXT("UI_Vehicle_C"))
            Widget->SetVisibility(ESlateVisibility::Collapsed);
    if (FParse::Param(FCommandLine::Get(),TEXT("TestDash"))) TestFrame=0;
    int32 CliWeather = -1;
    if (FParse::Value(FCommandLine::Get(), TEXT("Weather="), CliWeather) && CliWeather >= 0 && CliWeather <= 4)
    {
        Weather = CliWeather;
        bCustomTimeActive = false;
        ApplyWeather();
    }
    float CliHour = -1.f;
    if (FParse::Value(FCommandLine::Get(), TEXT("StartHour="), CliHour) && CliHour >= 0.f)
    {
        TimeOfDayHours = FMath::Fmod(CliHour, 24.f);
        bCustomTimeActive = true;
        ApplyTimeOfDay(TimeOfDayHours, true);
    }
    UE_LOG(LogTemp,Display,TEXT("Drive07 HUD ready | %d lanes"),Manager->Lanes.Num());
}

void AYaletownDriveHUD::TogglePause()
{
    const bool Next = !bMenu;
    if (UGameplayStatics::SetGamePaused(this,Next))
    {
        bMenu=Next;
        UE_LOG(LogTemp,Display,TEXT("Drive07 pause=%d"),bMenu);
    }
}
void AYaletownDriveHUD::MoveUp(){if(bMenu) Selection=(Selection+6)%7;}
void AYaletownDriveHUD::MoveDown(){if(bMenu) Selection=(Selection+1)%7;}
void AYaletownDriveHUD::Left(){if(bMenu) Adjust(-1);}
void AYaletownDriveHUD::Right(){if(bMenu) Adjust(1);}
void AYaletownDriveHUD::CycleWeather(){bCustomTimeActive=false; TimeCycleMode=0; Weather=(Weather+1)%(TestFrame>=0?3:5); ApplyWeather();}
void AYaletownDriveHUD::ScrubTimeOfDay(float DeltaHours)
{
    TimeOfDayHours = FMath::Fmod(TimeOfDayHours + DeltaHours + 24.f, 24.f);
    bCustomTimeActive = true;
    TimeCycleMode = 0;
    ApplyTimeOfDay(TimeOfDayHours, true);
}

void AYaletownDriveHUD::CycleTimeMode()
{
    TimeCycleMode = (TimeCycleMode + 1) % 3;
    bCustomTimeActive = (TimeCycleMode > 0);
    if (bCustomTimeActive) ApplyTimeOfDay(TimeOfDayHours, true);
    else ApplyWeather();
}
// One complete lighting setup. Sun strength is in lux and exposure limits are camera stops (EV100), so
// daylight is far brighter than the shops, as outdoors, and the camera adapts to it.
struct FSkyLook
{
    float SunPitch, SunYaw, Sun; FLinearColor SunColor;
    float Moon; FLinearColor MoonColor;
    float Sky; FLinearColor SkyColor;
    float Fog; FLinearColor FogColor;
    float EvMin, EvMax, Bias, Bloom, Vignette, ShadowLift, Saturation;
};
static FSkyLook MixLook(const FSkyLook& A, const FSkyLook& B, float T)
{
    auto F=[T](float X,float Y){return FMath::Lerp(X,Y,T);};
    auto C=[T](const FLinearColor& X,const FLinearColor& Y){return FMath::Lerp(X,Y,T);};
    return {F(A.SunPitch,B.SunPitch),F(A.SunYaw,B.SunYaw),F(A.Sun,B.Sun),C(A.SunColor,B.SunColor),F(A.Moon,B.Moon),C(A.MoonColor,B.MoonColor),
        F(A.Sky,B.Sky),C(A.SkyColor,B.SkyColor),F(A.Fog,B.Fog),C(A.FogColor,B.FogColor),F(A.EvMin,B.EvMin),F(A.EvMax,B.EvMax),F(A.Bias,B.Bias),
        F(A.Bloom,B.Bloom),F(A.Vignette,B.Vignette),F(A.ShadowLift,B.ShadowLift),F(A.Saturation,B.Saturation)};
}
static const FLinearColor kMoonBlue(.55f,.68f,.94f);
static FSkyLook WeatherLook(int32 W, bool bExpanded)
{
    switch (W)
    {
    case 1:  return {14.f,115.f,.02f,White,.88f,kMoonBlue,1.35f,FLinearColor(.42f,.62f,.88f),.0085f,FLinearColor(.026f,.064f,.102f),.2f,4.2f,.18f,.31f,.22f,1.05f,1.f};
    case 2:  return {-3.5f,152.f,7.5f,FLinearColor(1.f,.48f,.24f),.30f,FLinearColor(.88f,.64f,.72f),1.85f,FLinearColor(.92f,.62f,.68f),.0095f,FLinearColor(.38f,.17f,.22f),.2f,4.2f,.18f,.31f,.22f,1.03f,1.f};
    case 3:  return {-.8f,115.f,1.2f,FLinearColor(.45f,.62f,1.f),.72f,kMoonBlue,2.1f,FLinearColor(.30f,.50f,.95f),.0075f,FLinearColor(.08f,.16f,.36f),.2f,4.2f,.18f,.31f,.22f,1.05f,1.f};
    case 4:  return {-33.f,-100.f,72.f,FLinearColor(1.f,.93f,.82f),0.f,White,2.5f,FLinearColor(.94f,.97f,1.f),.0042f,FLinearColor(1.15f,1.45f,1.85f),1.2f,7.4f,.02f,.18f,.12f,1.10f,1.04f};
    default: return {14.f,115.f,.02f,White,1.05f,kMoonBlue,1.45f,FLinearColor(.46f,.60f,.84f),bExpanded?.020f:.014f,FLinearColor(.032f,.048f,.082f),.2f,4.2f,.18f,.31f,.22f,1.06f,1.f};
    }
}

static FSkyClouds WeatherClouds(int32 W)
{
    using C = FLinearColor;
    switch (W)   // cover, softness, opacity, stars, haze share, air share, lit edge, shaded body, city glow, horizon haze, upper sky
    {
    case 1:  return {.80f,.42f,.92f,0.f,.85f,1.f,C(.034f,.046f,.066f),C(.014f,.021f,.034f),C(.052f,.040f,.034f),C(.040f,.050f,.066f),C(.008f,.012f,.020f)};
    case 2:  return {.56f,.34f,.88f,.03f,.55f,.12f,C(.95f,.36f,.17f),C(.12f,.075f,.11f),C(.16f,.075f,.045f),C(.62f,.30f,.20f),C(.085f,.105f,.235f)};
    case 3:  return {.54f,.30f,.85f,.55f,.50f,.15f,C(.20f,.22f,.36f),C(.040f,.060f,.13f),C(.075f,.065f,.075f),C(.085f,.13f,.24f),C(.026f,.055f,.16f)};
    case 4:  return {.46f,.30f,.90f,0.f,.60f,1.f,C(15.f,14.6f,14.f),C(6.2f,6.9f,7.9f),C::Black,C(5.2f,6.2f,7.4f),C::Black};
    default: return {.90f,.50f,.96f,0.f,.90f,1.f,C(.030f,.036f,.048f),C(.012f,.016f,.024f),C(.105f,.074f,.052f),C(.050f,.050f,.056f),C(.006f,.008f,.013f)};
    }
}

static void ApplyLook(AYaletownWorldManager* District, const FSkyLook& L, const FSkyClouds& Clouds, bool bRecapture)
{
    UWorld* World=District->GetWorld();
    if (District->DrivingFx) District->DrivingFx->SetSky(Clouds,-FRotator(L.SunPitch,L.SunYaw,0.f).Vector());
    const bool bSunCasts=L.Sun>2.f && L.SunPitch<-1.5f;
    for (TActorIterator<ADirectionalLight> It(World);It;++It)
    {
        auto* Dir=Cast<UDirectionalLightComponent>(It->GetLightComponent());
        if (!Dir) continue;
        const bool bSun=Dir->IsUsedAsAtmosphereSunLight();
        if (bSun) It->SetActorRotation(FRotator(L.SunPitch,L.SunYaw,0.f));
        Dir->SetIntensity(bSun?L.Sun:L.Moon);
        Dir->SetLightColor(bSun?L.SunColor:L.MoonColor);
        // Only one light draws shadow maps: the sun by day, the moon by night.
        Dir->SetCastShadows(bSun==bSunCasts);
        Dir->SetDynamicShadowDistanceMovableLight(bSun?16000.f:9000.f);
        Dir->SetDynamicShadowCascades(bSun?3:2);
        Dir->SetCascadeDistributionExponent(bSun?2.6f:2.2f);
        Dir->SetVisibility((bSun?L.Sun:L.Moon)>.001f);
    }
    for (TActorIterator<ASkyLight> It(World);It;++It)
    {
        if (USkyLightComponent* Sky=It->GetLightComponent())
        {
            Sky->SetIntensity(L.Sky);
            Sky->SetLightColor(L.SkyColor);
            if (bRecapture) Sky->RecaptureSky();
        }
    }
    for (TActorIterator<AExponentialHeightFog> It(World);It;++It)
    {
        if (auto* Fog=It->FindComponentByClass<UExponentialHeightFogComponent>())
        {
            Fog->SetFogDensity(L.Fog);
            Fog->SetFogCutoffDistance(1500000.f); // the sky dome carries its own haze
            Fog->SetFogInscatteringColor(L.FogColor);
        }
    }
    for (TActorIterator<APostProcessVolume> It(World);It;++It)
    {
        FPostProcessSettings& P=It->Settings;
        P.bOverride_AutoExposureMinBrightness=P.bOverride_AutoExposureMaxBrightness=P.bOverride_AutoExposureBias=true;
        P.AutoExposureMinBrightness=L.EvMin; P.AutoExposureMaxBrightness=L.EvMax; P.AutoExposureBias=L.Bias;
        P.bOverride_BloomIntensity=P.bOverride_VignetteIntensity=true;
        P.BloomIntensity=L.Bloom; P.VignetteIntensity=L.Vignette;
        P.bOverride_ColorGammaShadows=P.bOverride_ColorSaturation=true;
        P.ColorGammaShadows=FVector4(1,1,1,L.ShadowLift); P.ColorSaturation=FVector4(1,1,1,L.Saturation);
    }
}

void AYaletownDriveHUD::ApplyTimeOfDay(float Hours, bool bAllowRecapture)
{
    if (!District.IsValid()) return;
    const float H = FMath::Fmod(Hours + 24.f, 24.f);
    // Sun elevation angle: rises at 6:00, peaks at 12:30 (-54 deg), sets at 19:30
    const float DayNorm = FMath::Sin((H - 6.0f) / 13.5f * PI);
    const bool bDay = (H >= 5.6f && H <= 20.0f) && (DayNorm > -0.12f);
    const float SunElev = bDay ? FMath::Clamp(DayNorm * 56.f, -2.f, 56.f) : -14.f;
    const float SunYaw = -75.f + (H - 6.0f) / 13.5f * 225.f;
    const float DayAlpha = FMath::SmoothStep(5.f, 24.f, SunElev);
    const float DuskAlpha = FMath::SmoothStep(-3.f, 4.f, SunElev);
    // The clock runs in clear weather: no rain, damp streets at night that dry through the morning.
    District->RainFactor = 0.f;
    District->RoadWetness = FMath::Lerp(.35f, 0.f, DayAlpha);
    District->NightLightScale = FMath::Lerp(FMath::Lerp(1.f, .62f, DuskAlpha), .05f, DayAlpha);
    FSkyLook L = MixLook(MixLook(WeatherLook(0, false), WeatherLook(2, false), DuskAlpha), WeatherLook(4, false), DayAlpha);
    L.SunPitch = -SunElev; L.SunYaw = SunYaw;
    if (SunElev > 24.f) L.Sun *= 1.f + .35f * (SunElev - 24.f) / 32.f;
    FSkyClouds Night = WeatherClouds(3); // clear night: thin cloud, a few stars
    Night.Cover = .34f; Night.Stars = .16f; Night.Lit *= .35f; Night.Shade *= .30f; Night.Haze *= .35f; Night.Zenith *= .25f; Night.Glow *= .75f;
    ApplyLook(District.Get(), L, FSkyClouds::Mix(FSkyClouds::Mix(Night, WeatherClouds(2), DuskAlpha), WeatherClouds(4), DayAlpha), bAllowRecapture);
    District->SyncWeatherMaterials(true);
}

void AYaletownDriveHUD::ApplyWeather()
{
    if (!District.IsValid()) return;
    const bool Drizzle=Weather==1, Dusk=Weather==2, BlueHour=Weather==3, Morning=Weather==4;
    District->RainFactor=Weather==0?1.f:(Drizzle?.28f:(BlueHour?.15f:0.f));
    District->RoadWetness=Morning?0.f:(Dusk?.42f:(BlueHour?.62f:(Drizzle?.78f:1.f)));
    District->NightLightScale=Morning?.05f:(Dusk?.62f:(BlueHour?.88f:(Drizzle?.96f:1.f)));
    ApplyLook(District.Get(),WeatherLook(Weather,District->Lanes.Num()>44),WeatherClouds(Weather),true);
    District->SyncWeatherMaterials(true);
    Adjust(0);
    UE_LOG(LogTemp,Display,TEXT("Drive07 sky=%s wet=%.2f night=%.2f"),Skies[Weather],District->RoadWetness,District->NightLightScale);
}

void AYaletownDriveHUD::Adjust(int32 Step)
{
    auto* D=District.Get();
    if (!D) return;
    if (Step && Selection==0) {Weather=(Weather+Step+5)%5; ApplyWeather();return;}
    if (!Step || Selection==1)
    {
        D->RainFactor=FMath::Clamp(D->RainFactor+.1f*Step,0.f,1.f);
        if (Step != 0)
        {
            D->RoadWetness = FMath::Clamp(D->RainFactor > 0.02f ? FMath::Lerp(0.35f, 1.0f, D->RainFactor) : 0.0f, 0.f, 1.f);
            D->SyncWeatherMaterials(false);
        }
        D->AudioSys->RainMix=D->RainFactor;
    }
    else if (Selection==2)
        D->AudioSys->EngineMix=FMath::Clamp(D->AudioSys->EngineMix+.1f*Step,0.f,1.5f);
    else if (Selection==3)
        D->VehicleRig->ViewOffset=FMath::Clamp(D->VehicleRig->ViewOffset+5.f*Step,-15.f,20.f);
    else if (Selection==4)
    {
        Quality=FMath::Clamp(Quality+Step,0,3);
        auto* Settings=GEngine->GetGameUserSettings();
        Settings->SetOverallScalabilityLevel(Quality);
        Settings->SetResolutionScaleValueEx(75.f);
        Settings->ApplyNonResolutionSettings();
    }
    else if (Selection==5 && Step)
    {
        const int32 Cur = D->TrafficDensity < .05f ? 0 : (D->TrafficDensity < .5f ? 1 : 2);
        const int32 Next = (Cur + Step + 3) % 3;
        D->TrafficDensity = Next==0 ? 0.f : (Next==1 ? .35f : .80f);
        D->PedestrianDensity = Next==0 ? 0.f : (Next==1 ? .30f : .70f);
    }
    else if (Selection==6 && Step)
    {
        TimeCycleMode = (TimeCycleMode + Step + 3) % 3;
        bCustomTimeActive = (TimeCycleMode > 0);
        if (bCustomTimeActive) ApplyTimeOfDay(TimeOfDayHours, true); else ApplyWeather();
    }
    UE_LOG(LogTemp,Display,TEXT("Drive07 rain=%.2f mix=%.2f fov=%+.0f quality=%d"),D->RainFactor,D->AudioSys->EngineMix,D->VehicleRig->ViewOffset,Quality);
}

void AYaletownDriveHUD::Label(const FString& S,float X,float Y,float Size,FLinearColor Color,float Align)
{
    UFont* Font=GEngine->GetLargeFont();
    float W,H;
    GetTextSize(S,W,H,Font,1.f);
    const float Zoom=Scale*Size/FMath::Max(1.f,H);
    DrawText(S,Color,X*Scale-W*Zoom*Align,Y*Scale-H*Zoom*.5f,Font,Zoom);
}
void AYaletownDriveHUD::Panel(float X,float Y,float W,float H,FLinearColor Color)
{
    DrawRect(Color,X*Scale,Y*Scale,W*Scale,H*Scale);
}
void AYaletownDriveHUD::Line(FVector2D A,FVector2D B,float Width,FLinearColor Color)
{
    DrawLine(A.X*Scale,A.Y*Scale,B.X*Scale,B.Y*Scale,Color,Width*Scale);
}

void AYaletownDriveHUD::Instruments(float W,float H,APawn* Car)
{
    auto* D=District.Get();
    auto* Rig=D->VehicleRig.Get();
    auto* Auto=D->AutopilotHud.Get();
    const FVector2D Map(160,H-165);
    Panel(36,H-292,248,254,Ink);
    Panel(36,H-292,248,3,Mint);
    const FVector2D Here(Car->GetActorLocation());
    const FVector2D Forward(Car->GetActorForwardVector().GetSafeNormal2D());
    const FVector2D Side(-Forward.Y,Forward.X);
    auto Project=[&](const FVector& V)
    {
        const FVector2D Diff=FVector2D(V)-Here;
        return FVector2D(Diff|Side,-(Diff|Forward))*.006;
    };
    // Clip each projected lane segment to the map panel.
    auto Segment=[&](FVector2D A,FVector2D B,float Thickness,FLinearColor Color)
    {
        const FVector2D Delta=B-A;
        double Lo=0.,Hi=1.;
        for (int Axis=0;Axis<2;Axis++)
        {
            const double R=Axis?87.:113.;
            if(FMath::Abs(Delta[Axis])<.00001){if(FMath::Abs(A[Axis])>R)return;continue;}
            double U=(-R-A[Axis])/Delta[Axis],V=(R-A[Axis])/Delta[Axis];
            if (U>V)Swap(U,V);
            Lo=FMath::Max(Lo,U); Hi=FMath::Min(Hi,V);
            if(Lo>=Hi)return;
        }
        Line(Map+A+Delta*Lo,Map+A+Delta*Hi,Thickness,Color);
    };
    for(const auto& Lane:D->Lanes)
    {
        if(FVector::DistSquared2D(Car->GetActorLocation(),Lane.Points[0])>FMath::Square(Lane.TotalLength+25000.f))continue;
        FVector2D A=Project(Lane.Points[0]);
        for(int i=1;i<Lane.Points.Num();i++)
        {
            const FVector2D B=Project(Lane.Points[i]);
            Segment(A,B,4.f,FLinearColor(.19f,.31f,.4f));
            A=B;
        }
    }
    if(Auto->IsAutopilotActive())
    {
        const auto& Route=Auto->UsingHills()?D->HillRoute:D->LoopRoute;
        for(int i=0;i<Route.Num();++i)
            Segment(Project(Route[i].Pos),Project(Route[(i+1)%Route.Num()].Pos),3,Mint);
    }
    if (D->GpsPathPoints.Num() >= 2)
    {
        for (int32 i = 1; i < D->GpsPathPoints.Num(); ++i)
            Segment(Project(D->GpsPathPoints[i-1]), Project(D->GpsPathPoints[i]), 3.6f, Mint);
    }
    if (D->ActiveCircuitIndex > 0 && D->CircuitGates.IsValidIndex(D->NextGateIndex))
    {
        Segment(FVector2D::ZeroVector, Project(D->CircuitGates[D->NextGateIndex]), 3.5f, Amber);
    }
    for(int i=0;i<2;++i)
    {
        const FVector2D Tip=Map+FVector2D(0,-11);
        Line(Tip,Map+FVector2D(i?9:-9,8),5,Amber);
    }
    const FVector2D North(-Side.Y,Forward.Y);
    const FVector2D Compass=Map+North*76.;
    Panel(Compass.X-9,Compass.Y-9,18,18,Ink);
    Label(TEXT("N"),Compass.X,Compass.Y,14,White);
    Label(D->CurrentStreetLabel.ToUpper(),160,H-60,21,White);
    Label(Auto->IsAutopilotActive()?(Auto->UsingHills()?TEXT("CRUISE   /   HILLS"):TEXT("CRUISE   /   LOOP")):(D->Lanes.Num()>44?TEXT("VANCOUVER"):TEXT("YALETOWN")),160,H-271,16,Mint);
    const FVector2D Center(W-158,H-154);
    const float Rpm=Rig->GetSmoothedRpm();
    const int Gear=Rig->GetCurrentGear();
    Panel(W-286,H-292,250,254,Ink);
    Panel(W-286,H-292,250,3,Amber);
    for(int i=0;i<=60;i++)
    {
        const double T=FMath::DegreesToRadians(142.+i*4.3);
        const FVector2D Dir(FMath::Cos(T),FMath::Sin(T));
        Line(Center+Dir*(i%8?93.:87.),Center+Dir*102.,4.5f,
            i*125<=Rpm?(i>=52?Red:Mint):FLinearColor(.12f,.2f,.26f));
    }
    // Seven-segment digits keep the speed legible at any viewport scale.
    constexpr uint8 Masks[]={0x3f,0x06,0x5b,0x4f,0x66,0x6d,0x7d,0x07,0x7f,0x6f};
    const FString Speed=FString::FromInt(FMath::RoundToInt(FMath::Abs(Rig->GetSpeedKmh())));
    for(int32 i=0;i<Speed.Len();++i)
    {
        const uint8 Bits=Masks[Speed[i]-'0'];
        const float X=Center.X-14.5f+36.f*(i-(Speed.Len()-1)*.5f), Y=Center.Y-35;
        if(Bits&1) Panel(X+2,Y,25,5,White);
        if(Bits&2) Panel(X+24,Y+3,5,20,White);
        if(Bits&4) Panel(X+24,Y+25,5,20,White);
        if(Bits&8) Panel(X+2,Y+43,25,5,White);
        if(Bits&16) Panel(X,Y+25,5,20,White);
        if(Bits&32) Panel(X,Y+3,5,20,White);
        if(Bits&64) Panel(X+2,Y+21.5f,25,5,White);
    }
    Label(TEXT("KM/H"),Center.X,Center.Y+32,16,Dim);
    Label(FString::Printf(TEXT("%d RPM"),FMath::RoundToInt(Rpm/50)*50),Center.X,Center.Y+64,18,White);
    Label(Gear<0?FString(TEXT("R")):Gear?FString::FromInt(Gear):FString(TEXT("N")),Center.X,Center.Y-62,25,Amber);
    const int32 Hr = FMath::FloorToInt(TimeOfDayHours) % 24;
    const int32 Mn = FMath::FloorToInt(FMath::Frac(TimeOfDayHours) * 60.f);
    const FString SkyTag = bCustomTimeActive ? FString::Printf(TEXT("%02d:%02d"), Hr, Mn) : FString(Skies[Weather]);
    Label(FString::Printf(TEXT("%s   /   %s"),Cameras[Rig->GetCameraMode()],D->AudioSys->IsMuted()?TEXT("MUTED"):*SkyTag),Center.X,H-60,16,Dim);
    if(D->EventToastTimer>0.f && !D->EventToastText.IsEmpty())
    {
        Panel(W/2-255,42,510,45,Ink); Panel(W/2-255,42,510,3,Amber);
        Label(D->EventToastText,W/2,64,21,Amber);
    }
    else if(D->ActiveCircuitIndex>0 && D->CircuitGates.IsValidIndex(D->NextGateIndex))
    {
        const float GateDist = FVector::Dist2D(Car->GetActorLocation(), D->CircuitGates[D->NextGateIndex]) / 100.f;
        Panel(W/2-245,42,490,44,Ink); Panel(W/2-245,42,490,3,Mint);
        Label(FString::Printf(TEXT("%s  |  GATE %d/%d  |  %.1fs  (%.0fm)"), *D->ActiveCircuitName, D->NextGateIndex+1, D->CircuitGates.Num(), D->CircuitTimerSec, GateDist), W/2, 64, 19, Mint);
    }
    else if(Auto->StreetToast()>0.f)
    {
        Panel(W/2-160,42,320,43,Ink);
        Label(TEXT("Entering ")+D->CurrentStreetLabel,W/2,63,22,Mint);
    }
    else if(D->GpsTargetIndex>0)
    {
        Panel(W/2-210,42,420,43,Ink);
        Label(FString::Printf(TEXT("GPS  %s   |   %.0f m"),*D->GpsTargetName,D->GpsRemainM),W/2,63,21,Mint);
    }
    if(Rig->GetDriftDisplayTimer()>0.f && Rig->GetDriftScore()>=15.f)
    {
        Panel(W-286,H-342,250,42,Ink); Panel(W-286,H-342,250,3,Amber);
        Label(FString::Printf(TEXT("DRIFT  %.0f DEG  |  +%d"), Rig->GetDriftAngleDeg(), FMath::RoundToInt(Rig->GetDriftScore())), W-161, H-321, 18, Amber);
    }
    Label(TEXT("F1   Controls      ESC   Settings"),W/2,H-42,17,White);
}

void AYaletownDriveHUD::Menu(float W,float H)
{
    auto* D=District.Get();
    const float X=W*.5f, Y=H*.5f;
    Panel(0,0,W,H,FLinearColor(.005f,.012f,.022f,.54f));
    Panel(X-304,Y-257,608,514,Ink);
    Panel(X-304,Y-257,608,4,Mint);
    Label(TEXT("GRANVILLE    /    VANCOUVER DRIVE"),X-258,Y-211,17,Mint,0);
    Label(bMenu?TEXT("Drive paused"):TEXT("Controls"),X-258,Y-160,42,White,0);
    if(bMenu)
    {
        const TCHAR* Rows[]={TEXT("Weather"),TEXT("Rain intensity"),TEXT("Engine volume"),TEXT("Camera FOV offset"),TEXT("Graphics preset"),TEXT("Street life"),TEXT("Time cycle")};
        const TCHAR* LifeVal = D->TrafficDensity < .05f ? TEXT("Off") : (D->TrafficDensity < .5f ? TEXT("Light night") : TEXT("Busy evening"));
        const TCHAR* TimeVals[]={TEXT("Locked"),TEXT("Slow 24h"),TEXT("Timelapse")};
        FString Values[]={Skies[Weather],FString::Printf(TEXT("%.0f%%"),100*D->RainFactor),
            FString::Printf(TEXT("%.0f%%"),100*D->AudioSys->EngineMix),
            FString::Printf(TEXT("%+.0f degrees"),D->VehicleRig->ViewOffset),Presets[Quality],LifeVal,TimeVals[TimeCycleMode]};
        for(int i=0;i<7;i++)
        {
            const float T=Y-108+i*42;
            if(i==Selection){ Panel(X-274,T-23,548,46,FLinearColor(.025f,.14f,.16f));Panel(X-274,T-23,4,46,Mint); }
            Label(Rows[i],X-251,T,23,White,0);
            Label(i==Selection?TEXT("<   ")+Values[i]+TEXT("   >"):Values[i],X+249,T,22,i==Selection?Mint:Dim,1);
        }
        Label(TEXT("Up / Down   Select       Left / Right   Adjust       Esc   Resume"),X,Y+209,18,Dim);
    }
    else
    {
        const TCHAR* Rows[]={TEXT("WASD   Drive   Space   Handbrake   R   Reset   C   Camera"),
        TEXT("P   Paint   H   Handling   V   Garage   L   Lights"),TEXT("N   GPS   G   Circuits   T   24h Sky   F6   Weather"),
        TEXT("F9   Photo Drone   F7   Travel   F8   Cruise   F   Horn   M   Mute"),TEXT("Q / E   Signals   [ ] Traffic   - = Peds   ESC   Settings")};
        for(int i=0;i<5;i++)Label(Rows[i],X-257,Y-86+i*48,21,White,0);
        Label(FString::Printf(TEXT("Landmarks %d/20   |   Z/X Shift (B Auto)   |   F9+F12 Photo   |   %.0f FPS"),D->DiscoveredLandmarks.Num(),1000/FMath::Max(1.f,D->SmoothedFrameMs)),X,Y+202,18,Mint);
    }
}

void AYaletownDriveHUD::DrawHUD()
{
    Super::DrawHUD();
    if(!Canvas || !District.IsValid())return;
    APawn* Car=GetOwningPlayerController()->GetPawn();
    if(!Car)return;
    Scale=FMath::Max(.1f,FMath::Min(Canvas->SizeX/1920.f,Canvas->SizeY/1080.f));
    const float W=Canvas->SizeX/Scale,H=Canvas->SizeY/Scale;
    if (TimeCycleMode > 0 && !bMenu)
    {
        const float Dt = FMath::Clamp(GetWorld()->GetDeltaSeconds(), 0.f, 0.1f);
        const float Rate = (TimeCycleMode == 2) ? 1.4f : 0.18f;
        TimeOfDayHours = FMath::Fmod(TimeOfDayHours + Dt * Rate, 24.f);
        TodRecaptureAccum += Dt;
        const bool bRecap = TodRecaptureAccum >= 2.5f;
        if (bRecap) TodRecaptureAccum = 0.f;
        ApplyTimeOfDay(TimeOfDayHours, bRecap);
    }
    if(District->bShowOverlay)Instruments(W,H,Car);
    if(bMenu||District->AutopilotHud->ShowingHelp())Menu(W,H);
    if(TestFrame>=0)RunInputTest();
}

void AYaletownDriveHUD::RunInputTest()
{
    // Packaged smoke check through the controller's normal input path.
    const FKey Keys[]={EKeys::Escape,EKeys::Right,EKeys::Down,EKeys::Right,
        EKeys::Down,EKeys::Left,EKeys::Down,EKeys::Right,EKeys::Down,EKeys::Left,EKeys::Right,EKeys::Escape,
        EKeys::F6,EKeys::F1,EKeys::F1,EKeys::F6,EKeys::F3,EKeys::F3,EKeys::F8};
    const int32 Index=TestFrame/10-2;
    if(Index>=0 && Index<UE_ARRAY_COUNT(Keys) && TestFrame%10<2)
    {
        auto* PC=GetOwningPlayerController();
        PC->InputKey(FInputKeyEventArgs(PC->GetWorld()->GetGameViewport()->Viewport,
            FInputDeviceId::CreateFromInternalId(0),Keys[Index],TestFrame%10?IE_Released:IE_Pressed,FPlatformTime::Cycles64()));
    }
    if(TestFrame==156 || TestFrame==186)
    {
        UE_LOG(LogTemp,Display,TEXT("Drive07 frame=%d overlay=%d help=%d"),
            TestFrame,District->bShowOverlay,District->AutopilotHud->ShowingHelp());
    }
    if (TestFrame==216)
    {
        UE_LOG(LogTemp,Display,TEXT("Drive07 test end | paused=%d overlay=%d auto=%d help=%d"),
            bMenu,District->bShowOverlay,District->AutopilotHud->IsAutopilotActive(),District->AutopilotHud->ShowingHelp());
    }
    ++TestFrame;
}

