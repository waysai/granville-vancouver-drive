#include "YaletownStreetRules.h"

#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

bool FStreetRules::Load(const TArray<int32>& LaneOfRaw, int32 NumLanes)
{
	*this = FStreetRules();
	FString Text;
	TSharedPtr<FJsonObject> Root;
	const FString Path = FPaths::ProjectContentDir() / TEXT("Yaletown/Data/crossings.json");
	if (!FFileHelper::LoadFileToString(Text, *Path) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root.IsValid()) return false;
	int32 Expected = 0;
	Root->TryGetNumberField(TEXT("lanes"), Expected);
	if (Expected != LaneOfRaw.Num())
	{
		UE_LOG(LogTemp, Error, TEXT("Street rules: made for %d lanes, the city has %d"), Expected, LaneOfRaw.Num());
		return false;
	}
	auto Rows = [&Root](const TCHAR* Name, int32 Width, TFunctionRef<void(const TArray<double>&)> Use)
	{
		const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
		if (!Root->TryGetArrayField(Name, List)) return;
		TArray<double> V;
		for (const TSharedPtr<FJsonValue>& Row : *List)
		{
			V.Reset();
			for (const TSharedPtr<FJsonValue>& N : Row->AsArray()) V.Add(N->AsNumber());
			if (V.Num() >= Width) Use(V);
		}
	};
	Stops.SetNum(NumLanes);
	Rows(TEXT("nodes"), 7, [this](const TArray<double>& V)
	{
		FStreetNode N;
		N.Pos = FVector(V[0], V[1], V[2]);
		N.bLight = V[3] > 0.;
		N.Group = int32(V[4]);
		N.Main = FVector(V[5], V[6], 0.).GetSafeNormal();
		Nodes.Add(N);
	});
	Rows(TEXT("stops"), 5, [this, &LaneOfRaw](const TArray<double>& V)
	{
		const int32 Lane = LaneOfRaw.IsValidIndex(int32(V[0])) ? LaneOfRaw[int32(V[0])] : INDEX_NONE;
		if (Lane == INDEX_NONE || !Nodes.IsValidIndex(int32(V[2]))) return;
		FStreetStop S;
		S.Dist = float(V[1]);
		S.Node = int32(V[2]);
		S.Axis = int32(V[3]);
		S.bMajor = V[4] > 0.;
		Stops[Lane].Add(S);
	});
	Rows(TEXT("lamps"), 6, [this](const TArray<double>& V)
	{
		FStreetLamp L;
		L.Pos = FVector(V[0], V[1], V[2]);
		L.Yaw = float(V[3]);
		L.Axis = int32(V[4]);
		L.Group = int32(V[5]);
		Lamps.Add(L);
	});
	Rows(TEXT("walks"), 12, [this](const TArray<double>& V)
	{
		if (!Nodes.IsValidIndex(int32(V[10]))) return;
		FStreetWalk W;
		for (int32 e = 0; e < 2; ++e)
		{
			W.Walk[e] = int32(V[e * 2]);
			W.Dist[e] = float(V[e * 2 + 1]);
			W.Curb[e] = FVector(V[4 + e * 3], V[5 + e * 3], V[6 + e * 3]);
		}
		W.Node = int32(V[10]);
		W.Axis = int32(V[11]);
		Walks.Add(W);
	});
	Rows(TEXT("bikes"), 4, [this](const TArray<double>& V)
	{
		FStreetBikeStop B;
		B.Bike = int32(V[0]);
		B.Dist = float(V[1]);
		B.Axis = int32(V[2]);
		B.Group = int32(V[3]);
		Bikes.Add(B);
	});
	int32 Lights = 0;
	for (const FStreetNode& N : Nodes) Lights += N.bLight;
	bReady = Nodes.Num() > 0;
	UE_LOG(LogTemp, Display, TEXT("Street rules ready: %d crossings, %d with lights, %d lamps, %d places to cross"), Nodes.Num(), Lights, Lamps.Num(), Walks.Num());
	return bReady;
}

float FStreetRules::PhaseTime(float Timer, int32 Axis, int32 Group)
{
	return FMath::Fmod(Timer + (NumGroups - Group) * Cycle / NumGroups + (Axis ? Cycle * .5f : 0.f), Cycle);
}

int32 FStreetRules::State(float Timer, int32 Axis, int32 Group)
{
	const float T = PhaseTime(Timer, Axis, Group);
	return T < Green ? 0 : (T < Green + Amber ? 1 : 2);
}

float FStreetRules::RedLeft(float Timer, int32 Axis, int32 Group)
{
	const float T = PhaseTime(Timer, Axis, Group);
	return T < Green + Amber ? 0.f : Cycle - T;
}
