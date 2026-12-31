#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Math/RandomStream.h"
#include "YaletownDuetTraffic.generated.h"

class AYaletownWorldManager;
class UInstancedStaticMeshComponent;
class UStaticMesh;
class UWorld;

// True on maps numbered 56 and up, where cars, people, plants and boats use the Duet models. Older maps keep their old look.
GRANVILLE_API bool UseDuetAssets(const UWorld* World);

// Draws moving and parked cars, trucks and buses with the Duet models. The world manager decides where they drive.
// Each model has one instanced component, and so does each wheel. Models face local +Y.
UCLASS(ClassGroup = (Yaletown))
class GRANVILLE_API UYaletownDuetTraffic : public UActorComponent
{
	GENERATED_BODY()

public:
	UYaletownDuetTraffic();

	static bool UseDuetAssets(const UWorld* World) { return ::UseDuetAssets(World); }

	// Both return false, and create nothing, when the map is too old or a model is missing.
	bool SpawnTraffic(int32 NumAgents);
	bool SpawnParked(const AYaletownWorldManager* Manager);
	bool HasVisuals() const { return bTrafficReady; }

	bool IsBus(int32 Agent) const;
	// Distances along the vehicle from its pivot, in cm. The rear ones are positive too.
	float GetFrontLength(int32 Agent) const;
	float GetFrontAxle(int32 Agent) const;
	float GetRearAxle(int32 Agent) const;
	float GetHalfWidth(int32 Agent) const;
	bool IsElectric(int32 Agent) const; // trolleybuses and small electric cars
	bool IsLong(int32 Agent) const;
	// Points along the middle of the vehicle, 1 m in from each bumper. Empty while hidden.
	const TArray<FVector>& GetSpine(int32 Agent) const;

	// Axle points are on the road. bGround also measures the exact road height below them. bJumped starts a fresh position. Returns the pivot.
	FVector PlaceVehicle(int32 Agent, const FVector& FrontAxle, const FVector& RearAxle, float MovedCm, float DeltaTime, bool bBraking, bool bGround, bool bJumped);
	void HideVehicle(int32 Agent);
	// Sends this frame's changes to the renderer, once per changed component.
	void Flush();

private:
	struct FPool
	{
		TArray<FTransform> Xf;
		TArray<float> Data;
		int32 Shown = 0;
		bool bMoved = false;
		bool bDataChanged = false;
	};
	struct FWheel
	{
		int32 Pool = 0;
		int32 Index = 0;
		FVector Local = FVector::ZeroVector;
		bool bFlip = false;
		bool bOnRear = false;
		float Radius = 35.f;
		float Angle = 0.f;
	};
	struct FVehicle
	{
		int32 Spec = 0;
		int32 BodyPool = 0;
		int32 BodyIndex = 0;
		int32 RearPool = INDEX_NONE;
		int32 RearIndex = 0;
		float FrontLength = 230.f;
		float RearLength = 230.f;
		float TrailerFront = 0.f;
		float TrailerRear = 0.f;
		TArray<FWheel> Wheels;
		TArray<FVector> Spine;
		FVector TrailerAxle = FVector::ZeroVector;
		float FrontLift = 0.f;
		float RearLift = 0.f;
		FVector LastForward = FVector::ZeroVector;
		float Lean = 0.f;    // two-wheelers in bends, in radians
		bool bShown = false;
		bool bBraking = false;
	};

	UInstancedStaticMeshComponent* MakeComponent(const FString& Name, UStaticMesh* Mesh, bool bCollide, int32 CullCm);
	int32 AddToPool(int32 Pool, const FLinearColor& Tint, float Lights);
	void SetInstance(int32 Pool, int32 Index, const FTransform& Tf);
	void SetBrake(int32 Pool, int32 Index, bool bBraking);
	void SetBeacon(int32 Pool, int32 Index, bool bOn);
	bool FindGround(const FVector& Point, float& OutZ) const;

	// One component per pool, in the same order.
	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> PoolISMs;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> ParkedISMs;

	TArray<FPool> Pools;
	TArray<FVehicle> Vehicles;
	FRandomStream CallRng;
	bool bAllBeacons = false;
	bool bTrafficReady = false;
};
