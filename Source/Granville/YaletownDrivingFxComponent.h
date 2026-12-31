#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "YaletownDrivingFxComponent.generated.h"

class APawn;
class APlayerController;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UStaticMeshComponent;
class UYaletownVehicleRigComponent;
class UPrimitiveComponent;

// Cloud and haze settings for the sky dome. Colours are brightness in the same units as the sun.
struct FSkyClouds
{
	float Cover = .5f, Soft = .3f, Opacity = .9f, Stars = 0.f, HazeMix = .5f, AtmosMix = 1.f;
	FLinearColor Lit = FLinearColor::White, Shade = FLinearColor::Gray, Glow = FLinearColor::Black, Haze = FLinearColor::Gray, Zenith = FLinearColor::Black;
	static FSkyClouds Mix(const FSkyClouds& A, const FSkyClouds& B, float T);
};

// Sky dome, tyre smoke, skid marks, road spray and rain. Everything here is drawing only; it never touches the driving.
UCLASS(ClassGroup = (Yaletown))
class GRANVILLE_API UYaletownDrivingFxComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UYaletownDrivingFxComponent();
	void Setup();
	void SetSky(const FSkyClouds& Clouds, const FVector& SunDirection);
	void UpdateFx(float DeltaTime, APlayerController* PC, APawn* Car, UYaletownVehicleRigComponent* Rig, float Wetness, float Rain);
	// Speed lost in the hardest hit since the last call, km/h. 0 when nothing was hit.
	float ConsumeCrash() { const float K = PendingCrash; PendingCrash = 0.f; return K; }

private:
	struct FPuff { FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector; float Age = 1.f, Life = 1.f, Size = 0.f, Alpha = 0.f, Roll = 0.f; };
	enum { NumSmoke = 56, NumSpray = 60, NumSkid = 640, NumRain = 460, NumSparks = 170, NumGlass = 130 };
	struct FBit { FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector; float Age = 1.f, Life = 1.f, Size = 0.f, Spin = 0.f; };

	UInstancedStaticMeshComponent* MakePool(const TCHAR* Name, UStaticMesh* Mesh, const TCHAR* Material, int32 Count, int32 DataFloats);
	void Emit(TArray<FPuff>& Pool, int32& Next, const FVector& Pos, const FVector& Vel, float Life, float Size, float Alpha);
	void DrawPuffs(TArray<FPuff>& Pool, UInstancedStaticMeshComponent* ISM, float DeltaTime, const FVector& Eye, float Grow, float Rise, float Drag);
	void UpdateSkids(const UYaletownVehicleRigComponent* Rig, float Slip, float Wetness);
	void UpdateRain(float DeltaTime, const FVector& Eye, const FVector& CarVel, float Rain);

	void UpdateCrash(float DeltaTime, APlayerController* PC, APawn* Car, UYaletownVehicleRigComponent* Rig);
	void Throw(TArray<FBit>& Pool, int32& Next, const FVector& Pos, const FVector& Vel, float Life, float Size);
	void DrawBits(TArray<FBit>& Pool, UInstancedStaticMeshComponent* ISM, float DeltaTime, bool bGlass, const FVector& Eye);
	void CrashTest(float DeltaTime, APawn* Car);

	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> SkyDome;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SkyMat;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> SmokeISM;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> SprayISM;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> SkidISM;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> RainISM;

	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> SparkISM;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> GlassISM;

	TArray<FBit> Sparks, Glass;
	int32 NextSpark = 0, NextGlass = 0;
	FVector LastVel = FVector::ZeroVector, LastPos = FVector::ZeroVector;
	bool bHaveLast = false;
	float PendingCrash = 0.f, BitFloor = -1.e6f;
	TArray<FPuff> Smoke, Spray;
	TArray<FVector> Drops;
	TArray<FTransform> Xf;
	int32 NextSmoke = 0, NextSpray = 0, NextSkid = 0;
	float SmokeDebt = 0.f, SprayDebt = 0.f;
	FVector LastSkid[2] = { FVector::ZeroVector, FVector::ZeroVector };
	bool bSkidding[2] = { false, false };
	FRandomStream Rng{ 4949 };
};
