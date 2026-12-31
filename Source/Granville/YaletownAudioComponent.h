#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "YaletownAudioComponent.generated.h"

class UAudioComponent;
class USoundBase;
class USoundAttenuation;
class USoundWaveProcedural;

// What the car does this frame, for its own sounds.
struct FCarSound
{
	float Rpm = 900.f, Throttle = 0.f, SpeedKmh = 0.f, Slip = 0.f, Wetness = 0.f, CrashKmh = 0.f;
	int32 View = 0; // 0 chase, 1 hood, 2 driver's seat
	bool bShifted = false;
};

// What is around the car this frame. Amounts run from 0 to 1.
struct FCitySound
{
	struct FVoice { int32 Id = -1; FVector Pos = FVector::ZeroVector; float SpeedCmS = 0.f; bool bHeavy = false, bElectric = false; };
	TArray<FVoice, TInlineAllocator<4>> Cars; // nearest first
	TArray<FVector, TInlineAllocator<2>> Trains;
	TArray<FVector, TInlineAllocator<3>> Boats;
	float Traffic = 0.f, People = 0.f, Cafes = 0.f, Water = 0.f, Night = 0.f;
};

// All sound: recordings from BigSoundBank (/Game/Yaletown/Audio62), the synthesised motor and the wet tyre hiss.
UCLASS(ClassGroup=(Yaletown), meta=(BlueprintSpawnableComponent))
class GRANVILLE_API UYaletownAudioComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UYaletownAudioComponent();

	void InitAudio(bool bEnableAudio);
	void TickAudio(float DeltaTime, const FCarSound& Car, const FCitySound& City);
	void PlayPlayerHorn();
	void PlayHornAt(const FVector& Location, bool bHeavy);
	void ToggleMute();
	void SetVehicleAudioProfile(int32 InProfile) { VehicleAudioProfile = FMath::Clamp(InProfile, 0, 2); }
	float EngineMix = 1.f;
	float RainMix = 1.f;
	bool IsUsingMetaSound() const { return bUsingMetaSound; }
	bool IsMuted() const { return bMuted; }

protected:
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	// Loops that follow the listener.
	enum ELoop { EngLow, EngLoad, EngHigh, Squeal, Squeal2, Roll, Cabin, RainRoof, RainRoad, RainGlass, Street, Cafe, Crowd, Traffic, Gulls, Marina, Masts, NumFlat,
		CarEngine0 = NumFlat, CarRoll0 = CarEngine0 + 4, Train0 = CarRoll0 + 4, Boat0 = Train0 + 2, NumLoops = Boat0 + 3 };

	USoundBase* Load(const TCHAR* Name);
	// Moves a loop towards a volume and pitch; it starts by itself and stops when it has been silent for a while.
	void Drive(int32 Loop, float DeltaTime, float Volume, float Pitch = 1.f, float Rate = 6.f);
	void PlayShot(const TCHAR* Name, float Volume, float Pitch, const FVector* At = nullptr);
	void TickTest(float DeltaTime);

	UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> Loops;
	UPROPERTY(Transient) TMap<FName, TObjectPtr<USoundBase>> Sounds;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> MotorComp;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> SprayComp;
	UPROPERTY(Transient) TObjectPtr<USoundWaveProcedural> SprayWave;
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> NearAtt;
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> FarAtt;

	TArray<int16> SprayPcm;
	float Vol[NumLoops] = {}, Silent[NumLoops] = {};
	int32 VoiceId[4] = { -1, -1, -1, -1 };
	bool bAudioInitialized = false, bUsingMetaSound = false, bMuted = false;
	int32 VehicleAudioProfile = 0; // 0 = sport sedan (small engine), 1 = coupe (V8), 2 = electric SUV
	int32 LoadedProfile = -1, LastHit = -1;
	float ShiftCooldown = 0.f, HitCooldown = 0.f, ShipIn = 60.f, SirenIn = 150.f;
	FRandomStream Rng{ 6262 };
	FString TestFile;
	double TestLog = 0.;
	bool bTestRecording = false;
};
