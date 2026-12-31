#pragma once

#include "CoreMinimal.h"

class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UStaticMesh;
class UWorld;

// Crossings of the whole city on maps numbered 57 and up: which have lights, where each lane stops, who goes first, and where people cross.
// The data comes from Yaletown/Data/crossings.json (Tools/Gfx/duet/place_crossings.py). All lengths in cm.
GRANVILLE_API bool UseStreetRules(const UWorld* World);

struct FStreetNode
{
	FVector Pos = FVector::ZeroVector;
	FVector Main = FVector::ForwardVector; // the way axis 0 runs
	int32 Group = 0;                       // lights in the same group change together
	bool bLight = false;
	int32 AxisOf(const FVector& Dir) const { return FMath::Abs(FVector::DotProduct(Dir, Main)) >= .7071 ? 0 : 1; }
};

struct FStreetStop
{
	float Dist = 0.f;    // where the front bumper stops, along the lane
	int32 Node = 0;
	int32 Axis = 0;
	bool bMajor = false; // goes first at a crossing without lights
};

struct FStreetWalk
{
	int32 Walk[2] = { 0, 0 };   // raw numbers of the walking paths
	float Dist[2] = { 0.f, 0.f };
	FVector Curb[2];
	int32 Node = 0;
	int32 Axis = 0;      // of the street that is crossed
};

struct FStreetLamp
{
	FVector Pos = FVector::ZeroVector;
	float Yaw = 0.f;
	int32 Axis = 0;
	int32 Group = 0;
};

struct FStreetBikeStop
{
	int32 Bike = 0;      // raw number of the bike route
	float Dist = 0.f;
	int32 Axis = 0;
	int32 Group = 0;
};

// Somebody walking on the road, for the vehicles.
struct FStreetCrosser
{
	FVector Pos = FVector::ZeroVector;
	FVector Vel = FVector::ZeroVector;
};

struct FStreetRules
{
	static constexpr int32 NumGroups = 4, NumAxes = 2;
	static constexpr float Cycle = 36.f, Green = 14.f, Amber = 3.f; // each axis: green, amber, then 1 s with red for all
	TArray<FStreetNode> Nodes;
	TArray<TArray<FStreetStop>> Stops; // per lane in use
	TArray<FStreetWalk> Walks;
	TArray<FStreetLamp> Lamps;
	TArray<FStreetBikeStop> Bikes;
	bool bReady = false;

	// LaneOfRaw: lane in use for each lane in the file, or INDEX_NONE.
	bool Load(const TArray<int32>& LaneOfRaw, int32 NumLanes);
	static float PhaseTime(float Timer, int32 Axis, int32 Group);
	static int32 State(float Timer, int32 Axis, int32 Group); // 0 green, 1 amber, 2 red
	static float RedLeft(float Timer, int32 Axis, int32 Group);
};
