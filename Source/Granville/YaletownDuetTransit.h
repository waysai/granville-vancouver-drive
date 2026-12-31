#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "YaletownDuetTransit.generated.h"

class APawn;
class AYaletownWorldManager;
class UInstancedStaticMeshComponent;
class UStaticMesh;

// SkyTrain, SeaBus, False Creek ferries and the floatplane, drawn with the Duet models. Models face local +Y.
// Each train and each boat has its own instanced component, so its bounds stay small. Nothing here collides.
UCLASS(ClassGroup = (Yaletown))
class GRANVILLE_API UYaletownDuetTransit : public UActorComponent
{
	GENERATED_BODY()

public:
	UYaletownDuetTransit();

	// Creates nothing when the map is too old or a model is missing.
	void Setup(AYaletownWorldManager* Manager);
	// Density is not used: there are only ten moving pieces.
	void Update(float DeltaTime, APawn* PlayerPawn, float Density);
	bool HasVisuals() const { return bReady; }
	// Where each running train is nearest to a place, and where the boats are, for their sound.
	void GetSoundSources(const FVector& Near, TArray<FVector, TInlineAllocator<2>>& OutTrains, TArray<FVector, TInlineAllocator<3>>& OutBoats) const;

private:
	struct FTrain
	{
		bool bEast = true;
		float Phase = 0.f;
		TArray<FTransform> Xf;
	};
	struct FBoat
	{
		// A closed loop: the last point is the first one again.
		TArray<FVector> Points;
		TArray<float> Cum;
		TArray<float> Stops;
		TArray<float> Limits;
		int32 NextStop = 0;
		float Dist = 0.f;
		float ToStop = 0.f;
		float Speed = 0.f;
		float MaxSpeed = 600.f;
		float Accel = 40.f;
		float DwellSec = 12.f;
		float Wait = 0.f;
		float Scale = 1.f;
		// Half the distance between the two points that give the heading.
		float HalfChord = 300.f;
	};

	UInstancedStaticMeshComponent* MakeComponent(const TCHAR* Name, UStaticMesh* Mesh, int32 Count, int32 CullCm);
	// The level direction of a boat at a distance along its loop, and the middle of the boat.
	FVector BoatHeading(const FBoat& Boat, float Dist, FVector* OutPos = nullptr) const;
	void AddBoat(const FIntPoint* Points, int32 NumPoints, TArray<float> Stops, float Scale, float MaxSpeed, float DwellSec, float HalfLength);
	void UpdateTrain(int32 Index, float DeltaTime);
	void UpdateBoat(int32 Index, float DeltaTime);
	void UpdatePlane(float DeltaTime);

	UPROPERTY(Transient)
	TObjectPtr<AYaletownWorldManager> CityManager;

	// In the same order as Trains and Boats.
	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> TrainISMs;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> BoatISMs;

	UPROPERTY(Transient)
	TObjectPtr<UInstancedStaticMeshComponent> PlaneISM;

	TArray<FTrain> Trains;
	TArray<FBoat> Boats;
	float PlaneAngle = 1.f;
	bool bReady = false;
};
