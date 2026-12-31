#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "YaletownVehicleRigComponent.generated.h"

class APawn;
class APlayerController;
class UCameraComponent;
class USpotLightComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMesh;
class USpringArmComponent;
class UStaticMeshComponent;
class UChaosWheeledVehicleMovementComponent;

UCLASS(ClassGroup = (Yaletown), meta = (BlueprintSpawnableComponent))
class GRANVILLE_API UYaletownVehicleRigComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UYaletownVehicleRigComponent();

	float ViewOffset = 0.f;
	float LampNightScale = 1.f; // 1 at night, about 0 in daylight
	void SetupForPawn(APawn* PlayerPawn);
	void TickRig(float DeltaTime, APlayerController* PC, APawn* PlayerPawn, bool bAutoLoopActive, float AutoSteer);
	void ToggleHeadlights();
	void CycleCameraMode(APawn* PlayerPawn);
	void CyclePaint();
	int32 GetPaintIndex() const { return PaintIndex; }
	void CycleHandlingMode(APawn* PlayerPawn);
	void CycleVehicleModel(APawn* PlayerPawn);
	const TCHAR* GetVehicleModelName() const;
	int32 GetVehicleModelIndex() const { return VehicleModelIndex; } // how it drives and sounds, 0-2
	int32 GetVehicleLookIndex() const { return LookIndex; }          // which car is drawn, 0-5
	void ShiftManualGear(APawn* PlayerPawn, int32 DeltaGear);
	void ToggleManualTransmission(APawn* PlayerPawn);
	bool IsManualTransmission() const { return bManualTransmission; }
	void SetRainIntensity(float InRain);
	int32 GetHandlingMode() const { return HandlingMode; }
	const TCHAR* GetHandlingModeName() const;
	float GetDriftAngleDeg() const { return DriftAngleDeg; }
	float GetDriftScore() const { return CurrentDriftScore; }
	float GetDriftDisplayTimer() const { return DriftDisplayTimer; }
	void ResetCameraOffsets();

	float GetSmoothedRpm() const { return SmoothedRpm; }
	float GetSmoothedThrottle() const { return SmoothedThrottle; }
	int32 GetCurrentGear() const { return CurrentGear; }
	float GetSpeedKmh() const { return SpeedKmh; }
	float GetLateralSlipCmS() const { return LateralSlipCmS; }
	bool ConsumeGearShifted();
	int32 GetCameraMode() const { return CameraMode; }
	// 0 = tyres gripping, 1 = rear tyres fully sliding or spinning. For smoke and marks only.
	float GetTyreSlip() const;
	// Shakes the view after a hit. LostKmh is the speed lost, LocalDir points to what was hit.
	void AddCameraJolt(float LostKmh, const FVector& LocalDir);
	bool GetRearContact(int32 Side, FVector& OutPoint, FVector& OutUp) const;

private:
	void ApplyCameraMode(bool bSwitchActiveCamera);
	void UpdateCameraOrbit(float DeltaTime, APlayerController* PC, APawn* PlayerPawn);
	void UpdateDrivingDynamics(float DeltaTime, APlayerController* PC, APawn* PlayerPawn, bool bAutoLoopActive);
	void UpdateTelemetryAndLights(float DeltaTime, APlayerController* PC, APawn* PlayerPawn, bool bAutoLoopActive, float AutoSteer);
	void UpdateRumble(float DeltaTime, APlayerController* PC, const FVector& Vel);

	TWeakObjectPtr<APawn> ConfiguredPawn;

	UPROPERTY(Transient)
	TObjectPtr<USpotLightComponent> PlayerHeadlightL;

	UPROPERTY(Transient)
	TObjectPtr<USpotLightComponent> PlayerHeadlightR;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SedanBodyComp;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> HeroWheelComps[4];

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> HeroDefaultPaintMat;

	bool bUsingHeroGlbRig = false;

	// Inner tail, left tail, right tail, left mirror, right mirror, left front strip, right front strip, front centre, main beam
	static constexpr int32 NumLamps = 9;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> LampMids[9];
	FLinearColor LampNow[9];
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> GlassMid;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> ContactShadowComp;

	UPROPERTY(Transient)
	TObjectPtr<USpotLightComponent> TailGlowLight;

	bool bHeroGrounded = true;
	void BindHeroLamps();
	void UpdateHeroLamps(float DeltaTime, bool bBraking, bool bReversing, int32 Turn, bool bBlinkOn);

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SedanGlassComp;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SedanTrimComp;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> WiperLComp;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> WiperRComp;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SedanSteerWheelComp;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SedanDashGlowComp;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SedanBrakeGlowComp;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SedanHeadLightComp;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SedanBrakeLightComp;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SedanReverseLightComp;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SedanTurnLComp;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SedanTurnRComp;

	UPROPERTY(Transient)
	TObjectPtr<USpringArmComponent> PlayerChaseArm;

	UPROPERTY(Transient)
	TObjectPtr<USpringArmComponent> PlayerFrontArm;

	UPROPERTY(Transient)
	TObjectPtr<UCameraComponent> BackCamera;

	UPROPERTY(Transient)
	TObjectPtr<UCameraComponent> FrontCamera;

	bool bHeadlightsOn = true;
	int32 CameraMode = 0; // 0 = Forza Chase, 1 = Low Wet-Hood Cam, 2 = Cockpit Dash Cam

	float SmoothedRpm = 900.0f;
	float SmoothedThrottle = 0.1f;
	int32 CurrentGear = 1;
	bool bHasInitialGear = false;
	bool bGearShifted = false;
	float GearShiftCooldown = 0.0f;
	float SpeedKmh = 0.0f;
	float LateralSlipCmS = 0.0f;
	float SmoothedSteer = 0.0f;
	float SpeedFovBoost = 0.0f;
	float JoltAmp = 0.0f, JoltTime = 0.0f;
	FVector JoltDir = FVector::ZeroVector;
	FRotator JoltBase[2];
	bool bJolting = false;
	void UpdateCameraJolt(float DeltaTime);
	float PrevRawThrottle = 0.0f;
	int32 PaintIndex = 0;
	int32 HandlingMode = 3; // 0=Touring, 1=Sport, 2=Drift, 3=Muscle (default)
	// Autopilot, benchmarks and unattended checks keep the Sport baseline so their results stay comparable.
	bool bAutoHandling = false;
	bool bSlideTest = false;
	int32 SlideStage = -1;
	float SlideTime = 0.f;
	bool bSlideCue = false;
	bool bSlideCaught = false;
	float PowerBreak = 0.f;
	float HandBreak = 0.f;
	FVector2D BodyLean = FVector2D::ZeroVector; // visible roll, pitch in degrees
	FVector2D BodyLeanRate = FVector2D::ZeroVector;
	FVector LeanPrevVel = FVector::ZeroVector;
	FVector LeanAccel = FVector::ZeroVector;
	float ThrottleStab = 0.f;
	float LastMuscleThrottle = 0.f;
	bool bSlideArmed = false;
	float LaunchBite = 0.f;
	float ShiftPull = 0.f;
	float AppliedPunch = 1.f;
	float AppliedFrontScale = 1.f;
	float StockThrottleRise = 0.f;
	float AppliedRearScale = 1.f;
	int32 GetActiveMode() const;
	void UpdateMuscleDynamics(float DeltaTime, UChaosWheeledVehicleMovementComponent* VMC, APawn* PlayerPawn, bool bHandbrake);
	void UpdateBodyLean(float DeltaTime, const FVector& Vel, const FVector& Fwd, const FVector& Right);
	void UpdateSlideTest(float DeltaTime, UChaosWheeledVehicleMovementComponent* VMC, APawn* PlayerPawn);
	int32 VehicleModelIndex = 0; // 0=German Sedan, 1=JDM Coupe, 2=PNW EV SUV
	// The drawn car. 0-2 are the three above. Maps 57 and up add 3=muscle coupe, 4=sport sedan, 5=performance SUV,
	// which borrow the physics and sound of one of the first three through VehicleModelIndex.
	int32 LookIndex = 0;
	int32 DuetPaint[3] = { 0, 0, 0 };
	bool bDuetHeroShown = false;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> HeroDiscComps[4];
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> HeroCaliperComps[4];
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> DuetHeroMids;
	bool HasLook(int32 Look) const;
	bool ApplyDuetHero(int32 Look);
	void HideDuetHero();
	void BindDuetHeroPart(UStaticMeshComponent* Comp, const FLinearColor& Tint, TMap<UMaterialInterface*, UMaterialInstanceDynamic*>& Shared);
	void UpdateDuetHeroLamps(float ReverseGlow, float Day);
	void SetBodyRotation(const FRotator& Lean);
	float RainIntensity = 1.0f;
	float WiperPhase = 0.0f;
	bool bManualTransmission = false;
	int32 ManualGear = 1;
	void ApplyVehicleModel();
	float DriftAngleDeg = 0.0f;
	float CurrentDriftScore = 0.0f;
	float BestDriftScore = 0.0f;
	float DriftDisplayTimer = 0.0f;
	void ApplyHandlingMode(APawn* PlayerPawn);

	int32 ManualTurnSignal = 0; // -1 = Left, 0 = Off, +1 = Right
	float BlinkTimer = 0.0f;

	float CamYawOffset = 0.0f;
	float CamPitchOffset = -9.0f;
	float FrontYawOffset = 0.0f;
	float FrontPitchOffset = 0.0f;
	float CamIdleTimer = 0.0f;
	float CamDriftLead = 0.0f;
	float CamArmOffset = 0.0f;
	float CamRollLean = 0.0f;
	float CamPullDistance = 540.0f;
	float CamObstacleLift = 0.0f;
	float ImpactDriftCooldown = 0.0f;
	float PrevDriftSpeedCmS = 0.0f;
	float PrevFwdSpeedCmS = 0.0f;
	float SmoothedLongAccel = 0.0f;
	float LastAppliedRainGrip = -1.0f;
	bool bIsCityTestRun = false;
	bool bSteeringTest = false;
	bool bSteeringTrace = false;
	float SteeringTestTime = 0.f;
	float StockSteerRise = 0.f;
	float StockSteerFall = 0.f;
	int32 SteeringTestStage = -1;

	float PrevVerticalVel = 0.0f;
	float RumbleCooldown = 0.0f;
};
