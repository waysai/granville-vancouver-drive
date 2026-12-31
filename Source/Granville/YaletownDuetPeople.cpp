#include "YaletownDuetPeople.h"
#include "YaletownDuetTraffic.h"
#include "YaletownWorldManager.h"

#include "Algo/BinarySearch.h"
#include "Camera/PlayerCameraManager.h"
#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/HitResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace DuetFolk
{
	struct FKind
	{
		const TCHAR* Name;
		const TCHAR* Pose;
		const TCHAR* Top;      // clothes as in the Duet manifest, sRGB
		const TCHAR* Bottom;
		int32 Count;           // copies in a full pool
		float Cycle;           // cm travelled during the four poses (two steps, or one turn of the pedals)
		float SpeedMin;
		float SpeedMax;
		float PoseLift;        // half the height difference between the poses with legs apart and together, cm
	};
	// Step length is the depth of the Walk1 mesh less one shoe. Umbrellas get the largest share: this is Vancouver.
	static const FKind Kinds[] =
	{
		{ TEXT("WalkerRainShellA"), TEXT("Walk"), TEXT("2F5D50"), TEXT("3A4A63"), 5, 146.f, 125.f, 152.f, 1.5f },
		{ TEXT("WalkerParkaM"),     TEXT("Walk"), TEXT("4E4C36"), TEXT("3B3A36"), 4, 162.f, 128.f, 155.f, 1.5f },
		{ TEXT("WalkerUmbrellaF"),  TEXT("Walk"), TEXT("8A6E4E"), TEXT("2B2D33"), 9, 136.f, 112.f, 140.f, .7f },
		{ TEXT("WalkerPufferM"),    TEXT("Walk"), TEXT("23272C"), TEXT("5A5D62"), 4, 172.f, 135.f, 165.f, 2.2f },
		{ TEXT("WalkerHoodieF"),    TEXT("Walk"), TEXT("8C3B45"), TEXT("1C1C1F"), 4, 150.f, 125.f, 158.f, 1.3f },
		{ TEXT("WalkerElderM"),     TEXT("Walk"), TEXT("5B5146"), TEXT("3A3A3D"), 3, 118.f, 78.f, 98.f, .6f },
		{ TEXT("WalkerTrenchF"),    TEXT("Walk"), TEXT("9C8A6A"), TEXT("1E1F24"), 4, 152.f, 122.f, 150.f, 1.5f },
		{ TEXT("WalkerHeavyM"),     TEXT("Walk"), TEXT("2C3E5A"), TEXT("3C4A60"), 4, 140.f, 108.f, 132.f, .8f },
		{ TEXT("DogWalkerF"),       TEXT("Walk"), TEXT("B8862E"), TEXT("1F2226"), 3, 144.f, 105.f, 128.f, 1.3f },
		{ TEXT("CyclistM"),         TEXT("Ride"), TEXT("C8462B"), TEXT("2D2F33"), 6, 440.f, 440.f, 540.f, 0.f },
	};
	constexpr int32 NumKinds = UE_ARRAY_COUNT(Kinds), Cyclist = NumKinds - 1, NumPoses = 4, DataFloats = 8;

	// Other clothes seen in the set, so two people of the same kind rarely match.
	static const TCHAR* Tops[] = { TEXT("2F5D50"), TEXT("8C3B45"), TEXT("CFC7B8"), TEXT("2C3E5A"), TEXT("9C8A6A"), TEXT("5B5146"), TEXT("B8862E"), TEXT("4B4F55"), TEXT("6E7F8C"), TEXT("7A3B2E"), TEXT("3F5A3C") };
	static const TCHAR* Bottoms[] = { TEXT("3A4A63"), TEXT("3B3A36"), TEXT("2B2D33"), TEXT("5A5D62"), TEXT("6B5E4B"), TEXT("1F2226"), TEXT("2E3D57") };

	// Distances from the camera, in cm.
	constexpr float SpawnFar = 13000.f, SpawnInView = 9000.f, SpawnNear = 1600.f, Recycle = 15000.f, CellSize = 6000.f;
	constexpr int32 CullStart = 14000, CullEnd = 15000;

	static UStaticMesh* LoadMesh(const FString& Name)
	{
		return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Yaletown/Duet/%s.%s"), *Name, *Name), FStringView(), LOAD_Quiet | LOAD_NoWarn);
	}

	// Waiting place for a copy: tiny, and far enough below its last position to be past the view distance.
	static FTransform Parked(const FVector& Near)
	{
		return FTransform(FQuat::Identity, FVector(Near.X, Near.Y, Near.Z - 30000.), FVector(.001));
	}

	static FIntPoint CellOf(const FVector& P)
	{
		return FIntPoint(FMath::FloorToInt32(P.X / CellSize), FMath::FloorToInt32(P.Y / CellSize));
	}

	static FLinearColor Cloth(const TCHAR* Own, TConstArrayView<const TCHAR*> Pool, const FRandomStream& Rng)
	{
		const TCHAR* Hex = Rng.FRand() < .45f ? Own : Pool[Rng.RandHelper(Pool.Num())];
		const FLinearColor C = FLinearColor(FColor::FromHex(FString(Hex))); // converts sRGB to linear
		const float Light = float(Rng.FRandRange(.8, 1.25));
		return FLinearColor(FMath::Clamp(C.R * Light, .008f, .9f), FMath::Clamp(C.G * Light, .008f, .9f), FMath::Clamp(C.B * Light, .008f, .9f));
	}

	// The models look along local +Y.
	static FQuat FacingYaw(float DirYaw)
	{
		return FRotator(0., DirYaw - 90., 0.).Quaternion();
	}
}

UYaletownDuetPeople::UYaletownDuetPeople()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UYaletownDuetPeople::Setup(AYaletownWorldManager* InManager)
{
	using namespace DuetFolk;
	if (bReady || !InManager || !GetOwner() || !UseDuetAssets(GetWorld())) return;

	// Everything has to be there before anything is created.
	TArray<UStaticMesh*> Meshes;
	TArray<FString> Names;
	for (const FKind& K : Kinds)
	{
		for (int32 Pose = 1; Pose <= NumPoses; ++Pose)
		{
			const FString Name = FString::Printf(TEXT("SM_Ped_%s_%s%d_01"), K.Name, K.Pose, Pose);
			UStaticMesh* Mesh = LoadMesh(Name);
			if (!Mesh)
			{
				UE_LOG(LogTemp, Warning, TEXT("Duet people: %s is missing, keeping the old people"), *Name);
				return;
			}
			Meshes.Add(Mesh);
			Names.Add(Name);
		}
	}
	if (!LoadRoutes(*InManager))
	{
		UE_LOG(LogTemp, Warning, TEXT("Duet people: no walking routes, keeping the old people"));
		return;
	}
	Manager = InManager;

	const FVector Start = GetOwner()->GetActorLocation();
	for (int32 k = 0; k < NumKinds; ++k)
	{
		const int32 Count = Kinds[k].Count;
		TArray<float> Data;
		Data.Reserve(Count * DataFloats);
		for (int32 i = 0; i < Count; ++i)
		{
			const FLinearColor Top = Cloth(Kinds[k].Top, Tops, Rng);
			const FLinearColor Bottom = Cloth(Kinds[k].Bottom, Bottoms, Rng);
			Data.Append({ Top.R, Top.G, Top.B, Bottom.R, Bottom.G, Bottom.B, 0.f, 0.f });
		}
		for (int32 Pose = 0; Pose < NumPoses; ++Pose)
		{
			const int32 Index = k * NumPoses + Pose;
			FPool& Pool = Pools.AddDefaulted_GetRef();
			Pool.Xf.Init(Parked(Start), Count);

			UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(GetOwner(), FName(*(TEXT("DuetPeople_") + Names[Index])));
			C->SetMobility(EComponentMobility::Movable);
			C->SetCollisionProfileName(TEXT("NoCollision"));
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCanEverAffectNavigation(false);
			C->SetCastShadow(false);
			C->bReceivesDecals = false;
			C->bAffectDistanceFieldLighting = false;
			C->bAffectDynamicIndirectLighting = false;
			C->NumCustomDataFloats = DataFloats;
			C->SetStaticMesh(Meshes[Index]);
			C->SetCullDistances(CullStart, CullEnd);
			C->RegisterComponent();
			C->SetWorldTransform(FTransform::Identity);
			C->AddInstances(Pool.Xf, false, true, false);
			C->SetCustomData(0, Count - 1, MakeArrayView(Data), false);
			C->MarkRenderStateDirty(); // colours never change after this
			PoseISMs.Add(C);
		}
	}

	auto MakePerson = [this](int32 Kind, int32 Slot)
	{
		FPerson P;
		P.Kind = Kind;
		P.Slot = Slot;
		P.Scale = float(Rng.FRandRange(.96, 1.04));
		P.BaseSpeed = float(Rng.FRandRange(Kinds[Kind].SpeedMin, Kinds[Kind].SpeedMax));
		P.Speed = P.BaseSpeed;
		P.KeepRight = float(Rng.FRandRange(12., 42.));
		P.Travel = float(Rng.FRandRange(0., 400.));
		return P;
	};
	// Mix the kinds, so a small crowd still has variety: always take the kind that has used the smallest share of its copies.
	int32 Used[NumKinds] = {};
	for (;;)
	{
		int32 Best = INDEX_NONE;
		float BestShare = 1.f;
		for (int32 k = 0; k < Cyclist; ++k)
		{
			const float Share = (Used[k] + .5f) / Kinds[k].Count;
			if (Used[k] < Kinds[k].Count && Share < BestShare) { Best = k; BestShare = Share; }
		}
		if (Best == INDEX_NONE) break;
		Walkers.Add(MakePerson(Best, Used[Best]++));
	}
	for (int32 i = 0; i < Kinds[Cyclist].Count; ++i) Riders.Add(MakePerson(Cyclist, i));

	bReady = true;
	UE_LOG(LogTemp, Display, TEXT("Duet people ready: %d walkers, %d riders, %d walks, %d bike routes, %d components"), Walkers.Num(), Riders.Num(), Walks.Num(), Bikes.Num(), PoseISMs.Num());
}

bool UYaletownDuetPeople::LoadRoutes(const AYaletownWorldManager& Source)
{
	TArray<TArray<float>> WalkWeights, BikeWeights;
	auto Finish = [](FRoute& R)
	{
		float Total = 0.f;
		R.Cum.Reset(R.Points.Num());
		for (int32 i = 0; i < R.Points.Num(); ++i)
		{
			if (i > 0) Total += float(FVector::Dist(R.Points[i - 1], R.Points[i]));
			R.Cum.Add(Total);
		}
		R.Length = Total;
		return R.Points.Num() >= 2 && Total > 1200.f;
	};

	FString Text;
	TSharedPtr<FJsonObject> Root;
	const FString Path = FPaths::ProjectContentDir() / TEXT("Yaletown/Data/people_paths.json");
	if (FFileHelper::LoadFileToString(Text, *Path))
	{
		const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
		if (!FJsonSerializer::Deserialize(Reader, Root)) Root.Reset();
	}
	if (Root.IsValid())
	{
		// Walk points: x, y, z, free width left, free width right, how busy. Bike points: x, y, z.
		const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
		if (Root->TryGetArrayField(TEXT("walks"), List))
		{
			for (const TSharedPtr<FJsonValue>& Value : *List)
			{
				const TSharedPtr<FJsonObject> Obj = Value->AsObject();
				const TArray<TSharedPtr<FJsonValue>>* N = nullptr;
				if (!Obj.IsValid() || !Obj->TryGetArrayField(TEXT("p"), N)) continue;
				FRoute R;
				TArray<float> Weight;
				int32 Loop = 0;
				Obj->TryGetNumberField(TEXT("l"), Loop);
				R.bLoop = Loop != 0;
				for (int32 i = 0; i + 5 < N->Num(); i += 6)
				{
					R.Points.Add(FVector((*N)[i]->AsNumber(), (*N)[i + 1]->AsNumber(), (*N)[i + 2]->AsNumber()));
					R.Left.Add(float((*N)[i + 3]->AsNumber()));
					R.Right.Add(float((*N)[i + 4]->AsNumber()));
					Weight.Add(float((*N)[i + 5]->AsNumber()));
				}
				WalkOfRaw.Add(INDEX_NONE);
				if (!Finish(R)) continue;
				WalkOfRaw.Last() = Walks.Add(MoveTemp(R));
				WalkWeights.Add(MoveTemp(Weight));
			}
		}
		if (Root->TryGetArrayField(TEXT("bikes"), List))
		{
			for (const TSharedPtr<FJsonValue>& Value : *List)
			{
				const TSharedPtr<FJsonObject> Obj = Value->AsObject();
				const TArray<TSharedPtr<FJsonValue>>* N = nullptr;
				if (!Obj.IsValid() || !Obj->TryGetArrayField(TEXT("p"), N)) continue;
				FRoute R;
				double Weight = 1.;
				Obj->TryGetNumberField(TEXT("w"), Weight);
				for (int32 i = 0; i + 2 < N->Num(); i += 3)
				{
					R.Points.Add(FVector((*N)[i]->AsNumber(), (*N)[i + 1]->AsNumber(), (*N)[i + 2]->AsNumber()));
				}
				const TArray<TSharedPtr<FJsonValue>>* Stops = nullptr;
				if (Obj->TryGetArrayField(TEXT("s"), Stops))
				{
					for (int32 i = 0; i + 1 < Stops->Num(); i += 2)
					{
						R.StopDist.Add(float((*Stops)[i]->AsNumber()));
						R.StopAxis.Add(FMath::RoundToInt32((*Stops)[i + 1]->AsNumber()));
						R.StopGroup.Add(0);
					}
				}
				BikeOfRaw.Add(INDEX_NONE);
				if (!Finish(R)) continue;
				BikeOfRaw.Last() = Bikes.Num();
				TArray<float> PointWeight;
				PointWeight.Init(float(Weight), R.Points.Num());
				Bikes.Add(MoveTemp(R));
				BikeWeights.Add(MoveTemp(PointWeight));
			}
		}
	}
	if (Walks.IsEmpty())
	{
		// Without the city file, use the old central routes, but not the ones that cross roads.
		for (const FYaletownPedPath& Old : Source.GetPedPaths())
		{
			if (Old.bIsCrossing) continue;
			FRoute R;
			R.Points = Old.Points;
			R.Left.Init(0.f, R.Points.Num());
			R.Right.Init(0.f, R.Points.Num());
			if (!Finish(R)) continue;
			TArray<float> Weight;
			Weight.Init(10.f, R.Points.Num());
			Walks.Add(MoveTemp(R));
			WalkWeights.Add(MoveTemp(Weight));
		}
	}
	const FStreetRules& Rules = Source.GetStreetRules();
	if (Rules.bReady && !WalkOfRaw.IsEmpty())
	{
		for (const FStreetWalk& Raw : Rules.Walks)
		{
			if (!WalkOfRaw.IsValidIndex(Raw.Walk[0]) || !WalkOfRaw.IsValidIndex(Raw.Walk[1])) continue;
			FStreetWalk W = Raw;
			for (int32 e = 0; e < 2; ++e) W.Walk[e] = WalkOfRaw[Raw.Walk[e]];
			if (W.Walk[0] == INDEX_NONE || W.Walk[1] == INDEX_NONE) continue;
			const int32 Index = Links.Add(W);
			for (int32 e = 0; e < 2; ++e) Walks[W.Walk[e]].Links.Add(FIntPoint(Index, e));
		}
		for (const FStreetBikeStop& B : Rules.Bikes)
		{
			if (!BikeOfRaw.IsValidIndex(B.Bike) || BikeOfRaw[B.Bike] == INDEX_NONE) continue;
			FRoute& R = Bikes[BikeOfRaw[B.Bike]];
			R.StopDist.Add(B.Dist);
			R.StopAxis.Add(B.Axis);
			R.StopGroup.Add(B.Group);
		}
	}
	AddSpots(Walks, WalkWeights, 1000.f, 0.f, WalkSpots, WalkCells);
	AddSpots(Bikes, BikeWeights, 1500.f, 6000.f, BikeSpots, BikeCells);
	return !WalkSpots.IsEmpty();
}

void UYaletownDuetPeople::AddSpots(const TArray<FRoute>& Routes, const TArray<TArray<float>>& Weights, float Step, float EndGap, TArray<FSpot>& Spots, TMap<FIntPoint, TArray<int32>>& Cells)
{
	for (int32 r = 0; r < Routes.Num(); ++r)
	{
		for (float D = Step * .5f; D < Routes[r].Length - EndGap; D += Step)
		{
			FSpot S;
			FVector Dir;
			int32 Segment = 0;
			Sample(Routes[r], D, S.Pos, Dir, Segment);
			S.Route = r;
			S.Dist = D;
			S.Weight = FMath::Max(.1f, Weights[r][Segment]);
			Cells.FindOrAdd(DuetFolk::CellOf(S.Pos)).Add(Spots.Add(S));
		}
	}
}

void UYaletownDuetPeople::Sample(const FRoute& Route, float Dist, FVector& OutPos, FVector& OutDir, int32& OutSegment) const
{
	const float D = FMath::Clamp(Dist, 0.f, Route.Length);
	OutSegment = FMath::Clamp(int32(Algo::UpperBound(Route.Cum, D)) - 1, 0, Route.Points.Num() - 2);
	const FVector& A = Route.Points[OutSegment];
	const FVector& B = Route.Points[OutSegment + 1];
	const float Len = FMath::Max(1.f, Route.Cum[OutSegment + 1] - Route.Cum[OutSegment]);
	OutPos = FMath::Lerp(A, B, double(FMath::Clamp((D - Route.Cum[OutSegment]) / Len, 0.f, 1.f)));
	OutDir = (B - A).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
}

bool UYaletownDuetPeople::InView(const FVector& Point) const
{
	if (!Eye.bValid) return false;
	const FVector To = Point + FVector(0., 0., 90.) - Eye.Pos;
	return FVector::DotProduct(To.GetSafeNormal(), Eye.Forward) > Eye.CosHalf;
}

// Lists the spots within reach, with a running total of their weights. Heading is zero, or the way a moving car goes.
void UYaletownDuetPeople::FindNearby(const TArray<FSpot>& Spots, const TMap<FIntPoint, TArray<int32>>& Cells, const FVector& Center, const FVector& Heading, TArray<int32>& OutSpots, TArray<float>& OutSum) const
{
	OutSpots.Reset();
	OutSum.Reset();
	float Sum = 0.f;
	const int32 Reach = FMath::CeilToInt32(DuetFolk::SpawnFar / DuetFolk::CellSize);
	const FIntPoint Mid = DuetFolk::CellOf(Center);
	for (int32 x = -Reach; x <= Reach; ++x)
	{
		for (int32 y = -Reach; y <= Reach; ++y)
		{
			const TArray<int32>* Cell = Cells.Find(FIntPoint(Mid.X + x, Mid.Y + y));
			if (!Cell) continue;
			for (const int32 Index : *Cell)
			{
				const FVector To = Spots[Index].Pos - Center;
				if (To.SizeSquared2D() > FMath::Square(double(DuetFolk::SpawnFar)) || FMath::Abs(To.Z) > 3000.) continue;
				const bool bAhead = !Heading.IsNearlyZero() && FVector::DotProduct(To, Heading) > 0.;
				Sum += Spots[Index].Weight * (bAhead ? 4.f : 1.f);
				OutSpots.Add(Index);
				OutSum.Add(Sum);
			}
		}
	}
}

bool UYaletownDuetPeople::Spawn(FPerson& P, const TArray<FPerson>& Others, const TArray<FSpot>& Spots, const TArray<int32>& Near, const TArray<float>& Sum, float MinGap, bool bAnywhere)
{
	using namespace DuetFolk;
	if (Near.IsEmpty()) return false;
	const bool bRider = P.Kind == Cyclist;
	for (int32 Try = 0; Try < 6; ++Try)
	{
		const int32 Pick = FMath::Clamp(int32(Algo::UpperBound(Sum, Rng.FRand() * Sum.Last())), 0, Near.Num() - 1);
		const FSpot& S = Spots[Near[Pick]];
		const double FromEye = FVector::Dist(S.Pos, Eye.Pos);
		if (FromEye < SpawnNear || (!bAnywhere && FromEye < SpawnInView && InView(S.Pos))) continue;
		bool bCrowded = false;
		for (const FPerson& O : Others)
		{
			if (O.bActive && FVector::DistSquared(O.Pos, S.Pos) < FMath::Square(double(MinGap))) { bCrowded = true; break; }
		}
		if (bCrowded) continue;

		P.Route = S.Route;
		P.Dist = S.Dist + float(Rng.FRandRange(-200., 200.));
		P.Direction = bRider || Rng.FRand() < .5f ? 1.f : -1.f;
		P.Speed = P.BaseSpeed;
		P.Side = 0.f;
		P.Stuck = 0.f;
		P.bActive = true;
		P.Cross = 0;
		P.LinkRest = 0.f;
		P.OnRoad = P.StillOnRoad = 0.f;
		FVector Dir;
		int32 Segment = 0;
		Sample(bRider ? Bikes[P.Route] : Walks[P.Route], P.Dist, P.Pos, Dir, Segment);
		P.Yaw = float((Dir * P.Direction).Rotation().Yaw);
		return true;
	}
	return false;
}

void UYaletownDuetPeople::Show(FPerson& P, int32 Pose, const FTransform& Tf)
{
	const int32 First = P.Kind * DuetFolk::NumPoses;
	if (P.Pose != Pose && P.Pose != INDEX_NONE)
	{
		FPool& Old = Pools[First + P.Pose];
		Old.Xf[P.Slot] = DuetFolk::Parked(P.Pos);
		Old.bMoved = true;
	}
	P.Pose = Pose;
	FPool& Pool = Pools[First + Pose];
	Pool.Xf[P.Slot] = Tf;
	Pool.bMoved = true;
}

void UYaletownDuetPeople::Hide(FPerson& P)
{
	if (P.Pose != INDEX_NONE)
	{
		FPool& Pool = Pools[P.Kind * DuetFolk::NumPoses + P.Pose];
		Pool.Xf[P.Slot] = DuetFolk::Parked(P.Pos);
		Pool.bMoved = true;
		P.Pose = INDEX_NONE;
	}
	P.bActive = false;
}

void UYaletownDuetPeople::MoveWalker(FPerson& P, float DeltaTime, const FVector& CarPos, const FVector& CarVel, bool bHasCar)
{
	using namespace DuetFolk;
	const FRoute& R = Walks[P.Route];
	FVector Pos, Dir;
	int32 Segment = 0;
	Sample(R, P.Dist, Pos, Dir, Segment);
	FVector Across = FVector(-Dir.Y, Dir.X, 0.).GetSafeNormal();
	const float FreeLeft = FMath::Min(R.Left[Segment], R.Left[Segment + 1]);
	const float FreeRight = FMath::Min(R.Right[Segment], R.Right[Segment + 1]);

	// Keep to the right of the path, so people who meet pass each other.
	float WantSide = FMath::Clamp(P.KeepRight * P.Direction, -FreeLeft, FreeRight);
	float WantSpeed = P.BaseSpeed;
	float SideRate = 1.6f;
	if (bHasCar)
	{
		const FVector FromCar = P.Pos - CarPos;
		const double Gap = FromCar.Size2D();
		const bool bLevel = FMath::Abs(FromCar.Z) < 400.;
		const double CarSpeed = CarVel.Size2D();
		const bool bComing = CarSpeed > 150. && FVector::DotProduct(FromCar, CarVel) > 0.;
		if (bLevel && (Gap < 320. || (Gap < 950. && bComing)))
		{
			// Step away from the car. Only a car that is almost touching pushes people past the edge of the free strip.
			const float Away = FVector::DotProduct(FromCar, Across) >= 0. ? 1.f : -1.f;
			const float Limit = Gap < 420. ? 190.f : (Away > 0.f ? FreeRight : FreeLeft);
			WantSide = Away * FMath::Min(190.f, Limit);
			WantSpeed *= 1.55f;
			SideRate = 4.5f;
		}
	}
	// Do not walk through someone slower on the same path.
	for (const FPerson& O : Walkers)
	{
		if (&O == &P || !O.bActive || O.Cross != 0 || O.Route != P.Route || O.Direction != P.Direction) continue;
		const float Ahead = (O.Dist - P.Dist) * P.Direction;
		if (Ahead > 0.f && Ahead < 170.f) WantSpeed = FMath::Min(WantSpeed, O.Speed * .92f);
	}

	P.Speed = FMath::FInterpTo(P.Speed, WantSpeed, DeltaTime, 3.f);
	P.Side = FMath::FInterpTo(P.Side, WantSide, DeltaTime, SideRate);
	const float Step = P.Speed * DeltaTime;
	P.Travel += Step;
	const float Before = P.Dist;
	P.Dist += P.Direction * Step;
	// Some people cross the road here.
	P.LinkRest -= DeltaTime;
	for (const FIntPoint& L : R.Links)
	{
		const float At = Links[L.X].Dist[L.Y];
		if ((Before - At) * (P.Dist - At) > 0.f || P.LinkRest > 0.f || Rng.FRand() > .6f) continue;
		P.Cross = 1;
		P.Link = L.X;
		P.LinkEnd = L.Y;
		P.OnRoad = P.StillOnRoad = 0.f;
		P.bCountedLate = false;
		break;
	}
	if (R.bLoop)
	{
		if (P.Dist >= R.Length) P.Dist -= R.Length;
		else if (P.Dist < 0.f) P.Dist += R.Length;
	}
	else if (P.Dist >= R.Length || P.Dist <= 0.f)
	{
		P.Dist = FMath::Clamp(P.Dist, 0.f, R.Length);
		P.Direction = P.Dist <= 0.f ? 1.f : -1.f;
	}

	Sample(R, P.Dist, Pos, Dir, Segment);
	Across = FVector(-Dir.Y, Dir.X, 0.).GetSafeNormal();
	P.Pos = Pos + Across * P.Side;
	const float WantYaw = float(FMath::RadiansToDegrees(FMath::Atan2(Dir.Y * P.Direction, Dir.X * P.Direction)));
	P.Yaw = FRotator3f::NormalizeAxis(P.Yaw + FMath::FindDeltaAngleDegrees(P.Yaw, WantYaw) * FMath::Min(1.f, DeltaTime * 5.f));
	ShowWalker(P, false);
}

void UYaletownDuetPeople::ShowWalker(FPerson& P, bool bStanding)
{
	using namespace DuetFolk;
	const FKind& K = Kinds[P.Kind];
	if (bStanding)
	{
		Show(P, 1, FTransform(FacingYaw(P.Yaw), P.Pos, FVector(P.Scale)));
		return;
	}
	// Poses 1 and 3 have the legs apart (body low), 2 and 4 together (body high). A small lift joins them into one smooth rise and fall.
	const float Phase = FMath::Frac(P.Travel / (K.Cycle * P.Scale)) * NumPoses;
	const int32 Nearest = FMath::RoundToInt32(Phase);
	const int32 Pose = Nearest % NumPoses;
	const float Part = Phase - Nearest; // -0.5 to 0.5 inside the pose
	const float Lift = K.PoseLift * (1.f - FMath::Cos(Part * UE_PI)) * (Pose % 2 == 0 ? 1.f : -1.f);
	Show(P, Pose, FTransform(FacingYaw(P.Yaw), P.Pos + FVector(0., 0., Lift), FVector(P.Scale)));
}

FString UYaletownDuetPeople::DescribeCrossings() const
{
	int32 Waiting = 0;
	for (const FPerson& P : Walkers) Waiting += P.bActive && P.Cross == 2;
	return FString::Printf(TEXT("people: %d crossed, %d waiting, %d on the road, %d late, %d stepped away, longest on the road %.0f s, longest standing there %.1f s"), Crossed, Waiting, Crossers.Num(), LateOnRoad, Dodges, LongestOnRoad, LongestStill);
}

// Nobody steps out in front of a moving vehicle.
bool UYaletownDuetPeople::RoadIsSafe(const FStreetWalk& W, const FVector& CarPos, const FVector& CarVel, bool bHasCar) const
{
	const FVector Mid = (W.Curb[0] + W.Curb[1]) * .5;
	auto Comes = [&Mid](const FVector& Pos, const FVector& Vel)
	{
		const FVector To = Mid - Pos;
		const double Speed = Vel.Size2D(), Away = To.Size2D();
		if (FMath::Abs(To.Z) > 500. || Away > 6000.) return false;
		if (Away < 650.) return true;
		return Speed > 120. && Away < Speed * 2.6 + 700. && FVector::DotProduct(To, Vel) > .8 * Away * Speed;
	};
	if (bHasCar && Comes(CarPos, CarVel)) return false;
	if (const AYaletownWorldManager* Source = Manager.Get())
	{
		for (const FTrafficAgent& A : Source->GetTrafficAgents())
		{
			if (!A.bNeedsStream && Comes(A.WorldPos, A.WorldRot.Vector() * A.Speed)) return false;
		}
	}
	return true;
}

// Path point to the near curb, wait for the light, over the road, and on to the other walking path.
bool UYaletownDuetPeople::CrossRoad(FPerson& P, float DeltaTime, const FVector& CarPos, const FVector& CarVel, const FVector& CarDir, bool bHasCar)
{
	const AYaletownWorldManager* Source = Manager.Get();
	if (!Source || !Links.IsValidIndex(P.Link)) return false;
	const FStreetWalk& W = Links[P.Link];
	const FStreetNode& Node = Source->GetStreetRules().Nodes[W.Node];
	const FVector& Near = W.Curb[P.LinkEnd];
	const FVector& Far = W.Curb[1 - P.LinkEnd];
	const FVector Over = (Far - Near).GetSafeNormal2D();
	const FVector Beside(-Over.Y, Over.X, 0.);
	const double Width = FVector::Dist2D(Near, Far);
	const FVector Shift = Beside * (8. + 22. * ((P.Kind + P.Slot * 3) % 4)); // everybody keeps a little to the right
	const float Timer = Source->GetSignalTimer();
	const int32 State = FStreetRules::State(Timer, W.Axis, Node.Group);
	const float RedLeft = FStreetRules::RedLeft(Timer, W.Axis, Node.Group);
	const float RoadSpeed = FMath::Max(140.f, P.BaseSpeed * 1.12f);

	FVector Target = Near + Shift;
	float WantSpeed = P.BaseSpeed;
	bool bFace = false;      // stand and look over the road
	const FVector FromCar = P.Pos - CarPos;
	const double CarSpeed = CarVel.Size2D();
	const bool bLevel = bHasCar && FMath::Abs(FromCar.Z) < 400.;
	if (P.Cross == 1 && FVector::DistSquared2D(P.Pos, Target) < FMath::Square(25.)) P.Cross = 2;
	if (P.Cross == 2)
	{
		bFace = true;
		// Back from the curb when a car comes close.
		if (bLevel && FromCar.Size2D() < (CarSpeed > 150. && FVector::DotProduct(FromCar, CarVel) > 0. ? 900. : 260.))
		{
			Target -= Over * 170.;
			WantSpeed = 260.f;
		}
		else if (State == 2 && RedLeft > Width / RoadSpeed + 1.5f && RoadIsSafe(W, CarPos, CarVel, bHasCar))
		{
			P.Cross = 3;
			P.OnRoad = P.StillOnRoad = 0.f;
			P.bCountedLate = false;
		}
	}
	if (P.Cross == 3)
	{
		bFace = false;
		Target = Far + Shift;
		const double Left = FMath::Max(0., FVector::DotProduct(Far - P.Pos, Over));
		WantSpeed = RoadSpeed;
		if (RedLeft < Left / RoadSpeed + .5f) WantSpeed = 270.f;
		if (bLevel && CarSpeed > 150.)
		{
			// Where does the car pass? Within its path: run to the side that is quicker to reach. Just beside it: let it pass.
			const FVector Heading = CarVel.GetSafeNormal2D();
			const FVector Side(-Heading.Y, Heading.X, 0.);
			const double Along = FVector::DotProduct(FromCar, Heading), Off = FVector::DotProduct(FromCar, Side), Turn = FVector::DotProduct(Over, Side);
			if (Along > -300. && Along < CarSpeed * 1.8 + 350. && FMath::Abs(Turn) > .35)
			{
				const double OnWay = Off * FMath::Sign(Turn); // negative: the car's line is still ahead of this person
				const double Done = Width - Left;
				if (FMath::Abs(OnWay) < 190.)
				{
					const bool bOn = OnWay > 0. || (OnWay > -60. && Done > Width * .4);
					Target = bOn ? Far + Shift : Near + Shift;
					WantSpeed = 380.f;
					if (P.StillOnRoad >= 0.f) { ++Dodges; P.StillOnRoad = -2.f; }
				}
				else if (OnWay < 0. && OnWay > -420.) WantSpeed = 0.f;
			}
		}
		else if (bLevel)
		{
			// A car that stands on the crossing: walk around it by the nearest corner.
			const FVector CarSide(-CarDir.Y, CarDir.X, 0.);
			auto Local = [&](const FVector& V) { const FVector D = V - CarPos; return FVector2D(FVector::DotProduct(D, CarDir), FVector::DotProduct(D, CarSide)); };
			auto Hits = [](const FVector2D& A, const FVector2D& B)
			{
				double T0 = 0., T1 = 1.;
				for (int32 i = 0; i < 2; ++i)
				{
					const double Half = i == 0 ? 285. : 140., D = B[i] - A[i];
					if (FMath::Abs(D) < 1.e-3) { if (FMath::Abs(A[i]) >= Half) return false; continue; }
					double U = (-Half - A[i]) / D, V = (Half - A[i]) / D;
					if (U > V) Swap(U, V);
					T0 = FMath::Max(T0, U);
					T1 = FMath::Min(T1, V);
				}
				return T0 < T1;
			};
			const FVector2D A = Local(P.Pos), B = Local(Target);
			if (Hits(A, B))
			{
				double Best = DBL_MAX;
				FVector2D Go = A;
				for (const double X : { -305., 305. })
				{
					for (const double Y : { -160., 160. })
					{
						const FVector2D C(X, Y);
						const bool bInside = FMath::Abs(A.X) < 285. && FMath::Abs(A.Y) < 140.;
						if (FVector2D::Distance(A, C) < 15.) continue; // already there: on to the next corner
						const double Cost = FVector2D::Distance(A, C) + FVector2D::Distance(C, B) + (Hits(C, B) ? 1.e4 : 0.) + (!bInside && Hits(A, C) ? 1.e5 : 0.);
						if (Cost < Best) { Best = Cost; Go = C; }
					}
				}
				Target = CarPos + CarDir * Go.X + CarSide * Go.Y;
			}
		}
		if (Left < 25.) { P.Cross = 4; ++Crossed; }
	}
	FVector PathPos, PathDir;
	int32 Segment = 0;
	if (P.Cross == 4)
	{
		Sample(Walks[W.Walk[1 - P.LinkEnd]], W.Dist[1 - P.LinkEnd], PathPos, PathDir, Segment);
		Target = PathPos;
		if (FVector::DistSquared2D(P.Pos, PathPos) < FMath::Square(30.))
		{
			P.Route = W.Walk[1 - P.LinkEnd];
			P.Dist = W.Dist[1 - P.LinkEnd];
			P.Direction = Rng.FRand() < .5f ? 1.f : -1.f;
			P.Side = float(FVector::DotProduct(P.Pos - PathPos, FVector(-PathDir.Y, PathDir.X, 0.)));
			P.Cross = 0;
			P.LinkRest = 15.f;
			return true;
		}
	}

	const FVector To = (Target - P.Pos) * FVector(1., 1., 0.);
	const float Reach = float(To.Size());
	const bool bThere = Reach < 12.f;
	P.Speed = FMath::FInterpTo(P.Speed, bThere ? 0.f : WantSpeed, DeltaTime, WantSpeed > 300.f ? 9.f : 5.f);
	const float Step = FMath::Min(P.Speed * DeltaTime, Reach);
	const FVector Way = To.GetSafeNormal();
	const FVector Old = P.Pos;
	P.Pos += Way * Step;
	P.Travel += Step;
	// Height: road level between the curbs, a step up at either side.
	const double Along = FVector::DotProduct(P.Pos - Near, Over);
	double Height;
	if (P.Cross == 4) Height = FMath::FInterpTo(float(P.Pos.Z), float(PathPos.Z), DeltaTime, 8.f);
	else
	{
		Height = FMath::Lerp(Near.Z, Far.Z, FMath::Clamp(Along / Width, 0., 1.)) - 15. * FMath::Clamp(FMath::Min(Along - 45., Width - Along - 45.) / 12., 0., 1.);
		Height = FMath::FInterpTo(float(P.Pos.Z), float(Height), DeltaTime, 14.f);
	}
	P.Pos.Z = Height;
	const FVector Look = bFace && Step < 1.f ? Over : Way;
	if (!Look.IsNearlyZero())
	{
		const float WantYaw = float(FMath::RadiansToDegrees(FMath::Atan2(Look.Y, Look.X)));
		P.Yaw = FRotator3f::NormalizeAxis(P.Yaw + FMath::FindDeltaAngleDegrees(P.Yaw, WantYaw) * FMath::Min(1.f, DeltaTime * 6.f));
	}
	if (P.Cross == 3 && Along > 50. && Along < Width - 50.)
	{
		Crossers.Add({ P.Pos, Way * P.Speed });
		P.OnRoad += DeltaTime;
		if (P.StillOnRoad < 0.f) P.StillOnRoad = FMath::Min(-.001f, P.StillOnRoad + DeltaTime);
		else P.StillOnRoad = P.Speed < 25.f ? P.StillOnRoad + DeltaTime : 0.f;
		if (P.StillOnRoad > -.01f && P.StillOnRoad < 0.f) P.StillOnRoad = 0.f;
		LongestStill = FMath::Max(LongestStill, P.StillOnRoad);
		LongestOnRoad = FMath::Max(LongestOnRoad, P.OnRoad);
		if (State == 0 && !P.bCountedLate) { P.bCountedLate = true; ++LateOnRoad; }
	}
	ShowWalker(P, P.Speed < 15.f);
	return true;
}

void UYaletownDuetPeople::MoveRider(FPerson& P, float DeltaTime, const FVector& CarPos, const FVector& CarVel, bool bHasCar)
{
	using namespace DuetFolk;
	const FKind& K = Kinds[P.Kind];
	const FRoute& R = Bikes[P.Route];
	const float YawRad = FMath::DegreesToRadians(P.Yaw);
	const FVector Forward(FMath::Cos(YawRad), FMath::Sin(YawRad), 0.);
	const FVector RightSide(-Forward.Y, Forward.X, 0.);
	float WantSpeed = P.BaseSpeed;
	float WantSide = 0.f;

	// Red or amber light ahead.
	if (const AYaletownWorldManager* Source = Manager.Get())
	{
		for (int32 i = 0; i < R.StopDist.Num(); ++i)
		{
			const float Ahead = R.StopDist[i] - P.Dist;
			if (Ahead > -20.f && Ahead < 1100.f && Source->GetSignalState(R.StopAxis[i], R.StopGroup[i]) != 0) WantSpeed = FMath::Min(WantSpeed, FMath::Max(0.f, Ahead * .9f - 20.f));
		}
	}
	// The end of the route.
	WantSpeed = FMath::Min(WantSpeed, FMath::Max(0.f, (R.Length - P.Dist) * .9f - 20.f));

	// Cars in the way: a ball rolled along the lane finds traffic, parked cars and the player.
	if (const UWorld* World = GetWorld())
	{
		FCollisionObjectQueryParams Objects;
		Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
		Objects.AddObjectTypesToQuery(ECC_Vehicle);
		Objects.AddObjectTypesToQuery(ECC_Pawn);
		Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
		const FVector From = P.Pos + Forward * 100. + FVector(0., 0., 85.);
		FHitResult Hit;
		if (World->SweepSingleByObjectType(Hit, From, From + Forward * 800., FQuat::Identity, Objects, FCollisionShape::MakeSphere(38.f), FCollisionQueryParams(FName(TEXT("DuetRider")), false)))
		{
			WantSpeed = FMath::Min(WantSpeed, FMath::Max(0.f, float(Hit.Distance) - 130.f));
		}
	}
	// Give the player's car room when it passes.
	if (bHasCar)
	{
		const FVector ToCar = CarPos - P.Pos;
		const double Along = FVector::DotProduct(ToCar, Forward);
		const double Beside = FVector::DotProduct(ToCar, RightSide);
		if (FMath::Abs(ToCar.Z) < 400. && FMath::Abs(Along) < 1000. && Beside < 40. && Beside > -330. && CarVel.SizeSquared2D() > FMath::Square(100.)) WantSide = 42.f;
	}

	P.Speed = FMath::FInterpConstantTo(P.Speed, WantSpeed, DeltaTime, WantSpeed < P.Speed ? 520.f : 130.f);
	P.Side = FMath::FInterpTo(P.Side, WantSide, DeltaTime, 2.2f);
	const float Step = P.Speed * DeltaTime;
	P.Stuck = P.Speed < 20.f ? P.Stuck + DeltaTime : 0.f;
	P.Travel += Step;
	P.Dist = FMath::Min(P.Dist + Step, R.Length);

	FVector Pos, Dir;
	int32 Segment = 0;
	Sample(R, P.Dist, Pos, Dir, Segment);
	P.Pos = Pos + FVector(-Dir.Y, Dir.X, 0.).GetSafeNormal() * P.Side;
	const float WantYaw = float(FMath::RadiansToDegrees(FMath::Atan2(Dir.Y, Dir.X)));
	P.Yaw = FRotator3f::NormalizeAxis(P.Yaw + FMath::FindDeltaAngleDegrees(P.Yaw, WantYaw) * FMath::Min(1.f, DeltaTime * 5.f));

	const float NewYaw = FMath::DegreesToRadians(P.Yaw);
	const FVector Slope = FVector(FMath::Cos(NewYaw), FMath::Sin(NewYaw), Dir.Z).GetSafeNormal();
	const int32 Pose = FMath::FloorToInt32(FMath::Frac(P.Travel / K.Cycle) * NumPoses) % NumPoses;
	Show(P, Pose, FTransform(FRotationMatrix::MakeFromYZ(Slope, FVector::UpVector).ToQuat(), P.Pos, FVector(P.Scale)));
}

void UYaletownDuetPeople::Flush()
{
	for (int32 i = 0; i < Pools.Num(); ++i)
	{
		if (!Pools[i].bMoved) continue;
		Pools[i].bMoved = false;
		// Marks the copies as changed once for the whole component. Moves need no rebuild of the render state.
		if (UInstancedStaticMeshComponent* C = PoseISMs[i]) C->BatchUpdateInstancesTransforms(0, Pools[i].Xf, true, false, true);
	}
}

void UYaletownDuetPeople::Update(float DeltaTime, APawn* PlayerPawn, float Density)
{
	using namespace DuetFolk;
	if (!bReady) return;
	const UWorld* World = GetWorld();
	if (!World) return;

	const bool bHasCar = PlayerPawn != nullptr;
	const FVector CarPos = bHasCar ? PlayerPawn->GetActorLocation() : FVector::ZeroVector;
	const FVector CarVel = bHasCar ? PlayerPawn->GetVelocity() : FVector::ZeroVector;
	Eye.bValid = false;
	if (const APlayerController* PC = World->GetFirstPlayerController())
	{
		if (const APlayerCameraManager* Camera = PC->PlayerCameraManager)
		{
			Eye.Pos = Camera->GetCameraLocation();
			Eye.Forward = Camera->GetCameraRotation().Vector();
			// Half the picture's width plus a margin, so nobody appears at its edge.
			Eye.CosHalf = FMath::Cos(FMath::DegreesToRadians(FMath::Clamp(Camera->GetFOVAngle() * .5f + 14.f, 30.f, 88.f)));
			Eye.bValid = true;
		}
	}
	if (!Eye.bValid)
	{
		if (!bHasCar) return;
		Eye.Pos = CarPos;
	}

	const float Amount = FMath::Clamp(Density, 0.f, 1.f);
	const bool bFast = CarVel.SizeSquared2D() > FMath::Square(700.);
	const bool bJumped = FVector::DistSquared2D(LastCenter, Eye.Pos) > FMath::Square(6000.);
	NearTimer -= DeltaTime;
	if (bJumped || Amount <= 0.f) bFillNow = true;
	if (NearTimer <= 0.f || bJumped)
	{
		NearTimer = .5f;
		LastCenter = Eye.Pos;
		const FVector Heading = bFast ? CarVel.GetSafeNormal2D() : FVector::ZeroVector;
		FindNearby(WalkSpots, WalkCells, Eye.Pos, Heading, NearWalk, NearWalkSum);
		FindNearby(BikeSpots, BikeCells, Eye.Pos, Heading, NearBike, NearBikeSum);
	}

	// Busy streets get the full number, quiet ones about half, and nobody is squeezed onto a short bit of sidewalk.
	float Busy = 0.f;
	for (const int32 Index : NearWalk) Busy += WalkSpots[Index].Weight;
	Busy = NearWalk.IsEmpty() ? 0.f : Busy / NearWalk.Num();
	const float Share = FMath::GetMappedRangeValueClamped(FVector2f(8.f, 20.f), FVector2f(.55f, 1.f), Busy);
	const int32 WantWalkers = FMath::Min(FMath::RoundToInt32(Amount * Share * Walkers.Num()), NearWalk.Num() / 2);
	const int32 WantRiders = FMath::Min(FMath::CeilToInt32(Amount * Riders.Num() - .01f), NearBike.Num() / 6);

	auto Turnover = [&](TArray<FPerson>& People, int32 Want, const TArray<FSpot>& Spots, const TArray<int32>& Near, const TArray<float>& Sum, float MinGap)
	{
		for (int32 i = 0; i < People.Num(); ++i)
		{
			FPerson& P = People[i];
			if (!P.bActive) continue;
			const double Gap = FVector::Dist(P.Pos, Eye.Pos);
			const bool bSeen = Gap < SpawnInView && InView(P.Pos);
			const bool bLeftBehind = !bSeen && bFast && Gap > 6000. && FVector::DotProduct(P.Pos - Eye.Pos, CarVel) < 0.;
			const bool bStuck = !bSeen && P.Stuck > 8.f;
			if (Amount <= 0.f || Gap > Recycle || bLeftBehind || bStuck || (i >= Want && !bSeen)) Hide(P);
		}
		// Except for that first filling, people only appear unseen or far away.
		int32 Budget = bFillNow ? Want : 3;
		for (int32 i = 0; i < Want && Budget > 0; ++i)
		{
			if (People[i].bActive) continue;
			--Budget;
			Spawn(People[i], People, Spots, Near, Sum, MinGap, bFillNow);
		}
	};
	Turnover(Walkers, WantWalkers, WalkSpots, NearWalk, NearWalkSum, 260.f);
	Turnover(Riders, WantRiders, BikeSpots, NearBike, NearBikeSum, 2500.f);
	if (Amount > 0.f && !NearWalk.IsEmpty()) bFillNow = false;

	const float Dt = FMath::Min(DeltaTime, .1f);
	const FVector CarDir = bHasCar ? PlayerPawn->GetActorForwardVector().GetSafeNormal2D() : FVector::ForwardVector;
	Crossers.Reset();
	for (FPerson& P : Walkers)
	{
		if (!P.bActive) continue;
		if (P.Cross == 0 || !CrossRoad(P, Dt, CarPos, CarVel, CarDir, bHasCar)) MoveWalker(P, Dt, CarPos, CarVel, bHasCar);
	}
	for (FPerson& P : Riders) if (P.bActive) MoveRider(P, Dt, CarPos, CarVel, bHasCar);
	Flush();
}

int32 UYaletownDuetPeople::CountNear(const FVector& Pos, float Radius) const
{
	int32 N = 0;
	for (const FPerson& P : Walkers) N += P.bActive && FVector::DistSquared2D(P.Pos, Pos) < FMath::Square(double(Radius)) ? 1 : 0;
	return N;
}
