#include "YaletownAutopilotComponent.h"

#include "ChaosWheeledVehicleMovementComponent.h"
#include "Engine/Engine.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace
{
	constexpr int32 kMinRouteWaypoints = 8;
	constexpr int32 kForwardSearchWindow = 16;
	constexpr float kOffRouteRecoveryDistSq = 2500.0f * 2500.0f; // 25 m
	constexpr float kTeleportIgnoreDistCm = 2000.0f;            // 20 m single-frame jump guard
	constexpr float kToastDurationSec = 2.5f;
	constexpr float kInitialToastGraceSec = 0.75f;
	constexpr float kShotIntervalSec = 8.0f;
}

UYaletownAutopilotComponent::UYaletownAutopilotComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UYaletownAutopilotComponent::InitRoutes(const TArray<FLoopWaypoint>& InLoopRoute, const TArray<FLoopWaypoint>& InHillRoute, const TArray<FLoopWaypoint>& InTourRoute, const TArray<FLoopWaypoint>& InStanleyRoute)
{
	LoopRoute = InLoopRoute;
	HillRoute = InHillRoute;
	TourRoute = InTourRoute;
	StanleyRoute = InStanleyRoute;

	const TCHAR* CmdLine = FCommandLine::Get();
	const bool bCliStanley = FParse::Param(CmdLine, TEXT("AutoStanley"));
	const bool bCliTour = FParse::Param(CmdLine, TEXT("AutoTour"));
	const bool bCliHills = FParse::Param(CmdLine, TEXT("AutoHills"));
	bObeyTraffic = FParse::Param(CmdLine, TEXT("TestCruise"));
	const bool bCliLoop = bObeyTraffic || FParse::Param(CmdLine, TEXT("AutoLoop"));
	bAutoLoopShots = FParse::Param(CmdLine, TEXT("LoopShots"));

	bAutopilotActive = false;
	bUsingHillRoute = false;
	bUsingTourRoute = false;
	bUsingStanleyRoute = false;

	if (bCliStanley && StanleyRoute.Num() >= kMinRouteWaypoints)
	{
		bUsingStanleyRoute = true;
		bAutopilotActive = true;
	}
	else if (bCliTour && TourRoute.Num() >= kMinRouteWaypoints)
	{
		bUsingTourRoute = true;
		bAutopilotActive = true;
	}
	else if (bCliHills)
	{
		if (HillRoute.Num() >= kMinRouteWaypoints)
		{
			bUsingHillRoute = true;
			bAutopilotActive = true;
		}
		else if (LoopRoute.Num() >= kMinRouteWaypoints)
		{
			UE_LOG(LogTemp, Warning, TEXT("YaletownAutopilot: -AutoHills requested but hill_route has only %d waypoints; falling back to loop_route"), HillRoute.Num());
			bUsingHillRoute = false;
			bAutopilotActive = true;
		}
	}
	else if (bCliLoop)
	{
		if (LoopRoute.Num() >= kMinRouteWaypoints)
		{
			bUsingHillRoute = false;
			bAutopilotActive = true;
		}
		else if (HillRoute.Num() >= kMinRouteWaypoints)
		{
			UE_LOG(LogTemp, Warning, TEXT("YaletownAutopilot: -AutoLoop requested but loop_route has only %d waypoints; falling back to hill_route"), LoopRoute.Num());
			bUsingHillRoute = true;
			bAutopilotActive = true;
		}
	}

	WpIndex = 0;
	LapsCompleted = 0;
	LogTimer = 0.0f;
	ShotTimer = 0.0f;
	TotalDistM = 0.0f;
	LastAutoSteer = 0.0f;
	PrevPos = FVector::ZeroVector;
	bWpInitialized = false;
	bJustDisabledAutopilot = false;

	UE_LOG(LogTemp, Log, TEXT("YaletownAutopilot: InitRoutes loop=%d hills=%d active=%d route=%s shots=%d"),
		LoopRoute.Num(), HillRoute.Num(), bAutopilotActive ? 1 : 0, GetActiveRouteName(), bAutoLoopShots ? 1 : 0);
}

const TArray<FLoopWaypoint>& UYaletownAutopilotComponent::GetActiveRoute() const
{
	if (bUsingStanleyRoute && StanleyRoute.Num() >= kMinRouteWaypoints) return StanleyRoute;
	if (bUsingTourRoute && TourRoute.Num() >= kMinRouteWaypoints) return TourRoute;
	if (bUsingHillRoute && HillRoute.Num() >= kMinRouteWaypoints) return HillRoute;
	if (LoopRoute.Num() >= kMinRouteWaypoints) return LoopRoute;
	return HillRoute;
}

const TCHAR* UYaletownAutopilotComponent::GetActiveRouteName() const
{
	if (bUsingStanleyRoute && StanleyRoute.Num() >= kMinRouteWaypoints) return TEXT("stanley");
	if (bUsingTourRoute && TourRoute.Num() >= kMinRouteWaypoints) return TEXT("tour");
	return (bUsingHillRoute && HillRoute.Num() >= kMinRouteWaypoints) ? TEXT("hills") : TEXT("loop");
}

int32 UYaletownAutopilotComponent::FindNearestWaypoint(const TArray<FLoopWaypoint>& Route, const FVector& Pos) const
{
	float BestD2 = FLT_MAX;
	int32 BestIdx = 0;
	for (int32 i = 0; i < Route.Num(); ++i)
	{
		const float D2 = FVector::DistSquared2D(Pos, Route[i].Pos);
		if (D2 < BestD2)
		{
			BestD2 = D2;
			BestIdx = i;
		}
	}
	return BestIdx;
}

void UYaletownAutopilotComponent::TickAutopilot(
	float DeltaTime,
	APlayerController* PC,
	APawn* PlayerPawn,
	float SmoothedFrameMs,
	FString& InOutStreetLabel)
{
	const float SafeDt = FMath::Max(0.0f, DeltaTime);
	ElapsedTime += SafeDt;
	ToastTimer = FMath::Max(0.0f, ToastTimer - SafeDt);

	if (bJustDisabledAutopilot && PlayerPawn)
	{
		if (UChaosWheeledVehicleMovementComponent* VMC = PlayerPawn->FindComponentByClass<UChaosWheeledVehicleMovementComponent>())
		{
			VMC->SetSteeringInput(0.0f);
			VMC->SetThrottleInput(0.0f);
			VMC->SetBrakeInput(0.0f);
		}
		bJustDisabledAutopilot = false;
	}

	const TArray<FLoopWaypoint>& Route = GetActiveRoute();
	if (bAutopilotActive && PlayerPawn && Route.Num() >= kMinRouteWaypoints)
	{
		if (UChaosWheeledVehicleMovementComponent* VMC = PlayerPawn->FindComponentByClass<UChaosWheeledVehicleMovementComponent>())
		{
			const FVector Pos = PlayerPawn->GetActorLocation();
			if (!PrevPos.IsNearlyZero())
			{
				const float StepCm = FVector::Dist2D(Pos, PrevPos);
				if (StepCm < kTeleportIgnoreDistCm)
				{
					TotalDistM += StepCm / 100.0f;
				}
			}
			PrevPos = Pos;

			const int32 N = Route.Num();
			if (!bWpInitialized)
			{
				WpIndex = FindNearestWaypoint(Route, Pos);
				bWpInitialized = true;
			}
			else
			{
				float BestD2 = FLT_MAX;
				int32 BestI = WpIndex;
				const int32 Window = FMath::Min(kForwardSearchWindow, N);
				for (int32 Off = 0; Off < Window; ++Off)
				{
					const int32 Idx = (WpIndex + Off) % N;
					const float D2 = FVector::DistSquared2D(Pos, Route[Idx].Pos);
					if (D2 < BestD2)
					{
						BestD2 = D2;
						BestI = Idx;
					}
				}

				if (BestD2 > kOffRouteRecoveryDistSq)
				{
					WpIndex = FindNearestWaypoint(Route, Pos);
				}
				else
				{
					if (BestI < WpIndex && WpIndex > N - Window)
					{
						++LapsCompleted;
						UE_LOG(LogTemp, Log, TEXT("LOOP_LAP_COMPLETE lap=%d dist_m=%.1f route=%s"),
							LapsCompleted, TotalDistM, GetActiveRouteName());
					}
					WpIndex = BestI;
				}
			}

			// Pure-pursuit target ~11-12 m ahead (3 waypoints at ~4 m spacing)
			const int32 TargetIdx = (WpIndex + 3) % N;
			const int32 FarIdx = (WpIndex + 7) % N;
			const FVector ToTarget = (Route[TargetIdx].Pos - Pos).GetSafeNormal2D();
			const FVector ToFar = (Route[FarIdx].Pos - Route[TargetIdx].Pos).GetSafeNormal2D();
			const FVector Fwd = PlayerPawn->GetActorForwardVector().GetSafeNormal2D();
			const FVector Rgt = PlayerPawn->GetActorRightVector().GetSafeNormal2D();

			const float HeadingErrRad = FMath::Atan2(FVector::DotProduct(ToTarget, Rgt), FVector::DotProduct(ToTarget, Fwd));
			const float Steer = FMath::Clamp(HeadingErrRad * 1.45f, -1.0f, 1.0f);
			LastAutoSteer = Steer;

			// Estimate upcoming road grade so the sedan climbs 11.0% Davie smoothly and checks speed on 11.3% Helmcken descent
			const float HorizCm = FVector::Dist2D(Route[WpIndex].Pos, Route[TargetIdx].Pos);
			const float Grade = (HorizCm > 50.0f) ? ((Route[TargetIdx].Pos.Z - Route[WpIndex].Pos.Z) / HorizCm) : 0.0f;
			const bool bSteepDownhill = (Grade < -0.055f);

			const float TurnDot = FVector::DotProduct(ToTarget, ToFar);
			const bool bApproachingTurn = (TurnDot < 0.72f || FMath::Abs(Steer) > 0.35f);
			const float TargetKmh = bApproachingTurn
				? (bSteepDownhill ? 22.0f : 26.0f)
				: (bSteepDownhill ? 44.0f : 52.0f);
			const float SpeedKmh = PlayerPawn->GetVelocity().Size2D() * 0.036f;
			const float RoadKmh = bObeyTraffic ? RoadLimit * 0.036f : 1.e6f;
			const bool bHeld = RoadKmh < TargetKmh;

			float Throttle = 0.0f;
			float Brake = 0.0f;
			const float UphillBoost = FMath::Clamp(Grade * 2.5f, 0.0f, 0.25f);
			const float BrakeMarginKmh = bSteepDownhill ? 3.0f : 5.0f;
			if (SpeedKmh < TargetKmh)
			{
				Throttle = FMath::Clamp((TargetKmh - SpeedKmh) / 14.0f + UphillBoost, 0.25f, 0.95f);
			}
			else if (SpeedKmh > TargetKmh + BrakeMarginKmh)
			{
				Brake = FMath::Clamp((SpeedKmh - TargetKmh) / 16.0f, 0.15f, 0.85f);
			}

			if (bHeld)
			{
				// Something ahead: follow it smoothly down to a full stop.
				Throttle = SpeedKmh < RoadKmh - 2.0f ? FMath::Clamp((RoadKmh - SpeedKmh) / 14.0f + UphillBoost, 0.15f, 0.7f) : 0.0f;
				Brake = SpeedKmh > RoadKmh + 1.0f ? FMath::Clamp((SpeedKmh - RoadKmh) / 9.0f, 0.12f, 1.0f) : 0.0f;
			}
			const bool bStandStill = bHeld && RoadKmh < 3.0f && SpeedKmh < 5.0f;
			if (bStandStill) { Throttle = 0.0f; Brake = 0.0f; }
			HeldTime = bStandStill ? HeldTime + SafeDt : 0.0f;
			LongestHeld = FMath::Max(LongestHeld, HeldTime);

			VMC->SetHandbrakeInput(bStandStill);
			VMC->SetSteeringInput(Steer);
			VMC->SetThrottleInput(Throttle);
			VMC->SetBrakeInput(Brake);

			if (!Route[WpIndex].Street.IsEmpty())
			{
				InOutStreetLabel = Route[WpIndex].Street;
			}

			// Log 1 Hz route telemetry for LoopBench report
			LogTimer += SafeDt;
			if (LogTimer >= 1.0f)
			{
				LogTimer -= 1.0f;
				UE_LOG(LogTemp, Log, TEXT("LOOP_STAT street=%s wp=%d/%d lap=%d dist_m=%.1f kmh=%.1f x=%.1f y=%.1f ms=%.2f route=%s"),
					*InOutStreetLabel, WpIndex, N, LapsCompleted, TotalDistM, SpeedKmh,
					Pos.X / 100.0f, Pos.Y / 100.0f, SmoothedFrameMs, GetActiveRouteName());
				if (bObeyTraffic) UE_LOG(LogTemp, Display, TEXT("CRUISE kmh=%.1f limit=%.1f held=%.0f longest=%.0f"), SpeedKmh, FMath::Min(RoadKmh, 999.0f), HeldTime, LongestHeld);
			}

			// Capture periodic screenshots when -LoopShots is active
			if (bAutoLoopShots && PC)
			{
				ShotTimer += SafeDt;
				if (ShotTimer >= kShotIntervalSec)
				{
					ShotTimer -= kShotIntervalSec;
					PC->ConsoleCommand(TEXT("Shot"), true);
				}
			}
		}
	}
	else
	{
		LastAutoSteer = 0.0f;
	}

	// Detect street transitions (both manual driving and autopilot) to trigger a 2.5s toast
	if (!InOutStreetLabel.IsEmpty())
	{
		if (!bHasObservedStreet || ElapsedTime < kInitialToastGraceSec)
		{
			LastObservedStreet = InOutStreetLabel;
			bHasObservedStreet = true;
		}
		else if (!InOutStreetLabel.Equals(LastObservedStreet, ESearchCase::IgnoreCase))
		{
			LastObservedStreet = InOutStreetLabel;
			ToastStreet = InOutStreetLabel;
			ToastTimer = kToastDurationSec;
		}
	}
}

void UYaletownAutopilotComponent::ToggleAutopilot()
{
	if (bAutopilotActive)
	{
		bAutopilotActive = false;
		bObeyTraffic = false;
		bJustDisabledAutopilot = true;
		LastAutoSteer = 0.0f;
		PrevPos = FVector::ZeroVector;
		return;
	}

	if (GetActiveRoute().Num() < kMinRouteWaypoints)
	{
		UE_LOG(LogTemp, Warning, TEXT("YaletownAutopilot: Cannot enable autopilot; no valid route loaded"));
		return;
	}

	bAutopilotActive = true;
	bObeyTraffic = true;
	bJustDisabledAutopilot = false;
	bWpInitialized = false;
	PrevPos = FVector::ZeroVector;
	LogTimer = 0.0f;
	ShotTimer = 0.0f;
}

void UYaletownAutopilotComponent::ToggleHelpLegend()
{
	bShowHelpLegend = !bShowHelpLegend;
}

bool UYaletownAutopilotComponent::IsAutopilotActive() const
{
	return bAutopilotActive;
}

float UYaletownAutopilotComponent::GetLastAutoSteer() const
{
	return LastAutoSteer;
}
