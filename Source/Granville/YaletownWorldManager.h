#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "YaletownStreetRules.h"
#include "YaletownAudioComponent.h"
#include "YaletownAutopilotComponent.h"
#include "YaletownVehicleRigComponent.h"
#include "YaletownWorldManager.generated.h"

class ACameraActor;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialParameterCollection;
class UYaletownDuetPeople;
class UYaletownDuetTraffic;
class UYaletownDuetTransit;

struct FYaletownLane
{
	FString FromId;
	FString ToId;
	FString StreetName;
	TArray<FVector> Points;
	TArray<float> CumDist;
	float TotalLength = 0.0f;
	float SpeedCmS = 1100.0f;
	int32 SignalAxis = 0;
	bool bEndSignalized = false;
};

struct FYaletownPedPath
{
	TArray<FVector> Points;
	TArray<float> CumDist;
	float TotalLength = 0.0f;
	bool bIsCrossing = false;
	float Weight = 1.0f;
};

struct FSignalHeadData
{
	FVector Location = FVector::ZeroVector;
	int32 Axis = 0;
};

struct FParkedCarData
{
	FVector Location = FVector::ZeroVector;
	float YawDeg = 0.0f;
	bool bIsOffroad = false;
};

struct FTrafficAgent
{
	int32 LaneIndex = 0;
	float DistAlong = 0.0f;
	float Speed = 0.0f;
	float TargetSpeed = 1000.0f;
	float LateralOffset = 0.0f;
	bool bIsOffroad = false;
	int32 VehicleKind = 0; // 0=SedanDark, 1=SedanSilver, 2=YellowCab, 3=TransLinkBus
	bool bBraking = false;
	float HonkCooldown = 0.0f;
	FVector WorldPos = FVector::ZeroVector;
	FRotator WorldRot = FRotator::ZeroRotator;

	// Duet traffic only. A connector is the curve from the end of one lane onto the next; it covers the ConnLen cm before JoinS.
	float JoinS = 0.0f;
	float ConnLen = 0.0f;
	FVector ConnFrom = FVector::ZeroVector;
	FVector ConnFromDir = FVector::ForwardVector;
	FVector ConnTo = FVector::ZeroVector;
	FVector ConnToDir = FVector::ForwardVector;
	bool bNeedsStream = true;
	bool bDeadEnd = false;
	float StreamWait = 0.0f;
	float StuckTime = 0.0f;
	int32 WaitsFor = -1;      // another vehicle, or -1 nothing, -2 red light, -3 the player
	int32 PassId = -1;
	float PassTime = 0.0f;

	// Crossings, on maps with street rules.
	int32 InNode = -1;        // the crossing it has entered, or may no longer stop for
	int32 InAxis = 0;
	float InTime = 0.0f;
	int32 AtNode = -1;        // the crossing it is coming to
	int32 AtAxis = 0;
	bool bAtMajor = false;
	float AtGap = 0.0f;
	float ArriveTime = 0.0f;  // when it reached the line
	bool bDidStop = false;
	bool bQueued = false;     // waits for a light, or behind somebody who does
	float WaitTime = 0.0f;
	bool bCounted = false;
	float DeadEndTime = 0.0f;
	bool bByPlayer = false;   // waits behind the player, or behind somebody who does
};

struct FPedAgent
{
	int32 PathIndex = 0;
	float DistAlong = 0.0f;
	float Direction = 1.0f;
	float WalkSpeed = 145.0f;
	float DodgeOffset = 0.0f;
	float Phase = 0.0f;
	FVector WorldPos = FVector::ZeroVector;
};

struct FRainStreak
{
	FVector LocalOffset;
	float FallSpeed;
};

UCLASS(Blueprintable)
class GRANVILLE_API AYaletownWorldManager : public AActor
{
	GENERATED_BODY()

public:
	AYaletownWorldManager();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Yaletown|Density", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float TrafficDensity = 0.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Yaletown|Density", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float PedestrianDensity = 0.0f;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<class UYaletownDrivingFxComponent> DrivingFx;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Yaletown|Rain")
	bool bEnableRain = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Yaletown|Audio")
	bool bEnableAudio = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Yaletown|HUD")
	bool bShowOverlay = true;

	// Read-only access for the Duet people, boats and trains.
	const TArray<FYaletownPedPath>& GetPedPaths() const { return PedPaths; }
	const TArray<FYaletownLane>& GetLanes() const { return Lanes; }
	const TArray<FParkedCarData>& GetParkedCars() const { return ParkedCars; }
	const TArray<FVector>& GetSkyTrainTrack(bool bEast) const { return bEast ? SkyTrainTrackEB : SkyTrainTrackWB; }
	const TArray<float>& GetSkyTrainCum(bool bEast) const { return bEast ? SkyTrainCumEB : SkyTrainCumWB; }
	void SamplePolyline(const TArray<FVector>& Pts, const TArray<float>& CumDist, float Dist, FVector& OutPos, FVector& OutDir) const;
	int32 GetSignalState(int32 Axis, int32 Group = 0) const;
	const FStreetRules& GetStreetRules() const { return StreetRules; }
	float GetSignalTimer() const { return SignalTimer; }
	const TArray<FTrafficAgent>& GetTrafficAgents() const { return TrafficAgents; }
	// The fastest the player's cruise control may go here, in cm/s: lights, vehicles and people ahead.
	bool bLogCruise = FParse::Param(FCommandLine::Get(), TEXT("TestCruise"));
	mutable double CruiseLogTime = 0.0;
	float GetCruiseLimit(const FVector& Pos, const FVector& Forward) const;

protected:
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;

private:
	friend class AYaletownDriveHUD;
	float RainFactor = 1.f;
	float RoadWetness = 1.f;
	float NightLightScale = 1.f;
	float LastLightNightScale = -1.f;
	TMap<TWeakObjectPtr<class ULocalLightComponent>, float> PlacedLights;
	bool bHudReady = false;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialParameterCollection> WeatherMPC;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> WeatherMIDs;
	void InitWeatherMIDs();
	void SyncWeatherMaterials(bool bForceLightRefresh = false);
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> RootScene;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UYaletownVehicleRigComponent> VehicleRig;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UYaletownAudioComponent> AudioSys;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UYaletownAutopilotComponent> AutopilotHud;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> TrafficSportsISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> TrafficOffroadISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> TrafficTaxiISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> TrafficGlassISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> BusBodyISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> BusStripeISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> BusGlassISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> BusLightsISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> BusTailISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> SkyTrainBodyISM;
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> SkyTrainStripeISM;
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> SkyTrainGlassISM;
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> SkyTrainLightsISM;
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> SkyTrainTailISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> SeaBusBodyISM;
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> SeaBusGlassISM;
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> SeaBusGlowISM;
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> FloatplaneBodyISM;
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> FloatplaneTrimISM;
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> AquabusBodyISM;
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> AquabusGlassISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> ParkedBodyISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> ParkedBodySilverISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> ParkedBodyBlueISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> ParkedBodyWhiteISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> ParkedGlassISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> ParkedTrimISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> ParkedWheelISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> TrafficHeadlightISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> TrafficTaillightISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> SignalGreenISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> SignalAmberISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> SignalRedISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> PedBodyISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> PedUmbrellaISM;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> CheckpointISM;


	TArray<FYaletownLane> Lanes;
	TMap<FString, TArray<int32>> OutgoingLanes;
	TArray<FYaletownPedPath> PedPaths;
	TArray<FSignalHeadData> SignalHeads;
	TArray<FParkedCarData> ParkedCars;
	TArray<FLoopWaypoint> LoopRoute;
	TArray<FLoopWaypoint> HillRoute;
	TArray<FLoopWaypoint> TourRoute;
	TArray<FLoopWaypoint> StanleyRoute;
	bool bDidStanleyTeleport = false;
	TArray<FVector> SkyTrainTrackEB;
	TArray<float> SkyTrainCumEB;
	TArray<FVector> SkyTrainTrackWB;
	TArray<float> SkyTrainCumWB;
	float SkyTrainPhase = 0.0f;
	void InitSkyTrainPool();
	void UpdateSkyTrain(float DeltaTime);
	float HarborTimeSec = 0.0f;
	void InitHarborPool();
	void UpdateHarborLife(float DeltaTime);

	// Phase 5: Optional Scenic Checkpoint Cruises (G), 5 Passive Speed Traps & BestTimes.json
	int32 ActiveCircuitIndex = 0;
	FString ActiveCircuitName;
	TArray<FVector> CircuitGates;
	int32 NextGateIndex = 0;
	float CircuitTimerSec = 0.0f;
	TMap<FString, float> BestCircuitTimes;
	TMap<FString, float> BestTrapSpeeds;
	float TrapCooldownSec = 0.0f;
	FString EventToastText;
	float EventToastTimer = 0.0f;
	void CycleCheckpointCircuit(APawn* PlayerPawn);
	void UpdateCheckpointsAndTraps(float DeltaTime, APawn* PlayerPawn);
	void UpdateCheckpointGateVisual();
	void LoadBestTimes();
	void SaveBestTimes();

	// Phase 5: GPS Dijkstra Router & Free-Roam Photo Drone Mode (N & F9)
	int32 GpsTargetIndex = 0;
	FString GpsTargetName;
	FVector GpsTargetLoc = FVector::ZeroVector;
	TArray<FVector> GpsPathPoints;
	float GpsRemainM = 0.0f;
	float GpsRefreshTimer = 0.0f;
	void CycleGpsDestination(APawn* PlayerPawn);
	void RecomputeGpsRoute(const FVector& FromPos);

	bool bPhotoDroneActive = false;
	bool bSavedOverlayBeforeDrone = true;
	UPROPERTY(Transient)
	TObjectPtr<ACameraActor> DroneCamera;
	FRotator DroneRot = FRotator::ZeroRotator;
	float DroneFov = 88.0f;
	float DroneRoll = 0.0f;
	void TogglePhotoDrone(APlayerController* PC, APawn* PlayerPawn);
	void TickPhotoDrone(float DeltaTime, APlayerController* PC);
	TSet<FString> DiscoveredLandmarks;
	float LandmarkCheckTimer = 0.0f;
	void UpdateLandmarkPassport(float DeltaTime, APawn* PlayerPawn);
	TArray<FTrafficAgent> TrafficAgents;
	TArray<FPedAgent> PedAgents;

	float SignalTimer = 0.0f;
	int32 LastSignalPhase = -1;
	float SmoothedFrameMs = 16.6f;
	FString CurrentStreetLabel = TEXT("Mainland St");

	bool LoadTrafficGraph();
	void SetupVisualMeshes();
	void SpawnTrafficPool();
	void SpawnParkedCars();
	void SpawnSignalHeads();
	void SpawnPedestrianPool();
	void UpdateTraffic(float DeltaTime, APawn* PlayerPawn);
	void UpdateSignals();
	void UpdatePedestrians(float DeltaTime, APawn* PlayerPawn);
	void HandleHotkeys(APlayerController* PC, APawn* PlayerPawn);
	int32 CityStop = 0;
    TArray<FVector> CityLights;
    UPROPERTY(Transient)
    TArray<TObjectPtr<class UPointLightComponent>> LightPool;
    struct FCorridorBounceLight
    {
        FVector Pos = FVector::ZeroVector;
        FLinearColor Color = FLinearColor(1.f, 0.78f, 0.44f);
        float Intensity = 16000.f;
        float Radius = 1200.f;
    };
    TArray<FCorridorBounceLight> CorridorLights;
    UPROPERTY(Transient)
    TArray<TObjectPtr<class UPointLightComponent>> StorefrontLightPool;
    void LoadCorridorLights();
	// What can be heard round the car.
	void UpdateSound(float DeltaTime, APlayerController* PC, APawn* PlayerPawn);
	float WaterNear[12] = {};
	int32 WaterProbe = 0;
	float HornWait = 0.0f, HornCooldown = 0.0f;
    FVector LastLightPosition = FVector(0,0,-100000);
    void UpdateCityLights(const FVector& Position);
    int32 CityTestFrame = -1;
    void ResetPlayerToClearRoad(APawn* PlayerPawn, TOptional<FVector> Destination = {});

	// Duet models, on maps numbered 56 and up.
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UYaletownDuetTraffic> DuetTraffic;
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UYaletownDuetPeople> DuetPeople;
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UYaletownDuetTransit> DuetTransit;
	TArray<bool> LaneTooSharp;
	FStreetRules StreetRules;
	TArray<bool> LaneNoExit[2]; // cars, long vehicles
	TArray<int32> LaneOfRaw;
	// New lights: one component per colour, axis and group. Only their visibility changes.
	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> LampISMs;
	int32 LampStates[8] = { -1, -1, -1, -1, -1, -1, -1, -1 };
	int32 RedRuns = 0, LinesCrossed = 0;
	float LongestWait = 0.0f;
	void SpawnStreetLamps();
	void ObeyCrossing(int32 AgentIndex, int32 ActiveCount, float Front, const FVector& Pos, const FVector& Dir, const APawn* PlayerPawn, float DeltaTime, float& DesiredSpeed);
	void YieldToWalkers(int32 AgentIndex, float Front, float HalfWidth, float& DesiredSpeed);
	FRandomStream TrafficRng = FRandomStream(5901);
	FVector LastTrafficPlayerPos = FVector(1.e8f, 1.e8f, 0.f);
	float TrafficFillTime = 1.0f;
	float TrafficReportTime = 0.0f;
	int32 TrafficRingsFreed = 0;
	void ApplyDefaultDensity();
	void InitDuetTraffic();
	void UpdateDuetTraffic(float DeltaTime, APawn* PlayerPawn);
	void SampleTrafficPath(const FTrafficAgent& Agent, float Dist, FVector& OutPos, FVector& OutDir) const;
	float GetTrafficOffset(int32 AgentIndex, const FYaletownLane& Lane) const;
	bool StreamDuetAgent(int32 AgentIndex, const FVector& PlayerPos, const FVector& PlayerForward);
	bool LinkDuetAgent(int32 AgentIndex);
	void ClearTrafficNear(const FVector& Point, float Radius);
};


