#include "YaletownWorldManager.h"
#include "UnrealClient.h"
#include "Algo/Reverse.h"
#include "YaletownDriveHUD.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Dom/JsonObject.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Components/LocalLightComponent.h"
#include "Engine/Light.h"
#include "UObject/UObjectIterator.h"
#include "YaletownDrivingFxComponent.h"
#include "YaletownDuetPeople.h"
#include "YaletownDuetTraffic.h"
#include "YaletownDuetTransit.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

static constexpr int32 kMaxTrafficAgents = 24;
static constexpr int32 kMaxDuetTraffic = 56;   // the new cars: 20 on "Light", 45 on "Busy"
static constexpr int32 kMaxPedAgents = 40;
static constexpr float kSignalCycleSec = 24.0f;

AYaletownWorldManager::AYaletownWorldManager()
{
	PrimaryActorTick.bCanEverTick = true;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	SetRootComponent(RootScene);

	VehicleRig = CreateDefaultSubobject<UYaletownVehicleRigComponent>(TEXT("VehicleRig"));
	DrivingFx = CreateDefaultSubobject<UYaletownDrivingFxComponent>(TEXT("DrivingFx"));
	AudioSys = CreateDefaultSubobject<UYaletownAudioComponent>(TEXT("AudioSys"));
	AutopilotHud = CreateDefaultSubobject<UYaletownAutopilotComponent>(TEXT("AutopilotHud"));

	DuetTraffic = CreateDefaultSubobject<UYaletownDuetTraffic>(TEXT("DuetTraffic"));
	DuetPeople = CreateDefaultSubobject<UYaletownDuetPeople>(TEXT("DuetPeople"));
	DuetTransit = CreateDefaultSubobject<UYaletownDuetTransit>(TEXT("DuetTransit"));

	auto MakeISM = [this](const TCHAR* Name, bool bCollision, bool bCastShadow)
	{
		UInstancedStaticMeshComponent* ISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(Name);
		ISM->SetupAttachment(RootScene);
		ISM->SetMobility(EComponentMobility::Movable);
		ISM->SetCastShadow(bCastShadow);
		ISM->bReceivesDecals = false;
		ISM->SetCollisionEnabled(bCollision ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
		ISM->SetCollisionProfileName(bCollision ? TEXT("BlockAllDynamic") : TEXT("NoCollision"));
		return ISM;
	};

	TrafficSportsISM = MakeISM(TEXT("TrafficSportsISM"), true, false);
	TrafficOffroadISM = MakeISM(TEXT("TrafficOffroadISM"), true, false);
	TrafficTaxiISM = MakeISM(TEXT("TrafficTaxiISM"), true, false);
	TrafficGlassISM = MakeISM(TEXT("TrafficGlassISM"), false, false);
	BusBodyISM = MakeISM(TEXT("BusBodyISM"), true, false);
	BusStripeISM = MakeISM(TEXT("BusStripeISM"), false, false);
	BusGlassISM = MakeISM(TEXT("BusGlassISM"), false, false);
	BusLightsISM = MakeISM(TEXT("BusLightsISM"), false, false);
	BusTailISM = MakeISM(TEXT("BusTailISM"), false, false);
	ParkedBodyISM = MakeISM(TEXT("ParkedBodyISM"), true, false);
	ParkedBodySilverISM = MakeISM(TEXT("ParkedBodySilverISM"), true, false);
	ParkedBodyBlueISM = MakeISM(TEXT("ParkedBodyBlueISM"), true, false);
	ParkedBodyWhiteISM = MakeISM(TEXT("ParkedBodyWhiteISM"), true, false);
	ParkedGlassISM = MakeISM(TEXT("ParkedGlassISM"), false, false);
	ParkedTrimISM = MakeISM(TEXT("ParkedTrimISM"), false, false);
	ParkedWheelISM = MakeISM(TEXT("ParkedWheelISM"), false, false);
	TrafficHeadlightISM = MakeISM(TEXT("TrafficHeadlightISM"), false, false);
	TrafficTaillightISM = MakeISM(TEXT("TrafficTaillightISM"), false, false);
	SignalGreenISM = MakeISM(TEXT("SignalGreenISM"), false, false);
	SignalAmberISM = MakeISM(TEXT("SignalAmberISM"), false, false);
	SignalRedISM = MakeISM(TEXT("SignalRedISM"), false, false);
	PedBodyISM = MakeISM(TEXT("PedBodyISM"), false, false);
	PedUmbrellaISM = MakeISM(TEXT("PedUmbrellaISM"), false, false);
	CheckpointISM = MakeISM(TEXT("CheckpointISM"), false, false);
	SkyTrainBodyISM = MakeISM(TEXT("SkyTrainBodyISM"), false, false);
	SkyTrainStripeISM = MakeISM(TEXT("SkyTrainStripeISM"), false, false);
	SkyTrainGlassISM = MakeISM(TEXT("SkyTrainGlassISM"), false, false);
	SkyTrainLightsISM = MakeISM(TEXT("SkyTrainLightsISM"), false, false);
	SkyTrainTailISM = MakeISM(TEXT("SkyTrainTailISM"), false, false);
	SeaBusBodyISM = MakeISM(TEXT("SeaBusBodyISM"), false, false);
	SeaBusGlassISM = MakeISM(TEXT("SeaBusGlassISM"), false, false);
	SeaBusGlowISM = MakeISM(TEXT("SeaBusGlowISM"), false, false);
	FloatplaneBodyISM = MakeISM(TEXT("FloatplaneBodyISM"), false, false);
	FloatplaneTrimISM = MakeISM(TEXT("FloatplaneTrimISM"), false, false);
	AquabusBodyISM = MakeISM(TEXT("AquabusBodyISM"), false, false);
	AquabusGlassISM = MakeISM(TEXT("AquabusGlassISM"), false, false);
}

void AYaletownWorldManager::BeginPlay()
{
	Super::BeginPlay();

	ApplyDefaultDensity();
	SetupVisualMeshes();
	if (LoadTrafficGraph())
	{
		if (UseStreetRules(GetWorld())) StreetRules.Load(LaneOfRaw, Lanes.Num());
		SpawnTrafficPool();
        // Approximate lights on the new streets. Leave authored lighting in the core.
        for (const auto& Lane : Lanes)
        {
            if (!Lane.FromId.StartsWith(TEXT("dt"))) continue;
            for (float S=1450.f; S<Lane.TotalLength-750.f; S+=3100.f)
            {
                FVector P,D;
                SamplePolyline(Lane.Points,Lane.CumDist,S,P,D);
                bool Core=false;
                for (const auto& Existing : Lanes)
                {
                    if (Existing.FromId.StartsWith(TEXT("dt"))) break;
                    for (const FVector& V : Existing.Points)
                        if (FVector::DistSquared2D(V,P)<FMath::Square(3200.)) { Core=true; break; }
                    if (Core) break;
                }
                if (!Core) CityLights.Add(P+FVector(-D.Y*425,D.X*425,640));
            }
        }
        for (int32 i=0;i<14 && CityLights.Num();++i)
        {
            auto* Lamp=NewObject<UPointLightComponent>(this);
            Lamp->SetMobility(EComponentMobility::Movable);
            Lamp->SetCastShadows(false);
            Lamp->SetVisibility(false);
            Lamp->SetIntensityUnits(ELightUnits::Lumens);
            Lamp->SetAttenuationRadius(2150.f);
            Lamp->SetSourceRadius(16.f);
            Lamp->RegisterComponent();
            LightPool.Add(Lamp);
        }
		for (int32 li = 0; li < Lanes.Num(); ++li)
		{
			const FYaletownLane& L = Lanes[li];
			if ((L.FromId.StartsWith(TEXT("sp_")) || L.FromId.StartsWith(TEXT("br_")) || L.FromId.StartsWith(TEXT("lg_")) || L.FromId.StartsWith(TEXT("gi_"))) && L.Points.Num() >= 2)
			{
				CityLights.Add(L.Points[L.Points.Num() / 2] + FVector(0.f, 0.f, 760.f));
			}
		}
		SpawnParkedCars();
		SpawnSignalHeads();
		SpawnStreetLamps();
		SpawnPedestrianPool();
		InitSkyTrainPool();
		InitHarborPool();
		LoadCorridorLights();
		LoadBestTimes();
		if (FParse::Param(FCommandLine::Get(), TEXT("TestEvent"))) { CycleCheckpointCircuit(nullptr); }
		// The Duet people, trains and boats create their own copies. Where they do, the old shapes are not needed.
		if (DuetPeople)
		{
			DuetPeople->Setup(this);
			if (DuetPeople->HasVisuals())
			{
				PedAgents.Reset();
				PedBodyISM->ClearInstances();
				PedUmbrellaISM->ClearInstances();
			}
		}
		if (DuetTransit)
		{
			DuetTransit->Setup(this);
			if (DuetTransit->HasVisuals())
			{
				for (UInstancedStaticMeshComponent* Old : { SkyTrainBodyISM.Get(), SkyTrainStripeISM.Get(), SkyTrainGlassISM.Get(), SkyTrainLightsISM.Get(), SkyTrainTailISM.Get(),
					SeaBusBodyISM.Get(), SeaBusGlassISM.Get(), SeaBusGlowISM.Get(), FloatplaneBodyISM.Get(), FloatplaneTrimISM.Get(), AquabusBodyISM.Get(), AquabusGlassISM.Get() })
				{
					if (Old) Old->ClearInstances();
				}
			}
		}
	}
	if (AutopilotHud)
	{
		AutopilotHud->InitRoutes(LoopRoute, HillRoute, TourRoute, StanleyRoute);
	}
	DrivingFx->Setup();
	if (AudioSys)
	{
		AudioSys->InitAudio(bEnableAudio);
	}
	WeatherMPC = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Yaletown/Materials/MPC_Weather.MPC_Weather"), FStringView(), LOAD_Quiet | LOAD_NoWarn);
	InitWeatherMIDs();
	SyncWeatherMaterials(true);
}

void AYaletownWorldManager::InitWeatherMIDs()
{
	WeatherMIDs.Reset();
	if (!GetWorld()) return;
	TMap<UMaterialInterface*, UMaterialInstanceDynamic*> SharedMap;
	// Any city material that exposes a weather parameter is driven, so new materials need no name list here.
	for (TObjectIterator<UStaticMeshComponent> It; It; ++It)
	{
		UStaticMeshComponent* SMC = *It;
		if (!IsValid(SMC) || SMC->GetWorld() != GetWorld() || !SMC->GetOwner() || SMC->GetOwner()->IsA<APawn>()) continue;
		const int32 NumMats = SMC->GetNumMaterials();
		for (int32 si = 0; si < NumMats; ++si)
		{
			UMaterialInterface* BaseMat = SMC->GetMaterial(si);
			if (!BaseMat || BaseMat->IsA<UMaterialInstanceDynamic>()) continue;
			float Unused = 0.f;
			const bool bWeatherAware = BaseMat->GetScalarParameterValue(FMaterialParameterInfo(TEXT("NightFactor")), Unused)
				|| BaseMat->GetScalarParameterValue(FMaterialParameterInfo(TEXT("Wetness")), Unused);
			if (!bWeatherAware) continue;
			UMaterialInstanceDynamic** Found = SharedMap.Find(BaseMat);
			UMaterialInstanceDynamic* Mid = Found ? *Found : nullptr;
			if (!Mid)
			{
				Mid = UMaterialInstanceDynamic::Create(BaseMat, this);
				if (Mid)
				{
					SharedMap.Add(BaseMat, Mid);
					WeatherMIDs.Add(Mid);
				}
			}
			if (Mid)
			{
				SMC->SetMaterial(si, Mid);
			}
		}
	}
	UE_LOG(LogTemp, Display, TEXT("WeatherMIDs bound: %d shared weather-reactive materials"), WeatherMIDs.Num());
}

void AYaletownWorldManager::SyncWeatherMaterials(bool bForceLightRefresh)
{
	const float Wet = FMath::Clamp(RoadWetness, 0.0f, 1.0f);
	const float Night = FMath::Clamp(NightLightScale, 0.0f, 1.0f);
	const float Rip = FMath::Clamp(RainFactor, 0.0f, 1.0f);
	for (UMaterialInstanceDynamic* Mid : WeatherMIDs)
	{
		if (!IsValid(Mid)) continue;
		Mid->SetScalarParameterValue(TEXT("Wetness"), Wet);
		// Lit signs on Robson were tuned when most street lights were missing. Rooms keep a small lamp glow by day, not a full one.
		const FString Name = Mid->Parent ? Mid->Parent->GetName() : FString();
		const float Cap = (Name == TEXT("M_MarqueeSign") || Name == TEXT("M_RobsonGlow")) ? .22f : 1.f;
		Mid->SetScalarParameterValue(TEXT("NightFactor"), (Night - .13f * (1.f - Night)) * Cap);
		Mid->SetScalarParameterValue(TEXT("RainRipples"), Rip);
	}
	if (WeatherMPC && GetWorld())
	{
		UKismetMaterialLibrary::SetScalarParameterValue(GetWorld(), WeatherMPC, TEXT("Wetness"), Wet);
		UKismetMaterialLibrary::SetScalarParameterValue(GetWorld(), WeatherMPC, TEXT("NightFactor"), Night);
		UKismetMaterialLibrary::SetScalarParameterValue(GetWorld(), WeatherMPC, TEXT("RainRipples"), Rip);
	}
	if (VehicleRig) VehicleRig->LampNightScale = Night;
	if (GetWorld())
	{
		// Hand-placed street and restaurant lights in the map used to burn at full strength all day.
		if (PlacedLights.IsEmpty())
		{
			for (TActorIterator<ALight> It(GetWorld()); It; ++It)
				if (ULocalLightComponent* L = Cast<ULocalLightComponent>(It->GetLightComponent())) PlacedLights.Add(L, L->Intensity);
		}
		for (auto& Pair : PlacedLights)
			if (ULocalLightComponent* L = Pair.Key.Get()) { L->SetIntensity(Pair.Value * Night); L->SetVisibility(Night > .08f); }
	}
	if (bForceLightRefresh)
	{
		LastLightPosition = FVector(1e9f, 1e9f, 1e9f);
		LastLightNightScale = -1.0f;
	}
}

static FString GetWorldMapFolder(const UWorld* World)
{
	if (!World)
	{
		return FString();
	}
	const UPackage* Outermost = World->GetOutermost();
	if (!Outermost)
	{
		return FString();
	}
	const FString PackageName = Outermost->GetName();
	int32 LastSlash = INDEX_NONE;
	if (PackageName.FindLastChar(TEXT('/'), LastSlash) && LastSlash > 0)
	{
		return PackageName.Left(LastSlash + 1);
	}
	return FString();
}

static bool TryParseGeneratedMapVersion(const FString& Path, int32& OutIndex, bool& bOutHasVariantSuffix)
{
	OutIndex = 0;
	bOutHasVariantSuffix = false;
	const FString Marker = TEXT("/Generated");
	int32 SearchFrom = 0;
	while (true)
	{
		const int32 Pos = Path.Find(Marker, ESearchCase::IgnoreCase, ESearchDir::FromStart, SearchFrom);
		if (Pos == INDEX_NONE)
		{
			return false;
		}
		const int32 DigitStart = Pos + Marker.Len();
		int32 DigitEnd = DigitStart;
		while (DigitEnd < Path.Len() && Path[DigitEnd] >= TEXT('0') && Path[DigitEnd] <= TEXT('9'))
		{
			++DigitEnd;
		}
		if (DigitEnd > DigitStart)
		{
			int32 SuffixEnd = DigitEnd;
			while (SuffixEnd < Path.Len())
			{
				const TCHAR Ch = Path[SuffixEnd];
				const bool bIsAlphaNum =
					(Ch >= TEXT('A') && Ch <= TEXT('Z')) ||
					(Ch >= TEXT('a') && Ch <= TEXT('z')) ||
					(Ch >= TEXT('0') && Ch <= TEXT('9'));
				if (!bIsAlphaNum)
				{
					break;
				}
				++SuffixEnd;
			}
			if (SuffixEnd == Path.Len() || Path[SuffixEnd] == TEXT('/'))
			{
				OutIndex = FCString::Atoi(*Path.Mid(DigitStart, DigitEnd - DigitStart));
				bOutHasVariantSuffix = (SuffixEnd > DigitEnd);
				return true;
			}
		}
		SearchFrom = Pos + Marker.Len();
	}
}

static bool IsExpandedDowntownMap(const UWorld* World)
{
	if (!World)
	{
		return false;
	}
	const UPackage* Outermost = World->GetOutermost();
	if (!Outermost)
	{
		return false;
	}
	const FString MapPath = Outermost->GetName();
	int32 GenIndex = 0;
	bool bHasSuffix = false;
	if (TryParseGeneratedMapVersion(MapPath, GenIndex, bHasSuffix))
	{
		return GenIndex >= 8;
	}
	return MapPath.Contains(TEXT("Downtown"), ESearchCase::IgnoreCase);
}

bool UseStreetRules(const UWorld* World)
{
	const UPackage* Outermost = World ? World->GetOutermost() : nullptr;
	int32 Version = 0;
	bool bHasSuffix = false;
	return Outermost && TryParseGeneratedMapVersion(Outermost->GetName(), Version, bHasSuffix) && Version >= 57;
}

bool UseDuetAssets(const UWorld* World)
{
	const UPackage* Outermost = World ? World->GetOutermost() : nullptr;
	int32 Version = 0;
	bool bHasSuffix = false;
	return Outermost && TryParseGeneratedMapVersion(Outermost->GetName(), Version, bHasSuffix) && Version >= 56;
}

static UMaterialInterface* LoadYaletownMat(const TCHAR* Name, const UWorld* World = nullptr)
{
	const FString ActiveFolder = GetWorldMapFolder(World);
	int32 ActiveIndex = 0;
	bool bActiveHasSuffix = false;
	const bool bHasActiveIndex = !ActiveFolder.IsEmpty() && TryParseGeneratedMapVersion(ActiveFolder, ActiveIndex, bActiveHasSuffix);

	if (!ActiveFolder.IsEmpty())
	{
		const FString ActivePath = FString::Printf(TEXT("%s%s.%s"), *ActiveFolder, Name, Name);
		if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, *ActivePath, FStringView(), LOAD_Quiet | LOAD_NoWarn))
		{
			return M;
		}
	}

	static const TCHAR* Folders[] = {
		TEXT("/Game/Yaletown/Generated43/"),
		TEXT("/Game/Yaletown/Generated11B/"),
		TEXT("/Game/Yaletown/Generated11/"),
		TEXT("/Game/Yaletown/Generated10B/"),
		TEXT("/Game/Yaletown/Generated10/"),
		TEXT("/Game/Yaletown/Generated09B/"),
		TEXT("/Game/Yaletown/Generated09/"),
		TEXT("/Game/Yaletown/Generated08/"),
		TEXT("/Game/Yaletown/Generated07/"),
		TEXT("/Game/Yaletown/Generated06/"),
		TEXT("/Game/Yaletown/Generated05/"),
		TEXT("/Game/Yaletown/Generated04/"),
		TEXT("/Game/Yaletown/Generated03/"),
		TEXT("/Game/Yaletown/Generated02/")
	};
	for (const TCHAR* F : Folders)
	{
		const FString FolderStr(F);
		if (!ActiveFolder.IsEmpty() && ActiveFolder.Equals(FolderStr, ESearchCase::IgnoreCase))
		{
			continue;
		}
		if (bHasActiveIndex)
		{
			int32 FolderIndex = 0;
			bool bFolderHasSuffix = false;
			if (TryParseGeneratedMapVersion(FolderStr, FolderIndex, bFolderHasSuffix))
			{
				if (FolderIndex > ActiveIndex || (FolderIndex == ActiveIndex && !bActiveHasSuffix && bFolderHasSuffix))
				{
					continue;
				}
			}
		}
		const FString Path = FString::Printf(TEXT("%s%s.%s"), F, Name, Name);
		if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, *Path, FStringView(), LOAD_Quiet | LOAD_NoWarn))
		{
			return M;
		}
	}
	return nullptr;
}

static void ApplyMatAllSlots(UInstancedStaticMeshComponent* ISM, UStaticMesh* Mesh, UMaterialInterface* Mat)
{
	if (!ISM || !Mesh) return;
	ISM->SetStaticMesh(Mesh);
	if (Mat)
	{
		const int32 NumMats = FMath::Max(1, Mesh->GetStaticMaterials().Num());
		for (int32 m = 0; m < NumMats; ++m)
		{
			ISM->SetMaterial(m, Mat);
		}
	}
}

static void ParseWaypointRoute(const TSharedPtr<FJsonObject>& RootObj, const TCHAR* FieldName, TArray<FLoopWaypoint>& OutRoute)
{
	OutRoute.Reset();
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!RootObj->TryGetArrayField(FieldName, Arr))
	{
		return;
	}
	for (const TSharedPtr<FJsonValue>& Val : *Arr)
	{
		const TSharedPtr<FJsonObject> Obj = Val->AsObject();
		if (!Obj.IsValid()) continue;
		const TArray<TSharedPtr<FJsonValue>>* P = nullptr;
		if (Obj->TryGetArrayField(TEXT("pos"), P) && P->Num() >= 3)
		{
			FLoopWaypoint W;
			W.Pos = FVector(
				static_cast<float>((*P)[0]->AsNumber()),
				static_cast<float>((*P)[1]->AsNumber()),
				static_cast<float>((*P)[2]->AsNumber()));
			Obj->TryGetStringField(TEXT("street"), W.Street);
			OutRoute.Add(MoveTemp(W));
		}
	}
}

void AYaletownWorldManager::SetupVisualMeshes()
{
	UStaticMesh* SedanBody = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_Body.SM_GermanSedan_Body"));
	UStaticMesh* SedanGlass = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_Glass.SM_GermanSedan_Glass"));
	UStaticMesh* SedanTrim = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_Trim.SM_GermanSedan_Trim"));
	UStaticMesh* SportsMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Vehicles/SportsCar/SM_SportsCar.SM_SportsCar"));
	UStaticMesh* WheelMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Vehicles/SportsCar/SM_SportsCar_Wheel.SM_SportsCar_Wheel"));
	UStaticMesh* CubeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UStaticMesh* CylMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UStaticMesh* ConeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cone.Cone"));
	UStaticMesh* SphereMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));

	const UWorld* World = GetWorld();
	UMaterialInterface* DarkSlateMat = LoadYaletownMat(TEXT("M_Slate"), World);
	UMaterialInterface* DarkCoatMat = LoadYaletownMat(TEXT("M_Awning"), World);
	if (!DarkCoatMat) DarkCoatMat = DarkSlateMat;
	UMaterialInterface* SedanBodyMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Yaletown/Vehicle/M_Sedan_Body.M_Sedan_Body"));
	UMaterialInterface* SedanGlassMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Yaletown/Vehicle/M_Sedan_Glass.M_Sedan_Glass"));
	UMaterialInterface* SedanTrimMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Yaletown/Vehicle/M_Sedan_Trim.M_Sedan_Trim"));
	UMaterialInterface* HeadlightMat = LoadYaletownMat(TEXT("M_LampHead"), World);
	UMaterialInterface* SigGreenMat = LoadYaletownMat(TEXT("M_SignalGreen"), World);
	UMaterialInterface* SigAmberMat = LoadYaletownMat(TEXT("M_SignalAmber"), World);
	if (!SigAmberMat) SigAmberMat = HeadlightMat;
	UMaterialInterface* SigRedMat = LoadYaletownMat(TEXT("M_SignalRed"), World);

	UStaticMesh* CarBodyFallback = SedanBody ? SedanBody : (SportsMesh ? SportsMesh : CubeMesh);
	UMaterialInterface* TaxiMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Yaletown/Vehicle/M_Taxi_Body.M_Taxi_Body"), FStringView(), LOAD_Quiet | LOAD_NoWarn);
	UMaterialInterface* TrSilver = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Yaletown/Vehicle/M_Parked_Paint_1.M_Parked_Paint_1"), FStringView(), LOAD_Quiet | LOAD_NoWarn);
	UMaterialInterface* TrBlue = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Yaletown/Vehicle/M_Parked_Paint_2.M_Parked_Paint_2"), FStringView(), LOAD_Quiet | LOAD_NoWarn);
	ApplyMatAllSlots(TrafficSportsISM, CarBodyFallback, TrSilver ? TrSilver : DarkSlateMat);
	ApplyMatAllSlots(TrafficOffroadISM, CarBodyFallback, TrBlue ? TrBlue : DarkCoatMat);
	ApplyMatAllSlots(TrafficTaxiISM, CarBodyFallback, TaxiMat ? TaxiMat : DarkCoatMat);
	if (SedanGlass) ApplyMatAllSlots(TrafficGlassISM, SedanGlass, SedanGlassMat ? SedanGlassMat : DarkSlateMat);
	auto SetupBusPart = [&](UInstancedStaticMeshComponent* ISM, const TCHAR* MeshP, const TCHAR* MatP)
	{
		UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, MeshP, FStringView(), LOAD_Quiet | LOAD_NoWarn);
		UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, MatP, FStringView(), LOAD_Quiet | LOAD_NoWarn);
		if (M) ApplyMatAllSlots(ISM, M, Mat ? Mat : DarkSlateMat);
	};
	SetupBusPart(BusBodyISM, TEXT("/Game/Yaletown/Vehicle/SM_TransLinkBus_Body.SM_TransLinkBus_Body"), TEXT("/Game/Yaletown/Vehicle/M_Bus_Body.M_Bus_Body"));
	SetupBusPart(BusStripeISM, TEXT("/Game/Yaletown/Vehicle/SM_TransLinkBus_Stripe.SM_TransLinkBus_Stripe"), TEXT("/Game/Yaletown/Vehicle/M_Bus_Stripe.M_Bus_Stripe"));
	SetupBusPart(BusGlassISM, TEXT("/Game/Yaletown/Vehicle/SM_TransLinkBus_Glass.SM_TransLinkBus_Glass"), TEXT("/Game/Yaletown/Vehicle/M_Bus_Glass.M_Bus_Glass"));
	SetupBusPart(BusLightsISM, TEXT("/Game/Yaletown/Vehicle/SM_TransLinkBus_Lights.SM_TransLinkBus_Lights"), TEXT("/Game/Yaletown/Vehicle/M_Bus_Lights.M_Bus_Lights"));
	SetupBusPart(BusTailISM, TEXT("/Game/Yaletown/Vehicle/SM_TransLinkBus_TailLights.SM_TransLinkBus_TailLights"), TEXT("/Game/Yaletown/Vehicle/M_Bus_TailLights.M_Bus_TailLights"));
	SetupBusPart(SkyTrainBodyISM, TEXT("/Game/Yaletown/Vehicle/SM_SkyTrain_Body.SM_SkyTrain_Body"), TEXT("/Game/Yaletown/Vehicle/M_SkyTrain_Body.M_SkyTrain_Body"));
	SetupBusPart(SkyTrainStripeISM, TEXT("/Game/Yaletown/Vehicle/SM_SkyTrain_Stripe.SM_SkyTrain_Stripe"), TEXT("/Game/Yaletown/Vehicle/M_Bus_Stripe.M_Bus_Stripe"));
	SetupBusPart(SkyTrainGlassISM, TEXT("/Game/Yaletown/Vehicle/SM_SkyTrain_Glass.SM_SkyTrain_Glass"), TEXT("/Game/Yaletown/Vehicle/M_Bus_Glass.M_Bus_Glass"));
	SetupBusPart(SkyTrainLightsISM, TEXT("/Game/Yaletown/Vehicle/SM_SkyTrain_Lights.SM_SkyTrain_Lights"), TEXT("/Game/Yaletown/Vehicle/M_Bus_Lights.M_Bus_Lights"));
	SetupBusPart(SkyTrainTailISM, TEXT("/Game/Yaletown/Vehicle/SM_SkyTrain_TailLights.SM_SkyTrain_TailLights"), TEXT("/Game/Yaletown/Vehicle/M_Bus_TailLights.M_Bus_TailLights"));
	for (UInstancedStaticMeshComponent* S : { SkyTrainBodyISM.Get(), SkyTrainStripeISM.Get(), SkyTrainGlassISM.Get(), SkyTrainLightsISM.Get(), SkyTrainTailISM.Get() }) if (S) S->SetCullDistances(0, 220000);
	SetupBusPart(SeaBusBodyISM, TEXT("/Game/Yaletown/Vehicle/SM_Harbor_SeaBus_Body.SM_Harbor_SeaBus_Body"), TEXT("/Game/Yaletown/Vehicle/M_Bus_Body.M_Bus_Body"));
	SetupBusPart(SeaBusGlassISM, TEXT("/Game/Yaletown/Vehicle/SM_Harbor_SeaBus_Glass.SM_Harbor_SeaBus_Glass"), TEXT("/Game/Yaletown/Vehicle/M_Bus_Glass.M_Bus_Glass"));
	SetupBusPart(SeaBusGlowISM, TEXT("/Game/Yaletown/Vehicle/SM_Harbor_SeaBus_Glow.SM_Harbor_SeaBus_Glow"), TEXT("/Game/Yaletown/Vehicle/M_Bus_Lights.M_Bus_Lights"));
	SetupBusPart(FloatplaneBodyISM, TEXT("/Game/Yaletown/Vehicle/SM_Harbor_Floatplane_Body.SM_Harbor_Floatplane_Body"), TEXT("/Game/Yaletown/Vehicle/M_Taxi_Body.M_Taxi_Body"));
	SetupBusPart(FloatplaneTrimISM, TEXT("/Game/Yaletown/Vehicle/SM_Harbor_Floatplane_Trim.SM_Harbor_Floatplane_Trim"), TEXT("/Game/Yaletown/Vehicle/M_Bus_Stripe.M_Bus_Stripe"));
	SetupBusPart(AquabusBodyISM, TEXT("/Game/Yaletown/Vehicle/SM_Harbor_Aquabus_Body.SM_Harbor_Aquabus_Body"), TEXT("/Game/Yaletown/Vehicle/M_Taxi_Body.M_Taxi_Body"));
	SetupBusPart(AquabusGlassISM, TEXT("/Game/Yaletown/Vehicle/SM_Harbor_Aquabus_Glass.SM_Harbor_Aquabus_Glass"), TEXT("/Game/Yaletown/Vehicle/M_Bus_Glass.M_Bus_Glass"));
	for (UInstancedStaticMeshComponent* H : { SeaBusBodyISM.Get(), SeaBusGlassISM.Get(), SeaBusGlowISM.Get(), FloatplaneBodyISM.Get(), FloatplaneTrimISM.Get(), AquabusBodyISM.Get(), AquabusGlassISM.Get() }) if (H) H->SetCullDistances(0, 320000);

	UMaterialInterface* PP0 = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Yaletown/Vehicle/M_Parked_Paint_0.M_Parked_Paint_0"), FStringView(), LOAD_Quiet | LOAD_NoWarn);
	UMaterialInterface* PP1 = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Yaletown/Vehicle/M_Parked_Paint_1.M_Parked_Paint_1"), FStringView(), LOAD_Quiet | LOAD_NoWarn);
	UMaterialInterface* PP2 = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Yaletown/Vehicle/M_Parked_Paint_2.M_Parked_Paint_2"), FStringView(), LOAD_Quiet | LOAD_NoWarn);
	UMaterialInterface* PP3 = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Yaletown/Vehicle/M_Parked_Paint_3.M_Parked_Paint_3"), FStringView(), LOAD_Quiet | LOAD_NoWarn);
	ApplyMatAllSlots(ParkedBodyISM, CarBodyFallback, PP0 ? PP0 : (SedanBodyMat ? SedanBodyMat : DarkCoatMat));
	ApplyMatAllSlots(ParkedBodySilverISM, CarBodyFallback, PP1 ? PP1 : (PP0 ? PP0 : DarkCoatMat));
	ApplyMatAllSlots(ParkedBodyBlueISM, CarBodyFallback, PP2 ? PP2 : (PP0 ? PP0 : DarkCoatMat));
	ApplyMatAllSlots(ParkedBodyWhiteISM, CarBodyFallback, PP3 ? PP3 : (PP0 ? PP0 : DarkCoatMat));
	if (SedanGlass) ApplyMatAllSlots(ParkedGlassISM, SedanGlass, SedanGlassMat ? SedanGlassMat : DarkSlateMat);
	if (SedanTrim) ApplyMatAllSlots(ParkedTrimISM, SedanTrim, SedanTrimMat ? SedanTrimMat : DarkCoatMat);
	ApplyMatAllSlots(ParkedWheelISM, WheelMesh ? WheelMesh : CylMesh, DarkCoatMat);
	ParkedBodyISM->SetCullDistances(0, 26000);
	ParkedBodySilverISM->SetCullDistances(0, 26000);
	ParkedBodyBlueISM->SetCullDistances(0, 26000);
	ParkedBodyWhiteISM->SetCullDistances(0, 26000);
	ParkedGlassISM->SetCullDistances(0, 24000);
	ParkedTrimISM->SetCullDistances(0, 22000);
	ParkedWheelISM->SetCullDistances(0, 22000);

	ApplyMatAllSlots(TrafficHeadlightISM, CubeMesh, HeadlightMat);
	ApplyMatAllSlots(TrafficTaillightISM, CubeMesh, SigRedMat);
	ApplyMatAllSlots(CheckpointISM, CubeMesh, SigGreenMat ? SigGreenMat : HeadlightMat);
	for (int32 i = 0; i < 3; ++i) CheckpointISM->AddInstance(FTransform(FRotator::ZeroRotator, FVector(0,0,-50000), FVector(0.01f)), true);
	CheckpointISM->SetVisibility(false);

	UStaticMesh* LensMesh = SphereMesh ? SphereMesh : CubeMesh;
	ApplyMatAllSlots(SignalGreenISM, LensMesh, SigGreenMat);
	ApplyMatAllSlots(SignalAmberISM, LensMesh, SigAmberMat);
	ApplyMatAllSlots(SignalRedISM, LensMesh, SigRedMat);

	ApplyMatAllSlots(PedBodyISM, CylMesh, DarkCoatMat);
	ApplyMatAllSlots(PedUmbrellaISM, ConeMesh, DarkSlateMat);
}

bool AYaletownWorldManager::LoadTrafficGraph()
{
	const bool Expanded = IsExpandedDowntownMap(GetWorld());
	const FString FilePath = FPaths::ProjectContentDir() / (Expanded ? TEXT("Yaletown/Data/downtown.json") : TEXT("Yaletown/Data/traffic.json"));
	if (Expanded && FParse::Param(FCommandLine::Get(), TEXT("CityTest"))) CityTestFrame = 0;
	FString JsonStr;
	if (!FFileHelper::LoadFileToString(JsonStr, *FilePath))
	{
		UE_LOG(LogTemp, Warning, TEXT("YaletownWorldManager: Could not load %s"), *FilePath);
		return false;
	}

	TSharedPtr<FJsonObject> RootObj;
	TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonStr);
	if (!FJsonSerializer::Deserialize(Reader, RootObj) || !RootObj.IsValid())
	{
		UE_LOG(LogTemp, Warning, TEXT("YaletownWorldManager: Invalid JSON in %s"), *FilePath);
		return false;
	}

	Lanes.Reset();
	LaneOfRaw.Reset();
	OutgoingLanes.Reset();
	const TArray<TSharedPtr<FJsonValue>>* LanesArr = nullptr;
	if (RootObj->TryGetArrayField(TEXT("lanes"), LanesArr))
	{
		for (const TSharedPtr<FJsonValue>& Val : *LanesArr)
		{
			LaneOfRaw.Add(INDEX_NONE);
			const TSharedPtr<FJsonObject> Obj = Val->AsObject();
			if (!Obj.IsValid()) continue;

			FYaletownLane Lane;
			Obj->TryGetStringField(TEXT("from"), Lane.FromId);
			Obj->TryGetStringField(TEXT("to"), Lane.ToId);
			Obj->TryGetStringField(TEXT("street"), Lane.StreetName);
			double Spd = 1100.0;
			Obj->TryGetNumberField(TEXT("speed_cms"), Spd);
			Lane.SpeedCmS = static_cast<float>(Spd);
			int32 Axis = 0;
			Obj->TryGetNumberField(TEXT("signal_axis"), Axis);
			Lane.SignalAxis = Axis;
			Obj->TryGetBoolField(TEXT("end_signal"), Lane.bEndSignalized);

			const TArray<TSharedPtr<FJsonValue>>* PtsArr = nullptr;
			if (Obj->TryGetArrayField(TEXT("pts"), PtsArr))
			{
				for (const TSharedPtr<FJsonValue>& PVal : *PtsArr)
				{
					const TArray<TSharedPtr<FJsonValue>>& Coords = PVal->AsArray();
					if (Coords.Num() >= 3)
					{
						Lane.Points.Add(FVector(
							static_cast<float>(Coords[0]->AsNumber()),
							static_cast<float>(Coords[1]->AsNumber()),
							static_cast<float>(Coords[2]->AsNumber())));
					}
				}
			}

			if (Lane.Points.Num() >= 2)
			{
				Lane.CumDist.Reserve(Lane.Points.Num());
				Lane.CumDist.Add(0.0f);
				float Acc = 0.0f;
				for (int32 i = 1; i < Lane.Points.Num(); ++i)
				{
					Acc += FVector::Dist(Lane.Points[i - 1], Lane.Points[i]);
					Lane.CumDist.Add(Acc);
				}
				Lane.TotalLength = Acc;
				if (Lane.TotalLength > 400.0f)
				{
					const int32 Idx = Lanes.Add(MoveTemp(Lane));
					OutgoingLanes.FindOrAdd(Lanes[Idx].FromId).Add(Idx);
					LaneOfRaw.Last() = Idx;
				}
			}
		}
	}

	PedPaths.Reset();
	const TArray<TSharedPtr<FJsonValue>>* PedsArr = nullptr;
	if (RootObj->TryGetArrayField(TEXT("ped_paths"), PedsArr))
	{
		for (const TSharedPtr<FJsonValue>& Val : *PedsArr)
		{
			const TSharedPtr<FJsonObject> Obj = Val->AsObject();
			if (!Obj.IsValid()) continue;

			FYaletownPedPath Path;
			Obj->TryGetBoolField(TEXT("crossing"), Path.bIsCrossing);
			double W = 1.0;
			Obj->TryGetNumberField(TEXT("weight"), W);
			Path.Weight = static_cast<float>(W);

			const TArray<TSharedPtr<FJsonValue>>* PtsArr = nullptr;
			if (Obj->TryGetArrayField(TEXT("pts"), PtsArr))
			{
				for (const TSharedPtr<FJsonValue>& PVal : *PtsArr)
				{
					const TArray<TSharedPtr<FJsonValue>>& Coords = PVal->AsArray();
					if (Coords.Num() >= 3)
					{
						Path.Points.Add(FVector(
							static_cast<float>(Coords[0]->AsNumber()),
							static_cast<float>(Coords[1]->AsNumber()),
							static_cast<float>(Coords[2]->AsNumber())));
					}
				}
			}

			if (Path.Points.Num() >= 2)
			{
				Path.CumDist.Reserve(Path.Points.Num());
				Path.CumDist.Add(0.0f);
				float Acc = 0.0f;
				for (int32 i = 1; i < Path.Points.Num(); ++i)
				{
					Acc += FVector::Dist(Path.Points[i - 1], Path.Points[i]);
					Path.CumDist.Add(Acc);
				}
				Path.TotalLength = Acc;
				if (Path.TotalLength > 300.0f)
				{
					PedPaths.Add(MoveTemp(Path));
				}
			}
		}
	}

	SignalHeads.Reset();
	const TArray<TSharedPtr<FJsonValue>>* SigArr = nullptr;
	if (RootObj->TryGetArrayField(TEXT("signal_heads"), SigArr))
	{
		for (const TSharedPtr<FJsonValue>& Val : *SigArr)
		{
			const TSharedPtr<FJsonObject> Obj = Val->AsObject();
			if (!Obj.IsValid()) continue;
			const TArray<TSharedPtr<FJsonValue>>* P = nullptr;
			if (Obj->TryGetArrayField(TEXT("pos"), P) && P->Num() >= 3)
			{
				FSignalHeadData S;
				S.Location = FVector(
					static_cast<float>((*P)[0]->AsNumber()),
					static_cast<float>((*P)[1]->AsNumber()),
					static_cast<float>((*P)[2]->AsNumber()));
				int32 Ax = 0;
				Obj->TryGetNumberField(TEXT("axis"), Ax);
				S.Axis = Ax;
				SignalHeads.Add(S);
			}
		}
	}

	ParkedCars.Reset();
	const TArray<TSharedPtr<FJsonValue>>* ParkArr = nullptr;
	if (RootObj->TryGetArrayField(TEXT("parked_cars"), ParkArr))
	{
		for (const TSharedPtr<FJsonValue>& Val : *ParkArr)
		{
			const TSharedPtr<FJsonObject> Obj = Val->AsObject();
			if (!Obj.IsValid()) continue;
			const TArray<TSharedPtr<FJsonValue>>* P = nullptr;
			if (Obj->TryGetArrayField(TEXT("pos"), P) && P->Num() >= 3)
			{
				FParkedCarData C;
				C.Location = FVector(
					static_cast<float>((*P)[0]->AsNumber()),
					static_cast<float>((*P)[1]->AsNumber()),
					static_cast<float>((*P)[2]->AsNumber()));
				double Yaw = 0.0;
				Obj->TryGetNumberField(TEXT("yaw"), Yaw);
				C.YawDeg = static_cast<float>(Yaw);
				Obj->TryGetBoolField(TEXT("offroad"), C.bIsOffroad);
				ParkedCars.Add(C);
			}
		}
	}

	ParseWaypointRoute(RootObj, TEXT("loop_route"), LoopRoute);
	ParseWaypointRoute(RootObj, TEXT("hill_route"), HillRoute);
	ParseWaypointRoute(RootObj, TEXT("tour_route"), TourRoute);
	ParseWaypointRoute(RootObj, TEXT("stanley_route"), StanleyRoute);
	SkyTrainTrackEB.Reset(); SkyTrainCumEB.Reset(); SkyTrainTrackWB.Reset(); SkyTrainCumWB.Reset();
	const TSharedPtr<FJsonObject>* StObj = nullptr;
	if (RootObj->TryGetObjectField(TEXT("skytrain_tracks"), StObj) && StObj && StObj->IsValid())
	{
		auto LoadTrack = [&](const TCHAR* Key, TArray<FVector>& Pts, TArray<float>& Cum)
		{
			const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
			if (!(*StObj)->TryGetArrayField(Key, Arr)) return;
			float Acc = 0.0f;
			for (const auto& V : *Arr)
			{
				const TArray<TSharedPtr<FJsonValue>>* P = nullptr;
				if (V->TryGetArray(P) && P->Num() >= 3)
				{
					FVector Pt((float)(*P)[0]->AsNumber(), (float)(*P)[1]->AsNumber(), (float)(*P)[2]->AsNumber());
					if (Pts.Num() > 0) Acc += FVector::Dist(Pts.Last(), Pt);
					Pts.Add(Pt); Cum.Add(Acc);
				}
			}
		};
		LoadTrack(TEXT("eb"), SkyTrainTrackEB, SkyTrainCumEB);
		LoadTrack(TEXT("wb"), SkyTrainTrackWB, SkyTrainCumWB);
	}

	UE_LOG(LogTemp, Log, TEXT("YaletownWorldManager: Loaded %d lanes, %d ped paths, %d signal heads, %d parked cars, %d loop pts, %d hill pts"),
		Lanes.Num(), PedPaths.Num(), SignalHeads.Num(), ParkedCars.Num(), LoopRoute.Num(), HillRoute.Num());
	return Lanes.Num() > 0;
}

void AYaletownWorldManager::SpawnTrafficPool()
{
	TrafficAgents.Reset();
	TrafficSportsISM->ClearInstances();
	TrafficOffroadISM->ClearInstances();
	TrafficTaxiISM->ClearInstances();
	TrafficGlassISM->ClearInstances();
	BusBodyISM->ClearInstances();
	BusStripeISM->ClearInstances();
	BusGlassISM->ClearInstances();
	BusLightsISM->ClearInstances();
	BusTailISM->ClearInstances();
	TrafficHeadlightISM->ClearInstances();
	TrafficTaillightISM->ClearInstances();
	if (Lanes.IsEmpty()) return;
	if (DuetTraffic && DuetTraffic->SpawnTraffic(kMaxDuetTraffic))
	{
		InitDuetTraffic();
		return;
	}

	FRandomStream Rng(21042);
	const FTransform HiddenTf(FRotator::ZeroRotator, FVector(0.0f, 0.0f, -50000.0f), FVector(0.01f));
	for (int32 i = 0; i < kMaxTrafficAgents; ++i)
	{
		FTrafficAgent A;
		A.LaneIndex = i % Lanes.Num();
		A.DistAlong = Rng.FRandRange(100.0f, FMath::Max(150.0f, Lanes[A.LaneIndex].TotalLength - 150.0f));
		// Mix: 4 TransLink Trolleybuses (slots 0,5,10,15), 5 Yellow Vancouver Cabs, rest metallic sedans
		if (i % 5 == 0 && i < 20) { A.VehicleKind = 3; A.TargetSpeed = 880.0f; }
		else if (i % 4 == 1)      { A.VehicleKind = 2; A.TargetSpeed = 1080.0f; }
		else if (i % 2 == 0)      { A.VehicleKind = 0; A.TargetSpeed = 1120.0f; }
		else                      { A.VehicleKind = 1; A.TargetSpeed = 1060.0f; }
		A.bIsOffroad = (A.VehicleKind == 1);
		A.Speed = A.TargetSpeed * 0.7f;
		TrafficAgents.Add(A);

		if (A.VehicleKind == 3)
		{
			BusBodyISM->AddInstance(HiddenTf, true);
			BusStripeISM->AddInstance(HiddenTf, true);
			BusGlassISM->AddInstance(HiddenTf, true);
			BusLightsISM->AddInstance(HiddenTf, true);
			BusTailISM->AddInstance(HiddenTf, true);
		}
		else
		{
			if (A.VehicleKind == 2) TrafficTaxiISM->AddInstance(HiddenTf, true);
			else if (A.VehicleKind == 1) TrafficOffroadISM->AddInstance(HiddenTf, true);
			else TrafficSportsISM->AddInstance(HiddenTf, true);
			TrafficGlassISM->AddInstance(HiddenTf, true);
		}
		TrafficHeadlightISM->AddInstance(HiddenTf, true);
		TrafficHeadlightISM->AddInstance(HiddenTf, true);
		TrafficTaillightISM->AddInstance(HiddenTf, true);
		TrafficTaillightISM->AddInstance(HiddenTf, true);
	}
}

void AYaletownWorldManager::SpawnParkedCars()
{
	ParkedBodyISM->ClearInstances();
	ParkedBodySilverISM->ClearInstances();
	ParkedBodyBlueISM->ClearInstances();
	ParkedBodyWhiteISM->ClearInstances();
	ParkedGlassISM->ClearInstances();
	ParkedTrimISM->ClearInstances();
	ParkedWheelISM->ClearInstances();
	if (DuetTraffic && DuetTraffic->SpawnParked(this)) return;

	UInstancedStaticMeshComponent* BodyBuckets[4] = { ParkedBodyISM, ParkedBodySilverISM, ParkedBodyBlueISM, ParkedBodyWhiteISM };
	int32 CarIdx = 0;
	for (const FParkedCarData& C : ParkedCars)
	{
		const FRotator Rot(0.0f, C.YawDeg, 0.0f);
		const FTransform Tf(Rot, C.Location + FVector(0.0f, 0.0f, 2.0f), FVector(0.92f));
		BodyBuckets[(CarIdx++) % 4]->AddInstance(Tf, true);
		if (ParkedGlassISM->GetStaticMesh()) ParkedGlassISM->AddInstance(Tf, true);
		if (ParkedTrimISM->GetStaticMesh()) ParkedTrimISM->AddInstance(Tf, true);

		const FVector FwdV = Rot.Vector();
		const FVector RgtV = FRotationMatrix(Rot).GetScaledAxis(EAxis::Y);
		for (float sx : { -123.0f, 125.0f })
		{
			for (float sy : { -82.0f, 82.0f })
			{
				const FRotator WRot(0.0f, C.YawDeg + (sy < 0.0f ? 180.0f : 0.0f), 0.0f);
				const FVector WPos = C.Location + FwdV * sx + RgtV * sy + FVector(0.0f, 0.0f, 34.0f);
				ParkedWheelISM->AddInstance(FTransform(WRot, WPos, FVector(0.86f)), true);
			}
		}
	}
	ParkedBodyISM->MarkRenderStateDirty();
	ParkedBodySilverISM->MarkRenderStateDirty();
	ParkedBodyBlueISM->MarkRenderStateDirty();
	ParkedBodyWhiteISM->MarkRenderStateDirty();
	ParkedGlassISM->MarkRenderStateDirty();
	ParkedTrimISM->MarkRenderStateDirty();
	ParkedWheelISM->MarkRenderStateDirty();
}

void AYaletownWorldManager::SpawnSignalHeads()
{
	SignalGreenISM->ClearInstances();
	SignalAmberISM->ClearInstances();
	SignalRedISM->ClearInstances();
	LastSignalPhase = -1;

	const FTransform HiddenTf(FRotator::ZeroRotator, FVector(0.0f, 0.0f, -50000.0f), FVector(0.01f));
	for (int32 i = 0; i < SignalHeads.Num(); ++i)
	{
		SignalGreenISM->AddInstance(HiddenTf, true);
		SignalAmberISM->AddInstance(HiddenTf, true);
		SignalRedISM->AddInstance(HiddenTf, true);
	}
	UpdateSignals();
}

void AYaletownWorldManager::SpawnPedestrianPool()
{
	PedAgents.Reset();
	PedBodyISM->ClearInstances();
	PedUmbrellaISM->ClearInstances();
	if (PedPaths.IsEmpty()) return;

	TArray<float> CumWeights;
	float TotalW = 0.0f;
	for (const FYaletownPedPath& P : PedPaths)
	{
		TotalW += FMath::Max(0.1f, P.Weight);
		CumWeights.Add(TotalW);
	}

	FRandomStream Rng(90421);
	const FTransform HiddenTf(FRotator::ZeroRotator, FVector(0.0f, 0.0f, -50000.0f), FVector(0.01f));

	for (int32 i = 0; i < kMaxPedAgents; ++i)
	{
		const float Pick = Rng.FRandRange(0.0f, TotalW);
		int32 PathIdx = 0;
		for (int32 j = 0; j < CumWeights.Num(); ++j)
		{
			if (Pick <= CumWeights[j]) { PathIdx = j; break; }
		}

		FPedAgent Ped;
		Ped.PathIndex = PathIdx;
		Ped.DistAlong = Rng.FRandRange(0.1f, 0.9f) * PedPaths[PathIdx].TotalLength;
		Ped.Direction = Rng.FRand() < 0.5f ? 1.0f : -1.0f;
		Ped.WalkSpeed = Rng.FRandRange(125.0f, 170.0f);
		Ped.Phase = Rng.FRandRange(0.0f, 6.283f);
		PedAgents.Add(Ped);

		PedBodyISM->AddInstance(HiddenTf, true);
		PedUmbrellaISM->AddInstance(HiddenTf, true);
	}
}

int32 AYaletownWorldManager::GetSignalState(int32 Axis, int32 Group) const
{
	if (StreetRules.bReady) return FStreetRules::State(SignalTimer, Axis, Group);
	const float T = FMath::Fmod(SignalTimer, kSignalCycleSec);
	if (Axis == 0)
	{
		if (T < 9.5f) return 0;
		if (T < 12.0f) return 1;
		return 2;
	}
	else
	{
		if (T >= 12.0f && T < 21.5f) return 0;
		if (T >= 21.5f) return 1;
		return 2;
	}
}

void AYaletownWorldManager::UpdateSignals()
{
	for (int32 k = 0; k < LampISMs.Num() / 3; ++k)
	{
		const int32 State = GetSignalState(k % 2, k / 2);
		if (State == LampStates[k]) continue;
		LampStates[k] = State;
		for (int32 c = 0; c < 3; ++c) LampISMs[k * 3 + c]->SetVisibility(c == State);
	}
	if (SignalHeads.IsEmpty()) return;

	const float T = FMath::Fmod(SignalTimer, kSignalCycleSec);
	const int32 Phase = StreetRules.bReady ? GetSignalState(0) * 3 + GetSignalState(1) : (T < 9.5f) ? 0 : (T < 12.0f) ? 1 : (T < 21.5f) ? 2 : 3;
	if (Phase == LastSignalPhase) return;
	LastSignalPhase = Phase;

	const FTransform HiddenTf(FRotator::ZeroRotator, FVector(0.0f, 0.0f, -50000.0f), FVector(0.01f));
	const FVector LensScale(0.42f);

	for (int32 i = 0; i < SignalHeads.Num(); ++i)
	{
		const FSignalHeadData& S = SignalHeads[i];
		const int32 State = GetSignalState(S.Axis);
		const FTransform ActiveTf(FRotator::ZeroRotator, S.Location, LensScale);

		SignalGreenISM->UpdateInstanceTransform(i, State == 0 ? ActiveTf : HiddenTf, true, false, true);
		SignalAmberISM->UpdateInstanceTransform(i, State == 1 ? ActiveTf : HiddenTf, true, false, true);
		SignalRedISM->UpdateInstanceTransform(i, State == 2 ? ActiveTf : HiddenTf, true, false, true);
	}
	SignalGreenISM->MarkRenderStateDirty();
	SignalAmberISM->MarkRenderStateDirty();
	SignalRedISM->MarkRenderStateDirty();
}

void AYaletownWorldManager::SamplePolyline(const TArray<FVector>& Pts, const TArray<float>& CumDist, float Dist, FVector& OutPos, FVector& OutDir) const
{
	if (Pts.Num() < 2)
	{
		OutPos = Pts.Num() == 1 ? Pts[0] : FVector::ZeroVector;
		OutDir = FVector::ForwardVector;
		return;
	}
	const float MaxD = CumDist.Last();
	const float D = FMath::Clamp(Dist, 0.0f, MaxD);
	int32 Seg = 0;
	while (Seg + 1 < CumDist.Num() - 1 && CumDist[Seg + 1] < D)
	{
		++Seg;
	}
	const float SegLen = FMath::Max(1.0f, CumDist[Seg + 1] - CumDist[Seg]);
	const float Alpha = FMath::Clamp((D - CumDist[Seg]) / SegLen, 0.0f, 1.0f);
	OutPos = FMath::Lerp(Pts[Seg], Pts[Seg + 1], Alpha);
	OutDir = (Pts[Seg + 1] - Pts[Seg]).GetSafeNormal();
}

void AYaletownWorldManager::UpdateTraffic(float DeltaTime, APawn* PlayerPawn)
{
	if (Lanes.IsEmpty() || TrafficAgents.IsEmpty()) return;
	if (DuetTraffic && DuetTraffic->HasVisuals())
	{
		UpdateDuetTraffic(DeltaTime, PlayerPawn);
		return;
	}

	const int32 ActiveCount = FMath::Clamp(FMath::RoundToInt(TrafficDensity * kMaxTrafficAgents), 0, kMaxTrafficAgents);
	const FVector PlayerPos = PlayerPawn ? PlayerPawn->GetActorLocation() : FVector(0.0f, 0.0f, -99999.0f);
	const FTransform HiddenTf(FRotator::ZeroRotator, FVector(0.0f, 0.0f, -50000.0f), FVector(0.01f));

	// Pick a nearby Downtown lane (90..360 m from player) for seamless radius streaming anywhere in the 78 km map!
	auto PickStreamLane = [&](int32 AgentIdx, bool bPreferTrolley) -> int32
	{
		int32 Best = -1; float BestScore = FLT_MAX;
		const int32 StartIdx = (AgentIdx * 37 + FMath::FloorToInt(SignalTimer * 3.f)) % Lanes.Num();
		for (int32 k = 0; k < Lanes.Num(); ++k)
		{
			const int32 Idx = (StartIdx + k) % Lanes.Num();
			const FYaletownLane& L = Lanes[Idx];
			if (L.Points.Num() < 2 || L.TotalLength < 1200.f) continue;
			const FVector Mid = L.Points[L.Points.Num() / 2];
			const float D = FVector::Dist2D(Mid, PlayerPos);
			if (D < 4500.f || D > 42000.f) continue;
			bool bIsTrolley = L.StreetName.Contains(TEXT("Granville")) || L.StreetName.Contains(TEXT("Robson")) || L.StreetName.Contains(TEXT("Davie"));
			if (bPreferTrolley && !bIsTrolley) continue;
			const float Score = FMath::Abs(D - (bPreferTrolley ? 12000.f : 18000.f));
			if (Score < BestScore) { BestScore = Score; Best = Idx; if (Score < 4000.f) break; }
		}
		return Best;
	};

	int32 SportsIdx = 0, OffroadIdx = 0, TaxiIdx = 0, GlassIdx = 0, BusIdx = 0;
	for (int32 i = 0; i < TrafficAgents.Num(); ++i)
	{
		FTrafficAgent& A = TrafficAgents[i];
		const bool bIsBus = (A.VehicleKind == 3);
		const int32 MyBus = bIsBus ? BusIdx++ : -1;
		const int32 MyGlass = bIsBus ? -1 : GlassIdx++;
		const int32 MyBody = bIsBus ? -1 : (A.VehicleKind == 2 ? TaxiIdx++ : (A.VehicleKind == 1 ? OffroadIdx++ : SportsIdx++));
		UInstancedStaticMeshComponent* BodyISM = (A.VehicleKind == 2) ? TrafficTaxiISM : (A.VehicleKind == 1 ? TrafficOffroadISM : TrafficSportsISM);

		if (i >= ActiveCount)
		{
			if (bIsBus)
			{
				BusBodyISM->UpdateInstanceTransform(MyBus, HiddenTf, true, false, true);
				BusStripeISM->UpdateInstanceTransform(MyBus, HiddenTf, true, false, true);
				BusGlassISM->UpdateInstanceTransform(MyBus, HiddenTf, true, false, true);
				BusLightsISM->UpdateInstanceTransform(MyBus, HiddenTf, true, false, true);
				BusTailISM->UpdateInstanceTransform(MyBus, HiddenTf, true, false, true);
			}
			else
			{
				BodyISM->UpdateInstanceTransform(MyBody, HiddenTf, true, false, true);
				TrafficGlassISM->UpdateInstanceTransform(MyGlass, HiddenTf, true, false, true);
			}
			TrafficHeadlightISM->UpdateInstanceTransform(i * 2, HiddenTf, true, false, true);
			TrafficHeadlightISM->UpdateInstanceTransform(i * 2 + 1, HiddenTf, true, false, true);
			TrafficTaillightISM->UpdateInstanceTransform(i * 2, HiddenTf, true, false, true);
			TrafficTaillightISM->UpdateInstanceTransform(i * 2 + 1, HiddenTf, true, false, true);
			continue;
		}

		// Radius stream: relocate traffic far outside 480 m bubble onto nearby Downtown streets!
		if (PlayerPawn && FVector::DistSquared2D(A.WorldPos, PlayerPos) > 48000.f * 48000.f)
		{
			int32 NewLane = PickStreamLane(i, bIsBus);
			if (NewLane < 0 && bIsBus) NewLane = PickStreamLane(i, false);
			if (NewLane >= 0)
			{
				A.LaneIndex = NewLane;
				A.DistAlong = FMath::Fmod(float(i * 1937 + 600), FMath::Max(400.f, Lanes[NewLane].TotalLength - 300.f));
				FVector P0, D0; SamplePolyline(Lanes[NewLane].Points, Lanes[NewLane].CumDist, A.DistAlong, P0, D0);
				A.WorldPos = P0; A.WorldRot = D0.Rotation();
			}
		}

		const FYaletownLane& Lane = Lanes[A.LaneIndex];
		FVector Pos, Dir;
		SamplePolyline(Lane.Points, Lane.CumDist, A.DistAlong, Pos, Dir);
		const FVector RightVec = FVector::CrossProduct(FVector::UpVector, Dir).GetSafeNormal();

		float DesiredSpeed = A.TargetSpeed;
		float TargetLat = Lane.FromId.StartsWith(TEXT("dt")) ? 210.0f : 0.0f;
		A.bBraking = false;
		A.HonkCooldown = FMath::Max(0.0f, A.HonkCooldown - DeltaTime);

		const float DistToEnd = Lane.TotalLength - A.DistAlong;
		if (Lane.bEndSignalized && DistToEnd < 1700.0f && DistToEnd > 650.0f && GetSignalState(Lane.SignalAxis) != 0)
		{
			DesiredSpeed = 0.0f; A.bBraking = true;
		}
		if (PlayerPawn)
		{
			const FVector ToPlayer = PlayerPos - Pos;
			const float FwdDist = FVector::DotProduct(ToPlayer, Dir);
			const float LatDist = FVector::DotProduct(ToPlayer, RightVec);
			if (FwdDist > -200.0f && FwdDist < 1600.0f && FMath::Abs(LatDist) < 350.0f)
			{
				if (FwdDist < 1050.0f) { DesiredSpeed = 0.0f; A.bBraking = true; }
				else { DesiredSpeed = FMath::Min(DesiredSpeed, 340.0f); A.bBraking = true; }
			}
		}
		for (int32 j = 0; j < ActiveCount; ++j)
		{
			if (j == i) continue;
			const FVector ToOther = TrafficAgents[j].WorldPos - Pos;
			const float Fwd = FVector::DotProduct(ToOther, Dir);
			const float Lat = FVector::DotProduct(ToOther, RightVec);
			if (Fwd > 0.0f && Fwd < 1450.0f && FMath::Abs(Lat) < 280.0f)
			{
				DesiredSpeed = FMath::Min(DesiredSpeed, Fwd < 850.0f ? 0.0f : TrafficAgents[j].Speed * 0.85f);
				A.bBraking = true;
			}
		}

		const float Accel = (DesiredSpeed < A.Speed) ? 900.0f : 360.0f;
		A.Speed = FMath::FInterpConstantTo(A.Speed, DesiredSpeed, DeltaTime, Accel);
		A.LateralOffset = FMath::FInterpTo(A.LateralOffset, TargetLat, DeltaTime, 2.5f);
		A.DistAlong += A.Speed * DeltaTime;

		if (A.DistAlong >= Lane.TotalLength)
		{
			const TArray<int32>* NextList = OutgoingLanes.Find(Lane.ToId);
			if (NextList && NextList->Num() > 0)
			{
				A.LaneIndex = (*NextList)[(i + FMath::FloorToInt(SignalTimer)) % NextList->Num()];
				A.DistAlong = 100.0f;
			}
			else
			{
				int32 NewL = PickStreamLane(i, bIsBus);
				if (NewL >= 0) { A.LaneIndex = NewL; A.DistAlong = 100.0f; }
				else { A.DistAlong = 0.0f; }
			}
		}

		const FYaletownLane& CurLane = Lanes[A.LaneIndex];
		SamplePolyline(CurLane.Points, CurLane.CumDist, A.DistAlong, Pos, Dir);
		const FVector CurRight = FVector::CrossProduct(FVector::UpVector, Dir).GetSafeNormal();
		Pos += CurRight * A.LateralOffset;

		const FRotator TargetRot = Dir.Rotation();
		A.WorldRot = FMath::RInterpTo(A.WorldRot, TargetRot, DeltaTime, 6.5f);
		A.WorldPos = Pos;

		if (bIsBus)
		{
			const FTransform BusTf(A.WorldRot, Pos + FVector(0.0f, 0.0f, 4.0f), FVector(1.0f));
			BusBodyISM->UpdateInstanceTransform(MyBus, BusTf, true, false, true);
			BusStripeISM->UpdateInstanceTransform(MyBus, BusTf, true, false, true);
			BusGlassISM->UpdateInstanceTransform(MyBus, BusTf, true, false, true);
			BusLightsISM->UpdateInstanceTransform(MyBus, BusTf, true, false, true);
			BusTailISM->UpdateInstanceTransform(MyBus, BusTf, true, false, true);
			TrafficHeadlightISM->UpdateInstanceTransform(i * 2, HiddenTf, true, false, true);
			TrafficHeadlightISM->UpdateInstanceTransform(i * 2 + 1, HiddenTf, true, false, true);
			TrafficTaillightISM->UpdateInstanceTransform(i * 2, HiddenTf, true, false, true);
			TrafficTaillightISM->UpdateInstanceTransform(i * 2 + 1, HiddenTf, true, false, true);
		}
		else
		{
			const FVector BodyPos = Pos + FVector(0.0f, 0.0f, 4.0f);
			const FTransform CarTf(A.WorldRot, BodyPos, FVector(0.94f));
			BodyISM->UpdateInstanceTransform(MyBody, CarTf, true, false, true);
			TrafficGlassISM->UpdateInstanceTransform(MyGlass, CarTf, true, false, true);

			const FVector FwdV = A.WorldRot.Vector();
			const FVector RgtV = FRotationMatrix(A.WorldRot).GetScaledAxis(EAxis::Y);
			const FVector UpV = FVector::UpVector;
			const FVector HL = BodyPos + FwdV * 220.0f - RgtV * 70.0f + UpV * 64.0f;
			const FVector HR = BodyPos + FwdV * 220.0f + RgtV * 70.0f + UpV * 64.0f;
			const FVector TL = BodyPos - FwdV * 222.0f - RgtV * 68.0f + UpV * 80.0f;
			const FVector TR = BodyPos - FwdV * 222.0f + RgtV * 68.0f + UpV * 80.0f;
			const FVector HeadScale(0.08f, 0.30f, 0.12f);
			const FVector TailScale = A.bBraking ? FVector(0.10f, 0.42f, 0.16f) : FVector(0.08f, 0.30f, 0.10f);
			TrafficHeadlightISM->UpdateInstanceTransform(i * 2, FTransform(A.WorldRot, HL, HeadScale), true, false, true);
			TrafficHeadlightISM->UpdateInstanceTransform(i * 2 + 1, FTransform(A.WorldRot, HR, HeadScale), true, false, true);
			TrafficTaillightISM->UpdateInstanceTransform(i * 2, FTransform(A.WorldRot, TL, TailScale), true, false, true);
			TrafficTaillightISM->UpdateInstanceTransform(i * 2 + 1, FTransform(A.WorldRot, TR, TailScale), true, false, true);
		}
	}

	TrafficSportsISM->MarkRenderStateDirty();
	TrafficOffroadISM->MarkRenderStateDirty();
	TrafficTaxiISM->MarkRenderStateDirty();
	TrafficGlassISM->MarkRenderStateDirty();
	BusBodyISM->MarkRenderStateDirty();
	BusStripeISM->MarkRenderStateDirty();
	BusGlassISM->MarkRenderStateDirty();
	BusLightsISM->MarkRenderStateDirty();
	BusTailISM->MarkRenderStateDirty();
	TrafficHeadlightISM->MarkRenderStateDirty();
	TrafficTaillightISM->MarkRenderStateDirty();
}

void AYaletownWorldManager::ApplyDefaultDensity()
{
	const TCHAR* Cmd = FCommandLine::Get();
	if (FParse::Param(Cmd, TEXT("TestTraffic")))
	{
		TrafficDensity = 0.65f;
		PedestrianDensity = 0.45f;
	}
	else if (UseDuetAssets(GetWorld()))
	{
		// Players start with the menu's "Light" level. Tests, benchmarks and pictures need an empty road.
		bool bClearRoad = FApp::IsUnattended() || FCString::Stristr(Cmd, TEXT("-GfxShot=")) || FCString::Stristr(Cmd, TEXT("-GfxCam=")) || FCString::Stristr(Cmd, TEXT("-MainlandView="));
		for (const TCHAR* Flag : { TEXT("SlideTest"), TEXT("SteeringTest"), TEXT("SteeringTrace"), TEXT("CityTest"), TEXT("TestDash"), TEXT("TestEvent"), TEXT("AutoLoop"), TEXT("AutoHills"), TEXT("AutoTour"), TEXT("AutoStanley"), TEXT("LoopShots"), TEXT("benchmark") })
		{
			bClearRoad |= FParse::Param(Cmd, Flag);
		}
		TrafficDensity = bClearRoad ? 0.0f : 0.35f;
		PedestrianDensity = bClearRoad ? 0.0f : 0.30f;
	}
	if (FParse::Param(Cmd, TEXT("NoLife")))
	{
		TrafficDensity = 0.0f;
		PedestrianDensity = 0.0f;
	}
}

void AYaletownWorldManager::InitDuetTraffic()
{
	for (int32 i = 0; i < kMaxDuetTraffic; ++i)
	{
		FTrafficAgent A;
		A.LaneIndex = i % Lanes.Num();
		A.VehicleKind = DuetTraffic->IsBus(i) ? 3 : 0;
		A.TargetSpeed = DuetTraffic->IsBus(i) ? 880.0f : (DuetTraffic->IsLong(i) ? 960.0f : 1040.0f + 30.0f * (i % 5));
		A.WorldPos = FVector(0.0f, 0.0f, -50000.0f);
		TrafficAgents.Add(A);
	}
	// A few lanes fold back on themselves. Nothing should drive there.
	LaneTooSharp.Init(false, Lanes.Num());
	for (int32 l = 0; l < Lanes.Num(); ++l)
	{
		const TArray<FVector>& P = Lanes[l].Points;
		for (int32 k = 2; k < P.Num(); ++k)
		{
			if (FVector::DotProduct((P[k - 1] - P[k - 2]).GetSafeNormal2D(), (P[k] - P[k - 1]).GetSafeNormal2D()) < 0.5) LaneTooSharp[l] = true;
		}
	}
	// Find the streets without a way out once, by trying to leave each of them. Traffic then avoids them.
	for (int32 Long = 0; StreetRules.bReady && Long < 2; ++Long)
	{
		int32 Tester = 0;
		while (Tester < TrafficAgents.Num() - 1 && DuetTraffic->IsLong(Tester) != (Long == 1)) ++Tester;
		const FTrafficAgent Saved = TrafficAgents[Tester];
		TArray<bool>& Closed = LaneNoExit[Long];
		Closed.Init(false, Lanes.Num());
		int32 Count = 0, Before = -1;
		// Again for the streets that only lead into those. Two steps back only: following them all the way empties half the city.
		for (int32 Pass = 0; Pass < 2 && Count != Before; ++Pass)
		{
		Before = Count;
		for (int32 l = 0; l < Lanes.Num(); ++l)
		{
			if (Closed[l]) continue;
			FTrafficAgent T = Saved;
			T.LaneIndex = l;
			T.LateralOffset = GetTrafficOffset(Tester, Lanes[l]);
			T.DistAlong = Lanes[l].TotalLength - DuetTraffic->GetFrontAxle(Tester) - 100.0f;
			TrafficAgents[Tester] = T;
			Closed[l] = !LinkDuetAgent(Tester) || Closed[TrafficAgents[Tester].LaneIndex];
			Count += Closed[l];
		}
		UE_LOG(LogTemp, Display, TEXT("Street rules: pass %d closes %d lanes"), Pass, Count);
		}
		TrafficAgents[Tester] = Saved;
		UE_LOG(LogTemp, Display, TEXT("Street rules: %d of %d lanes have no way out for %s"), Count, Lanes.Num(), Long ? TEXT("long vehicles") : TEXT("cars"));
	}
}

float AYaletownWorldManager::GetTrafficOffset(int32 AgentIndex, const FYaletownLane& Lane) const
{
	// Downtown lanes follow the middle of the street. Keep right of it, but clear of the parked cars, whose sides are 3 to 3.5 m out.
	if (!Lane.FromId.StartsWith(TEXT("dt"))) return 0.0f;
	return DuetTraffic->IsLong(AgentIndex) ? 140.0f : 165.0f;
}

void AYaletownWorldManager::SampleTrafficPath(const FTrafficAgent& Agent, float Dist, FVector& OutPos, FVector& OutDir) const
{
	if (Agent.ConnLen > 0.0f && Dist < Agent.JoinS)
	{
		const float T = (Dist - (Agent.JoinS - Agent.ConnLen)) / Agent.ConnLen;
		if (T <= 0.0f)
		{
			OutDir = Agent.ConnFromDir;
			OutPos = Agent.ConnFrom + OutDir * (T * Agent.ConnLen);
			return;
		}
		const float H = Agent.ConnLen * 0.36f, U = 1.0f - T;
		const FVector& P0 = Agent.ConnFrom;
		const FVector& P3 = Agent.ConnTo;
		const FVector P1 = P0 + Agent.ConnFromDir * H;
		const FVector P2 = P3 - Agent.ConnToDir * H;
		OutPos = P0 * (U * U * U) + P1 * (3.0f * U * U * T) + P2 * (3.0f * U * T * T) + P3 * (T * T * T);
		OutDir = ((P1 - P0) * (U * U) + (P2 - P1) * (2.0f * U * T) + (P3 - P2) * (T * T)).GetSafeNormal();
		return;
	}
	// The direction is taken over 6 m, so the side offset does not jump where the lane bends. Past either end the lane goes straight on.
	const FYaletownLane& Lane = Lanes[Agent.LaneIndex];
	const float On = FMath::Clamp(Dist, 0.0f, Lane.TotalLength);
	FVector Back, Ahead, SegDir;
	SamplePolyline(Lane.Points, Lane.CumDist, On - 300.0f, Back, SegDir);
	SamplePolyline(Lane.Points, Lane.CumDist, On + 300.0f, Ahead, SegDir);
	SamplePolyline(Lane.Points, Lane.CumDist, On, OutPos, SegDir);
	OutDir = (Ahead - Back).GetSafeNormal();
	if (OutDir.IsNearlyZero()) OutDir = SegDir;
	OutPos += FVector::CrossProduct(FVector::UpVector, OutDir).GetSafeNormal() * Agent.LateralOffset + OutDir * (Dist - On);
}

bool AYaletownWorldManager::StreamDuetAgent(int32 AgentIndex, const FVector& PlayerPos, const FVector& PlayerForward)
{
	FTrafficAgent& A = TrafficAgents[AgentIndex];
	const bool bBus = A.VehicleKind == 3;
	const TArray<bool>& NoExit = LaneNoExit[DuetTraffic->IsLong(AgentIndex) ? 1 : 0];
	// Every second vehicle first looks for the street the player is on, so traffic is where it is seen. Buses then look for the trolley streets. The last round accepts any lane near the player that is out of the way.
	for (int32 Round = AgentIndex % 2 ? -1 : (bBus ? 0 : 1); Round < 3; ++Round)
	{
		if (Round == 0 && !bBus) continue;
		const float MaxDist = Round == 0 || Round == 1 ? 21000.0f : 29000.0f;
		const int32 Start = TrafficRng.RandRange(0, Lanes.Num() - 1);
		for (int32 k = 0; k < Lanes.Num(); ++k)
		{
			const int32 Idx = (Start + k) % Lanes.Num();
			const FYaletownLane& L = Lanes[Idx];
			if (L.TotalLength < 2500.0f || LaneTooSharp[Idx] || (!NoExit.IsEmpty() && NoExit[Idx]) || FVector::DistSquared2D(L.Points[0], PlayerPos) > FMath::Square(MaxDist + L.TotalLength)) continue;
			if (Round == 0 && !L.StreetName.Contains(TEXT("Granville")) && !L.StreetName.Contains(TEXT("Robson")) && !L.StreetName.Contains(TEXT("Davie"))) continue;
			const float Dist = TrafficRng.FRandRange(0.15f, 0.6f) * L.TotalLength;
			FVector P, D;
			SamplePolyline(L.Points, L.CumDist, Dist, P, D);
			const FVector To = P - PlayerPos;
			const double Away = To.Size2D();
			// Never appear close by, and further off when it is ahead of the player.
			const bool bAhead = FVector::DotProduct(To.GetSafeNormal2D(), PlayerForward) > 0.4;
			if (Away > MaxDist || Away < (TrafficFillTime > 0.0f ? 3500.0 : (bAhead ? 17000.0 : 9000.0))) continue;
			if (Round == -1 && (FMath::Abs(FVector::DotProduct(D.GetSafeNormal2D(), PlayerForward)) < 0.94 || FMath::Abs(FVector::CrossProduct(PlayerForward, To).Z) > 2600.0)) continue;
			bool bFree = true;
			for (int32 j = 0; j < TrafficAgents.Num() && bFree; ++j)
			{
				bFree = j == AgentIndex || TrafficAgents[j].bNeedsStream || FVector::DistSquared(TrafficAgents[j].WorldPos, P) > FMath::Square(3500.0);
			}
			if (!bFree) continue;
			A.LaneIndex = Idx;
			A.DistAlong = Dist;
			A.LateralOffset = GetTrafficOffset(AgentIndex, L);
			A.Speed = A.TargetSpeed * 0.7f;
			A.JoinS = A.ConnLen = 0.0f;
			A.StuckTime = 0.0f;
			A.bNeedsStream = A.bDeadEnd = false;
			A.InNode = A.AtNode = -1;
			A.WaitTime = 0.0f;
			A.bQueued = A.bDidStop = A.bCounted = false;
			return true;
		}
	}
	return false;
}

bool AYaletownWorldManager::LinkDuetAgent(int32 AgentIndex)
{
	// Most downtown lanes are not joined in the data, so look for lanes that pass close to the end of this one and go roughly the same way.
	FTrafficAgent& A = TrafficAgents[AgentIndex];
	FVector From, FromDir;
	SampleTrafficPath(A, A.DistAlong, From, FromDir);
	const FYaletownLane& Old = Lanes[A.LaneIndex];
	const FVector End = Old.Points.Last();
	const bool bLong = DuetTraffic->IsLong(AgentIndex);

	FTrafficAgent Best;
	float TotalWeight = 0.0f;
	for (int32 l = 0; l < Lanes.Num(); ++l)
	{
		const FYaletownLane& L = Lanes[l];
		if (l == A.LaneIndex || LaneTooSharp[l] || FVector::DistSquared2D(L.Points[0], End) > FMath::Square(L.TotalLength + 1500.0f)) continue;
		double Nearest = FMath::Square(1500.0);
		float S = -1.0f;
		for (int32 k = 1; k < L.Points.Num(); ++k)
		{
			const FVector Q = FMath::ClosestPointOnSegment(End, L.Points[k - 1], L.Points[k]);
			const double D2 = FVector::DistSquared(Q, End);
			if (D2 < Nearest) { Nearest = D2; S = L.CumDist[k - 1] + float(FVector::Dist(L.Points[k - 1], Q)); }
		}
		if (S < 0.0f) continue;

		FTrafficAgent Next;
		Next.LaneIndex = l;
		Next.LateralOffset = GetTrafficOffset(AgentIndex, L);
		FVector Pos, Dir;
		SampleTrafficPath(Next, S + 300.0f, Pos, Dir);
		const float Turn = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(float(FVector::DotProduct(Dir.GetSafeNormal2D(), FromDir.GetSafeNormal2D())), -1.0f, 1.0f)));
		if (Turn > (bLong ? 80.0f : 100.0f)) continue;
		Next.JoinS = S + 500.0f + Turn * (bLong ? 14.0f : 8.0f);
		if (Next.JoinS > L.TotalLength - 1500.0f) continue;
		SampleTrafficPath(Next, Next.JoinS, Next.ConnTo, Next.ConnToDir);
		const FVector Gap = Next.ConnTo - From;
		const double Chord = Gap.Size();
		if (Chord < 300.0 || Chord > 5000.0 || FVector::DotProduct(Gap, FromDir) < 200.0 || FVector::DotProduct(Gap, Next.ConnToDir) < 0.0) continue;
		Next.ConnFrom = From;
		Next.ConnFromDir = FromDir;
		const float TurnRad = FMath::DegreesToRadians(Turn);
		Next.ConnLen = float(Chord) * (1.0f + TurnRad * TurnRad / 24.0f);

		// Going straight on is the most common choice. Lanes joined in the data come first.
		const float Weight = (Turn < 25.0f ? 5.0f : (bLong ? 0.4f : 1.2f)) * (L.FromId == Old.ToId ? 4.0f : 1.0f) * (!LaneNoExit[bLong ? 1 : 0].IsEmpty() && LaneNoExit[bLong ? 1 : 0][l] ? 0.001f : 1.0f);
		TotalWeight += Weight;
		if (TrafficRng.FRand() * TotalWeight <= Weight) Best = Next;
	}
	if (TotalWeight <= 0.0f) return false;

	A.LaneIndex = Best.LaneIndex;
	A.LateralOffset = Best.LateralOffset;
	A.JoinS = Best.JoinS;
	A.ConnLen = Best.ConnLen;
	A.ConnFrom = Best.ConnFrom;
	A.ConnFromDir = Best.ConnFromDir;
	A.ConnTo = Best.ConnTo;
	A.ConnToDir = Best.ConnToDir;
	A.DistAlong = Best.JoinS - Best.ConnLen;
	return true;
}

void AYaletownWorldManager::ClearTrafficNear(const FVector& Point, float Radius)
{
	if (!DuetTraffic || !DuetTraffic->HasVisuals()) return;
	for (int32 i = 0; i < TrafficAgents.Num(); ++i)
	{
		for (const FVector& Q : DuetTraffic->GetSpine(i))
		{
			if (FVector::DistSquared(Q, Point) > FMath::Square(double(Radius))) continue;
			TrafficAgents[i].bNeedsStream = true;
			TrafficAgents[i].StreamWait = 0.0f;
			DuetTraffic->HideVehicle(i);
			break;
		}
	}
}

void AYaletownWorldManager::UpdateDuetTraffic(float DeltaTime, APawn* PlayerPawn)
{
	const int32 ActiveCount = PlayerPawn ? FMath::Clamp(FMath::RoundToInt(TrafficDensity * kMaxDuetTraffic), 0, TrafficAgents.Num()) : 0;
	const FVector PlayerPos = PlayerPawn ? PlayerPawn->GetActorLocation() : FVector::ZeroVector;
	const FVector PlayerForward = PlayerPawn ? PlayerPawn->GetActorForwardVector().GetSafeNormal2D() : FVector::ForwardVector;
	if (PlayerPawn)
	{
		// The car was put somewhere else: nothing may stand on top of it.
		if (FVector::DistSquared(PlayerPos, LastTrafficPlayerPos) > FMath::Square(1500.0))
		{
			// The streets around a new place fill up at once.
			ClearTrafficNear(PlayerPos, 1200.0f);
			TrafficFillTime = 1.0f;
		}
		else TrafficFillTime -= DeltaTime;
		LastTrafficPlayerPos = PlayerPos;
	}

	for (int32 i = 0; i < TrafficAgents.Num(); ++i)
	{
		FTrafficAgent& A = TrafficAgents[i];
		if (i >= ActiveCount)
		{
			A.bNeedsStream = true;
			A.StreamWait = 0.0f;
			DuetTraffic->HideVehicle(i);
			continue;
		}
		const double PlayerDist = A.bNeedsStream ? 0.0 : FVector::Dist2D(A.WorldPos, PlayerPos);
		if (A.bDeadEnd && PlayerDist < 3500.0) A.DeadEndTime += DeltaTime; else A.DeadEndTime = 0.0f;
		if (A.DeadEndTime > 10.0f) A.bNeedsStream = true; // stands in the player's way with nowhere to go
		else if (PlayerDist > 32000.0 || (PlayerDist > 12000.0 && (A.bDeadEnd || A.StuckTime > 8.0f))
			|| ((A.bDeadEnd || A.StuckTime > 8.0f) && PlayerDist > 3500.0 && FVector::DotProduct(A.WorldPos - PlayerPos, PlayerForward) < 0.0)) A.bNeedsStream = true;
		bool bJumped = false;
		if (A.bNeedsStream)
		{
			A.StreamWait -= DeltaTime;
			if (A.StreamWait > 0.0f || !StreamDuetAgent(i, PlayerPos, PlayerForward))
			{
				if (A.StreamWait <= 0.0f) A.StreamWait = 0.5f;
				DuetTraffic->HideVehicle(i);
				continue;
			}
			A.StreamWait = 0.0f;
			bJumped = true;
		}

		const float Front = DuetTraffic->GetFrontLength(i);
		const float HalfWidth = DuetTraffic->GetHalfWidth(i);
		const bool bLong = DuetTraffic->IsLong(i);
		FVector Pos, Dir;
		SampleTrafficPath(A, A.DistAlong, Pos, Dir);
		const FVector RightVec = FVector::CrossProduct(FVector::UpVector, Dir).GetSafeNormal();

		float DesiredSpeed = A.TargetSpeed;
		A.bBraking = false;

		// Slow down for bends and turns.
		FVector AheadPos, AheadDir, FarDir;
		SampleTrafficPath(A, A.DistAlong + Front + 200.0f, AheadPos, AheadDir);
		SampleTrafficPath(A, A.DistAlong + Front + 900.0f, AheadPos, FarDir);
		const float Bend = float(FMath::Min(FVector::DotProduct(Dir, AheadDir), FVector::DotProduct(Dir, FarDir)));
		if (Bend < 0.97f)
		{
			DesiredSpeed = FMath::Min(DesiredSpeed, FMath::Lerp(bLong ? 330.0f : 430.0f, 850.0f, FMath::Clamp((Bend - 0.2f) / 0.77f, 0.0f, 1.0f)));
			A.bBraking = A.Speed > DesiredSpeed + 60.0f;
		}

		const FYaletownLane& Lane = Lanes[A.LaneIndex];
		const float NoseToEnd = Lane.TotalLength - A.DistAlong - (Front - 230.0f);
		A.WaitsFor = -1;
		if (!StreetRules.bReady && Lane.bEndSignalized && NoseToEnd < 1700.0f && NoseToEnd > 650.0f && GetSignalState(Lane.SignalAxis) != 0)
		{
			DesiredSpeed = 0.0f; A.bBraking = true;
			A.WaitsFor = -2;
		}
		if (A.bDeadEnd)
		{
			DesiredSpeed = 0.0f; A.bBraking = true;
		}

		// Gaps are measured from this vehicle's front bumper.
		const FVector ToPlayer = PlayerPos - Pos;
		const float PlayerAhead = float(FVector::DotProduct(ToPlayer, Dir));
		if (PlayerAhead > -200.0f && FMath::Abs(FVector::DotProduct(ToPlayer, RightVec)) < HalfWidth + 190.0f && FMath::Abs(ToPlayer.Z) < 450.0)
		{
			const float Gap = PlayerAhead - Front - 230.0f;
			if (Gap < 590.0f) { DesiredSpeed = 0.0f; A.bBraking = true; A.WaitsFor = -3; }
			else if (Gap < 1140.0f) { DesiredSpeed = FMath::Min(DesiredSpeed, 340.0f); A.bBraking = true; }
		}
		bool bBlocked = false;
		float NearestGap = FLT_MAX;
		A.PassTime -= DeltaTime;
		for (int32 j = 0; j < ActiveCount; ++j)
		{
			if (j == i || TrafficAgents[j].bNeedsStream || (A.PassTime > 0.0f && j == A.PassId)) continue;
			const float Reach = HalfWidth + DuetTraffic->GetHalfWidth(j) + 30.0f;
			float Gap = FLT_MAX;
			for (const FVector& Q : DuetTraffic->GetSpine(j))
			{
				const FVector To = Q - Pos;
				const float Fwd = float(FVector::DotProduct(To, Dir));
				if (Fwd > Front - 150.0f && FMath::Abs(FVector::DotProduct(To, RightVec)) < Reach && FMath::Abs(To.Z) < 450.0) Gap = FMath::Min(Gap, Fwd - Front - 100.0f);
			}
			if (Gap < 990.0f)
			{
				DesiredSpeed = FMath::Min(DesiredSpeed, Gap < 390.0f ? 0.0f : TrafficAgents[j].Speed * 0.85f + (Gap - 390.0f) * 0.6f);
				A.bBraking = true;
				bBlocked = true;
				if (Gap < 430.0f && Gap < NearestGap && A.WaitsFor > -2) { NearestGap = Gap; A.WaitsFor = j; }
			}
		}
		if (StreetRules.bReady)
		{
			ObeyCrossing(i, ActiveCount, Front, Pos, Dir, PlayerPawn, DeltaTime, DesiredSpeed);
			YieldToWalkers(i, Front, HalfWidth, DesiredSpeed);
			A.bBraking |= DesiredSpeed < A.Speed - 40.0f || A.Speed < 20.0f;
			A.bQueued = A.WaitsFor == -2 || (A.WaitsFor >= 0 && TrafficAgents[A.WaitsFor].bQueued && !TrafficAgents[A.WaitsFor].bNeedsStream);
			A.bByPlayer = A.WaitsFor == -3 || (A.WaitsFor >= 0 && TrafficAgents[A.WaitsFor].bByPlayer && !TrafficAgents[A.WaitsFor].bNeedsStream);
			A.WaitTime = A.Speed < 20.0f && !A.bByPlayer ? A.WaitTime + DeltaTime : FMath::Max(0.0f, A.WaitTime - DeltaTime * 8.0f);
			LongestWait = FMath::Max(LongestWait, A.WaitTime);
		}
		// Vehicles that wait for each other in a ring: the one with the lowest number goes first.
		if (A.WaitsFor >= 0 && A.StuckTime > 2.5f)
		{
			int32 Next = A.WaitsFor, Lowest = i;
			for (int32 Step = 0; Step < ActiveCount && Next >= 0 && Next != i; ++Step)
			{
				Lowest = FMath::Min(Lowest, Next);
				Next = TrafficAgents[Next].bNeedsStream ? -1 : TrafficAgents[Next].WaitsFor;
			}
			if (Next == i && Lowest == i)
			{
				A.PassId = A.WaitsFor;
				A.PassTime = 4.0f;
				A.StuckTime = 0.0f;
				++TrafficRingsFreed;
			}
		}
		// Two vehicles that wait for each other are moved elsewhere once the player is far enough away not to see it.
		// A queue at a red light is not stuck, unless it lasts two full turns of the lights.
		A.StuckTime = (bBlocked && A.Speed < 20.0f && (!A.bQueued || A.WaitTime > 1.5f * FStreetRules::Cycle)) ? A.StuckTime + DeltaTime : 0.0f;

		const float Accel = (DesiredSpeed < A.Speed) ? 900.0f : (bLong ? 200.0f : 360.0f);
		A.Speed = FMath::FInterpConstantTo(A.Speed, DesiredSpeed, DeltaTime, Accel);
		const float Moved = A.Speed * DeltaTime;
		A.DistAlong += Moved;

		// Turn off before the front wheels run out of lane.
		if (!A.bDeadEnd && A.DistAlong > Lane.TotalLength - DuetTraffic->GetFrontAxle(i) - 100.0f && !LinkDuetAgent(i))
		{
			A.bDeadEnd = true;
		}

		FVector FrontAxle, RearAxle, Unused;
		SampleTrafficPath(A, A.DistAlong + DuetTraffic->GetFrontAxle(i), FrontAxle, Unused);
		SampleTrafficPath(A, A.DistAlong - DuetTraffic->GetRearAxle(i), RearAxle, Unused);
		const bool bNear = FVector::DistSquared2D(FrontAxle, PlayerPos) < FMath::Square(15000.0);
		A.WorldPos = DuetTraffic->PlaceVehicle(i, FrontAxle, RearAxle, Moved, DeltaTime, A.bBraking, bNear, bJumped);
		A.WorldRot = (FrontAxle - RearAxle).Rotation();
	}
	DuetTraffic->Flush();

	// Test runs report how the traffic is doing.
	static const bool bReport = FParse::Param(FCommandLine::Get(), TEXT("TestTraffic"));
	TrafficReportTime += DeltaTime;
	if (bReport && TrafficReportTime >= 4.0f)
	{
		TrafficReportTime = 0.0f;
		int32 Red = 0, Player = 0, Behind = 0;
		int32 Waiting = 0, Near = 0, Mid = 0, Stopped = 0, Dead = 0, Street = 0;
		for (int32 i = 0; i < ActiveCount; ++i)
		{
			const FTrafficAgent& A = TrafficAgents[i];
			if (A.bNeedsStream) { ++Waiting; continue; }
			const FVector To = A.WorldPos - PlayerPos;
			Near += To.Size2D() < 10000.0;
			Mid += To.Size2D() < 20000.0;
			Stopped += A.Speed < 20.0f;
			Dead += A.bDeadEnd;
			if (A.Speed < 20.0f) { Red += A.WaitsFor == -2; Player += A.WaitsFor == -3; Behind += A.WaitsFor >= 0; }
			Street += FMath::Abs(FVector::CrossProduct(PlayerForward, To).Z) < 1500.0;
		}
		UE_LOG(LogTemp, Display, TEXT("Duet traffic: %d active, %d waiting, %d within 100 m, %d within 200 m, %d on this street, %d stopped (%d red light, %d player, %d behind another), %d at dead ends, %d rings freed"), ActiveCount, Waiting, Near, Mid, Street, Stopped, Red, Player, Behind, Dead, TrafficRingsFreed);
		if (StreetRules.bReady)
		{
			UE_LOG(LogTemp, Display, TEXT("Street rules: %d lines crossed, %d on red, longest wait %.0f s; %s"), LinesCrossed, RedRuns, LongestWait, DuetPeople ? *DuetPeople->DescribeCrossings() : TEXT(""));
		}
	}
}

// The new lights: a dark head on the arm and one on the pole (SM_Signal_Mast), with lit lenses in front of them.
void AYaletownWorldManager::SpawnStreetLamps()
{
	if (!StreetRules.bReady || StreetRules.Lamps.IsEmpty()) return;
	UInstancedStaticMeshComponent* Old[3] = { SignalGreenISM, SignalAmberISM, SignalRedISM };
	const float Height[3] = { -36.0f, 0.0f, 36.0f };
	for (int32 k = 0; k < FStreetRules::NumGroups * FStreetRules::NumAxes; ++k)
	{
		for (int32 c = 0; c < 3; ++c)
		{
			TArray<FTransform> Lenses;
			for (const FStreetLamp& L : StreetRules.Lamps)
			{
				if (L.Axis != k % 2 || L.Group != k / 2) continue;
				const FTransform Mast(FRotator(0.0f, L.Yaw, 0.0f), L.Pos);
				for (const FVector& Head : { FVector(440.0f, -17.0f, 540.0f), FVector(0.0f, -34.0f, 330.0f) })
				{
					Lenses.Add(FTransform(FQuat::Identity, Head + FVector(0.0f, 0.0f, Height[c]), FVector(0.29f, 0.10f, 0.29f)) * Mast);
				}
			}
			UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this, FName(*FString::Printf(TEXT("StreetLamp_%d_%d"), k, c)));
			C->SetMobility(EComponentMobility::Movable);
			C->SetCollisionProfileName(TEXT("NoCollision"));
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCanEverAffectNavigation(false);
			C->SetCastShadow(false);
			C->bAffectDistanceFieldLighting = false;
			C->bAffectDynamicIndirectLighting = false;
			C->SetStaticMesh(Old[c]->GetStaticMesh());
			C->SetMaterial(0, Old[c]->GetMaterial(0));
			C->SetCullDistances(32000, 35000);
			C->SetVisibility(false);
			C->SetupAttachment(GetRootComponent());
			C->RegisterComponent();
			C->SetWorldTransform(FTransform::Identity);
			C->AddInstances(Lenses, false, true, false);
			LampISMs.Add(C);
		}
	}
	UpdateSignals();
}

static float SpeedToStopIn(float Gap, float Brake)
{
	return Gap <= 10.0f ? 0.0f : FMath::Sqrt(2.0f * Brake * (Gap - 10.0f));
}

void AYaletownWorldManager::ObeyCrossing(int32 i, int32 ActiveCount, float Front, const FVector& Pos, const FVector& Dir, const APawn* PlayerPawn, float DeltaTime, float& DesiredSpeed)
{
	FTrafficAgent& A = TrafficAgents[i];
	if (A.InNode >= 0)
	{
		const FVector To = StreetRules.Nodes[A.InNode].Pos - Pos;
		A.InTime += DeltaTime;
		if (FVector::DotProduct(To, Dir) < 0.0 && To.Size2D() > 750.0f + Front) A.InNode = -1;
	}
	const FStreetStop* Stop = nullptr;
	float Gap = 0.0f;
	for (const FStreetStop& S : StreetRules.Stops[A.LaneIndex])
	{
		const float G = S.Dist - A.DistAlong - Front;
		if (S.Dist < A.JoinS || G < -150.0f || G > 3500.0f || (Stop && G > Gap)) continue;
		Stop = &S;
		Gap = G;
	}
	if (!Stop) { A.AtNode = -1; return; }

	const FStreetNode& Node = StreetRules.Nodes[Stop->Node];
	const int32 State = Node.bLight ? GetSignalState(Stop->Axis, Node.Group) : 0;
	if (A.AtNode != Stop->Node)
	{
		A.AtNode = Stop->Node;
		A.AtAxis = Stop->Axis;
		A.bAtMajor = Stop->bMajor;
		A.bDidStop = A.bCounted = false;
		A.ArriveTime = FLT_MAX;
	}
	A.AtGap = Gap;
	if (Gap < 250.0f && A.ArriveTime == FLT_MAX) A.ArriveTime = SignalTimer;
	if (Gap <= 0.0f && !A.bCounted)
	{
		A.bCounted = true;
		if (Node.bLight) { ++LinesCrossed; RedRuns += State == 2; }
	}
	const float Braking = A.Speed * A.Speed / 1300.0f;
	if (A.InNode == Stop->Node)
	{
		// It was let through, but had to wait behind somebody and the light changed.
		if (!(Gap > 0.0f && State != 0 && (Gap > Braking + 30.0f || A.Speed < 60.0f))) return;
		A.InNode = -1;
	}

	bool bHold = false;
	if (State == 2 || (State == 1 && Gap > Braking))
	{
		bHold = true;
		if (A.WaitsFor == -1) A.WaitsFor = -2;
	}
	else
	{
		const float Waited = A.ArriveTime == FLT_MAX ? 0.0f : SignalTimer - A.ArriveTime;
		const bool bFirst = Node.bLight || Stop->bMajor;
		if (Gap < 250.0f && A.Speed < 40.0f) A.bDidStop = true;
		if (!bFirst && !A.bDidStop) bHold = true;
		// Is somebody else in the crossing, or coming to it with the right to go first?
		for (int32 j = 0; j < ActiveCount && !bHold && Gap < Braking + 500.0f; ++j)
		{
			const FTrafficAgent& B = TrafficAgents[j];
			if (j == i || B.bNeedsStream) continue;
			if (B.InNode == Stop->Node && B.InAxis != Stop->Axis && B.InTime < 15.0f) bHold = true;
			if (!Node.bLight && B.AtNode == Stop->Node && B.AtAxis != Stop->Axis && B.InNode != Stop->Node && Waited < 12.0f)
			{
				if (B.bAtMajor && !Stop->bMajor) bHold |= B.Speed > 60.0f && B.AtGap < B.Speed * 3.5f + 300.0f;
				else if (B.bAtMajor == Stop->bMajor) bHold |= B.ArriveTime < A.ArriveTime && B.AtGap < 300.0f && B.WaitsFor < 0;
			}
			// No room on the other side: wait here and keep the crossing free.
			if (B.Speed < 60.0f && Waited < 20.0f && FVector::DistSquared2D(B.WorldPos, Pos) < FMath::Square(6000.0))
			{
				const FVector RightVec = FVector::CrossProduct(FVector::UpVector, Dir).GetSafeNormal();
				for (const FVector& Q : DuetTraffic->GetSpine(j))
				{
					const FVector To = Q - Pos;
					const float Beyond = float(FVector::DotProduct(To, Dir)) - Front - Gap;
					if (Beyond > 500.0f && Beyond < 1900.0f + 2.0f * Front && FMath::Abs(FVector::DotProduct(To, RightVec)) < 190.0 && FMath::Abs(To.Z) < 450.0) { bHold = true; break; }
				}
			}
		}
		// The player in the crossing, or about to cross it. After a while it is this vehicle's turn.
		if (!bHold && PlayerPawn && Waited < 8.0f)
		{
			const FVector To = Node.Pos - PlayerPawn->GetActorLocation(), Vel = PlayerPawn->GetVelocity();
			const double Speed = Vel.Size2D(), Away = To.Size2D();
			if (Speed > 150.0 && FMath::Abs(To.Z) < 500.0 && FMath::Abs(FVector::DotProduct(Vel.GetSafeNormal2D(), Dir)) < 0.8)
			{
				bHold = Away < 900.0 || (!Node.bLight && Away < Speed * 2.5 + 700.0 && FVector::DotProduct(To.GetSafeNormal2D(), Vel.GetSafeNormal2D()) > 0.93);
			}
		}
		if (bHold && Gap < 60.0f && A.WaitsFor == -1) A.WaitsFor = -4;
	}
	if (bHold)
	{
		// Already over the line and unable to stop before the crossing: carry on.
		if (Gap < Braking - 250.0f && A.Speed > 200.0f && State != 2) bHold = false;
		else DesiredSpeed = FMath::Min(DesiredSpeed, SpeedToStopIn(Gap, 420.0f));
	}
	if (!bHold && Gap < FMath::Max(Braking, 120.0f))
	{
		A.InNode = Stop->Node;
		A.InAxis = Stop->Axis;
		A.InTime = 0.0f;
	}
}

void AYaletownWorldManager::YieldToWalkers(int32 i, float Front, float HalfWidth, float& DesiredSpeed)
{
	if (!DuetPeople) return;
	FTrafficAgent& A = TrafficAgents[i];
	for (const FStreetCrosser& W : DuetPeople->GetCrossers())
	{
		if (FVector::DistSquared2D(W.Pos, A.WorldPos) > FMath::Square(2600.0 + Front) || FMath::Abs(W.Pos.Z - A.WorldPos.Z) > 450.0) continue;
		for (float Ahead = 50.0f; Ahead < 1700.0f; Ahead += 200.0f)
		{
			FVector P, D;
			SampleTrafficPath(A, A.DistAlong + Front + Ahead, P, D);
			// Where the walker will be when this vehicle gets there.
			const FVector At = W.Pos + W.Vel * FMath::Min(2.5f, Ahead / FMath::Max(200.0f, A.Speed));
			if (FMath::Min(FVector::DistSquared2D(P, W.Pos), FVector::DistSquared2D(P, At)) > FMath::Square(HalfWidth + 130.0)) continue;
			DesiredSpeed = FMath::Min(DesiredSpeed, SpeedToStopIn(Ahead - 160.0f, 450.0f));
			if (A.WaitsFor == -1) A.WaitsFor = -5;
			break;
		}
	}
}

void AYaletownWorldManager::UpdateSound(float DeltaTime, APlayerController* PC, APawn* PlayerPawn)
{
	FCarSound Car;
	Car.Rpm = VehicleRig->GetSmoothedRpm();
	Car.Throttle = VehicleRig->GetSmoothedThrottle();
	Car.SpeedKmh = VehicleRig->GetSpeedKmh();
	Car.bShifted = VehicleRig->ConsumeGearShifted();
	Car.Slip = VehicleRig->GetTyreSlip();
	Car.Wetness = RoadWetness;
	Car.View = VehicleRig->GetCameraMode();
	Car.CrashKmh = DrivingFx->ConsumeCrash();
	AudioSys->SetVehicleAudioProfile(VehicleRig->GetVehicleModelIndex());

	FCitySound City;
	if (PlayerPawn)
	{
		const FVector Me = PlayerPawn->GetActorLocation();
		City.Night = FMath::Clamp(NightLightScale, 0.0f, 1.0f);
		if (DuetTraffic && DuetTraffic->HasVisuals())
		{
			float Moving = 0.0f;
			TArray<TPair<double, int32>> Near;
			for (int32 i = 0; i < TrafficAgents.Num(); ++i)
			{
				const FTrafficAgent& A = TrafficAgents[i];
				if (A.bNeedsStream) continue;
				const double D = FVector::Dist(A.WorldPos, Me);
				if (D < 12000.0) Moving += A.Speed > 100.0f ? 1.0f : 0.35f;
				if (D < 6000.0) Near.Emplace(D, i);
			}
			City.Traffic = FMath::Clamp(Moving / 9.0f, 0.0f, 1.0f);
			Near.Sort([](const TPair<double, int32>& L, const TPair<double, int32>& R) { return L.Key < R.Key; });
			for (int32 k = 0; k < FMath::Min(4, Near.Num()); ++k)
			{
				const int32 i = Near[k].Value;
				City.Cars.Add({ i, TrafficAgents[i].WorldPos, TrafficAgents[i].Speed, DuetTraffic->IsLong(i) || DuetTraffic->GetHalfWidth(i) > 105.0f, DuetTraffic->IsElectric(i) });
			}
			// Somebody behind honks when the player stands in the way for no reason.
			HornCooldown = FMath::Max(0.0f, HornCooldown - DeltaTime);
			int32 Behind = -1;
			for (const TPair<double, int32>& N : Near) if (TrafficAgents[N.Value].WaitsFor == -3 && TrafficAgents[N.Value].Speed < 20.0f) { Behind = N.Value; break; }
			const bool bBlocking = Behind >= 0 && FMath::Abs(Car.SpeedKmh) < 4.0f && GetCruiseLimit(Me, PlayerPawn->GetActorForwardVector().GetSafeNormal2D()) > 300.0f;
			HornWait = bBlocking ? HornWait + DeltaTime : 0.0f;
			if (HornWait > 7.0f && HornCooldown <= 0.0f)
			{
				HornCooldown = 14.0f;
				AudioSys->PlayHornAt(TrafficAgents[Behind].WorldPos, DuetTraffic->IsLong(Behind));
			}
		}
		if (DuetPeople && DuetPeople->HasVisuals()) City.People = FMath::Clamp(DuetPeople->CountNear(Me, 4500.0f) / 7.0f, 0.0f, 1.0f);
		if (DuetTransit && DuetTransit->HasVisuals()) DuetTransit->GetSoundSources(Me, City.Trains, City.Boats);
		int32 Fronts = 0;
		for (const FCorridorBounceLight& L : CorridorLights) Fronts += FVector::DistSquared(L.Pos, Me) < FMath::Square(2600.0) ? 1 : 0;
		City.Cafes = FMath::Clamp(Fronts / 7.0f, 0.0f, 1.0f);
		// Open water has no ground under it. One probe a frame, in twelve directions, 50 m and 130 m away in turn.
		static_assert(UE_ARRAY_COUNT(WaterNear) == 12);
		WaterProbe = (WaterProbe + 1) % 24;
		const float Angle = (WaterProbe % 12) * (2.0f * PI / 12.0f);
		const bool bFar = WaterProbe >= 12;
		const FVector At = Me + FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.0f) * (bFar ? 13000.0 : 5000.0);
		FHitResult Ground;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(WaterSound), false, PlayerPawn);
		const bool bLand = GetWorld()->LineTraceSingleByObjectType(Ground, At + FVector(0.0, 0.0, 30000.0), At - FVector(0.0, 0.0, 12000.0), FCollisionObjectQueryParams(ECC_WorldStatic), Q);
		float& W = WaterNear[WaterProbe % 12];
		if (!bFar) W = bLand ? 0.0f : 1.0f;
		else W = FMath::Max(W, bLand ? 0.0f : 0.45f);
		static float WaterShown = 0.0f;
		if (WaterProbe == 23)
		{
			float Sum = 0.0f;
			for (float V : WaterNear) Sum += V;
			WaterShown = FMath::Clamp(Sum / 4.0f, 0.0f, 1.0f);
		}
		City.Water = WaterShown;
	}
	AudioSys->TickAudio(DeltaTime, Car, City);
}

float AYaletownWorldManager::GetCruiseLimit(const FVector& Pos, const FVector& Forward) const
{
	float Limit = 1.e6f;
	FString Why; // what holds the car, for the test log
	auto Hold = [&](float New, auto&& Text) { if (New < Limit) { Limit = New; if (bLogCruise && New < 60.0f) Why = Text(); } };
	const FVector RightVec = FVector::CrossProduct(FVector::UpVector, Forward).GetSafeNormal();
	const float Nose = 235.0f;
	if (DuetTraffic && DuetTraffic->HasVisuals())
	{
		for (int32 j = 0; j < TrafficAgents.Num(); ++j)
		{
			const FTrafficAgent& B = TrafficAgents[j];
			if (B.bNeedsStream || FVector::DistSquared2D(B.WorldPos, Pos) > FMath::Square(7000.0)) continue;
			for (const FVector& Q : DuetTraffic->GetSpine(j))
			{
				const FVector To = Q - Pos;
				const float Ahead = float(FVector::DotProduct(To, Forward));
				if (Ahead < 150.0f || Ahead > 6000.0f || FMath::Abs(To.Z) > 450.0 || FMath::Abs(FVector::DotProduct(To, RightVec)) > 95.0 + DuetTraffic->GetHalfWidth(j) + 25.0) continue;
				// It stands beside the car and lets it go first: do not wait for it in return.
				if (B.WaitsFor == -3 && B.Speed < 20.0f && FMath::Abs(FVector::DotProduct(To, RightVec)) > 95.0 + DuetTraffic->GetHalfWidth(j) + 2.0) continue;
				const float Same = FMath::Max(0.0f, B.Speed * float(FVector::DotProduct(B.WorldRot.Vector(), Forward)));
				Hold(Same * 0.9f + SpeedToStopIn(Ahead - Nose - 450.0f, 300.0f), [&] { return FString::Printf(TEXT("car %d, %.0f cm ahead, %.0f to the side, heading %.2f, speed %.0f, it waits for %d, dead end %d"), j, Ahead, FVector::DotProduct(To, RightVec), FVector::DotProduct(B.WorldRot.Vector(), Forward), B.Speed, B.WaitsFor, B.bDeadEnd ? 1 : 0); });
			}
		}
	}
	for (const FStreetNode& N : StreetRules.Nodes)
	{
		const FVector To = N.Pos - Pos;
		const float Ahead = float(FVector::DotProduct(To, Forward)) - 1060.0f - Nose;
		if (!N.bLight || Ahead < -250.0f || Ahead > 5000.0f || FMath::Abs(To.Z) > 500.0 || FMath::Abs(FVector::DotProduct(To, RightVec)) > 750.0) continue;
		const int32 State = GetSignalState(N.AxisOf(Forward), N.Group);
		if (State == 2 || (State == 1 && Ahead > 1300.0f)) Hold(SpeedToStopIn(Ahead, 300.0f), [&] { return FString::Printf(TEXT("light, state %d, %.0f cm ahead"), State, Ahead); });
	}
	if (DuetPeople)
	{
		for (const FStreetCrosser& W : DuetPeople->GetCrossers())
		{
			const FVector To = W.Pos + W.Vel * 0.8f - Pos;
			const float Ahead = float(FVector::DotProduct(To, Forward));
			if (Ahead > 150.0f && Ahead < 4000.0f && FMath::Abs(To.Z) < 450.0 && FMath::Abs(FVector::DotProduct(To, RightVec)) < 260.0) Hold(SpeedToStopIn(Ahead - Nose - 250.0f, 350.0f), [&] { return FString::Printf(TEXT("walker, %.0f cm ahead, %.0f to the side, speed %.0f"), Ahead, FVector::DotProduct(To, RightVec), W.Vel.Size()); });
		}
	}
	if (!Why.IsEmpty() && GetWorld()->GetTimeSeconds() - CruiseLogTime > 2.0) { CruiseLogTime = GetWorld()->GetTimeSeconds(); UE_LOG(LogTemp, Display, TEXT("CRUISEHOLD %s"), *Why); }
	return Limit;
}

void AYaletownWorldManager::UpdatePedestrians(float DeltaTime, APawn* PlayerPawn)
{
	if (PedPaths.IsEmpty() || PedAgents.IsEmpty()) return;

	const int32 ActiveCount = FMath::Clamp(FMath::RoundToInt(PedestrianDensity * kMaxPedAgents), 0, kMaxPedAgents);
	const FVector PlayerPos = PlayerPawn ? PlayerPawn->GetActorLocation() : FVector(0.0f, 0.0f, -99999.0f);
	const FTransform HiddenTf(FRotator::ZeroRotator, FVector(0.0f, 0.0f, -50000.0f), FVector(0.01f));

	for (int32 i = 0; i < PedAgents.Num(); ++i)
	{
		FPedAgent& P = PedAgents[i];
		if (i >= ActiveCount)
		{
			PedBodyISM->UpdateInstanceTransform(i, HiddenTf, true, false, true);
			PedUmbrellaISM->UpdateInstanceTransform(i, HiddenTf, true, false, true);
			continue;
		}

		const FYaletownPedPath& Path = PedPaths[P.PathIndex];
		P.Phase += DeltaTime * 6.5f;
		float SpeedMul = 1.0f;

		FVector Pos, Dir;
		SamplePolyline(Path.Points, Path.CumDist, P.DistAlong, Pos, Dir);
		const FVector RightVec = FVector::CrossProduct(FVector::UpVector, Dir).GetSafeNormal();

		float TargetDodge = 0.0f;
		if (PlayerPawn)
		{
			const float DistToPlayer = FVector::Dist2D(Pos, PlayerPos);
			if (DistToPlayer < 950.0f)
			{
				const FVector Away = (Pos - PlayerPos).GetSafeNormal2D();
				const float SideSign = FVector::DotProduct(Away, RightVec) >= 0.0f ? 1.0f : -1.0f;
				TargetDodge = SideSign * 190.0f;
				SpeedMul = 1.65f;
			}
		}

		P.DodgeOffset = FMath::FInterpTo(P.DodgeOffset, TargetDodge, DeltaTime, 4.5f);
		P.DistAlong += P.Direction * P.WalkSpeed * SpeedMul * DeltaTime;
		if (P.DistAlong >= Path.TotalLength)
		{
			P.DistAlong = Path.TotalLength;
			P.Direction = -1.0f;
		}
		else if (P.DistAlong <= 0.0f)
		{
			P.DistAlong = 0.0f;
			P.Direction = 1.0f;
		}

		SamplePolyline(Path.Points, Path.CumDist, P.DistAlong, Pos, Dir);
		Pos += RightVec * P.DodgeOffset;
		P.WorldPos = Pos;

		const float Bob = FMath::Abs(FMath::Sin(P.Phase)) * 5.0f;
		const FRotator Facing = (Dir * P.Direction).Rotation();

		const FTransform BodyTf(Facing, Pos + FVector(0.0f, 0.0f, 88.0f + Bob), FVector(0.42f, 0.42f, 1.68f));
		const FTransform UmbTf(Facing, Pos + FVector(0.0f, 0.0f, 196.0f + Bob), FVector(1.15f, 1.15f, 0.30f));

		PedBodyISM->UpdateInstanceTransform(i, BodyTf, true, false, true);
		PedUmbrellaISM->UpdateInstanceTransform(i, UmbTf, true, false, true);
	}

	PedBodyISM->MarkRenderStateDirty();
	PedUmbrellaISM->MarkRenderStateDirty();
}

void AYaletownWorldManager::ResetPlayerToClearRoad(APawn* PlayerPawn, TOptional<FVector> Destination)
{
	if (!PlayerPawn || Lanes.IsEmpty()) return;

	const FVector CurPos = Destination.Get(PlayerPawn->GetActorLocation());
	float BestDistSq = FLT_MAX;
	FVector BestPos = CurPos + FVector(0.0f, 0.0f, 120.0f);
	FVector BestDir = PlayerPawn->GetActorForwardVector();
	FString BestStreet = CurrentStreetLabel;

	const bool bUse3D = !Destination.IsSet() || FMath::Abs(CurPos.Z) > 5.0f;
	for (const FYaletownLane& Lane : Lanes)
	{
		for (int32 i = 0; i < Lane.Points.Num(); ++i)
		{
			const float Dz = bUse3D ? (CurPos.Z - Lane.Points[i].Z) * 3.0f : 0.0f;
			const float D2 = FVector::DistSquared2D(CurPos, Lane.Points[i]) + Dz * Dz;
			if (D2 < BestDistSq)
			{
				BestDistSq = D2;
				BestPos = Lane.Points[i];
				const int32 NextI = FMath::Min(i + 1, Lane.Points.Num() - 1);
				const int32 PrevI = FMath::Max(NextI - 1, 0);
				BestDir = (Lane.Points[NextI] - Lane.Points[PrevI]).GetSafeNormal();
				BestStreet = Lane.StreetName;
			}
		}
	}

	ClearTrafficNear(BestPos, 1200.0f);
	const FVector SafeLoc = BestPos + FVector(0.0f, 0.0f, 55.0f);
	const FRotator SafeRot(0.0f, BestDir.Rotation().Yaw, 0.0f);
	PlayerPawn->SetActorLocationAndRotation(SafeLoc, SafeRot, false, nullptr, ETeleportType::TeleportPhysics);
	if (UPrimitiveComponent* Prim = Cast<UPrimitiveComponent>(PlayerPawn->GetRootComponent()))
	{
		Prim->SetPhysicsLinearVelocity(FVector::ZeroVector);
		Prim->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
	}
	if (VehicleRig)
	{
		VehicleRig->ResetCameraOffsets();
	}
	CurrentStreetLabel = BestStreet;
}

void AYaletownWorldManager::HandleHotkeys(APlayerController* PC, APawn* PlayerPawn)
{
	if (!PC) return;

	if (PlayerPawn && Lanes.Num()>44 && !AutopilotHud->IsAutopilotActive())
    {
        // Coordinates in centimetres, snapped to the nearest street sample.
        const FVector Stops[] = { {-12000,-104700,0}, {122500,-101800,0}, {59100,530,0}, {-79000,-171400,0}, {0,0,0}, {32000,-285000,200}, {-152670,-421090,5816}, {-250590,-298270,977}, {-122040,-3170,2550}, {-168820,26060,950}, {114900,-33260,1271}, {118320,-65230,-252}, {47740,-57440,1801}, {-116360,-455590,6528}, {-98080,-563050,2800}, {-94160,31000,-280}, {-79890,21890,2794}, {53670,20180,1691} };
        if (PC->WasInputKeyJustPressed(EKeys::F7) || CityTestFrame==10)
        {
            ResetPlayerToClearRoad(PlayerPawn,Stops[CityStop]);
            CityStop=(CityStop+1)%UE_ARRAY_COUNT(Stops);
        }
        if (CityTestFrame>=0 && ++CityTestFrame%30==0)
        {
            UE_LOG(LogTemp,Display,TEXT("CITY_TEST %d %s %s %.1f km/h"),CityTestFrame,*CurrentStreetLabel,*PlayerPawn->GetActorLocation().ToString(),VehicleRig->GetSpeedKmh());
        }
    }
    if (!bPhotoDroneActive)
	{
		if (PC->WasInputKeyJustPressed(EKeys::LeftBracket))  TrafficDensity = FMath::Clamp(TrafficDensity - 0.1f, 0.0f, 1.0f);
		if (PC->WasInputKeyJustPressed(EKeys::RightBracket)) TrafficDensity = FMath::Clamp(TrafficDensity + 0.1f, 0.0f, 1.0f);
		if (PC->WasInputKeyJustPressed(EKeys::Hyphen))       PedestrianDensity = FMath::Clamp(PedestrianDensity - 0.1f, 0.0f, 1.0f);
		if (PC->WasInputKeyJustPressed(EKeys::Equals))       PedestrianDensity = FMath::Clamp(PedestrianDensity + 0.1f, 0.0f, 1.0f);
	}
	if (PC->WasInputKeyJustPressed(EKeys::L) && VehicleRig)
	{
		VehicleRig->ToggleHeadlights();
	}
	if (PC->WasInputKeyJustPressed(EKeys::C) && VehicleRig)
	{
		VehicleRig->CycleCameraMode(PlayerPawn);
	}
	if (PC->WasInputKeyJustPressed(EKeys::P) && VehicleRig)
	{
		VehicleRig->CyclePaint();
	}
	if ((PC->WasInputKeyJustPressed(EKeys::F) || PC->WasInputKeyJustPressed(EKeys::Gamepad_LeftThumbstick)) && AudioSys)
	{
		AudioSys->PlayPlayerHorn();
	}
	if (PC->WasInputKeyJustPressed(EKeys::H) && VehicleRig)
	{
		VehicleRig->CycleHandlingMode(PlayerPawn);
		EventToastText = FString::Printf(TEXT("HANDLING  |  %s"), VehicleRig->GetHandlingModeName());
		EventToastTimer = 2.4f;
	}
	if (PC->WasInputKeyJustPressed(EKeys::G))
	{
		CycleCheckpointCircuit(PlayerPawn);
	}
	if (PC->WasInputKeyJustPressed(EKeys::V) && VehicleRig)
	{
		VehicleRig->CycleVehicleModel(PlayerPawn);
		EventToastText = FString::Printf(TEXT("GARAGE  |  %s"), VehicleRig->GetVehicleModelName());
		EventToastTimer = 2.6f;
	}
	if (PC->WasInputKeyJustPressed(EKeys::B) && VehicleRig && !bPhotoDroneActive)
	{
		VehicleRig->ToggleManualTransmission(PlayerPawn);
		EventToastText = VehicleRig->IsManualTransmission() ? TEXT("TRANSMISSION  |  MANUAL (Z / X)") : TEXT("TRANSMISSION  |  AUTOMATIC");
		EventToastTimer = 2.4f;
	}
	if (PC->WasInputKeyJustPressed(EKeys::Z) && VehicleRig && !bPhotoDroneActive)
	{
		VehicleRig->ShiftManualGear(PlayerPawn, -1);
	}
	if (PC->WasInputKeyJustPressed(EKeys::X) && VehicleRig && !bPhotoDroneActive)
	{
		VehicleRig->ShiftManualGear(PlayerPawn, 1);
	}
	if (PC->WasInputKeyJustPressed(EKeys::N))
	{
		CycleGpsDestination(PlayerPawn);
	}
	if (PC->WasInputKeyJustPressed(EKeys::F9))
	{
		TogglePhotoDrone(PC, PlayerPawn);
	}
	if (PC->WasInputKeyJustPressed(EKeys::M) && AudioSys)
	{
		AudioSys->ToggleMute();
	}
	if (PC->WasInputKeyJustPressed(EKeys::R) || PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Up))
	{
		ResetPlayerToClearRoad(PlayerPawn);
	}
	if (PC->WasInputKeyJustPressed(EKeys::F8) && AutopilotHud)
	{
		AutopilotHud->ToggleAutopilot();
	}
	if (PC->WasInputKeyJustPressed(EKeys::F3))
	{
		bShowOverlay = !bShowOverlay;
	}
	if (PC->WasInputKeyJustPressed(EKeys::F1) && AutopilotHud)
	{
		AutopilotHud->ToggleHelpLegend();
	}
}

void AYaletownWorldManager::LoadCorridorLights()
{
    CorridorLights.Reset();
    const FString Path = FPaths::ProjectContentDir() / TEXT("Yaletown/Data/corridor_lights.json");
    FString JsonStr;
    if (!FFileHelper::LoadFileToString(JsonStr, *Path)) return;
    TSharedPtr<FJsonObject> RootObj;
    const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonStr);
    if (!FJsonSerializer::Deserialize(Reader, RootObj) || !RootObj.IsValid()) return;
    const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
    if (!RootObj->TryGetArrayField(TEXT("lights"), Arr) || !Arr) return;
    CorridorLights.Reserve(Arr->Num());
    for (const TSharedPtr<FJsonValue>& Val : *Arr)
    {
        const TArray<TSharedPtr<FJsonValue>>* Tuple = nullptr;
        if (!Val.IsValid() || !Val->TryGetArray(Tuple) || !Tuple || Tuple->Num() < 8) continue;
        FCorridorBounceLight Item;
        Item.Pos = FVector((*Tuple)[0]->AsNumber(), (*Tuple)[1]->AsNumber(), (*Tuple)[2]->AsNumber());
        Item.Color = FLinearColor(
            static_cast<float>((*Tuple)[3]->AsNumber()),
            static_cast<float>((*Tuple)[4]->AsNumber()),
            static_cast<float>((*Tuple)[5]->AsNumber()));
        Item.Intensity = static_cast<float>((*Tuple)[6]->AsNumber());
        Item.Radius = static_cast<float>((*Tuple)[7]->AsNumber());
        CorridorLights.Add(Item);
    }
    for (int32 i = 0; i < 6 && CorridorLights.Num() > 0; ++i)
    {
        auto* Bounce = NewObject<UPointLightComponent>(this);
        Bounce->SetMobility(EComponentMobility::Movable);
        Bounce->SetCastShadows(false);
        Bounce->SetVisibility(false);
        // The points sit about a metre from the walls, where inverse-square light burns a white spot. Even falloff lights the whole front.
        Bounce->bUseInverseSquaredFalloff = false;
        Bounce->SetLightFalloffExponent(2.2f);
        Bounce->SetAttenuationRadius(1250.f);
        Bounce->SetSourceRadius(24.f);
        Bounce->RegisterComponent();
        StorefrontLightPool.Add(Bounce);
    }
    UE_LOG(LogTemp, Display, TEXT("Storefront bounce pool ready: %d corridor light anchors"), CorridorLights.Num());
}

void AYaletownWorldManager::UpdateCityLights(const FVector& Position)
{
    const bool bNightChanged = FMath::Abs(NightLightScale - LastLightNightScale) > 0.02f;
    if (LightPool.IsEmpty() || (!bNightChanged && FVector::DistSquared(Position,LastLightPosition)<FMath::Square(180.))) return;
    if (FMath::Abs(Position.X) < 15000.f && FMath::Abs(Position.Y) < 15000.f)
    {
        for (auto& L : LightPool) if (L) L->SetVisibility(false);
        for (auto& S : StorefrontLightPool) if (S) S->SetVisibility(false);
        LastLightPosition = Position;
        LastLightNightScale = NightLightScale;
        return;
    }
    LastLightPosition=Position;
    LastLightNightScale=NightLightScale;
    const bool bLightsVisible = (NightLightScale >= 0.08f);
    TArray<int32> Nearby;
    if (bLightsVisible)
    {
        for (int32 i=0;i<CityLights.Num();++i)
            if (FVector::DistSquared(Position,CityLights[i])<FMath::Square(12000.)) Nearby.Add(i);
        Nearby.Sort([&](int32 A,int32 B){
            return FVector::DistSquared(Position,CityLights[A])<FVector::DistSquared(Position,CityLights[B]);
        });
    }
    for (int32 i=0;i<LightPool.Num();++i)
    {
        auto* Lamp=LightPool[i].Get();
        if (!bLightsVisible || !Nearby.IsValidIndex(i)) { Lamp->SetVisibility(false); continue; }
        const int32 Id=Nearby[i];
        const FVector P=CityLights[Id];
        const float Fade=FMath::Clamp((12000.f-float(FVector::Distance(P,Position)))/4000.f,0.f,1.f);
        Lamp->SetWorldLocation(P);
        FLinearColor Tint = (Id%3) ? FLinearColor(1.f,.70f,.40f) : FLinearColor(.52f,.78f,1.f);
        if (P.X > 65000.f && P.Y < -82000.f) Tint = FLinearColor(1.f,.62f,.24f); // Gastown warm amber
        else if (P.X > -25000.f && P.X < 35000.f && P.Y > -105000.f && P.Y < -35000.f)
            Tint = (Id%3==0) ? FLinearColor(1.f,.58f,.76f) : ((Id%3==1) ? FLinearColor(.50f,.88f,1.f) : FLinearColor(1.f,.76f,.28f)); // Granville neon
        else if (P.Y < -75000.f && P.X > -90000.f && P.X < 50000.f) Tint = FLinearColor(1.f,.90f,.76f); // Robson retail
        else if (P.Y > -15000.f || P.X < -105000.f) Tint = FLinearColor(.72f,.86f,1.f); // Waterfront coastal LED
        Lamp->SetLightColor(Tint);
        Lamp->SetIntensity(14500.f*Fade*NightLightScale);
        Lamp->SetVisibility(true);
    }

    // Player-following 6-light Storefront Bounce Pool (scaled cleanly by NightLightScale so daytime stays crisp!)
    if (!StorefrontLightPool.IsEmpty() && !CorridorLights.IsEmpty())
    {
        TArray<int32> NearStore;
        constexpr float MaxStoreDist = 6500.f;
        const float MaxStoreDistSq = MaxStoreDist * MaxStoreDist;
        if (bLightsVisible)
        {
            for (int32 i = 0; i < CorridorLights.Num(); ++i)
            {
                if (FVector::DistSquared(Position, CorridorLights[i].Pos) < MaxStoreDistSq)
                {
                    NearStore.Add(i);
                }
            }
            NearStore.Sort([&](int32 A, int32 B) {
                return FVector::DistSquared(Position, CorridorLights[A].Pos) < FVector::DistSquared(Position, CorridorLights[B].Pos);
            });
        }
        for (int32 i = 0; i < StorefrontLightPool.Num(); ++i)
        {
            auto* Bounce = StorefrontLightPool[i].Get();
            if (!Bounce) continue;
            if (!bLightsVisible || !NearStore.IsValidIndex(i))
            {
                Bounce->SetVisibility(false);
                continue;
            }
            const FCorridorBounceLight& Info = CorridorLights[NearStore[i]];
            const float Dist = static_cast<float>(FVector::Distance(Info.Pos, Position));
            const float Fade = FMath::Clamp((MaxStoreDist - Dist) / 2200.f, 0.f, 1.f);
            Bounce->SetWorldLocation(Info.Pos);
            Bounce->SetLightColor(Info.Color);
            Bounce->SetAttenuationRadius(Info.Radius);
            Bounce->SetIntensity(Info.Intensity * .00016f * Fade * NightLightScale);
            Bounce->SetVisibility(true);
        }
    }
}

void AYaletownWorldManager::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	const float ClampedDt = FMath::Min(DeltaTime, 0.05f);
	SignalTimer += ClampedDt;
	SmoothedFrameMs = FMath::Lerp(SmoothedFrameMs, DeltaTime * 1000.0f, 0.08f);

	APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0);
	APawn* PlayerPawn = PC ? PC->GetPawn() : nullptr;

	if (PlayerPawn)
	{
		if (!Lanes.IsEmpty())
		{
			const FVector P = PlayerPawn->GetActorLocation();
			float BestD2 = FLT_MAX;
			for (const FYaletownLane& Lane : Lanes)
			{
				if (FVector::DistSquared2D(P,Lane.Points[0]) > FMath::Square(Lane.TotalLength+5000.f) && BestD2 < 25000000.f) continue;
                for (int32 I = 1; I < Lane.Points.Num(); ++I)
				{
					const FVector Closest = FMath::ClosestPointOnSegment(P, Lane.Points[I-1], Lane.Points[I]);
					const float Dz = (P.Z - Closest.Z) * 3.0f;
					const float D2 = FVector::DistSquared2D(P, Closest) + Dz * Dz;
					if (D2 < BestD2)
					{
						BestD2 = D2;
						CurrentStreetLabel = Lane.StreetName;
					}
				}
			}
		}

		if (VehicleRig)
		{
			VehicleRig->SetupForPawn(PlayerPawn);
		}
		if (AutopilotHud && !bDidStanleyTeleport && AutopilotHud->IsUsingStanleyRoute() && StanleyRoute.Num() >= 2)
		{
			bDidStanleyTeleport = true;
			ResetPlayerToClearRoad(PlayerPawn, StanleyRoute[0].Pos);
		}
		if (AutopilotHud)
		{
			if (AutopilotHud->ObeysTraffic()) AutopilotHud->SetRoadLimit(GetCruiseLimit(PlayerPawn->GetActorLocation(), PlayerPawn->GetActorForwardVector().GetSafeNormal2D()));
			AutopilotHud->TickAutopilot(ClampedDt, PC, PlayerPawn, SmoothedFrameMs, CurrentStreetLabel);
		}
		if (VehicleRig)
		{
			VehicleRig->SetRainIntensity(RainFactor);
			const bool bAutoActive = AutopilotHud ? AutopilotHud->IsAutopilotActive() : false;
			const float AutoSteer = AutopilotHud ? AutopilotHud->GetLastAutoSteer() : 0.0f;
			VehicleRig->TickRig(ClampedDt, PC, PlayerPawn, bAutoActive, AutoSteer);
		}
	}

	HandleHotkeys(PC, PlayerPawn);
	UpdateSignals();
	UpdateTraffic(ClampedDt, PlayerPawn);
	if (DuetPeople) DuetPeople->Update(ClampedDt, PlayerPawn, PedestrianDensity);
	if (!DuetPeople || !DuetPeople->HasVisuals()) UpdatePedestrians(ClampedDt, PlayerPawn);
	if (DuetTransit) DuetTransit->Update(ClampedDt, PlayerPawn, 1.0f);
	if (!DuetTransit || !DuetTransit->HasVisuals())
	{
		UpdateSkyTrain(ClampedDt);
		UpdateHarborLife(ClampedDt);
	}
	UpdateCheckpointsAndTraps(ClampedDt, PlayerPawn);
	UpdateLandmarkPassport(ClampedDt, PlayerPawn);
	DrivingFx->UpdateFx(ClampedDt, PC, PlayerPawn, VehicleRig, RoadWetness, bEnableRain ? RainFactor : 0.f);
    if (bPhotoDroneActive)
    {
        TickPhotoDrone(ClampedDt, PC);
        if (IsValid(DroneCamera)) UpdateCityLights(DroneCamera->GetActorLocation());
    }
    else if (PlayerPawn)
    {
        UpdateCityLights(PlayerPawn->GetActorLocation());
        if (GpsTargetIndex > 0)
        {
            GpsRemainM = FVector::Dist2D(PlayerPawn->GetActorLocation(), GpsTargetLoc) / 100.0f;
            GpsRefreshTimer -= ClampedDt;
            if (GpsRemainM < 45.0f) { GpsTargetIndex = 0; GpsPathPoints.Reset(); GpsTargetName.Empty(); }
            else if (GpsRefreshTimer <= 0.0f) { RecomputeGpsRoute(PlayerPawn->GetActorLocation()); GpsRefreshTimer = 2.5f; }
        }
    }

	if (AudioSys && VehicleRig)
	{
		UpdateSound(ClampedDt, PC, PlayerPawn);
	}

#if !UE_BUILD_SHIPPING
	// -GfxShot=file.png writes one picture after five simulated seconds, or at -GfxAt=seconds.
	static FString GfxShot;
	static float GfxAt = 5.f;
	static const bool bGfxAt = FParse::Value(FCommandLine::Get(), TEXT("GfxAt="), GfxAt);
	static const bool bGfxShot = FParse::Value(FCommandLine::Get(), TEXT("GfxShot="), GfxShot);
	if (bGfxShot && !GfxShot.IsEmpty() && GetWorld()->GetTimeSeconds() > GfxAt)
	{
		FScreenshotRequest::RequestScreenshot(GfxShot, false, false);
		UE_LOG(LogTemp, Display, TEXT("GFX_SHOT %s"), *GfxShot);
		GfxShot.Empty();
	}
#endif

	if (PC && PlayerPawn && !bHudReady && PC->IsLocalController())
	{
		PC->ClientSetHUD(AYaletownDriveHUD::StaticClass());
		if (AYaletownDriveHUD* Dash = Cast<AYaletownDriveHUD>(PC->GetHUD()))
		{
			Dash->AttachToDistrict(this);
			bHudReady = true;
#if !UE_BUILD_SHIPPING
            // Fixed inspection views, only when explicitly selected on the command line.
            int32 View=0;
            if (FParse::Value(FCommandLine::Get(),TEXT("MainlandView="),View) && View>=1 && View<=3)
            {
                const FVector Eyes[]={{5000,-5350,270},{11200,-11250,400},{5750,-5400,350}};
                const FVector Targets[]={{6270,-4740,770},{6600,-6550,650},{3900,-6150,760}};
                const FVector Eye=Eyes[View-1];
                const FRotator Rotation=(Targets[View-1]-Eye).Rotation();
                if (ACameraActor* Shot=GetWorld()->SpawnActor<ACameraActor>(Eye,Rotation))
                {
                    Shot->GetCameraComponent()->SetFieldOfView(88.f);
                    PC->SetViewTarget(Shot);
                    bShowOverlay=false;
                    UE_LOG(LogTemp,Display,TEXT("Mainland inspection view %d"),View);
                }
            }
            // -GfxCam=x,y,z,tx,ty,tz,fov: camera fixed to the player's car, for matched before/after pictures.
            FString Spec;
            if (FParse::Value(FCommandLine::Get(),TEXT("GfxCam="),Spec,false))
            {
                TArray<FString> N; Spec.ParseIntoArray(N,TEXT(","));
                if (N.Num()==7)
                {
                    auto V=[&](int32 I){return FCString::Atof(*N[I]);};
                    const FVector Eye(V(0),V(1),V(2)),Target(V(3),V(4),V(5));
                    if (ACameraActor* Shot=GetWorld()->SpawnActor<ACameraActor>())
                    {
                        Shot->GetRootComponent()->SetMobility(EComponentMobility::Movable);
                        Shot->AttachToActor(PlayerPawn,FAttachmentTransformRules::SnapToTargetNotIncludingScale);
                        Shot->SetActorRelativeLocation(Eye);
                        Shot->SetActorRelativeRotation((Target-Eye).Rotation());
                        Shot->GetCameraComponent()->SetFieldOfView(V(6));
                        Shot->GetCameraComponent()->bConstrainAspectRatio=false;
                        PC->SetViewTarget(Shot);
                        bShowOverlay=false;
                    }
                }
            }
#endif
		}
	}
}

// Short sheets of droplets leave the rear tires. Keep the wet-road effect
// independent of falling rain so the car still kicks up water at dusk.
void AYaletownWorldManager::CycleGpsDestination(APawn* PlayerPawn)
{
	struct FGpsDest { const TCHAR* Name; FVector Pos; };
	static const FGpsDest Dests[] = {
		{ TEXT(""),                           FVector::ZeroVector },
		{ TEXT("Granville Neon"),             FVector(7500.f, -66400.f, 0.f) },
		{ TEXT("Gastown Steam Clock"),        FVector(97385.f, -108814.f, 0.f) },
		{ TEXT("Canada Place"),               FVector(75000.f, -148000.f, 0.f) },
		{ TEXT("Robson Street"),              FVector(-12000.f, -104700.f, 0.f) },
		{ TEXT("BC Place / Pacific Blvd"),    FVector(45310.f, 5736.f, 0.f) },
		{ TEXT("Vancouver House"),            FVector(-45043.f, 15304.f, 0.f) },
		{ TEXT("English Bay / Stanley Park"), FVector(-145000.f, -138500.f, 0.f) },
		{ TEXT("Brockton Point Lighthouse"),  FVector(32000.f, -285000.f, 200.f) },
		{ TEXT("Prospect Point Overlook"),    FVector(-152670.f, -421090.f, 5816.f) },
		{ TEXT("Second Beach Coastal Dr"),    FVector(-250590.f, -298270.f, 977.f) },
		{ TEXT("Burrard Street Bridge"),      FVector(-122040.f, -3170.f, 2550.f) },
		{ TEXT("Georgia Viaduct (BC Place)"), FVector(114900.f, -33260.f, 1271.f) },
		{ TEXT("Chinatown Millennium Gate"),  FVector(118320.f, -65230.f, -252.f) },
		{ TEXT("VPL Colosseum & Art Gallery"),FVector(47740.f, -57440.f, 1801.f) },
		{ TEXT("Lions Gate Bridge"),          FVector(-116360.f, -455590.f, 6528.f) },
		{ TEXT("North Shore Overlook"),       FVector(-98080.f, -563050.f, 2800.f) },
		{ TEXT("Granville Island Market"),    FVector(-94160.f, 31000.f, -280.f) },
		{ TEXT("Granville Street Bridge"),    FVector(-79890.f, 21890.f, 2794.f) },
		{ TEXT("Cambie Bridge"),              FVector(53670.f, 20180.f, 1691.f) },
		{ TEXT("Yaletown Mainland"),          FVector(6395.f, -5980.f, 0.f) },
	};
	GpsTargetIndex = (GpsTargetIndex + 1) % UE_ARRAY_COUNT(Dests);
	if (GpsTargetIndex == 0)
	{
		GpsTargetName.Empty();
		GpsPathPoints.Reset();
		GpsRemainM = 0.0f;
		return;
	}
	GpsTargetName = Dests[GpsTargetIndex].Name;
	GpsTargetLoc = Dests[GpsTargetIndex].Pos;
	GpsRefreshTimer = 2.5f;
	if (PlayerPawn)
	{
		GpsRemainM = FVector::Dist2D(PlayerPawn->GetActorLocation(), GpsTargetLoc) / 100.0f;
		RecomputeGpsRoute(PlayerPawn->GetActorLocation());
	}
}

void AYaletownWorldManager::RecomputeGpsRoute(const FVector& FromPos)
{
	GpsPathPoints.Reset();
	if (Lanes.IsEmpty() || GpsTargetIndex == 0) return;

	const int32 N = Lanes.Num();
	auto NearestLane = [&](const FVector& P) -> int32
	{
		int32 Best = 0; float BestD2 = FLT_MAX;
		for (int32 i = 0; i < N; ++i)
		{
			if (Lanes[i].Points.IsEmpty()) continue;
			const FVector Mid = Lanes[i].Points[Lanes[i].Points.Num() / 2];
			const float D2 = FVector::DistSquared2D(P, Mid);
			if (D2 < BestD2) { BestD2 = D2; Best = i; }
		}
		return Best;
	};

	const int32 Src = NearestLane(FromPos);
	const int32 Dst = NearestLane(GpsTargetLoc);
	if (Src == Dst)
	{
		GpsPathPoints.Add(FromPos);
		GpsPathPoints.Add(GpsTargetLoc);
		return;
	}

	// Lightweight bidirectional shortest path over lane endpoints (O(N) spatial snap per node)
	TArray<float> Dist; Dist.Init(FLT_MAX, N);
	TArray<int32> Prev; Prev.Init(-1, N);
	TArray<bool> Vis; Vis.Init(false, N);
	Dist[Src] = 0.0f;

	for (int32 Step = 0; Step < FMath::Min(N, 520); ++Step)
	{
		int32 U = -1; float Best = FLT_MAX;
		for (int32 i = 0; i < N; ++i) if (!Vis[i] && Dist[i] < Best) { Best = Dist[i]; U = i; }
		if (U < 0 || U == Dst) break;
		Vis[U] = true;
		const FVector U0 = Lanes[U].Points[0];
		const FVector U1 = Lanes[U].Points.Last();
		for (int32 V = 0; V < N; ++V)
		{
			if (Vis[V] || Lanes[V].Points.Num() < 2) continue;
			const FVector V0 = Lanes[V].Points[0];
			const FVector V1 = Lanes[V].Points.Last();
			const float Gap2 = FMath::Min(
				FMath::Min(FVector::DistSquared2D(U1, V0), FVector::DistSquared2D(U1, V1)),
				FMath::Min(FVector::DistSquared2D(U0, V0), FVector::DistSquared2D(U0, V1)));
			if (Gap2 > 2200.f * 2200.f) continue;
			const float Cand = Dist[U] + Lanes[V].TotalLength + FMath::Sqrt(Gap2);
			if (Cand < Dist[V]) { Dist[V] = Cand; Prev[V] = U; }
		}
	}

	if (Prev[Dst] < 0)
	{
		GpsPathPoints.Add(FromPos);
		GpsPathPoints.Add(GpsTargetLoc);
		return;
	}
	TArray<int32> Seq;
	for (int32 Cur = Dst; Cur >= 0; Cur = Prev[Cur]) Seq.Add(Cur);
	Algo::Reverse(Seq);
	for (int32 Idx : Seq)
	{
		const TArray<FVector>& Pts = Lanes[Idx].Points;
		if (Pts.Num() < 2) continue;
		const bool bRev = GpsPathPoints.Num() > 0 && FVector::DistSquared2D(GpsPathPoints.Last(), Pts.Last()) < FVector::DistSquared2D(GpsPathPoints.Last(), Pts[0]);
		if (bRev) { for (int32 k = Pts.Num() - 1; k >= 0; k -= 2) GpsPathPoints.Add(Pts[k]); }
		else      { for (int32 k = 0; k < Pts.Num(); k += 2) GpsPathPoints.Add(Pts[k]); }
	}
}

void AYaletownWorldManager::TogglePhotoDrone(APlayerController* PC, APawn* PlayerPawn)
{
	if (!PC || !PlayerPawn) return;
	bPhotoDroneActive = !bPhotoDroneActive;
	if (bPhotoDroneActive)
	{
		bSavedOverlayBeforeDrone = bShowOverlay;
		bShowOverlay = false;
		FVector EyeLoc; FRotator EyeRot;
		PC->GetPlayerViewPoint(EyeLoc, EyeRot);
		DroneRot = EyeRot;
		if (!IsValid(DroneCamera))
		{
			DroneCamera = GetWorld()->SpawnActor<ACameraActor>(EyeLoc, EyeRot);
		}
		else
		{
			DroneCamera->SetActorLocationAndRotation(EyeLoc, EyeRot);
		}
		if (IsValid(DroneCamera))
		{
			DroneCamera->GetCameraComponent()->SetFieldOfView(88.0f);
			PC->SetViewTarget(DroneCamera);
		}
		if (UPrimitiveComponent* Prim = Cast<UPrimitiveComponent>(PlayerPawn->GetRootComponent()))
		{
			Prim->SetPhysicsLinearVelocity(FVector::ZeroVector);
			Prim->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
		}
	}
	else
	{
		bShowOverlay = bSavedOverlayBeforeDrone;
		PC->SetViewTarget(PlayerPawn);
	}
}

void AYaletownWorldManager::TickPhotoDrone(float DeltaTime, APlayerController* PC)
{
	if (!PC || !IsValid(DroneCamera)) return;
	float DX = 0.f, DY = 0.f;
	PC->GetInputMouseDelta(DX, DY);
	DroneRot.Yaw += DX * 2.2f;
	DroneRot.Pitch = FMath::Clamp(DroneRot.Pitch + DY * 1.8f, -85.f, 85.f);
	if (PC->IsInputKeyDown(EKeys::Z)) DroneRoll = FMath::Clamp(DroneRoll - 24.f * DeltaTime, -25.f, 25.f);
	if (PC->IsInputKeyDown(EKeys::X)) DroneRoll = FMath::Clamp(DroneRoll + 24.f * DeltaTime, -25.f, 25.f);
	if (PC->IsInputKeyDown(EKeys::Hyphen)) DroneFov = FMath::Clamp(DroneFov - 28.f * DeltaTime, 42.f, 115.f);
	if (PC->IsInputKeyDown(EKeys::Equals)) DroneFov = FMath::Clamp(DroneFov + 28.f * DeltaTime, 42.f, 115.f);
	if (PC->WasInputKeyJustPressed(EKeys::R)) { DroneRoll = 0.f; DroneFov = 88.f; }
	if (AYaletownDriveHUD* Dash = Cast<AYaletownDriveHUD>(PC->GetHUD()))
	{
		if (PC->WasInputKeyJustPressed(EKeys::LeftBracket))  Dash->ScrubTimeOfDay(-0.5f);
		if (PC->WasInputKeyJustPressed(EKeys::RightBracket)) Dash->ScrubTimeOfDay(0.5f);
	}
	if (PC->WasInputKeyJustPressed(EKeys::F12))
	{
		const FString Dir = FPaths::ProjectSavedDir() / TEXT("PhotoMode");
		IFileManager::Get().MakeDirectory(*Dir, true);
		const FString File = Dir / FString::Printf(TEXT("Vancouver_%s.png"), *FDateTime::Now().ToString(TEXT("%Y%m%d_%H%M%S")));
		FScreenshotRequest::RequestScreenshot(File, false, false);
		UE_LOG(LogTemp, Display, TEXT("PHOTO_SAVED %s"), *File);
	}
	DroneRot.Roll = DroneRoll;
	DroneCamera->GetCameraComponent()->SetFieldOfView(DroneFov);
	const float Speed = PC->IsInputKeyDown(EKeys::LeftShift) ? 4800.f : 1600.f;
	FVector Move = FVector::ZeroVector;
	const FVector Fwd = DroneRot.Vector();
	const FVector Rgt = FRotationMatrix(DroneRot).GetScaledAxis(EAxis::Y);
	if (PC->IsInputKeyDown(EKeys::W)) Move += Fwd;
	if (PC->IsInputKeyDown(EKeys::S)) Move -= Fwd;
	if (PC->IsInputKeyDown(EKeys::D)) Move += Rgt;
	if (PC->IsInputKeyDown(EKeys::A)) Move -= Rgt;
	if (PC->IsInputKeyDown(EKeys::E)) Move += FVector::UpVector;
	if (PC->IsInputKeyDown(EKeys::Q)) Move -= FVector::UpVector;
	const FVector NextLoc = DroneCamera->GetActorLocation() + Move.GetSafeNormal() * Speed * DeltaTime;
	DroneCamera->SetActorLocationAndRotation(NextLoc, DroneRot);
}


void AYaletownWorldManager::InitSkyTrainPool()
{
	if (SkyTrainTrackEB.Num() < 4 || !SkyTrainBodyISM || !SkyTrainBodyISM->GetStaticMesh()) return;
	for (UInstancedStaticMeshComponent* S : { SkyTrainBodyISM.Get(), SkyTrainStripeISM.Get(), SkyTrainGlassISM.Get(), SkyTrainLightsISM.Get(), SkyTrainTailISM.Get() })
	{
		if (!S) continue;
		S->ClearInstances();
		for (int32 i = 0; i < 8; ++i) S->AddInstance(FTransform(FRotator::ZeroRotator, FVector(0, 0, -50000), FVector(1.f)), true);
	}
	SkyTrainPhase = 24000.0f; // Start EB train gliding right beside Stadium-Chinatown & BC Place!
	UpdateSkyTrain(0.0f);
}

void AYaletownWorldManager::UpdateSkyTrain(float DeltaTime)
{
	if (SkyTrainTrackEB.Num() < 4 || SkyTrainTrackWB.Num() < 4 || !SkyTrainBodyISM || SkyTrainBodyISM->GetInstanceCount() < 8) return;
	const float MaxEB = SkyTrainCumEB.Last();
	const float MaxWB = SkyTrainCumWB.Last();
	SkyTrainPhase = FMath::Fmod(SkyTrainPhase + DeltaTime * 1650.0f, MaxEB + 24000.0f);

	auto PlaceConsist = [&](const TArray<FVector>& Track, const TArray<float>& Cum, float HeadDist, int32 BaseIdx)
	{
		const float MaxD = Cum.Last();
		for (int32 c = 0; c < 4; ++c)
		{
			const float D = HeadDist - c * 1720.0f;
			FTransform Tf(FRotator::ZeroRotator, FVector(0, 0, -50000), FVector(0.01f));
			if (D >= 0.0f && D <= MaxD)
			{
				FVector P, Dir;
				SamplePolyline(Track, Cum, D, P, Dir);
				Tf = FTransform(Dir.Rotation(), P, FVector(1.0f));
			}
			const int32 Idx = BaseIdx + c;
			SkyTrainBodyISM->UpdateInstanceTransform(Idx, Tf, true, false, true);
			if (SkyTrainStripeISM->GetInstanceCount() > Idx) SkyTrainStripeISM->UpdateInstanceTransform(Idx, Tf, true, false, true);
			if (SkyTrainGlassISM->GetInstanceCount() > Idx) SkyTrainGlassISM->UpdateInstanceTransform(Idx, Tf, true, false, true);
			if (SkyTrainLightsISM->GetInstanceCount() > Idx) SkyTrainLightsISM->UpdateInstanceTransform(Idx, c == 0 ? Tf : FTransform(FRotator::ZeroRotator, FVector(0, 0, -50000), FVector(0.01f)), true, false, true);
			if (SkyTrainTailISM->GetInstanceCount() > Idx) SkyTrainTailISM->UpdateInstanceTransform(Idx, c == 3 ? Tf : FTransform(FRotator::ZeroRotator, FVector(0, 0, -50000), FVector(0.01f)), true, false, true);
		}
	};

	PlaceConsist(SkyTrainTrackEB, SkyTrainCumEB, SkyTrainPhase, 0);
	PlaceConsist(SkyTrainTrackWB, SkyTrainCumWB, FMath::Fmod(SkyTrainPhase + MaxWB * 0.55f, MaxWB + 24000.0f), 4);
	for (UInstancedStaticMeshComponent* S : { SkyTrainBodyISM.Get(), SkyTrainStripeISM.Get(), SkyTrainGlassISM.Get(), SkyTrainLightsISM.Get(), SkyTrainTailISM.Get() })
	{
		if (S) S->MarkRenderStateDirty();
	}
}


void AYaletownWorldManager::LoadBestTimes()
{
	const FString Path = FPaths::ProjectSavedDir() / TEXT("BestTimes.json");
	FString Str;
	if (!FFileHelper::LoadFileToString(Str, *Path)) return;
	TSharedPtr<FJsonObject> Root;
	auto Reader = TJsonReaderFactory<>::Create(Str);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid()) return;
	const TSharedPtr<FJsonObject>* CMap = nullptr;
	if (Root->TryGetObjectField(TEXT("circuits"), CMap) && CMap && CMap->IsValid())
		for (const auto& KV : (*CMap)->Values) BestCircuitTimes.Add(FString(FStringView(KV.Key)), (float)KV.Value->AsNumber());
	const TSharedPtr<FJsonObject>* TMapObj = nullptr;
	if (Root->TryGetObjectField(TEXT("traps"), TMapObj) && TMapObj && TMapObj->IsValid())
		for (const auto& KV : (*TMapObj)->Values) BestTrapSpeeds.Add(FString(FStringView(KV.Key)), (float)KV.Value->AsNumber());
	const TArray<TSharedPtr<FJsonValue>>* LmArr = nullptr;
	if (Root->TryGetArrayField(TEXT("landmarks"), LmArr) && LmArr)
		for (const auto& V : *LmArr) DiscoveredLandmarks.Add(V->AsString());
}

void AYaletownWorldManager::SaveBestTimes()
{
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	TSharedRef<FJsonObject> CMap = MakeShared<FJsonObject>();
	for (const auto& KV : BestCircuitTimes) CMap->SetNumberField(KV.Key, KV.Value);
	TSharedRef<FJsonObject> TMapObj = MakeShared<FJsonObject>();
	for (const auto& KV : BestTrapSpeeds) TMapObj->SetNumberField(KV.Key, KV.Value);
	Root->SetObjectField(TEXT("circuits"), CMap);
	Root->SetObjectField(TEXT("traps"), TMapObj);
	TArray<TSharedPtr<FJsonValue>> LmOut;
	for (const FString& L : DiscoveredLandmarks) LmOut.Add(MakeShared<FJsonValueString>(L));
	Root->SetArrayField(TEXT("landmarks"), LmOut);
	FString Out;
	auto Writer = TJsonWriterFactory<>::Create(&Out);
	if (FJsonSerializer::Serialize(Root, Writer))
		FFileHelper::SaveStringToFile(Out, *(FPaths::ProjectSavedDir() / TEXT("BestTimes.json")));
}

void AYaletownWorldManager::UpdateCheckpointGateVisual()
{
	if (!CheckpointISM) return;
	if (ActiveCircuitIndex == 0 || !CircuitGates.IsValidIndex(NextGateIndex))
	{
		CheckpointISM->SetVisibility(false);
		return;
	}
	CheckpointISM->SetVisibility(true);
	const FVector G = CircuitGates[NextGateIndex];
	FVector Dir = FVector(1, 0, 0);
	if (CircuitGates.Num() >= 2)
	{
		const FVector NextG = CircuitGates[(NextGateIndex + 1) % CircuitGates.Num()];
		Dir = (NextG - G).GetSafeNormal2D();
		if (Dir.IsNearlyZero()) Dir = FVector(1, 0, 0);
	}
	const FVector Rgt(-Dir.Y, Dir.X, 0.f);
	const FRotator Rot = Dir.Rotation();
	CheckpointISM->UpdateInstanceTransform(0, FTransform(Rot, G - Rgt * 620.f + FVector(0, 0, 420.f), FVector(0.55f, 0.55f, 8.4f)), true, false, true);
	CheckpointISM->UpdateInstanceTransform(1, FTransform(Rot, G + Rgt * 620.f + FVector(0, 0, 420.f), FVector(0.55f, 0.55f, 8.4f)), true, false, true);
	CheckpointISM->UpdateInstanceTransform(2, FTransform(Rot, G + FVector(0, 0, 840.f), FVector(0.65f, 13.0f, 0.55f)), true, false, true);
	CheckpointISM->MarkRenderStateDirty();
}

void AYaletownWorldManager::CycleCheckpointCircuit(APawn* PlayerPawn)
{
	ActiveCircuitIndex = (ActiveCircuitIndex + 1) % 5;
	CircuitGates.Reset();
	NextGateIndex = 0;
	CircuitTimerSec = 0.0f;
	if (ActiveCircuitIndex == 0)
	{
		ActiveCircuitName.Empty();
		EventToastText = TEXT("FREE ROAM  |  CHECKPOINTS OFF");
		EventToastTimer = 2.2f;
		UpdateCheckpointGateVisual();
		return;
	}
	auto SnapZ = [&](float X, float Y, float HintZ) -> FVector
	{
		FVector Best(X, Y, HintZ); float BestD2 = FLT_MAX;
		const bool bUseZ = FMath::Abs(HintZ) > 10.f;
		for (const auto& L : Lanes)
		{
			for (const FVector& P : L.Points)
			{
				const float Dz = bUseZ ? (P.Z - HintZ) * 3.f : 0.f;
				const float D2 = FVector::DistSquared2D(FVector(X, Y, 0), P) + Dz * Dz;
				if (D2 < BestD2) { BestD2 = D2; Best = P; }
			}
		}
		return Best;
	};

	if (ActiveCircuitIndex == 1)
	{
		ActiveCircuitName = TEXT("Yaletown Night Circuit");
		CircuitGates = { SnapZ(6395,-5980,0), SnapZ(200,-600,0), SnapZ(-8500,-9600,0), SnapZ(15500,-24500,0), SnapZ(19500,-18500,0) };
	}
	else if (ActiveCircuitIndex == 2)
	{
		ActiveCircuitName = TEXT("Granville-Gastown Neon Sprint");
		CircuitGates = { SnapZ(7500,-66400,0), SnapZ(-12000,-104700,0), SnapZ(52000,-118000,0), SnapZ(97385,-108814,0), SnapZ(118320,-65230,-252), SnapZ(47740,-57440,1801) };
	}
	else if (ActiveCircuitIndex == 3)
	{
		ActiveCircuitName = TEXT("Viaduct & Burrard Bridge Loop");
		CircuitGates = { SnapZ(76000,-42600,1050), SnapZ(114900,-33260,1271), SnapZ(181000,-25000,1150), SnapZ(95000,-51000,1150), SnapZ(-74290,-27090,1588), SnapZ(-122040,-3170,2550), SnapZ(-165420,26060,950) };
	}
	else
	{
		ActiveCircuitName = TEXT("Stanley Park Coastal Run");
		CircuitGates = { SnapZ(-105750,-222090,-411), SnapZ(-28000,-255000,0), SnapZ(32000,-285000,200), SnapZ(-55000,-380000,1200), SnapZ(-152670,-421090,5816), SnapZ(-238000,-375000,2500), SnapZ(-250590,-298270,977), SnapZ(-170380,-175770,-23) };
	}
	UpdateCheckpointGateVisual();
	EventToastText = FString::Printf(TEXT("CIRCUIT  |  %s (%d GATES)"), *ActiveCircuitName.ToUpper(), CircuitGates.Num());
	EventToastTimer = 3.0f;
	UE_LOG(LogTemp, Display, TEXT("EVENT_TEST circuit=%d name=%s gates=%d"), ActiveCircuitIndex, *ActiveCircuitName, CircuitGates.Num());
	if (PlayerPawn && CircuitGates.Num() > 0 && FVector::Dist2D(PlayerPawn->GetActorLocation(), CircuitGates[0]) > 45000.f)
	{
		ResetPlayerToClearRoad(PlayerPawn, CircuitGates[0]);
	}
}

void AYaletownWorldManager::UpdateCheckpointsAndTraps(float DeltaTime, APawn* PlayerPawn)
{
	if (EventToastTimer > 0.f) EventToastTimer = FMath::Max(0.f, EventToastTimer - DeltaTime);
	if (TrapCooldownSec > 0.f) TrapCooldownSec = FMath::Max(0.f, TrapCooldownSec - DeltaTime);
	if (!PlayerPawn) return;

	const FVector P = PlayerPawn->GetActorLocation();
	const float Kmh = VehicleRig ? VehicleRig->GetSpeedKmh() : 0.f;

	// Active optional scenic checkpoint progression
	if (ActiveCircuitIndex > 0 && CircuitGates.IsValidIndex(NextGateIndex))
	{
		CircuitTimerSec += DeltaTime;
		if (FVector::Dist2D(P, CircuitGates[NextGateIndex]) < 1900.f && FMath::Abs(P.Z - CircuitGates[NextGateIndex].Z) < 600.f)
		{
			NextGateIndex++;
			if (NextGateIndex >= CircuitGates.Num())
			{
				const float* PrevBest = BestCircuitTimes.Find(ActiveCircuitName);
				const bool bNewBest = (!PrevBest || CircuitTimerSec < *PrevBest);
				if (bNewBest) { BestCircuitTimes.Add(ActiveCircuitName, CircuitTimerSec); SaveBestTimes(); }
				EventToastText = FString::Printf(TEXT("FINISH %s | %.1fs%s"), *ActiveCircuitName.ToUpper(), CircuitTimerSec, bNewBest ? TEXT(" (NEW BEST!)") : TEXT(""));
				EventToastTimer = 4.5f;
				UE_LOG(LogTemp, Display, TEXT("CIRCUIT_COMPLETE %s time=%.2f new_best=%d"), *ActiveCircuitName, CircuitTimerSec, bNewBest ? 1 : 0);
				NextGateIndex = 0;
				CircuitTimerSec = 0.0f;
			}
			else
			{
				EventToastText = FString::Printf(TEXT("GATE %d / %d   |   %.1fs"), NextGateIndex, CircuitGates.Num(), CircuitTimerSec);
				EventToastTimer = 1.8f;
			}
			UpdateCheckpointGateVisual();
		}
	}

	// 5 Passive Roadside Radar Speed Traps (trigger cleanly > 75 km/h with 12s cooldown)
	if (TrapCooldownSec <= 0.f && Kmh > 75.f)
	{
		struct FSpeedTrap { const TCHAR* Name; FVector Pos; };
		static const FSpeedTrap Traps[] = {
			{ TEXT("BURRARD BRIDGE"),    FVector(-122040.f, -3170.f, 2550.f) },
			{ TEXT("GEORGIA VIADUCT"),   FVector(114900.f, -33260.f, 1271.f) },
			{ TEXT("GRANVILLE STRIP"),   FVector(7500.f, -66400.f, 1800.f) },
			{ TEXT("PACIFIC BLVD"),      FVector(45310.f, 5736.f, 0.f) },
			{ TEXT("STANLEY CAUSEWAY"),  FVector(-28000.f, -255000.f, 0.f) },
		};
		for (const auto& T : Traps)
		{
			if (FVector::Dist2D(P, T.Pos) < 2000.f)
			{
				const float* Prev = BestTrapSpeeds.Find(T.Name);
				const bool bPB = (!Prev || Kmh > *Prev);
				if (bPB) { BestTrapSpeeds.Add(T.Name, Kmh); SaveBestTimes(); }
				EventToastText = FString::Printf(TEXT("SPEED TRAP | %s | %.0f KM/H%s"), T.Name, Kmh, bPB ? TEXT(" (PB!)") : TEXT(""));
				EventToastTimer = 3.2f;
				TrapCooldownSec = 12.0f;
				break;
			}
		}
	}
}


void AYaletownWorldManager::InitHarborPool()
{
	auto AddN = [](UInstancedStaticMeshComponent* ISM, int32 N)
	{
		if (!ISM || !ISM->GetStaticMesh()) return;
		ISM->ClearInstances();
		for (int32 i = 0; i < N; ++i) ISM->AddInstance(FTransform(FRotator::ZeroRotator, FVector(0, 0, -50000), FVector(1.f)), true);
	};
	AddN(SeaBusBodyISM, 1); AddN(SeaBusGlassISM, 1); AddN(SeaBusGlowISM, 1);
	AddN(FloatplaneBodyISM, 1); AddN(FloatplaneTrimISM, 1);
	AddN(AquabusBodyISM, 3); AddN(AquabusGlassISM, 3);
	HarborTimeSec = 18.0f;
	UpdateHarborLife(0.0f);
}

void AYaletownWorldManager::UpdateHarborLife(float DeltaTime)
{
	HarborTimeSec += DeltaTime;
	// 1. TransLink SeaBus catamaran gliding smoothly across Burrard Inlet (Canada Place <-> Lonsdale Quay)
	if (SeaBusBodyISM && SeaBusBodyISM->GetInstanceCount() >= 1)
	{
		const float Phase = FMath::Fmod(HarborTimeSec * 0.011f, 2.0f);
		const float U = (Phase <= 1.0f) ? Phase : (2.0f - Phase);
		const float SmoothU = 0.5f - 0.5f * FMath::Cos(U * PI);
		const FVector A(84000.f, -168000.f, -812.f), B(94000.f, -345000.f, -812.f);
		const FVector Pos = FMath::Lerp(A, B, SmoothU);
		const FRotator Rot = ((Phase <= 1.0f) ? (B - A) : (A - B)).Rotation();
		const FTransform Tf(Rot, Pos, FVector(1.f));
		SeaBusBodyISM->UpdateInstanceTransform(0, Tf, true, false, true);
		if (SeaBusGlassISM->GetInstanceCount() >= 1) SeaBusGlassISM->UpdateInstanceTransform(0, Tf, true, false, true);
		if (SeaBusGlowISM->GetInstanceCount() >= 1) SeaBusGlowISM->UpdateInstanceTransform(0, Tf, true, false, true);
		SeaBusBodyISM->MarkRenderStateDirty();
		if (SeaBusGlassISM) SeaBusGlassISM->MarkRenderStateDirty();
		if (SeaBusGlowISM) SeaBusGlowISM->MarkRenderStateDirty();
	}
	// 2. Harbour Air Beaver Floatplane coastal loop: takeoff Coal Harbour -> climb & bank over Burrard Inlet & Stanley Park!
	if (FloatplaneBodyISM && FloatplaneBodyISM->GetInstanceCount() >= 1)
	{
		const float Ang = HarborTimeSec * 0.055f;
		const float Cx = -28000.f, Cy = -255000.f;
		const float Rx = 128000.f, Ry = 76000.f;
		const float X = Cx + Rx * FMath::Cos(Ang);
		const float Y = Cy + Ry * FMath::Sin(Ang);
		const float Vx = -Rx * FMath::Sin(Ang), Vy = Ry * FMath::Cos(Ang);
		const float Climb = FMath::Clamp(FMath::Sin(Ang - 0.8f) * 0.5f + 0.5f, 0.f, 1.f);
		const float Z = -805.f + Climb * Climb * 15500.f;
		const float Yaw = FMath::RadiansToDegrees(FMath::Atan2(Vy, Vx));
		const float Pitch = FMath::Cos(Ang - 0.8f) * Climb * 11.0f;
		const float Roll = -16.0f * Climb;
		const FTransform Tf(FRotator(Pitch, Yaw, Roll), FVector(X, Y, Z), FVector(1.35f));
		FloatplaneBodyISM->UpdateInstanceTransform(0, Tf, true, false, true);
		if (FloatplaneTrimISM->GetInstanceCount() >= 1) FloatplaneTrimISM->UpdateInstanceTransform(0, Tf, true, false, true);
		FloatplaneBodyISM->MarkRenderStateDirty();
		if (FloatplaneTrimISM) FloatplaneTrimISM->MarkRenderStateDirty();
	}
	// 3. 3 False Creek Aquabus Mini-Ferries shuttling between Granville Island, Yaletown & Science World!
	if (AquabusBodyISM && AquabusBodyISM->GetInstanceCount() >= 3)
	{
		const FVector Routes[3][2] = {
			{ FVector(-94000.f, 13000.f, -812.f), FVector(-15000.f, 18000.f, -812.f) },
			{ FVector(-15000.f, 22000.f, -812.f), FVector(65000.f, 24000.f, -812.f) },
			{ FVector(62000.f, 28000.f, -812.f),  FVector(142000.f, 32000.f, -812.f) },
		};
		for (int32 i = 0; i < 3; ++i)
		{
			const float Phase = FMath::Fmod(HarborTimeSec * (0.022f + i * 0.004f) + i * 0.65f, 2.0f);
			const float U = (Phase <= 1.0f) ? Phase : (2.0f - Phase);
			const FVector Pos = FMath::Lerp(Routes[i][0], Routes[i][1], 0.5f - 0.5f * FMath::Cos(U * PI));
			const FRotator Rot = ((Phase <= 1.0f) ? (Routes[i][1] - Routes[i][0]) : (Routes[i][0] - Routes[i][1])).Rotation();
			const FTransform Tf(Rot, Pos, FVector(1.1f));
			AquabusBodyISM->UpdateInstanceTransform(i, Tf, true, false, true);
			if (AquabusGlassISM->GetInstanceCount() > i) AquabusGlassISM->UpdateInstanceTransform(i, Tf, true, false, true);
		}
		AquabusBodyISM->MarkRenderStateDirty();
		if (AquabusGlassISM) AquabusGlassISM->MarkRenderStateDirty();
	}
}


void AYaletownWorldManager::UpdateLandmarkPassport(float DeltaTime, APawn* PlayerPawn)
{
	if (!PlayerPawn || FApp::IsUnattended()) return;
	LandmarkCheckTimer -= DeltaTime;
	if (LandmarkCheckTimer > 0.f) return;
	LandmarkCheckTimer = 0.5f;
	const FVector P = PlayerPawn->GetActorLocation();
	struct FPassportSpot { const TCHAR* Name; FVector Pos; };
	static const FPassportSpot Spots[] = {
		{ TEXT("Yaletown Heritage District"), FVector(6395.f, -5980.f, 0.f) },
		{ TEXT("BC Place Stadium"),           FVector(78000.f, -15000.f, 0.f) },
		{ TEXT("Rogers Arena"),               FVector(105000.f, -26000.f, 0.f) },
		{ TEXT("Science World Dome"),         FVector(142000.f, 22000.f, 0.f) },
		{ TEXT("Vancouver House"),            FVector(-45043.f, 15304.f, 0.f) },
		{ TEXT("Granville Neon Strip"),       FVector(7500.f, -66400.f, 0.f) },
		{ TEXT("Gastown Steam Clock"),        FVector(97385.f, -108814.f, 0.f) },
		{ TEXT("Canada Place Sails"),         FVector(75000.f, -148000.f, 0.f) },
		{ TEXT("Harbour Centre Lookout"),     FVector(73935.f, -111937.f, 0.f) },
		{ TEXT("Chinatown Millennium Gate"),  FVector(118320.f, -65230.f, 0.f) },
		{ TEXT("VPL Central Colosseum"),      FVector(47740.f, -57440.f, 0.f) },
		{ TEXT("Vancouver Art Gallery"),      FVector(12080.f, -93030.f, 0.f) },
		{ TEXT("English Bay Inukshuk"),       FVector(-154560.f, -137520.f, 0.f) },
		{ TEXT("Lost Lagoon Fountain"),       FVector(-143000.f, -203500.f, 0.f) },
		{ TEXT("Brockton Point Lighthouse"),  FVector(32000.f, -285000.f, 0.f) },
		{ TEXT("Prospect Point Overlook"),    FVector(-152670.f, -421090.f, 0.f) },
		{ TEXT("Lions Gate Bridge"),          FVector(-116360.f, -455590.f, 0.f) },
		{ TEXT("North Shore Overlook"),       FVector(-98080.f, -563050.f, 0.f) },
		{ TEXT("Burrard Street Bridge"),      FVector(-122040.f, -3170.f, 0.f) },
		{ TEXT("Granville Island Market"),    FVector(-94160.f, 31000.f, 0.f) },
	};
	for (const auto& S : Spots)
	{
		if (DiscoveredLandmarks.Contains(S.Name)) continue;
		if (FVector::Dist2D(P, S.Pos) < 13500.f)
		{
			DiscoveredLandmarks.Add(S.Name);
			SaveBestTimes();
			EventToastText = FString::Printf(TEXT("LANDMARK  |  %s (%d/20)"), *FString(S.Name).ToUpper(), DiscoveredLandmarks.Num());
			EventToastTimer = 3.5f;
			UE_LOG(LogTemp, Display, TEXT("LANDMARK_DISCOVERED %s (%d/20)"), S.Name, DiscoveredLandmarks.Num());
			break;
		}
	}
}
