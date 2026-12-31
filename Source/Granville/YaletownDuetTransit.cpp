#include "YaletownDuetTransit.h"
#include "YaletownDuetTraffic.h"
#include "YaletownWorldManager.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"

namespace DuetTransit
{
	constexpr int32 CarsPerTrain = 4;
	// Married pairs: cars 1 and 3 run backwards, so there is a lit cab at both ends of the train. Distance of each pivot behind the first one, in cm.
	constexpr float CarOffset[CarsPerTrain] = { 0.f, 1824.f, 3586.f, 5410.f };
	constexpr bool CarReversed[CarsPerTrain] = { false, true, false, true };
	constexpr float Bogie = 585.f;
	constexpr float TrainSpeed = 1650.f;
	// Empty track time between two runs, as a distance.
	constexpr float TrainGap = 24000.f;
	// The track points are 3 cm above the top of the rails.
	constexpr float RailDrop = 3.f;

	// Ferries turn at most this fast, in radians per second.
	constexpr float BoatTurn = 0.21f;
	constexpr float LimitStep = 400.f;

	// The floatplane circles over Burrard Inlet, clear of Stanley Park and the towers, and touches the water at the east end.
	const FVector PlaneCenter(26000.f, -275000.f, -820.f);
	constexpr float PlaneRx = 128000.f, PlaneRy = 76000.f, PlaneTop = 15500.f, PlaneTurn = 0.055f, PlaneLow = 1.5f;

	// Closed routes in cm, made and checked against the shore, piers and docks by Tools/Gfx/duet (water_lanes.py).
	const FIntPoint kCreekA[] = {
		{-96550,11220}, {-93130,10090}, {-91980,9740}, {-90820,9420}, {-89640,9180}, {-89050,9110}, {-88450,9090}, {-87850,9120}, {-87250,9220}, {-86680,9380}, {-86130,9620}, {-85610,9920},
		{-85120,10280}, {-84670,10680}, {-84260,11110}, {-83870,11570}, {-83510,12050}, {-82820,13040}, {-81190,15560}, {-80510,16550}, {-79800,17520}, {-79430,17990}, {-78670,18920}, {-77880,19830},
		{-76640,21130}, {-75330,22370}, {-74410,23150}, {-73940,23520}, {-72960,24210}, {-71930,24830}, {-71390,25110}, {-70850,25360}, {-70290,25580}, {-69150,25960}, {-68570,26110}, {-67390,26350},
		{-65610,26600}, {-63810,26790}, {-62620,26940}, {-61440,27130}, {-60850,27250}, {-59680,27540}, {-59110,27720}, {-57990,28150}, {-56900,28670}, {-55860,29270}, {-54870,29950}, {-53920,30680},
		{-53000,31460}, {-51670,32670}, {-47340,36840}, {-46010,38060}, {-44640,39230}, {-43220,40330}, {-42230,41020}, {-41210,41650}, {-40160,42240}, {-39620,42510}, {-39080,42770}, {-37980,43240},
		{-36850,43660}, {-35710,44030}, {-33970,44520}, {-32800,44800}, {-31630,45050}, {-30440,45250}, {-29250,45390}, {-28650,45440}, {-27450,45440}, {-26850,45400}, {-26260,45330}, {-25080,45070},
		{-24510,44880}, {-23410,44400}, {-22890,44110}, {-22380,43790}, {-21890,43440}, {-20960,42680}, {-20520,42270}, {-19690,41400}, {-19300,40940}, {-18930,40470}, {-18240,39490}, {-17640,38450},
		{-17360,37910}, {-17120,37360}, {-16700,36240}, {-16530,35660}, {-16260,34490}, {-16070,33300}, {-15950,32110}, {-15850,30310}, {-15810,29110}, {-15760,28510}, {-15420,28040}, {-14860,27930},
		{-14370,28240}, {-14200,28800}, {-14290,31200}, {-14370,32400}, {-14500,33590}, {-14690,34780}, {-14810,35370}, {-14950,35950}, {-15120,36530}, {-15310,37100}, {-15750,38220}, {-16270,39300},
		{-16880,40330}, {-17220,40830}, {-17570,41320}, {-18320,42260}, {-18720,42710}, {-19560,43570}, {-20460,44360}, {-21430,45070}, {-21930,45400}, {-22450,45700}, {-23540,46220}, {-24100,46430},
		{-24670,46610}, {-25250,46760}, {-25840,46880}, {-26440,46970}, {-27630,47050}, {-28840,47030}, {-30030,46920}, {-30630,46840}, {-31220,46750}, {-32990,46400}, {-34740,45970}, {-36470,45470},
		{-37610,45090}, {-38730,44660}, {-39290,44430}, {-40380,43920}, {-41440,43370}, {-42480,42760}, {-43980,41760}, {-44940,41040}, {-45880,40280}, {-46340,39900}, {-47240,39100}, {-49000,37470},
		{-52020,34540}, {-52890,33720}, {-54230,32510}, {-55160,31740}, {-56120,31020}, {-56620,30690}, {-57660,30080}, {-58190,29810}, {-59300,29350}, {-60450,28990}, {-61620,28720}, {-63400,28450},
		{-66980,28030}, {-68170,27830}, {-69340,27570}, {-70490,27220}, {-71600,26780}, {-72150,26520}, {-73200,25950}, {-74210,25300}, {-74700,24950}, {-75650,24200}, {-76110,23820}, {-77000,23010},
		{-78280,21740}, {-79500,20420}, {-80650,19030}, {-81020,18560}, {-81730,17590}, {-82080,17100}, {-82750,16100}, {-84380,13580}, {-85090,12610}, {-85480,12150}, {-85900,11720}, {-86360,11340},
		{-86880,11030}, {-87440,10820}, {-88030,10710}, {-88630,10690}, {-89230,10740}, {-89820,10840}, {-90990,11120}, {-92140,11460}, {-95570,12580}, {-96140,12750}, {-96710,12650}, {-97060,12190},
		{-97000,11600}, {-96550,11220},
	};
	const FIntPoint kCreekB[] = {
		{-11800,29050}, {-11670,30850}, {-11610,31440}, {-11520,32040}, {-11410,32630}, {-11270,33210}, {-11080,33780}, {-10850,34330}, {-10560,34860}, {-10220,35350}, {-9820,35810}, {-9380,36210},
		{-8900,36570}, {-8390,36890}, {-7860,37170}, {-6770,37680}, {-5120,38390}, {-4020,38890}, {-2940,39420}, {-270,40790}, {1370,41530}, {2500,41950}, {3070,42130}, {3640,42300},
		{4810,42580}, {5990,42790}, {7780,43010}, {9580,43140}, {11980,43230}, {14980,43280}, {18580,43300}, {31200,43290}, {37200,43210}, {40200,43130}, {42000,43050}, {43200,42970},
		{44400,42870}, {45590,42730}, {46780,42550}, {48550,42230}, {51490,41600}, {53260,41270}, {54450,41090}, {55040,41020}, {56240,40900}, {57440,40820}, {59240,40750}, {61640,40710},
		{77850,40700}, {80860,40680}, {82060,40660}, {84460,40570}, {85660,40490}, {86850,40370}, {88040,40220}, {89230,40010}, {90400,39760}, {91560,39460}, {92710,39100}, {93850,38710},
		{95530,38070}, {96640,37610}, {98840,36650}, {102120,35170}, {114150,29690}, {117960,27930}, {119580,27130}, {120110,26850}, {120640,26560}, {121660,25940}, {122160,25600}, {123090,24840},
		{123530,24430}, {123930,23990}, {124300,23510}, {124640,23020}, {124930,22490}, {125190,21950}, {125410,21390}, {125600,20820}, {125750,20240}, {125970,19060}, {126150,17270}, {126250,14270},
		{126180,13680}, {125760,13260}, {125170,13250}, {124740,13650}, {124650,14240}, {124580,16640}, {124500,17840}, {124440,18430}, {124360,19030}, {124250,19620}, {124110,20200}, {123930,20780},
		{123720,21340}, {123450,21880}, {123140,22390}, {122780,22870}, {122380,23320}, {121940,23730}, {121480,24110}, {120490,24790}, {119970,25100}, {118920,25670}, {117300,26470}, {115670,27230},
		{100920,33960}, {98180,35190}, {94870,36610}, {92620,37450}, {92050,37640}, {90890,37980}, {90310,38130}, {89140,38400}, {88550,38510}, {87370,38700}, {86170,38840}, {83780,39000},
		{81980,39060}, {80770,39080}, {77770,39100}, {61560,39110}, {59160,39150}, {57360,39220}, {56160,39300}, {54960,39420}, {53180,39660}, {51990,39870}, {48470,40610}, {47290,40840},
		{46100,41040}, {44910,41200}, {44320,41270}, {41920,41450}, {38920,41570}, {33520,41670}, {31120,41690}, {16100,41690}, {11900,41630}, {10700,41590}, {9500,41530}, {7700,41390},
		{6510,41250}, {5330,41050}, {4740,40920}, {4160,40780}, {3580,40610}, {2440,40230}, {1330,39770}, {240,39260}, {-2970,37620}, {-4050,37110}, {-6260,36160}, {-6800,35910},
		{-7340,35640}, {-7860,35340}, {-8350,34990}, {-8780,34570}, {-9150,34100}, {-9440,33570}, {-9650,33010}, {-9810,32430}, {-9930,31850}, {-10020,31250}, {-10230,28860}, {-10530,28370},
		{-11090,28210}, {-11610,28490}, {-11800,29050},
	};
	const FIntPoint kSeaBus[] = {
		{93500,-123190}, {97100,-123190}, {98300,-123210}, {99500,-123260}, {100100,-123320}, {100690,-123410}, {101270,-123570}, {101810,-123830}, {102250,-124230}, {102560,-124740}, {102760,-125310}, {102880,-125890},
		{102960,-126490}, {103060,-127690}, {103190,-130680}, {103330,-132480}, {103570,-134260}, {103790,-135450}, {104030,-136620}, {104560,-138960}, {107580,-151820}, {108080,-154170}, {108280,-155350}, {108430,-156550},
		{108520,-157740}, {108570,-158940}, {108600,-161340}, {108600,-164950}, {108560,-167350}, {108440,-169140}, {108280,-170330}, {108070,-171520}, {107810,-172690}, {105370,-181980}, {104940,-183730}, {104440,-186080},
		{104010,-188440}, {103510,-191400}, {100260,-210940}, {99820,-213910}, {99680,-215100}, {99500,-216900}, {98900,-225880}, {96050,-270820}, {92900,-324760}, {92680,-328960}, {92580,-331960}, {92400,-343960},
		{92520,-344550}, {92870,-345030}, {93390,-345320}, {93980,-345360}, {94530,-345160}, {94950,-344750}, {95160,-344200}, {95210,-343600}, {95390,-331600}, {95500,-328600}, {95690,-325000}, {99060,-267470},
		{101920,-222530}, {102200,-218340}, {102400,-215940}, {102610,-214160}, {102780,-212970}, {103250,-210000}, {106110,-192830}, {106810,-188680}, {107130,-186910}, {107370,-185730}, {107900,-183390}, {110340,-174100},
		{110880,-171760}, {111080,-170580}, {111230,-169390}, {111350,-167590}, {111400,-164590}, {111400,-160990}, {111380,-159190}, {111340,-157990}, {111260,-156790}, {111140,-155590}, {110860,-153810}, {110500,-152050},
		{110100,-150290}, {107350,-138600}, {106570,-135090}, {106350,-133910}, {106110,-132120}, {106010,-130930}, {105840,-127330}, {105740,-126130}, {105660,-125540}, {105540,-124950}, {105390,-124370}, {105190,-123800},
		{104930,-123260}, {104630,-122740}, {104240,-122290}, {103830,-121850}, {102840,-121190}, {102280,-120970}, {101710,-120780}, {101120,-120650}, {100530,-120550}, {99930,-120480}, {98740,-120420}, {96930,-120390},
		{93930,-120390}, {93340,-120420}, {92780,-120620}, {92360,-121030}, {92140,-121580}, {92170,-122170}, {92450,-122690}, {92920,-123050}, {93500,-123190},
	};

	static UStaticMesh* LoadMesh(const TCHAR* Name)
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Yaletown/Duet/%s.%s"), Name, Name), FStringView(), LOAD_Quiet | LOAD_NoWarn);
		if (!Mesh) UE_LOG(LogTemp, Warning, TEXT("Duet transit: %s is missing, keeping the old trains and boats"), Name);
		return Mesh;
	}

	// The harbour sheet ends at y = -3100 m. The city water beyond it is 80 cm lower.
	static float WaterZ(float Y)
	{
		return FMath::GetMappedRangeValueClamped(FVector2f(-311000.f, -309000.f), FVector2f(-900.f, -820.f), Y);
	}

	// Turns a model that faces +Y so that it faces along Dir.
	static FQuat Facing(const FVector& Dir, float Roll = 0.f)
	{
		FRotator Travel = Dir.Rotation();
		Travel.Roll = Roll;
		return Travel.Quaternion() * FRotator(0.f, -90.f, 0.f).Quaternion();
	}

	static float Wrap(float Dist, float Length)
	{
		const float D = FMath::Fmod(Dist, Length);
		return D < 0.f ? D + Length : D;
	}

	static FVector PlanePoint(float Angle)
	{
		const float Climb = FMath::Sin(Angle - PlaneLow) * 0.5f + 0.5f;
		return PlaneCenter + FVector(PlaneRx * FMath::Cos(Angle), PlaneRy * FMath::Sin(Angle), PlaneTop * Climb);
	}
}

UYaletownDuetTransit::UYaletownDuetTransit()
{
	PrimaryComponentTick.bCanEverTick = false;
}

UInstancedStaticMeshComponent* UYaletownDuetTransit::MakeComponent(const TCHAR* Name, UStaticMesh* Mesh, int32 Count, int32 CullCm)
{
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(GetOwner(), FName(Name));
	C->SetMobility(EComponentMobility::Movable);
	C->SetCollisionProfileName(TEXT("NoCollision"));
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCanEverAffectNavigation(false);
	C->SetCastShadow(false);
	C->bReceivesDecals = false;
	C->bAffectDistanceFieldLighting = false;
	C->bAffectDynamicIndirectLighting = false;
	C->NumCustomDataFloats = 8;
	C->SetStaticMesh(Mesh);
	C->SetCullDistances(FMath::RoundToInt(CullCm * 0.95f), CullCm);
	C->RegisterComponent();
	C->SetWorldTransform(FTransform::Identity);
	// Two tints, brake off, lights on. These never change.
	const float Data[8] = { 1.f, 1.f, 1.f, 1.f, 1.f, 1.f, 0.f, 1.f };
	for (int32 i = 0; i < Count; ++i)
	{
		C->AddInstance(FTransform(FVector(0.f, 0.f, -50000.f)), true);
		C->SetCustomData(i, MakeArrayView(Data, 8), false);
	}
	C->MarkRenderStateDirty();
	return C;
}

FVector UYaletownDuetTransit::BoatHeading(const FBoat& Boat, float Dist, FVector* OutPos) const
{
	const float Length = Boat.Cum.Last();
	FVector Bow, Stern, Unused;
	CityManager->SamplePolyline(Boat.Points, Boat.Cum, DuetTransit::Wrap(Dist + Boat.HalfChord, Length), Bow, Unused);
	CityManager->SamplePolyline(Boat.Points, Boat.Cum, DuetTransit::Wrap(Dist - Boat.HalfChord, Length), Stern, Unused);
	if (OutPos) *OutPos = (Bow + Stern) * 0.5;
	// Boats stay level.
	return FVector(Bow.X - Stern.X, Bow.Y - Stern.Y, 0.0).GetSafeNormal();
}

void UYaletownDuetTransit::AddBoat(const FIntPoint* Points, int32 NumPoints, TArray<float> Stops, float Scale, float MaxSpeed, float DwellSec, float HalfLength)
{
	FBoat& B = Boats.AddDefaulted_GetRef();
	B.Points.Reserve(NumPoints);
	B.Cum.Reserve(NumPoints);
	float Total = 0.f;
	for (int32 i = 0; i < NumPoints; ++i)
	{
		const float Y = float(Points[i].Y);
		const FVector P(float(Points[i].X), Y, DuetTransit::WaterZ(Y));
		if (i > 0) Total += float(FVector::Dist2D(P, B.Points.Last()));
		B.Points.Add(P);
		B.Cum.Add(Total);
	}
	B.Stops = MoveTemp(Stops);
	B.Scale = Scale;
	B.MaxSpeed = MaxSpeed;
	B.DwellSec = DwellSec;
	B.HalfChord = HalfLength * Scale * 0.6f;

	// Slow down for bends: the highest speed at every LimitStep along the loop, with room to brake before each bend.
	const int32 NumLimits = FMath::Max(1, FMath::CeilToInt(Total / DuetTransit::LimitStep));
	B.Limits.SetNum(NumLimits);
	for (int32 i = 0; i < NumLimits; ++i)
	{
		const float D = i * DuetTransit::LimitStep;
		const FVector Before = BoatHeading(B, D - B.HalfChord), After = BoatHeading(B, D + B.HalfChord);
		const float Turn = float(FMath::Acos(FMath::Clamp(FVector::DotProduct(Before, After), -1.0, 1.0)));
		B.Limits[i] = FMath::Min(MaxSpeed, DuetTransit::BoatTurn * 2.f * B.HalfChord / FMath::Max(Turn, 0.001f));
	}
	for (int32 k = 2 * NumLimits - 1; k >= 0; --k)
	{
		const float Next = B.Limits[(k + 1) % NumLimits];
		float& Limit = B.Limits[k % NumLimits];
		Limit = FMath::Min(Limit, FMath::Sqrt(Next * Next + 2.f * B.Accel * DuetTransit::LimitStep));
	}

	// Begin alongside the first landing.
	B.Dist = B.Stops[0];
	B.Wait = DwellSec;
}

void UYaletownDuetTransit::Setup(AYaletownWorldManager* Manager)
{
	using namespace DuetTransit;
	if (bReady || !Manager || !GetOwner() || !UseDuetAssets(GetWorld())) return;
	if (Manager->GetSkyTrainTrack(true).Num() < 4 || Manager->GetSkyTrainTrack(false).Num() < 4) return;

	UStaticMesh* TrainMesh = LoadMesh(TEXT("SM_Transport_TrainCar_01"));
	UStaticMesh* FerryMesh = LoadMesh(TEXT("SM_Transport_HarbourFerry_01"));
	UStaticMesh* PlaneMesh = LoadMesh(TEXT("SM_Transport_Floatplane_01"));
	if (!TrainMesh || !FerryMesh || !PlaneMesh) return;

	CityManager = Manager;
	Trains.SetNum(2);
	Trains[0].bEast = true;
	Trains[0].Phase = 24000.f;	// beside Stadium-Chinatown and BC Place
	Trains[1].bEast = false;
	Trains[1].Phase = 24000.f + Manager->GetSkyTrainCum(false).Last() * 0.55f;
	TrainISMs.Add(MakeComponent(TEXT("DuetTransit_TrainEast"), TrainMesh, CarsPerTrain, 220000));
	TrainISMs.Add(MakeComponent(TEXT("DuetTransit_TrainWest"), TrainMesh, CarsPerTrain, 220000));

	const float HalfLength = float(FerryMesh->GetBoundingBox().GetExtent().Y);
	AddBoat(kSeaBus, UE_ARRAY_COUNT(kSeaBus), { 465218.f }, 1.f, 1100.f, 25.f, HalfLength);
	AddBoat(kCreekA, UE_ARRAY_COUNT(kCreekA), { 104036.f, 213190.f }, 0.6f, 600.f, 14.f, HalfLength);
	AddBoat(kCreekB, UE_ARRAY_COUNT(kCreekB), { 156027.f, 310674.f }, 0.6f, 600.f, 14.f, HalfLength);
	BoatISMs.Add(MakeComponent(TEXT("DuetTransit_SeaBus"), FerryMesh, 1, 320000));
	BoatISMs.Add(MakeComponent(TEXT("DuetTransit_CreekFerryA"), FerryMesh, 1, 160000));
	BoatISMs.Add(MakeComponent(TEXT("DuetTransit_CreekFerryB"), FerryMesh, 1, 160000));
	PlaneISM = MakeComponent(TEXT("DuetTransit_Floatplane"), PlaneMesh, 1, 320000);

	bReady = true;
	Update(0.f, nullptr, 1.f);
	UE_LOG(LogTemp, Display, TEXT("Duet transit ready: %d trains, %d ferries, 1 floatplane"), Trains.Num(), Boats.Num());
}

void UYaletownDuetTransit::Update(float DeltaTime, APawn* PlayerPawn, float Density)
{
	if (!bReady || !CityManager) return;
	for (int32 i = 0; i < Trains.Num(); ++i) UpdateTrain(i, DeltaTime);
	for (int32 i = 0; i < Boats.Num(); ++i) UpdateBoat(i, DeltaTime);
	UpdatePlane(DeltaTime);
}

void UYaletownDuetTransit::GetSoundSources(const FVector& Near, TArray<FVector, TInlineAllocator<2>>& OutTrains, TArray<FVector, TInlineAllocator<3>>& OutBoats) const
{
	for (const FTrain& T : Trains)
	{
		FVector Best = FVector(0., 0., -1.e6);
		for (const FTransform& X : T.Xf) if (X.GetScale3D().X > .5 && FVector::DistSquared(X.GetLocation(), Near) < FVector::DistSquared(Best, Near)) Best = X.GetLocation();
		OutTrains.Add(Best);
	}
	for (const FBoat& B : Boats)
	{
		FVector Pos;
		BoatHeading(B, B.Dist, &Pos);
		OutBoats.Add(Pos);
	}
}

void UYaletownDuetTransit::UpdateTrain(int32 Index, float DeltaTime)
{
	using namespace DuetTransit;
	FTrain& T = Trains[Index];
	const TArray<FVector>& Track = CityManager->GetSkyTrainTrack(T.bEast);
	const TArray<float>& Cum = CityManager->GetSkyTrainCum(T.bEast);
	const float Length = Cum.Last();
	T.Phase = FMath::Fmod(T.Phase + DeltaTime * TrainSpeed, Length + TrainGap);
	T.Xf.SetNum(CarsPerTrain);
	int32 Shown = 0;
	for (int32 c = 0; c < CarsPerTrain; ++c)
	{
		const float D = T.Phase - CarOffset[c];
		FVector Front, Back, Unused;
		CityManager->SamplePolyline(Track, Cum, D + Bogie, Front, Unused);
		CityManager->SamplePolyline(Track, Cum, D - Bogie, Back, Unused);
		const FVector Pos = (Front + Back) * 0.5 - FVector(0.f, 0.f, RailDrop);
		const bool bOnTrack = D >= Bogie && D <= Length - Bogie;
		// A car that is off the track waits at the end of it, too small to see, so the bounds stay tight.
		const FVector Dir = bOnTrack ? (Front - Back) : FVector::ForwardVector;
		T.Xf[c] = FTransform(Facing(CarReversed[c] ? -Dir : Dir), Pos, FVector(bOnTrack ? 1.f : 0.001f));
		Shown += bOnTrack ? 1 : 0;
	}
	UInstancedStaticMeshComponent* C = TrainISMs[Index];
	if (!C) return;
	if (C->IsVisible() != (Shown > 0)) C->SetVisibility(Shown > 0);
	if (Shown > 0) C->BatchUpdateInstancesTransforms(0, T.Xf, true, false, true);
}

void UYaletownDuetTransit::UpdateBoat(int32 Index, float DeltaTime)
{
	using namespace DuetTransit;
	FBoat& B = Boats[Index];
	const float Length = B.Cum.Last();
	if (B.Wait > 0.f)
	{
		B.Wait -= DeltaTime;
		if (B.Wait <= 0.f)
		{
			// The way to the next landing. With a single landing it is one whole loop.
			B.NextStop = (B.NextStop + 1) % B.Stops.Num();
			B.ToStop = Wrap(B.Stops[B.NextStop] - B.Dist, Length);
			if (B.ToStop < 1.f) B.ToStop = Length;
		}
	}
	else
	{
		const float Limit = B.Limits[FMath::Clamp(FMath::FloorToInt(B.Dist / LimitStep), 0, B.Limits.Num() - 1)];
		const float Allowed = FMath::Min(Limit, FMath::Sqrt(2.f * B.Accel * B.ToStop) + 5.f);
		B.Speed = FMath::Min(B.Speed + B.Accel * DeltaTime, Allowed);
		B.ToStop -= B.Speed * DeltaTime;
		if (B.ToStop < 1.f)
		{
			B.ToStop = 0.f;
			B.Speed = 0.f;
			B.Wait = B.DwellSec;
		}
		B.Dist = Wrap(B.Stops[B.NextStop] - B.ToStop, Length);
	}

	FVector Pos;
	const FVector Dir = BoatHeading(B, B.Dist, &Pos);
	const FTransform Tf(Facing(Dir), Pos, FVector(B.Scale));
	if (UInstancedStaticMeshComponent* C = BoatISMs[Index]) C->UpdateInstanceTransform(0, Tf, true, false, true);
}

void UYaletownDuetTransit::UpdatePlane(float DeltaTime)
{
	using namespace DuetTransit;
	PlaneAngle = FMath::Fmod(PlaneAngle + DeltaTime * PlaneTurn, 2.f * UE_PI);
	const FVector Pos = PlanePoint(PlaneAngle);
	const FVector Dir = PlanePoint(PlaneAngle + 0.004f) - PlanePoint(PlaneAngle - 0.004f);
	// The circle turns right, so the right wing is down in the air and level on the water.
	const float Height = float(Pos.Z - PlaneCenter.Z) / PlaneTop;
	const FTransform Tf(Facing(Dir, 16.f * Height), Pos, FVector(1.f));
	if (PlaneISM) PlaneISM->UpdateInstanceTransform(0, Tf, true, false, true);
}
