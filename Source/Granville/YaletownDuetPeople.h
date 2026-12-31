#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Math/RandomStream.h"
#include "YaletownStreetRules.h"
#include "YaletownDuetPeople.generated.h"

class APawn;
class AYaletownWorldManager;
class UInstancedStaticMeshComponent;

// Walking people, dog walkers and cyclists from the Duet models, kept in a pool around the player.
// Routes come from Yaletown/Data/people_paths.json (Tools/Gfx/duet/place_people.py). Every person has four frozen poses,
// each its own instanced component; one copy is shown at a time, chosen by the distance walked. Drawing only, no collision.
UCLASS(ClassGroup = (Yaletown))
class GRANVILLE_API UYaletownDuetPeople : public UActorComponent
{
	GENERATED_BODY()

public:
	UYaletownDuetPeople();

	// Creates nothing when the map is too old, or a model or the route file is missing.
	void Setup(AYaletownWorldManager* InManager);
	void Update(float DeltaTime, APawn* PlayerPawn, float Density);
	bool HasVisuals() const { return bReady; }
	// Everybody who is on the road right now.
	const TArray<FStreetCrosser>& GetCrossers() const { return Crossers; }
	FString DescribeCrossings() const;
	// How many people are on foot near a place, for the sound of the street.
	int32 CountNear(const FVector& Pos, float Radius) const;

private:
	struct FRoute
	{
		TArray<FVector> Points;
		TArray<float> Cum;
		TArray<float> Left;      // free width beside each point, in cm (walks only)
		TArray<float> Right;
		TArray<float> StopDist;  // signals along a bike route
		TArray<int32> StopAxis;
		TArray<int32> StopGroup;
		TArray<FIntPoint> Links; // places to cross that touch this walk: number, end
		float Length = 0.f;
		bool bLoop = false;
	};
	// A place where someone can appear.
	struct FSpot
	{
		FVector Pos = FVector::ZeroVector;
		int32 Route = 0;
		float Dist = 0.f;
		float Weight = 1.f;
	};
	struct FPool
	{
		TArray<FTransform> Xf;
		bool bMoved = false;
	};
	struct FPerson
	{
		int32 Kind = 0;
		int32 Slot = 0;          // copy number in each of the kind's four pools
		int32 Pose = INDEX_NONE; // pose on show, INDEX_NONE while hidden
		int32 Route = 0;
		float Dist = 0.f;
		float Travel = 0.f;      // total distance, drives the poses
		float Direction = 1.f;
		float BaseSpeed = 140.f;
		float Speed = 140.f;
		float KeepRight = 20.f;
		float Side = 0.f;
		float Yaw = 0.f;
		float Scale = 1.f;
		float Stuck = 0.f;
		FVector Pos = FVector::ZeroVector;
		bool bActive = false;
		// Crossing a road: 0 not, 1 going to the curb, 2 waiting for the light, 3 on the road, 4 leaving the far curb.
		int32 Cross = 0;
		int32 Link = 0;
		int32 LinkEnd = 0;       // the end it started from
		float LinkRest = 0.f;    // seconds until it may cross again
		float OnRoad = 0.f;
		float StillOnRoad = 0.f;
		bool bCountedLate = false;
	};
	struct FEye
	{
		FVector Pos = FVector::ZeroVector;
		FVector Forward = FVector::ForwardVector;
		float CosHalf = .5f;
		bool bValid = false;
	};

	bool LoadRoutes(const AYaletownWorldManager& Source);
	void AddSpots(const TArray<FRoute>& Routes, const TArray<TArray<float>>& Weights, float Step, float EndGap, TArray<FSpot>& Spots, TMap<FIntPoint, TArray<int32>>& Cells);
	void FindNearby(const TArray<FSpot>& Spots, const TMap<FIntPoint, TArray<int32>>& Cells, const FVector& Center, const FVector& Heading, TArray<int32>& OutSpots, TArray<float>& OutSum) const;
	bool Spawn(FPerson& P, const TArray<FPerson>& Others, const TArray<FSpot>& Spots, const TArray<int32>& Near, const TArray<float>& Sum, float MinGap, bool bAnywhere);
	bool InView(const FVector& Point) const;
	void Sample(const FRoute& Route, float Dist, FVector& OutPos, FVector& OutDir, int32& OutSegment) const;
	void MoveWalker(FPerson& P, float DeltaTime, const FVector& CarPos, const FVector& CarVel, bool bHasCar);
	bool CrossRoad(FPerson& P, float DeltaTime, const FVector& CarPos, const FVector& CarVel, const FVector& CarDir, bool bHasCar);
	bool RoadIsSafe(const FStreetWalk& W, const FVector& CarPos, const FVector& CarVel, bool bHasCar) const;
	void ShowWalker(FPerson& P, bool bStanding);
	void MoveRider(FPerson& P, float DeltaTime, const FVector& CarPos, const FVector& CarVel, bool bHasCar);
	void Show(FPerson& P, int32 Pose, const FTransform& Tf);
	void Hide(FPerson& P);
	void Flush();

	TWeakObjectPtr<AYaletownWorldManager> Manager;

	// Four per kind, in pose order.
	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> PoseISMs;

	TArray<FPool> Pools;
	TArray<FRoute> Walks;
	TArray<FRoute> Bikes;
	TArray<FSpot> WalkSpots;
	TArray<FSpot> BikeSpots;
	TMap<FIntPoint, TArray<int32>> WalkCells;
	TMap<FIntPoint, TArray<int32>> BikeCells;
	TArray<FPerson> Walkers;
	TArray<FPerson> Riders;
	TArray<int32> WalkOfRaw;
	TArray<int32> BikeOfRaw;
	TArray<FStreetWalk> Links;   // walk numbers changed to the ones in use
	TArray<FStreetCrosser> Crossers;
	int32 Crossed = 0, LateOnRoad = 0, Dodges = 0;
	float LongestStill = 0.f, LongestOnRoad = 0.f;
	TArray<int32> NearWalk;
	TArray<int32> NearBike;
	TArray<float> NearWalkSum;
	TArray<float> NearBikeSum;
	FEye Eye;
	FVector LastCenter = FVector::ZeroVector;
	float NearTimer = 0.f;
	FRandomStream Rng{ 5826 };
	bool bReady = false;
	bool bFillNow = true;    // fill the street at once, also in view: after a start, a jump or a change from no people
};
