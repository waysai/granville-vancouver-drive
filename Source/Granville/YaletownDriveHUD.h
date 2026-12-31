#pragma once
#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "YaletownDriveHUD.generated.h"

class AYaletownWorldManager;

UCLASS()
class GRANVILLE_API AYaletownDriveHUD : public AHUD
{
    GENERATED_BODY()
public:
    void AttachToDistrict(AYaletownWorldManager* Manager);
    virtual void DrawHUD() override;
    void ScrubTimeOfDay(float DeltaHours);
private:
    TWeakObjectPtr<AYaletownWorldManager> District;
    bool bMenu = false;
    int32 Selection = 0;
    int32 Weather = 0;
    int32 TimeCycleMode = 0;
    float TimeOfDayHours = 22.5f;
    float TodRecaptureAccum = 0.f;
    bool bCustomTimeActive = false;
    int32 Quality = 2;
    int32 TestFrame = -1;
    float Scale = 1.f;
    void TogglePause();
    void CycleWeather();
    void CycleTimeMode();
    void ApplyWeather();
    void ApplyTimeOfDay(float Hours, bool bAllowRecapture);
    void MoveUp();
    void MoveDown();
    void Left();
    void Right();
    void Adjust(int32 Step);
    void Menu(float W, float H);
    void Instruments(float W, float H, APawn* Car);
    void Label(const FString& S, float X, float Y, float Size, FLinearColor Color, float Align=.5f);
    void Panel(float X,float Y,float W,float H,FLinearColor Color);
    void Line(FVector2D A,FVector2D B,float Width,FLinearColor Color);
    void RunInputTest();
};
