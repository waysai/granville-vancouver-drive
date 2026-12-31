#include "YaletownAudioComponent.h"

#include "AudioMixerBlueprintLibrary.h"
#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"
#include "Misc/Paths.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundWaveProcedural.h"

namespace
{
	constexpr int32 kSprayRate = 22050;
	constexpr float kMaster = 1.8f; // overall level, set so that driving measures about -26 dB and a hard crash peaks near 0.65
	const TCHAR* kFlat[] = { TEXT("Eng_Small"), TEXT("Eng_V8Load"), TEXT("Eng_High"), TEXT("Squeal"), TEXT("Squeal2"), TEXT("Roll"), TEXT("Cabin"), TEXT("RainRoof"), TEXT("RainRoad"),
		TEXT("RainGlass"), TEXT("Street"), TEXT("Cafe"), TEXT("Crowd"), TEXT("Traffic"), TEXT("Gulls"), TEXT("Marina"), TEXT("Masts") };
	float Ramp(float X, float A, float B) { return FMath::Clamp((X - A) / (B - A), 0.f, 1.f); }
	// The sound may run in a test without a player: silently, into a file.
	bool AudioTestFile(FString& Out) { return FParse::Value(FCommandLine::Get(), TEXT("AudioTest="), Out); }
}

UYaletownAudioComponent::UYaletownAudioComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

USoundBase* UYaletownAudioComponent::Load(const TCHAR* Name)
{
	if (const TObjectPtr<USoundBase>* Known = Sounds.Find(Name)) return *Known;
	USoundBase* S = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Yaletown/Audio62/S_%s.S_%s"), Name, Name), nullptr, LOAD_Quiet | LOAD_NoWarn);
	Sounds.Add(Name, S);
	return S;
}

void UYaletownAudioComponent::InitAudio(bool bEnableAudio)
{
	const bool bTest = AudioTestFile(TestFile);
	if (!bEnableAudio || bAudioInitialized || (FApp::IsUnattended() && !bTest) || !GetOwner() || !GetWorld()) return;

	auto Attenuation = [this](float Inner, float Falloff)
	{
		USoundAttenuation* A = NewObject<USoundAttenuation>(this);
		A->Attenuation.bAttenuate = A->Attenuation.bSpatialize = true;
		A->Attenuation.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
		A->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
		A->Attenuation.AttenuationShapeExtents = FVector(Inner);
		A->Attenuation.FalloffDistance = Falloff;
		A->Attenuation.dBAttenuationAtMax = -42.f;
		return A;
	};
	NearAtt = Attenuation(350.f, 6500.f);
	FarAtt = Attenuation(1500.f, 20000.f);

	int32 Found = 0;
	Loops.SetNum(NumLoops);
	for (int32 i = 0; i < NumLoops; ++i)
	{
		UAudioComponent* C = NewObject<UAudioComponent>(GetOwner());
		C->bAutoActivate = false;
		C->bAutoDestroy = false;
		C->bAllowSpatialization = i >= NumFlat;
		if (i >= NumFlat)
		{
			C->AttenuationSettings = i < Train0 ? NearAtt : FarAtt;
			C->SetUsingAbsoluteLocation(true);
		}
		C->SetSound(Load(i < NumFlat ? kFlat[i] : i < CarRoll0 ? TEXT("Eng_Courier") : i < Train0 ? TEXT("Roll") : i < Boat0 ? TEXT("Train") : TEXT("Eng_Diesel")));
		C->RegisterComponent();
		Found += C->Sound ? 1 : 0;
		Loops[i] = C;
	}

	if (USoundBase* Motor = LoadObject<USoundBase>(nullptr, TEXT("/Game/Yaletown/Audio/MS_GermanSedanEngine.MS_GermanSedanEngine")))
	{
		MotorComp = UGameplayStatics::SpawnSound2D(GetOwner(), Motor, 0.01f, 1.f, 0.f, nullptr, false, false);
		bUsingMetaSound = MotorComp != nullptr;
	}

	// Wet tyre hiss.
	SprayPcm.SetNum(kSprayRate * 3);
	FRandomStream Noise(4421);
	float LP = 0.f, HP = 0.f;
	for (int16& S : SprayPcm)
	{
		LP = LP * 0.72f + Noise.FRandRange(-1.f, 1.f) * 0.28f;
		HP = LP - (HP * 0.94f + LP * 0.06f);
		S = static_cast<int16>(FMath::Clamp(HP * 7500.f, -32000.f, 32000.f));
	}
	SprayWave = NewObject<USoundWaveProcedural>(this);
	SprayWave->SetSampleRate(kSprayRate);
	SprayWave->NumChannels = 1;
	SprayWave->Duration = INDEFINITELY_LOOPING_DURATION;
	SprayWave->bLooping = true;
	SprayWave->QueueAudio(reinterpret_cast<const uint8*>(SprayPcm.GetData()), SprayPcm.Num() * sizeof(int16));
	SprayComp = UGameplayStatics::SpawnSound2D(GetOwner(), SprayWave, 0.005f, 1.f, 0.f, nullptr, false, false);

	bAudioInitialized = true;
	UE_LOG(LogTemp, Display, TEXT("SOUND ready loops=%d of %d motor=%d"), Found, int32(NumLoops), bUsingMetaSound);
}

void UYaletownAudioComponent::Drive(int32 i, float Dt, float Volume, float Pitch, float Rate)
{
	UAudioComponent* C = Loops[i];
	if (!C || !C->Sound) return;
	Vol[i] = FMath::FInterpTo(Vol[i], bMuted ? 0.f : FMath::Max(0.f, Volume), Dt, Rate);
	if (Vol[i] < 0.002f)
	{
		Silent[i] += Dt;
		if (Silent[i] > 1.f && C->IsPlaying()) C->Stop();
		if (C->IsPlaying()) C->SetVolumeMultiplier(0.f);
		return;
	}
	Silent[i] = 0.f;
	C->SetVolumeMultiplier(Vol[i] * kMaster);
	C->SetPitchMultiplier(FMath::Clamp(Pitch, 0.4f, 3.f));
	// Beds start somewhere inside the recording, so the city never opens with the same second.
	if (!C->IsPlaying()) C->Play(C->Sound->GetDuration() < 1000.f ? Rng.FRandRange(0.f, C->Sound->GetDuration() * 0.8f) : 0.f);
}

void UYaletownAudioComponent::PlayShot(const TCHAR* Name, float Volume, float Pitch, const FVector* At)
{
	USoundBase* S = Load(Name);
	if (!S || bMuted || !bAudioInitialized) return;
	if (At) UGameplayStatics::PlaySoundAtLocation(GetOwner(), S, *At, Volume * kMaster, Pitch, 0.f, FarAtt);
	else UGameplayStatics::PlaySound2D(GetOwner(), S, Volume * kMaster, Pitch);
	if (!TestFile.IsEmpty()) UE_LOG(LogTemp, Display, TEXT("SOUND shot %s volume %.2f"), Name, Volume);
}

void UYaletownAudioComponent::TickAudio(float DeltaTime, const FCarSound& Car, const FCitySound& City)
{
	if (!bAudioInitialized) return;
	const float Dt = FMath::Clamp(DeltaTime, 0.f, 0.1f);
	const float Kmh = FMath::Abs(Car.SpeedKmh), Rpm = FMath::Clamp(Car.Rpm, 650.f, 7800.f), Thr = FMath::Clamp(Car.Throttle, 0.f, 1.f);
	const bool bInside = Car.View == 2;
	const float Out = bInside ? 0.5f : 1.f; // how much of the street comes in
	const int32 P = VehicleAudioProfile;

	// Own engine: a low and a high recording, blended by revs, with a loaded layer for the V8. The synthesised motor fills the gap between them.
	if (P != LoadedProfile)
	{
		LoadedProfile = P;
		Loops[EngLow]->Stop();
		Loops[EngLow]->SetSound(Load(P == 1 ? TEXT("Eng_V8") : TEXT("Eng_Small")));
		Vol[EngLow] = 0.f;
	}
	const float High = P == 1 ? Ramp(Rpm, 1500.f, 3100.f) : Ramp(Rpm, 1900.f, 3900.f);
	const float LowRef = P == 1 ? 1000.f : 1200.f, HighRef = P == 1 ? 3300.f : 4300.f; // revs of the recordings
	const float Eng = (P == 2 ? 0.f : EngineMix) * (bInside ? 0.75f : 1.f);
	const float Work = 0.55f + 0.45f * Thr;
	Drive(EngLow, Dt, Eng * 0.75f * FMath::Sqrt(1.f - High) * (P == 1 ? 1.f - 0.6f * Thr : Work + 0.15f), Rpm / LowRef, 14.f);
	Drive(EngLoad, Dt, P == 1 ? Eng * 0.85f * FMath::Sqrt(1.f - High) * Thr : 0.f, Rpm / LowRef, 14.f);
	Drive(EngHigh, Dt, Eng * 0.8f * FMath::Sqrt(High) * Work * (0.6f + 0.4f * Ramp(Rpm, 2500.f, 6500.f)), Rpm / HighRef, 14.f);
	ShiftCooldown = FMath::Max(0.f, ShiftCooldown - Dt);
	if (MotorComp)
	{
		MotorComp->SetFloatParameter(FName(TEXT("RPM")), P == 2 ? FMath::Clamp(1200.f + Kmh * 42.f, 1100.f, 6800.f) : Rpm);
		MotorComp->SetFloatParameter(FName(TEXT("Throttle")), P == 2 ? FMath::Clamp(Thr * 0.45f, 0.05f, 0.55f) : Thr);
		if (Car.bShifted && P != 2 && ShiftCooldown <= 0.f)
		{
			MotorComp->SetTriggerParameter(FName(TEXT("OnShift")));
			ShiftCooldown = 0.12f;
		}
		MotorComp->SetVolumeMultiplier(bMuted ? 0.f : kMaster * EngineMix * (P == 2 ? 0.22f : 0.13f));
	}

	// Tyres and road.
	const float Wet = FMath::Clamp(Car.Wetness, 0.f, 1.f), Fast = Ramp(Kmh, 6.f, 130.f);
	const float Slide = Ramp(Car.Slip, 0.28f, 0.8f) * Ramp(Kmh, 4.f, 18.f) * (1.f - 0.8f * Ramp(Wet, 0.15f, 0.6f));
	Drive(Squeal, Dt, Out * 0.55f * FMath::Sqrt(Slide), 0.88f + 0.2f * Slide, 12.f);
	Drive(Squeal2, Dt, Out * 0.4f * Ramp(Car.Slip, 0.6f, 1.f) * Slide, 0.92f + 0.12f * Slide, 10.f);
	Drive(Roll, Dt, bInside ? 0.f : 0.34f * FMath::Pow(Fast, 1.2f), 0.75f + 0.55f * Fast);
	Drive(Cabin, Dt, (bInside ? 0.6f : 0.12f) * Fast, 0.8f + 0.35f * Fast);
	if (SprayComp && SprayWave)
	{
		if (SprayWave->GetAvailableAudioByteCount() < kSprayRate * 2) SprayWave->QueueAudio(reinterpret_cast<const uint8*>(SprayPcm.GetData()), SprayPcm.Num() * sizeof(int16));
		SprayComp->SetVolumeMultiplier(bMuted ? 0.f : FMath::Max(0.001f, kMaster * Out * Wet * (0.18f * Ramp(Kmh, 8.f, 78.f) + 0.14f * Ramp(Car.Slip, 0.25f, 0.9f))));
		SprayComp->SetPitchMultiplier(0.85f + 0.42f * Ramp(Kmh, 8.f, 78.f));
	}

	// Rain: on the road from outside, on the roof and glass from the driver's seat.
	const float Rain = FMath::Clamp(RainMix, 0.f, 1.5f);
	Drive(RainRoad, Dt, (bInside ? 0.08f : 0.4f) * Rain, 1.f, 2.f);
	Drive(RainRoof, Dt, (bInside ? 0.42f : 0.05f) * Rain, 1.f, 2.f);
	Drive(RainGlass, Dt, bInside ? 0.25f * Rain : 0.f, 1.f, 2.f);

	// City.
	const float Dry = 1.f - 0.6f * FMath::Min(Rain, 1.f), Calm = Out * (1.f - 0.45f * Fast), Day = 1.f - City.Night;
	Drive(Traffic, Dt, Calm * 0.24f * FMath::Max(0.25f, City.Traffic), 1.f, 0.8f);
	Drive(Street, Dt, Calm * 0.34f * City.People, 1.f, 0.8f);
	Drive(Crowd, Dt, Calm * 0.22f * Ramp(City.People, 0.5f, 1.f), 1.f, 0.8f);
	Drive(Cafe, Dt, Calm * 0.26f * City.Cafes * Dry * (0.5f + 0.5f * City.Night), 1.f, 1.2f);
	Drive(Gulls, Dt, Calm * 0.24f * City.Water * Dry * Day, 1.f, 0.8f);
	Drive(Marina, Dt, Calm * 0.18f * City.Water, 1.f, 0.8f);
	Drive(Masts, Dt, Calm * 0.07f * Ramp(City.Water, 0.5f, 1.f), 1.f, 0.8f);

	// The nearest cars. A voice keeps its car while that car stays among them, and fades out before it moves to another.
	for (int32 v = 0; v < 4; ++v)
	{
		const FCitySound::FVoice* Mine = City.Cars.FindByPredicate([&](const FCitySound::FVoice& C) { return C.Id == VoiceId[v]; });
		if (!Mine && Vol[CarEngine0 + v] < 0.01f && Vol[CarRoll0 + v] < 0.01f)
			for (const FCitySound::FVoice& C : City.Cars)
			{
				bool bTaken = false;
				for (int32 o = 0; o < 4; ++o) bTaken |= VoiceId[o] == C.Id;
				if (bTaken) continue;
				VoiceId[v] = C.Id;
				Mine = &C;
				Loops[CarEngine0 + v]->Stop();
				Loops[CarEngine0 + v]->SetSound(Load(C.bHeavy ? TEXT("Eng_Diesel") : TEXT("Eng_Courier")));
				break;
			}
		if (Mine) for (int32 L : { int32(CarEngine0), int32(CarRoll0) }) Loops[L + v]->SetWorldLocation(Mine->Pos);
		const float S = Mine ? Mine->SpeedCmS : 0.f;
		Drive(CarEngine0 + v, Dt, Mine ? Out * (Mine->bElectric ? 0.f : Mine->bHeavy ? 0.8f : 0.4f) : 0.f, 0.85f + (Mine && Mine->bHeavy ? 0.5f : 1.f) * Ramp(S, 0.f, 1800.f), Mine ? 4.f : 9.f);
		Drive(CarRoll0 + v, Dt, Mine ? Out * (Mine->bHeavy ? 1.f : 0.75f) * Ramp(S, 80.f, 1400.f) : 0.f, 0.75f + 0.4f * Ramp(S, 0.f, 1800.f), Mine ? 4.f : 9.f);
	}
	for (int32 i = 0; i < 2; ++i)
	{
		const bool bOn = City.Trains.IsValidIndex(i);
		if (bOn) Loops[Train0 + i]->SetWorldLocation(City.Trains[i]);
		Drive(Train0 + i, Dt, bOn ? Out * 0.9f : 0.f, 0.92f, 2.f);
	}
	for (int32 i = 0; i < 3; ++i)
	{
		const bool bOn = City.Boats.IsValidIndex(i);
		if (bOn) Loops[Boat0 + i]->SetWorldLocation(City.Boats[i]);
		Drive(Boat0 + i, Dt, bOn ? Out * 0.5f : 0.f, 0.72f, 2.f);
	}

	ShipIn -= City.Water > 0.3f ? Dt : 0.f;
	if (ShipIn < 0.f) { ShipIn = Rng.FRandRange(150.f, 320.f); PlayShot(TEXT("Ship"), Out * 0.14f, 0.85f); }
	SirenIn -= City.Traffic > 0.2f ? Dt : 0.f;
	if (SirenIn < 0.f) { SirenIn = Rng.FRandRange(260.f, 520.f); PlayShot(TEXT("Siren"), Out * 0.035f, 1.f); }

	// Crashes.
	HitCooldown = FMath::Max(0.f, HitCooldown - Dt);
	if (Car.CrashKmh > 1.5f && HitCooldown <= 0.f)
	{
		HitCooldown = 0.14f;
		int32 V = Rng.RandRange(0, 2);
		if (V == LastHit) V = (V + 1) % 3;
		LastHit = V;
		const float K = Car.CrashKmh;
		PlayShot(*FString::Printf(TEXT("Hit_%s%d"), K < 12.f ? TEXT("Light") : K < 32.f ? TEXT("Mid") : TEXT("Hard"), V + 1),
			K < 12.f ? FMath::Lerp(0.25f, 0.7f, K / 12.f) : K < 32.f ? FMath::Lerp(0.6f, 0.9f, (K - 12.f) / 20.f) : FMath::Lerp(0.75f, 1.f, Ramp(K, 32.f, 90.f)), Rng.FRandRange(0.94f, 1.06f));
	}
	TickTest(Dt);
}

void UYaletownAudioComponent::TickTest(float Dt)
{
#if !UE_BUILD_SHIPPING
	// -AudioTest=file.wav -AudioTestEnd=seconds with -DeterministicAudio writes the mix from second 5 on.
	static double Leave = 0.;
	const double T = GetWorld()->GetTimeSeconds();
	if (Leave > 0. && T > Leave) { Leave = 1.e9; FPlatformMisc::RequestExit(false); }
	if (TestFile.IsEmpty()) return;
	static float End = 20.f;
	static const bool bEnd = FParse::Value(FCommandLine::Get(), TEXT("AudioTestEnd="), End);
	if (!bTestRecording && T > 5. && T < End) { bTestRecording = true; UAudioMixerBlueprintLibrary::StartRecordingOutput(this, End); }
	if (T - TestLog > 1.)
	{
		TestLog = T;
		FString Line;
		static const TCHAR* Extra[] = { TEXT("car"), TEXT("car"), TEXT("car"), TEXT("car"), TEXT("roll"), TEXT("roll"), TEXT("roll"), TEXT("roll"), TEXT("train"), TEXT("train"), TEXT("boat"), TEXT("boat"), TEXT("boat") };
		for (int32 i = 0; i < NumLoops; ++i) if (Vol[i] > 0.004f) Line += FString::Printf(TEXT(" %s=%.2f%s"), i < NumFlat ? kFlat[i] : Extra[i - NumFlat], Vol[i], Loops[i]->IsPlaying() ? TEXT("") : TEXT("(stopped)"));
		UE_LOG(LogTemp, Display, TEXT("SOUND t=%.0f%s"), T, *Line);
	}
	if (bTestRecording && T > End)
	{
		UAudioMixerBlueprintLibrary::StopRecordingOutputToAnyPath(this, EAudioRecordingExportType::WavFile, FPaths::GetBaseFilename(TestFile), FPaths::GetPath(TestFile));
		UE_LOG(LogTemp, Display, TEXT("SOUND recorded %s"), *TestFile);
		TestFile.Empty();
		Leave = T + 2.;
	}
#endif
}

void UYaletownAudioComponent::PlayPlayerHorn() { PlayShot(VehicleAudioProfile == 2 ? TEXT("Horn2") : TEXT("Horn1"), 0.55f, VehicleAudioProfile == 1 ? 0.9f : 1.f); }

void UYaletownAudioComponent::PlayHornAt(const FVector& Location, bool bHeavy) { PlayShot(bHeavy ? TEXT("HornTruck") : TEXT("Horn2"), 0.6f, Rng.FRandRange(0.92f, 1.1f), &Location); }

void UYaletownAudioComponent::ToggleMute()
{
	bMuted = !bMuted;
}

void UYaletownAudioComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	for (UAudioComponent* C : Loops) if (C && C->IsPlaying()) C->Stop();
	if (MotorComp) MotorComp->Stop();
	if (SprayComp) SprayComp->Stop();
	Super::EndPlay(EndPlayReason);
}
