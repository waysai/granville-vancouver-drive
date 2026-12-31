#include "YaletownDuetTraffic.h"
#include "YaletownStreetRules.h"
#include "YaletownWorldManager.h"

#include "CollisionQueryParams.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/HitResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Math/RandomStream.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace DuetCars
{
	enum EPaint { PaintCar, PaintTaxi, PaintWork, PaintBus, PaintCity };

	// Numbers from the Duet manifests, in cm. Axle positions are along local +Y (front). Track is half the distance between the wheels.
	struct FSpec
	{
		const TCHAR* Name;
		const TCHAR* WheelFront;
		const TCHAR* WheelRear;
		float Radius;
		float TrackFront;
		float TrackRear;
		float AxleFront;
		float AxleRear;
		float HalfWidth;
		EPaint Paint;
		int32 ParkedWeight;
	};
	enum ESpec { CompactSUV, Hatchback, Wagon, OlderSedan, Taxi, SmallEV, LargeSUV, Minivan, Pickup, DeliveryVan, CourierVan, BoxTruck, NumCars, Trolley12 = NumCars, Trolley18,
		FirstCity, Police = FirstCity, Ambulance, FireEngine, GarbageTruck, CementMixer, TowTruck, StreetSweeper, TourCoach, ShuttleBus, Motorcycle, Scooter, FoodTruck, NumSpecs };
	static const FSpec Specs[NumSpecs] =
	{
		{ TEXT("CompactSUV"),  TEXT("SM_CarWheel_Alloy17_01"),  TEXT("SM_CarWheel_Alloy17_01"),  35.5f, 80.f, 80.f, 135.5f, -132.5f, 93.f, PaintCar, 18 },
		{ TEXT("Hatchback"),   TEXT("SM_CarWheel_Alloy16_01"),  TEXT("SM_CarWheel_Alloy16_01"),  31.5f, 77.f, 77.f, 127.f, -137.f, 90.f, PaintCar, 15 },
		{ TEXT("Wagon"),       TEXT("SM_CarWheel_Alloy17_01"),  TEXT("SM_CarWheel_Alloy17_01"),  35.5f, 79.f, 79.f, 143.f, -144.f, 92.f, PaintCar, 11 },
		{ TEXT("OlderSedan"),  TEXT("SM_CarWheel_Hubcap16_01"), TEXT("SM_CarWheel_Hubcap16_01"), 33.f, 75.f, 75.f, 130.f, -140.f, 88.f, PaintCar, 17 },
		{ TEXT("Taxi"),        TEXT("SM_CarWheel_Hubcap16_01"), TEXT("SM_CarWheel_Hubcap16_01"), 33.f, 78.f, 78.f, 136.f, -144.f, 90.f, PaintTaxi, 2 },
		{ TEXT("SmallEV"),     TEXT("SM_CarWheel_Aero17_01"),   TEXT("SM_CarWheel_Aero17_01"),   34.5f, 77.f, 77.f, 128.f, -136.f, 89.f, PaintCar, 14 },
		{ TEXT("LargeSUV"),    TEXT("SM_CarWheel_Alloy18_01"),  TEXT("SM_CarWheel_Alloy18_01"),  37.5f, 85.f, 85.f, 157.5f, -142.5f, 99.f, PaintCar, 9 },
		{ TEXT("Minivan"),     TEXT("SM_CarWheel_Alloy17_01"),  TEXT("SM_CarWheel_Alloy17_01"),  35.5f, 86.f, 86.f, 153.f, -154.f, 100.f, PaintCar, 5 },
		{ TEXT("Pickup"),      TEXT("SM_CarWheel_Truck17_01"),  TEXT("SM_CarWheel_Truck17_01"),  38.5f, 86.f, 86.f, 166.f, -174.f, 100.f, PaintCar, 5 },
		{ TEXT("DeliveryVan"), TEXT("SM_CarWheel_Truck17_01"),  TEXT("SM_CarWheel_Truck17_01"),  38.5f, 87.f, 87.f, 192.f, -174.f, 101.f, PaintWork, 3 },
		{ TEXT("CourierVan"),  TEXT("SM_CarWheel_Steel16_01"),  TEXT("SM_CarWheel_Steel16_01"),  34.5f, 78.f, 78.f, 140.f, -138.f, 92.f, PaintWork, 4 },
		{ TEXT("BoxTruck"),    TEXT("SM_CarWheel_Truck17_01"),  TEXT("SM_CarWheel_Truck17_01"),  38.5f, 90.f, 100.5f, 270.f, -190.f, 108.f, PaintWork, 2 },
		{ TEXT("SM_Transport_Trolleybus12m_01"), TEXT("SM_Transport_BusWheelFront_01"), TEXT("SM_Transport_BusWheelRearDual_01"), 49.f, 106.f, 93.f, 340.f, -280.f, 131.f, PaintBus, 0 },
		{ TEXT("SM_Transport_TrolleybusArtic18mFront_01"), TEXT("SM_Transport_BusWheelFront_01"), TEXT("SM_Transport_BusWheelRearDual_01"), 49.f, 106.f, 93.f, 275.f, -375.f, 131.f, PaintBus, 0 },
		// City vehicles, maps 57 and up. With two rear axles the bend is steered from between them, see Cities.
		{ TEXT("Police"),        TEXT("SM_Car_Wheel_Police17_01"),     TEXT("SM_Car_Wheel_Police17_01"),     34.5f, 81.f, 81.f, 137.7f, -159.3f, 95.f, PaintCity, 0 },
		{ TEXT("Ambulance"),     TEXT("SM_Car_Wheel_LightTruck19_01"), TEXT("SM_Car_Wheel_LightTruck19_01"), 40.f, 87.f, 100.5f, 248.2f, -142.3f, 120.f, PaintCity, 0 },
		{ TEXT("FireEngine"),    TEXT("SM_Car_Wheel_Truck22_01"),      TEXT("SM_Car_Wheel_Truck22_01"),      51.f, 103.f, 105.f, 402.f, -183.f, 126.f, PaintCity, 0 },
		{ TEXT("GarbageTruck"),  TEXT("SM_Car_Wheel_Truck22_01"),      TEXT("SM_Car_Wheel_Truck22_01"),      51.f, 103.f, 105.f, 326.f, -179.5f, 126.f, PaintCity, 0 },
		{ TEXT("CementMixer"),   TEXT("SM_Car_Wheel_Truck22_01"),      TEXT("SM_Car_Wheel_Truck22_01"),      51.f, 103.f, 105.f, 361.7f, -145.8f, 126.f, PaintCity, 0 },
		{ TEXT("TowTruck"),      TEXT("SM_Car_Wheel_LightTruck19_01"), TEXT("SM_Car_Wheel_LightTruck19_01"), 40.f, 102.f, 108.5f, 325.f, -155.f, 122.f, PaintCity, 0 },
		{ TEXT("StreetSweeper"), TEXT("SM_Car_Wheel_Van16_01"),        TEXT("SM_Car_Wheel_Van16_01"),        35.5f, 92.f, 92.f, 195.f, -172.f, 118.f, PaintCity, 0 },
		{ TEXT("TourCoach"),     TEXT("SM_Car_Wheel_Coach22_01"),      TEXT("SM_Car_Wheel_Coach22_01"),      52.5f, 110.f, 110.f, 399.5f, -320.f, 131.f, PaintCity, 0 },
		{ TEXT("ShuttleBus"),    TEXT("SM_Car_Wheel_LightTruck19_01"), TEXT("SM_Car_Wheel_LightTruck19_01"), 40.f, 87.f, 104.f, 290.f, -140.f, 121.f, PaintCity, 0 },
		{ TEXT("MotorcycleRider"),      TEXT("SM_Car_Wheel_MotoFront_01"),    TEXT("SM_Car_Wheel_MotoRear_01"),    31.f, 0.f, 0.f, 75.6f, -68.4f, 42.f, PaintCity, 0 },
		{ TEXT("DeliveryScooterRider"), TEXT("SM_Car_Wheel_ScooterFront_01"), TEXT("SM_Car_Wheel_ScooterRear_01"), 23.f, 0.f, 0.f, 67.9f, -58.1f, 40.f, PaintCity, 0 },
		// Parked only. The open hatch is on the right, so the truck itself stands 43 cm to the left of the pivot. Track is for the front wheels.
		{ TEXT("FoodTruck"),     TEXT("SM_Car_Wheel_LightTruck19_01"), TEXT("SM_Car_Wheel_LightTruck19_01"), 40.f, 90.f, 100.5f, 261.5f, -153.5f, 178.f, PaintCity, 0 },
	};

	// Flashing lights: on a call only some of the time, or working lights that are always on.
	enum EBeacon { BeaconNone, BeaconCall, BeaconWork };
	struct FCity
	{
		FLinearColor Tint;
		float Inner;        // inner twin wheels, distance from the middle. 0 = none
		float RearRadius;
		float Axle1;        // rear axles, along local +Y
		float Axle2;        // 0 = none
		float Inner2;
		EBeacon Beacon;
	};
	static const FCity Cities[NumSpecs - FirstCity] =
	{
		{ FLinearColor(.86f, .87f, .88f), 0.f, 34.5f, -159.3f, 0.f, 0.f, BeaconCall },       // police
		{ FLinearColor(.86f, .86f, .85f), 74.5f, 40.f, -142.3f, 0.f, 0.f, BeaconCall },      // ambulance
		{ FLinearColor(.55f, .03f, .03f), 74.f, 51.f, -183.f, 0.f, 0.f, BeaconCall },        // fire engine
		{ FLinearColor(.10f, .32f, .16f), 74.f, 51.f, -112.f, -247.f, 74.f, BeaconWork },    // garbage truck
		{ FLinearColor(.82f, .82f, .80f), 74.f, 51.f, -78.3f, -213.3f, 74.f, BeaconNone },   // cement mixer
		{ FLinearColor(.06f, .06f, .07f), 83.5f, 40.f, -155.f, 0.f, 0.f, BeaconWork },       // tow truck
		{ FLinearColor(.84f, .84f, .82f), 0.f, 35.5f, -172.f, 0.f, 0.f, BeaconWork },        // street sweeper
		{ FLinearColor(.86f, .86f, .85f), 78.f, 52.5f, -270.5f, -410.5f, 0.f, BeaconNone },  // tour coach
		{ FLinearColor(.86f, .86f, .85f), 79.f, 40.f, -140.f, 0.f, 0.f, BeaconNone },        // shuttle bus
		{ FLinearColor(.45f, .05f, .05f), 0.f, 32.f, -68.4f, 0.f, 0.f, BeaconNone },         // motorcycle
		{ FLinearColor(.80f, .80f, .78f), 0.f, 23.f, -58.1f, 0.f, 0.f, BeaconNone },         // scooter
		{ FLinearColor(.85f, .70f, .20f), 74.5f, 40.f, -153.5f, 0.f, 0.f, BeaconNone },      // food truck
	};
	static bool IsTwoWheeler(int32 Spec) { return Spec == Motorcycle || Spec == Scooter; }
	// The 18 m bus: joint in each part, and the one axle of the rear part.
	static const TCHAR* Trailer = TEXT("SM_Transport_TrolleybusArtic18mRear_01");
	constexpr float HitchOnFront = -545.f, HitchOnRear = 377.5f, TrailerAxleY = -72.5f;
	constexpr float TrailerReach = HitchOnRear - TrailerAxleY;

	// Car type per traffic slot. Slots 0, 5, 10 and 15 are the buses. "Light" traffic uses the first 8, "Busy" 19.
	static const int32 SlotCars[] = { -1, OlderSedan, CompactSUV, SmallEV, Hatchback, -1, LargeSUV, Taxi, Wagon, Pickup, -1, CompactSUV, DeliveryVan, OlderSedan, Minivan, -1, SmallEV, BoxTruck, Hatchback, Taxi, CourierVan, OlderSedan, CompactSUV, LargeSUV };

	// The same for maps 57 and up: 17 of the 56 are city vehicles, 6 of them among the first 20.
	static const int32 CitySlotCars[] =
	{
		-1, OlderSedan, CompactSUV, Police, Hatchback, -1, LargeSUV, Motorcycle, Taxi, Wagon,
		-1, CompactSUV, GarbageTruck, OlderSedan, Scooter, -1, SmallEV, ShuttleBus, Pickup, Ambulance,
		Minivan, CourierVan, TowTruck, CompactSUV, Hatchback, Taxi, FireEngine, SmallEV, OlderSedan, -1,
		TourCoach, CompactSUV, DeliveryVan, LargeSUV, Motorcycle, Wagon, Taxi, CementMixer, Hatchback, -1,
		Pickup, SmallEV, StreetSweeper, CompactSUV, OlderSedan, Police, BoxTruck, Minivan, Scooter, Hatchback,
		ShuttleBus, TourCoach, LargeSUV, Motorcycle, SmallEV, Taxi
	};

	// Parked cars of the list that make way for a food truck: Robson, Davie at the park, W Cordova and Davie in the West End.
	static const FVector2D FoodTruckSpots[] = { FVector2D(-14914., -106965.), FVector2D(13128., 13582.), FVector2D(33501., -148960.), FVector2D(-98895., -97244.) };

	struct FPaintChip { FLinearColor Color; int32 Weight; };
	static const FPaintChip Chips[] =
	{
		{ FLinearColor(.86f, .87f, .88f), 20 },     // white
		{ FLinearColor(.50f, .51f, .53f), 13 },     // silver
		{ FLinearColor(.21f, .22f, .235f), 14 },    // grey
		{ FLinearColor(.075f, .08f, .09f), 13 },    // dark grey
		{ FLinearColor(.014f, .015f, .017f), 17 },  // black
		{ FLinearColor(.035f, .11f, .32f), 8 },     // blue
		{ FLinearColor(.015f, .035f, .10f), 5 },    // navy
		{ FLinearColor(.36f, .028f, .028f), 5 },    // red
		{ FLinearColor(.028f, .09f, .055f), 3 },    // green
		{ FLinearColor(.42f, .37f, .28f), 2 },      // beige
	};

	static int32 PickChip(FRandomStream& Rng)
	{
		int32 Total = 0;
		for (const FPaintChip& C : Chips) Total += C.Weight;
		int32 Roll = Rng.RandRange(0, Total - 1);
		for (int32 i = 0; i < UE_ARRAY_COUNT(Chips); ++i)
		{
			Roll -= Chips[i].Weight;
			if (Roll < 0) return i;
		}
		return 0;
	}

	static FLinearColor PaintFor(const FSpec& Spec, int32 Chip, FRandomStream& Rng)
	{
		const float Fade = Rng.FRandRange(.92f, 1.f);
		if (Spec.Paint == PaintTaxi) return FLinearColor(.95f * Fade, .72f * Fade, .10f);
		if (Spec.Paint == PaintWork) return FLinearColor(.88f * Fade, .88f * Fade, .87f * Fade);
		if (Spec.Paint == PaintBus) return FLinearColor(.22f, .42f, .47f);
		return Chips[Chip].Color;
	}

	static UStaticMesh* LoadMesh(const FString& Name)
	{
		return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Yaletown/Duet/%s.%s"), *Name, *Name), FStringView(), LOAD_Quiet | LOAD_NoWarn);
	}

	static FString BodyName(int32 Spec)
	{
		return Spec < NumCars || Spec >= FirstCity ? FString::Printf(TEXT("SM_Car_%s_01"), Specs[Spec].Name) : FString(Specs[Spec].Name);
	}

	// Rotation that points local +Y along Forward, with the top as close to Up as possible.
	static FQuat Facing(const FVector& Forward, const FVector& Up = FVector::UpVector)
	{
		return FRotationMatrix::MakeFromYZ(Forward, Up).ToQuat();
	}

	// Waiting place for unused copies: full size, so nothing is rebuilt when they return, and beyond every view distance.
	static FTransform Hidden(int32 Pool, int32 Index)
	{
		return FTransform(FVector(Index * 3000.f, Pool * 1000.f, -50000.f));
	}

	// Per-copy numbers besides the tint. Tints stay below 1.5, so older maps, where 3 to 5 repeat the tint, keep the painted plate and no flashing.
	constexpr int32 DataPlate = 3, DataBeacon = 4, DataPhase = 5;
	constexpr float BeaconOn = 2.f;
	static float RandomPlate(FRandomStream& Rng) { return float(Rng.RandRange(2, 127)); }

	constexpr int32 DataFloats = 8;
	constexpr int32 TrafficCull = 35000, ParkedCull = 26000, WheelCull = 22000;
}

UYaletownDuetTraffic::UYaletownDuetTraffic()
{
	PrimaryComponentTick.bCanEverTick = false;
}

UInstancedStaticMeshComponent* UYaletownDuetTraffic::MakeComponent(const FString& Name, UStaticMesh* Mesh, bool bCollide, int32 CullCm)
{
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(GetOwner(), FName(*Name));
	C->SetMobility(EComponentMobility::Movable);
	C->SetCollisionProfileName(bCollide ? TEXT("BlockAllDynamic") : TEXT("NoCollision"));
	C->SetCollisionEnabled(bCollide ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	C->SetCanEverAffectNavigation(false);
	C->SetCastShadow(false);
	C->bReceivesDecals = false;
	C->bAffectDistanceFieldLighting = false;
	C->bAffectDynamicIndirectLighting = false;
	C->NumCustomDataFloats = DuetCars::DataFloats;
	C->SetStaticMesh(Mesh);
	C->SetCullDistances(FMath::RoundToInt(CullCm * .95f), CullCm);
	C->RegisterComponent();
	C->SetWorldTransform(FTransform::Identity);
	return C;
}

int32 UYaletownDuetTraffic::AddToPool(int32 Pool, const FLinearColor& Tint, float Lights)
{
	FPool& P = Pools[Pool];
	const int32 Index = P.Xf.Num();
	P.Xf.Add(DuetCars::Hidden(Pool, Index));
	P.Data.Append({ Tint.R, Tint.G, Tint.B, Tint.R, Tint.G, Tint.B, 0.f, Lights });
	return Index;
}

bool UYaletownDuetTraffic::SpawnTraffic(int32 NumAgents)
{
	using namespace DuetCars;
	if (bTrafficReady) return true;
	if (!GetOwner() || !UseDuetAssets(GetWorld())) return false;

	// Everything has to be there before anything is created.
	TMap<FString, UStaticMesh*> Meshes;
	TArray<FString> Order;
	auto Need = [&](const FString& Name) -> bool
	{
		if (Meshes.Contains(Name)) return true;
		UStaticMesh* Mesh = LoadMesh(Name);
		if (!Mesh)
		{
			UE_LOG(LogTemp, Warning, TEXT("Duet traffic: %s is missing, keeping the old cars"), *Name);
			return false;
		}
		Meshes.Add(Name, Mesh);
		Order.Add(Name);
		return true;
	};
	for (int32 s = 0; s < FirstCity; ++s)
	{
		if (!Need(BodyName(s)) || !Need(Specs[s].WheelFront) || !Need(Specs[s].WheelRear)) return false;
	}
	if (!Need(Trailer)) return false;
	const bool bCity = UseStreetRules(GetWorld());
	bool bCityReady[NumSpecs] = {};
	for (int32 s = FirstCity; bCity && s < FoodTruck; ++s)
	{
		// One that is missing only costs that one: a car takes its place.
		bCityReady[s] = LoadMesh(BodyName(s)) && LoadMesh(Specs[s].WheelFront) && LoadMesh(Specs[s].WheelRear);
		if (bCityReady[s]) { Need(BodyName(s)); Need(Specs[s].WheelFront); Need(Specs[s].WheelRear); }
		else UE_LOG(LogTemp, Warning, TEXT("Duet traffic: %s or its wheels are missing, using a car"), *BodyName(s));
	}

	TMap<FString, int32> PoolOf;
	Pools.SetNum(Order.Num());
	for (int32 i = 0; i < Order.Num(); ++i) PoolOf.Add(Order[i], i);

	FRandomStream Rng(5956), PlateRng(5757);
	CallRng.Initialize(9110);
	// Test runs can ask for the city vehicles in the first slots, with every beacon on.
	const bool bTestCity = bCity && FParse::Param(FCommandLine::Get(), TEXT("TestCityCars"));
	bAllBeacons = bTestCity;
	Vehicles.SetNum(NumAgents);
	int32 Buses = 0;
	for (int32 i = 0; i < NumAgents; ++i)
	{
		FVehicle& V = Vehicles[i];
		int32 SlotCar = bCity ? CitySlotCars[i % UE_ARRAY_COUNT(CitySlotCars)] : SlotCars[i % UE_ARRAY_COUNT(SlotCars)];
		if (bTestCity && i < FoodTruck - FirstCity) SlotCar = FirstCity + i;
		if (SlotCar >= FirstCity && !bCityReady[SlotCar]) SlotCar = CompactSUV;
		if (SlotCar >= 0) V.Spec = SlotCar;
		else V.Spec = (Buses++ % 2 == 0) ? Trolley12 : Trolley18;
		const FSpec& Spec = Specs[V.Spec];
		const bool bCityCar = V.Spec >= FirstCity;
		const int32 Chip = PickChip(Rng);
		FLinearColor Tint = PaintFor(Spec, Chip, Rng);
		if (bCityCar) Tint = V.Spec == Motorcycle ? Chips[Chip].Color : Cities[V.Spec - FirstCity].Tint;
		const FString Body = BodyName(V.Spec);
		const FBox Box = Meshes[Body]->GetBoundingBox();
		V.FrontLength = float(Box.Max.Y);
		V.RearLength = float(-Box.Min.Y);
		V.BodyPool = PoolOf[Body];
		V.BodyIndex = AddToPool(V.BodyPool, Tint, 1.f);
		if (bCity)
		{
			float* Own = &Pools[V.BodyPool].Data[V.BodyIndex * DataFloats];
			Own[DataPlate] = RandomPlate(PlateRng);
			Own[DataBeacon] = bCityCar && (bAllBeacons || Cities[V.Spec - FirstCity].Beacon == BeaconWork) ? BeaconOn : 0.f;
			Own[DataPhase] = PlateRng.FRand();
		}

		const bool bBusWheels = Spec.Paint == PaintBus;
		auto AddWheel = [&](const TCHAR* Mesh, float X, float Y, bool bInner, bool bOnRear, float Radius)
		{
			FWheel W;
			W.Pool = PoolOf[FString(Mesh)];
			W.Index = AddToPool(W.Pool, FLinearColor::White, 1.f);
			W.Local = FVector(X, Y, Radius);
			// Car wheels are modelled for the right side (-X), bus wheels for the left side (+X). Inner twin wheels face the other way.
			W.bFlip = ((X > 0.f) != bBusWheels) != bInner;
			W.bOnRear = bOnRear;
			W.Radius = Radius;
			V.Wheels.Add(W);
		};
		if (IsTwoWheeler(V.Spec))
		{
			AddWheel(Spec.WheelFront, 0.f, Spec.AxleFront, false, false, Spec.Radius);
			AddWheel(Spec.WheelRear, 0.f, Spec.AxleRear, false, false, Cities[V.Spec - FirstCity].RearRadius);
			continue;
		}
		for (float Side : { 1.f, -1.f })
		{
			AddWheel(Spec.WheelFront, Side * Spec.TrackFront, Spec.AxleFront, false, false, Spec.Radius);
			if (bCityCar)
			{
				const FCity& City = Cities[V.Spec - FirstCity];
				AddWheel(Spec.WheelRear, Side * Spec.TrackRear, City.Axle1, false, false, City.RearRadius);
				if (City.Inner > 0.f) AddWheel(Spec.WheelRear, Side * City.Inner, City.Axle1, true, false, City.RearRadius);
				if (City.Axle2 < 0.f) AddWheel(Spec.WheelRear, Side * Spec.TrackRear, City.Axle2, false, false, City.RearRadius);
				if (City.Inner2 > 0.f) AddWheel(Spec.WheelRear, Side * City.Inner2, City.Axle2, true, false, City.RearRadius);
				continue;
			}
			AddWheel(Spec.WheelRear, Side * Spec.TrackRear, Spec.AxleRear, false, false, Spec.Radius);
			if (V.Spec == BoxTruck) AddWheel(Spec.WheelRear, Side * 73.5f, Spec.AxleRear, true, false, Spec.Radius);
			if (V.Spec == Trolley18) AddWheel(Spec.WheelRear, Side * Spec.TrackRear, TrailerAxleY, false, true, Spec.Radius);
		}
		if (V.Spec == Trolley18)
		{
			const FBox TrailerBox = Meshes[Trailer]->GetBoundingBox();
			V.TrailerFront = float(TrailerBox.Max.Y);
			V.TrailerRear = float(-TrailerBox.Min.Y);
			V.RearPool = PoolOf[Trailer];
			V.RearIndex = AddToPool(V.RearPool, Tint, 1.f);
		}
	}

	int32 Copies = 0;
	for (int32 p = 0; p < Pools.Num(); ++p)
	{
		const bool bWheel = Order[p].Contains(TEXT("Wheel"));
		UInstancedStaticMeshComponent* C = MakeComponent(TEXT("DuetTraffic_") + Order[p], Meshes[Order[p]], !bWheel, bWheel ? WheelCull : TrafficCull);
		PoolISMs.Add(C);
		C->SetVisibility(false);
		if (Pools[p].Xf.IsEmpty()) continue;
		C->AddInstances(Pools[p].Xf, false, true, false);
		C->SetCustomData(0, Pools[p].Xf.Num() - 1, MakeArrayView(Pools[p].Data), false);
		C->MarkRenderStateDirty();
		Copies += Pools[p].Xf.Num();
	}
	bTrafficReady = true;
	UE_LOG(LogTemp, Display, TEXT("Duet traffic ready: %d vehicles, %d copies in %d components"), Vehicles.Num(), Copies, PoolISMs.Num());
	return true;
}

bool UYaletownDuetTraffic::IsBus(int32 Agent) const { return Vehicles.IsValidIndex(Agent) && (Vehicles[Agent].Spec == DuetCars::Trolley12 || Vehicles[Agent].Spec == DuetCars::Trolley18); }
float UYaletownDuetTraffic::GetFrontLength(int32 Agent) const { return Vehicles[Agent].FrontLength; }
float UYaletownDuetTraffic::GetFrontAxle(int32 Agent) const { return DuetCars::Specs[Vehicles[Agent].Spec].AxleFront; }
float UYaletownDuetTraffic::GetRearAxle(int32 Agent) const { return -DuetCars::Specs[Vehicles[Agent].Spec].AxleRear; }
float UYaletownDuetTraffic::GetHalfWidth(int32 Agent) const { return DuetCars::Specs[Vehicles[Agent].Spec].HalfWidth; }
bool UYaletownDuetTraffic::IsElectric(int32 Agent) const { const int32 S = Vehicles[Agent].Spec; return S == DuetCars::SmallEV || S == DuetCars::Trolley12 || S == DuetCars::Trolley18; }
bool UYaletownDuetTraffic::IsLong(int32 Agent) const { return Vehicles[Agent].FrontLength + Vehicles[Agent].RearLength > 700.f; }
const TArray<FVector>& UYaletownDuetTraffic::GetSpine(int32 Agent) const { return Vehicles[Agent].Spine; }

bool UYaletownDuetTraffic::FindGround(const FVector& Point, float& OutZ) const
{
	const UWorld* World = GetWorld();
	if (!World) return false;
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(DuetGround), false);
	const FVector Reach(0.f, 0.f, 70.f);
	if (!World->LineTraceSingleByObjectType(Hit, Point + Reach, Point - Reach, FCollisionObjectQueryParams(ECC_WorldStatic), Params)) return false;
	if (Hit.bStartPenetrating || Hit.ImpactNormal.Z < .85f) return false;
	OutZ = float(Hit.ImpactPoint.Z);
	return true;
}

void UYaletownDuetTraffic::SetInstance(int32 Pool, int32 Index, const FTransform& Tf)
{
	Pools[Pool].Xf[Index] = Tf;
	Pools[Pool].bMoved = true;
}

void UYaletownDuetTraffic::SetBrake(int32 Pool, int32 Index, bool bBraking)
{
	Pools[Pool].Data[Index * DuetCars::DataFloats + 6] = bBraking ? 1.f : 0.f;
	Pools[Pool].bDataChanged = true;
}

void UYaletownDuetTraffic::SetBeacon(int32 Pool, int32 Index, bool bOn)
{
	float& Value = Pools[Pool].Data[Index * DuetCars::DataFloats + DuetCars::DataBeacon];
	const float Wanted = bOn ? DuetCars::BeaconOn : 0.f;
	if (Value == Wanted) return;
	Value = Wanted;
	Pools[Pool].bDataChanged = true;
}

FVector UYaletownDuetTraffic::PlaceVehicle(int32 Agent, const FVector& FrontAxle, const FVector& RearAxle, float MovedCm, float DeltaTime, bool bBraking, bool bGround, bool bJumped)
{
	using namespace DuetCars;
	FVehicle& V = Vehicles[Agent];
	const FSpec& Spec = Specs[V.Spec];
	bJumped |= !V.bShown;

	// The driving lanes are up to 20 cm off the real road in places. Close to the player the wheels follow the road itself.
	FVector Front = FrontAxle, Rear = RearAxle;
	auto Settle = [&](FVector& Point, float& Lift)
	{
		float Z = 0.f;
		const float Target = (bGround && FindGround(Point, Z)) ? Z - float(Point.Z) : 2.f;
		Lift = bJumped ? Target : FMath::FInterpTo(Lift, Target, DeltaTime, 8.f);
		Point.Z += Lift;
	};
	Settle(Front, V.FrontLift);
	Settle(Rear, V.RearLift);

	FVector Forward = (Front - Rear).GetSafeNormal();
	if (Forward.IsNearlyZero()) Forward = FVector::ForwardVector;
	const FVector Pivot = Rear - Forward * Spec.AxleRear;
	FVector Up = FVector::UpVector;
	if (IsTwoWheeler(V.Spec))
	{
		// Riders lean into the bend as far as their speed asks for, at most 25 degrees.
		float Target = 0.f;
		if (!bJumped && DeltaTime > KINDA_SMALL_NUMBER)
		{
			const FVector Was = V.LastForward.GetSafeNormal2D(), Now = Forward.GetSafeNormal2D();
			const float Turned = FMath::Asin(FMath::Clamp(float(FVector::CrossProduct(Was, Now).Z), -1.f, 1.f)); // positive to the right
			Target = FMath::Clamp(FMath::Atan(MovedCm * Turned / (FMath::Square(DeltaTime) * 981.f)), -.44f, .44f);
		}
		V.LastForward = Forward;
		V.Lean = bJumped ? 0.f : FMath::FInterpTo(V.Lean, Target, DeltaTime, 4.f);
		Up += FVector::CrossProduct(FVector::UpVector, Forward).GetSafeNormal() * FMath::Tan(V.Lean);
	}
	if (bJumped && V.Spec >= FirstCity && Cities[V.Spec - FirstCity].Beacon == BeaconCall)
	{
		// A fresh start, out of the player's sight: about every third one is on a call.
		SetBeacon(V.BodyPool, V.BodyIndex, bAllBeacons || CallRng.FRand() < .35f);
	}
	const FTransform BodyTf(Facing(Forward, Up), Pivot);
	SetInstance(V.BodyPool, V.BodyIndex, BodyTf);

	FTransform TrailerTf = BodyTf;
	if (V.RearPool != INDEX_NONE)
	{
		// The rear part is pulled by the joint, so its axle cuts corners a little, as on the real bus.
		const FVector Joint = BodyTf.TransformPosition(FVector(0.f, HitchOnFront, 0.f));
		if (bJumped) V.TrailerAxle = Joint - Forward * TrailerReach;
		FVector Pull = (Joint - V.TrailerAxle).GetSafeNormal();
		const float MaxBend = .64f; // cosine of 50 degrees
		if (FVector::DotProduct(Pull, Forward) < MaxBend)
		{
			const FVector Side = (Pull - Forward * FVector::DotProduct(Pull, Forward)).GetSafeNormal();
			Pull = Forward * MaxBend + Side * FMath::Sqrt(1.f - MaxBend * MaxBend);
		}
		V.TrailerAxle = Joint - Pull * TrailerReach;
		float Z = 0.f;
		if (bGround && FindGround(V.TrailerAxle, Z)) V.TrailerAxle.Z = bJumped ? Z : FMath::FInterpTo(float(V.TrailerAxle.Z), Z, DeltaTime, 8.f);
		Pull = (Joint - V.TrailerAxle).GetSafeNormal();
		TrailerTf = FTransform(Facing(Pull), Joint - Pull * HitchOnRear);
		SetInstance(V.RearPool, V.RearIndex, TrailerTf);
	}

	for (FWheel& W : V.Wheels)
	{
		W.Angle = FMath::Fmod(W.Angle + MovedCm / W.Radius, UE_TWO_PI);
		// Rolling towards +Y turns the wheel the negative way around +X.
		const FQuat Spin = FQuat(FVector(1.f, 0.f, 0.f), -W.Angle) * FQuat(FVector(0.f, 0.f, 1.f), W.bFlip ? UE_PI : 0.f);
		SetInstance(W.Pool, W.Index, FTransform(Spin, W.Local) * (W.bOnRear ? TrailerTf : BodyTf));
	}

	V.Spine.Reset();
	auto AddSpine = [&V](const FTransform& Tf, float Back, float Ahead)
	{
		const int32 Steps = FMath::Max(1, FMath::CeilToInt((Ahead - Back) / 250.f));
		for (int32 k = 0; k <= Steps; ++k) V.Spine.Add(Tf.TransformPosition(FVector(0.f, FMath::Lerp(Back, Ahead, float(k) / Steps), 0.f)));
	};
	AddSpine(BodyTf, 100.f - V.RearLength, V.FrontLength - 100.f);
	if (V.RearPool != INDEX_NONE) AddSpine(TrailerTf, 100.f - V.TrailerRear, V.TrailerFront - 100.f);

	if (bBraking != V.bBraking)
	{
		V.bBraking = bBraking;
		SetBrake(V.BodyPool, V.BodyIndex, bBraking);
		if (V.RearPool != INDEX_NONE) SetBrake(V.RearPool, V.RearIndex, bBraking);
	}
	if (!V.bShown)
	{
		V.bShown = true;
		++Pools[V.BodyPool].Shown;
		if (V.RearPool != INDEX_NONE) ++Pools[V.RearPool].Shown;
		for (const FWheel& W : V.Wheels) ++Pools[W.Pool].Shown;
	}
	return Pivot;
}

void UYaletownDuetTraffic::HideVehicle(int32 Agent)
{
	using namespace DuetCars;
	FVehicle& V = Vehicles[Agent];
	if (!V.bShown) return;
	V.bShown = false;
	V.Spine.Reset();
	SetInstance(V.BodyPool, V.BodyIndex, Hidden(V.BodyPool, V.BodyIndex));
	--Pools[V.BodyPool].Shown;
	if (V.RearPool != INDEX_NONE)
	{
		SetInstance(V.RearPool, V.RearIndex, Hidden(V.RearPool, V.RearIndex));
		--Pools[V.RearPool].Shown;
	}
	for (const FWheel& W : V.Wheels)
	{
		SetInstance(W.Pool, W.Index, Hidden(W.Pool, W.Index));
		--Pools[W.Pool].Shown;
	}
}

void UYaletownDuetTraffic::Flush()
{
	for (int32 p = 0; p < Pools.Num(); ++p)
	{
		FPool& P = Pools[p];
		UInstancedStaticMeshComponent* C = PoolISMs[p];
		if (!C || !(P.bMoved || P.bDataChanged)) continue;
		if (P.bDataChanged) C->SetCustomData(0, P.Xf.Num() - 1, MakeArrayView(P.Data), false);
		if (P.bMoved) C->BatchUpdateInstancesTransforms(0, P.Xf, true, false, true);
		if (C->IsVisible() != (P.Shown > 0)) C->SetVisibility(P.Shown > 0);
		if (P.bDataChanged) C->MarkRenderStateDirty(); // only colours and lamps need the full refresh; it costs render time every frame
		P.bMoved = P.bDataChanged = false;
	}
}

bool UYaletownDuetTraffic::SpawnParked(const AYaletownWorldManager* Manager)
{
	using namespace DuetCars;
	if (!Manager || !GetOwner() || !UseDuetAssets(GetWorld())) return false;
	if (!ParkedISMs.IsEmpty()) return true;

	UStaticMesh* Meshes[NumCars];
	float HalfLength[NumCars];
	int32 TotalWeight = 0;
	for (int32 s = 0; s < NumCars; ++s)
	{
		const FString Name = FString::Printf(TEXT("SM_CarP_%s_01"), Specs[s].Name);
		Meshes[s] = LoadMesh(Name);
		if (!Meshes[s])
		{
			UE_LOG(LogTemp, Warning, TEXT("Duet parked cars: %s is missing, keeping the old cars"), *Name);
			return false;
		}
		const FBox Box = Meshes[s]->GetBoundingBox();
		HalfLength[s] = float(FMath::Max(Box.Max.Y, -Box.Min.Y));
		TotalWeight += Specs[s].ParkedWeight;
	}

	// Food trucks take the place of a few cars on maps 57 and up. Without the models those cars stay.
	const bool bCity = UseStreetRules(GetWorld());
	UStaticMesh* TruckMesh = bCity ? LoadMesh(BodyName(FoodTruck)) : nullptr;
	UStaticMesh* TruckWheel = bCity ? LoadMesh(Specs[FoodTruck].WheelFront) : nullptr;
	const bool bTrucks = TruckMesh && TruckWheel;
	if (bCity && !bTrucks) UE_LOG(LogTemp, Warning, TEXT("Duet parked cars: the food truck or its wheels are missing, parking cars there"));
	const float TruckHalfLength = bTrucks ? float(FMath::Max(TruckMesh->GetBoundingBox().Max.Y, -TruckMesh->GetBoundingBox().Min.Y)) : 0.f;
	TArray<FTransform> TruckXf, TruckWheelXf;
	TArray<float> TruckData, TruckWheelData;
	FRandomStream PlateRng(5758);

	struct FPlaced { FVector Pos; FVector Forward; FVector Right; int32 Spec; int32 Chip; };
	TArray<FPlaced> Placed;
	TArray<FTransform> Xf[NumCars];
	TArray<float> Data[NumCars];
	FRandomStream Rng(7186);
	const TArray<FYaletownLane>& Lanes = Manager->GetLanes();

	for (const FParkedCarData& Car : Manager->GetParkedCars())
	{
		FVector Pos = Car.Location;
		const FVector Forward = FRotator(0.f, Car.YawDeg, 0.f).Vector();
		const FVector Right(-Forward.Y, Forward.X, 0.f);

		// The nearest lane gives the slope and tells kerbside parking from the angled spots in Yaletown.
		double Best = FMath::Square(1500.);
		FVector LaneDir = Forward, LanePoint = Pos;
		bool bDowntown = false, bFound = false;
		for (const FYaletownLane& Lane : Lanes)
		{
			if (FVector::DistSquared2D(Pos, Lane.Points[0]) > FMath::Square(Lane.TotalLength + 1500.f)) continue;
			for (int32 k = 1; k < Lane.Points.Num(); ++k)
			{
				const FVector Near = FMath::ClosestPointOnSegment(Pos, Lane.Points[k - 1], Lane.Points[k]);
				const double D2 = FVector::DistSquared(Pos, Near);
				if (D2 >= Best || FVector::DistSquared2D(Lane.Points[k], Lane.Points[k - 1]) < 100.) continue;
				Best = D2; LanePoint = Near; LaneDir = Lane.Points[k] - Lane.Points[k - 1]; bFound = true;
				bDowntown = Lane.FromId.StartsWith(TEXT("dt"));
			}
		}
		const FVector Along = LaneDir.GetSafeNormal2D();
		const float Grade = bFound ? float(LaneDir.Z / FMath::Max(1., LaneDir.Size2D())) : 0.f;
		const FVector LaneRight(-Along.Y, Along.X, 0.f);
		const float Offset = float(FVector::DotProduct(Pos - LanePoint, LaneRight));
		const bool bAngled = FMath::Abs(FVector::DotProduct(Along, Forward)) < .97;
		const bool bTrafficSide = Offset > 0.f; // downtown lanes run one way, on the right of the line

		auto Fits = [&](int32 s, int32 Chip, bool bVaried) -> bool
		{
			if (bAngled && HalfLength[s] > 245.f) return false;
			if (s == BoxTruck && (bAngled || bTrafficSide || !bDowntown)) return false;
			for (const FPlaced& O : Placed)
			{
				if (FVector::DistSquared2D(O.Pos, Pos) > FMath::Square(6500.)) continue;
				if (bVaried && (O.Spec == s || (O.Chip == Chip && Specs[s].Paint == PaintCar && Specs[O.Spec].Paint == PaintCar))) return false;
				const float Ahead = float(FMath::Abs(FVector::DotProduct(O.Pos - Pos, Forward)));
				const float Beside = float(FMath::Abs(FVector::DotProduct(O.Pos - Pos, Right)));
				if (Beside < 260.f && Ahead < HalfLength[s] + (O.Spec == FoodTruck ? TruckHalfLength : HalfLength[O.Spec]) + 100.f) return false;
			}
			return true;
		};
		int32 Spec = INDEX_NONE, Chip = 0;
		const bool bKerbside = bFound && bDowntown && !bAngled && FMath::Abs(FMath::Abs(Offset) - 415.f) < 30.f;
		if (bTrucks && bKerbside && FVector::DotProduct(LaneRight * Offset, Right) > 0.) // the hatch has to open over the sidewalk
		{
			for (const FVector2D& Spot : FoodTruckSpots) if (FVector2D::DistSquared(Spot, FVector2D(Pos)) < FMath::Square(100.)) Spec = FoodTruck;
		}
		for (int32 Try = 0; Try < 60 && Spec == INDEX_NONE; ++Try)
		{
			int32 Roll = Rng.RandRange(0, TotalWeight - 1), s = 0;
			while (s < NumCars - 1 && Roll >= Specs[s].ParkedWeight) Roll -= Specs[s++].ParkedWeight;
			Chip = PickChip(Rng);
			if (Fits(s, Chip, Try < 45)) Spec = s;
		}
		if (Spec == INDEX_NONE) Spec = SmallEV;

		// Tyres 15 cm from the kerb line (5.35 m from the middle of the street).
		// The food truck: tyres 5 cm from it, 69 cm to the right of the pivot.
		if (bKerbside)
			Pos += LaneRight * (FMath::Sign(Offset) * (Spec == FoodTruck ? 461.f : 520.f - Specs[Spec].HalfWidth) - Offset);

		// Stand on the road: measured under the middle and both axles, or from the slope of the lane.
		float SlopeAhead = Grade * float(FVector::DotProduct(Along, Forward));
		const float SlopeSide = Grade * float(FVector::DotProduct(Along, Right));
		const float Front = Specs[Spec].AxleFront, Rear = Specs[Spec].AxleRear;
		const FVector FrontPoint = Pos + Forward * Front + FVector(0.f, 0.f, SlopeAhead * Front);
		const FVector RearPoint = Pos + Forward * Rear + FVector(0.f, 0.f, SlopeAhead * Rear);
		float FrontZ = 0.f, RearZ = 0.f, MiddleZ = 0.f;
		if (FindGround(FrontPoint, FrontZ) && FindGround(RearPoint, RearZ) && FMath::Abs(FrontZ - FrontPoint.Z) < 30. && FMath::Abs(RearZ - RearPoint.Z) < 30.)
		{
			SlopeAhead = (FrontZ - RearZ) / (Front - Rear);
			Pos.Z = FrontZ - SlopeAhead * Front;
		}
		else if (FindGround(Pos, MiddleZ) && FMath::Abs(MiddleZ - Pos.Z) < 30.)
		{
			Pos.Z = MiddleZ;
		}
		const FVector Up = (FVector::UpVector - Forward * SlopeAhead - Right * SlopeSide).GetSafeNormal();
		const FQuat Rot = FRotationMatrix::MakeFromZY(Up, Forward).ToQuat();

		if (Spec == FoodTruck)
		{
			// Headlamps off. The material keeps the hatch lit either way.
			const FCity& City = Cities[FoodTruck - FirstCity];
			const FTransform TruckTf(Rot, Pos);
			TruckXf.Add(TruckTf);
			TruckData.Append({ City.Tint.R, City.Tint.G, City.Tint.B, RandomPlate(PlateRng), 0.f, 0.f, 0.f, 0.f });
			auto AddWheel = [&](float X, float Y, bool bFlip)
			{
				TruckWheelXf.Add(FTransform(FQuat(FVector(0.f, 0.f, 1.f), bFlip ? UE_PI : 0.f), FVector(43.1f + X, Y, City.RearRadius)) * TruckTf);
				TruckWheelData.Append({ 1.f, 1.f, 1.f, 1.f, 1.f, 1.f, 0.f, 0.f });
			};
			for (float Side : { 1.f, -1.f })
			{
				AddWheel(Side * Specs[Spec].TrackFront, Front, Side > 0.f);
				AddWheel(Side * Specs[Spec].TrackRear, Rear, Side > 0.f);
				AddWheel(Side * City.Inner, Rear, Side < 0.f);
			}
			Placed.Add({ Pos, Forward, Right, Spec, Chip });
			continue;
		}
		const FLinearColor Tint = PaintFor(Specs[Spec], Chip, Rng);
		Xf[Spec].Add(FTransform(Rot, Pos));
		if (bCity) Data[Spec].Append({ Tint.R, Tint.G, Tint.B, RandomPlate(PlateRng), 0.f, 0.f, 0.f, 0.f });
		else Data[Spec].Append({ Tint.R, Tint.G, Tint.B, Tint.R, Tint.G, Tint.B, 0.f, 0.f });
		Placed.Add({ Pos, Forward, Right, Spec, Chip });
	}

	FString Mix;
	for (int32 s = 0; s < NumCars; ++s)
	{
		if (Xf[s].IsEmpty()) continue;
		UInstancedStaticMeshComponent* C = MakeComponent(FString::Printf(TEXT("DuetParked_%s"), Specs[s].Name), Meshes[s], true, ParkedCull);
		ParkedISMs.Add(C);
		C->AddInstances(Xf[s], false, true, false);
		C->SetCustomData(0, Xf[s].Num() - 1, MakeArrayView(Data[s]), false);
		C->MarkRenderStateDirty();
		Mix += FString::Printf(TEXT(" %s=%d"), Specs[s].Name, Xf[s].Num());
	}
	if (!TruckXf.IsEmpty())
	{
		auto AddParked = [&](const TCHAR* Name, UStaticMesh* Mesh, bool bCollide, int32 CullCm, const TArray<FTransform>& Where, TArray<float>& Own)
		{
			UInstancedStaticMeshComponent* C = MakeComponent(Name, Mesh, bCollide, CullCm);
			ParkedISMs.Add(C);
			C->AddInstances(Where, false, true, false);
			C->SetCustomData(0, Where.Num() - 1, MakeArrayView(Own), false);
			C->MarkRenderStateDirty();
		};
		AddParked(TEXT("DuetParked_FoodTruck"), TruckMesh, true, ParkedCull, TruckXf, TruckData);
		AddParked(TEXT("DuetParked_FoodTruckWheel"), TruckWheel, false, WheelCull, TruckWheelXf, TruckWheelData);
		Mix += FString::Printf(TEXT(" FoodTruck=%d"), TruckXf.Num());
	}
	UE_LOG(LogTemp, Display, TEXT("Duet parked cars: %d placed%s"), Placed.Num(), *Mix);
	return true;
}
