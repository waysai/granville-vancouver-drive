#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "YaletownAutopilotComponent.generated.h"

class APlayerController;
class APawn;

struct FLoopWaypoint
{
	FVector Pos = FVector::ZeroVector;
	FString Street;
};

UCLASS(ClassGroup = (Yaletown), meta = (BlueprintSpawnableComponent))
class GRANVILLE_API UYaletownAutopilotComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UYaletownAutopilotComponent();

	void InitRoutes(const TArray<FLoopWaypoint>& InLoopRoute, const TArray<FLoopWaypoint>& InHillRoute, const TArray<FLoopWaypoint>& InTourRoute = TArray<FLoopWaypoint>(), const TArray<FLoopWaypoint>& InStanleyRoute = TArray<FLoopWaypoint>());
	bool IsUsingStanleyRoute() const { return bUsingStanleyRoute; }

	void TickAutopilot(
		float DeltaTime,
		APlayerController* PC,
		APawn* PlayerPawn,
		float SmoothedFrameMs,
		FString& InOutStreetLabel);

	bool ShowingHelp() const { return bShowHelpLegend; }
	bool UsingHills() const { return bUsingHillRoute; }
	float StreetToast() const { return ToastTimer; }

	// Fastest allowed speed from lights, traffic and people ahead, in cm/s. Only used while cruising with F8 or -TestCruise.
	void SetRoadLimit(float CmPerSecond) { RoadLimit = CmPerSecond; }
	bool ObeysTraffic() const { return bAutopilotActive && bObeyTraffic; }
	void ToggleAutopilot();
	void ToggleHelpLegend();
	bool IsAutopilotActive() const;
	float GetLastAutoSteer() const;

private:
	const TArray<FLoopWaypoint>& GetActiveRoute() const;
	const TCHAR* GetActiveRouteName() const;
	int32 FindNearestWaypoint(const TArray<FLoopWaypoint>& Route, const FVector& Pos) const;

	TArray<FLoopWaypoint> LoopRoute;
	TArray<FLoopWaypoint> HillRoute;
	TArray<FLoopWaypoint> TourRoute;
	TArray<FLoopWaypoint> StanleyRoute;

	bool bAutopilotActive = false;
	bool bObeyTraffic = false;
	float RoadLimit = 1.e6f;
	float HeldTime = 0.0f, LongestHeld = 0.0f;
	bool bUsingHillRoute = false;
	bool bUsingTourRoute = false;
	bool bUsingStanleyRoute = false;
	bool bAutoLoopShots = false;
	bool bShowHelpLegend = false;
	bool bWpInitialized = false;
	bool bJustDisabledAutopilot = false;

	int32 WpIndex = 0;
	int32 LapsCompleted = 0;
	float LogTimer = 0.0f;
	float ShotTimer = 0.0f;
	float TotalDistM = 0.0f;
	float LastAutoSteer = 0.0f;
	FVector PrevPos = FVector::ZeroVector;

	float ElapsedTime = 0.0f;
	float ToastTimer = 0.0f;
	bool bHasObservedStreet = false;
	FString LastObservedStreet;
	FString ToastStreet;
};
