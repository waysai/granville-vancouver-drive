#include "YaletownVehicleRigComponent.h"

#include "Camera/CameraComponent.h"
#include "ChaosVehicleWheel.h"
#include "ChaosWheeledVehicleMovementComponent.h"
#include "CollisionQueryParams.h"
#include "Components/BoxComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "InputCoreTypes.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "YaletownStreetRules.h"

namespace
{
	constexpr float kDefaultChasePitch = -9.0f;
	constexpr float kHoodCamPitch = -4.5f;
	constexpr float kCockpitCamPitch = -4.0f;
	constexpr float kBlinkPeriodSec = 0.68f;
	constexpr float kBlinkOnSec = 0.34f;

	// MUSCLE mode: heavy nose, loose rear axle, slides made by the tyres rather than by scripted yaw.
	// Each value can be overridden for skid-pad tuning, e.g. -MuscleRearGrip=1.9
	struct FMuscleTune
	{
		float FrontGrip = 2.35f;   // tyre friction multiplier, front
		float RearGrip = 2.95f;    // tyre friction multiplier, rear
		float PowerLoss = 0.56f;   // share of rear grip lost when power breaks the tyres loose
		float HandLoss = 0.62f;    // share of rear grip lost with the handbrake locked
		float Thrust = 700.f;      // forward push of spinning rear tyres in a slide, cm/s2
		float Torque = 1.0f;       // scales per-car engine torque
		float YawDamp = 0.55f;     // light natural yaw damping
		float Align = 3.2f;        // self-aligning pull when the wheel is released or countersteered
		float Catch = 6.0f;        // soft catch past the slide limit
		float LimitDeg = 34.f;     // slide angle where the soft catch begins
		float SlideKmh = 70.f;     // full power slides up to this speed...
		float PlantKmh = 120.f;    // ...fading to a planted car by this one
		float Plant = 1.0f;        // strength of high-speed stability
		float Hold = 3.0f;         // how firmly a fast car points where it is going
		float Return = 8.0f;       // damping as a slide straightens, stops it whipping the other way
		float Launch = 0.25f;      // extra rear bite pulling away in a straight line
		float Punch = 0.70f;       // extra low-rev engine torque
		FMuscleTune()
		{
			const TCHAR* Cmd = FCommandLine::Get();
			FParse::Value(Cmd, TEXT("MuscleSlideKmh="), SlideKmh);
			FParse::Value(Cmd, TEXT("MusclePlantKmh="), PlantKmh);
			FParse::Value(Cmd, TEXT("MusclePlant="), Plant);
			FParse::Value(Cmd, TEXT("MuscleHold="), Hold);
			FParse::Value(Cmd, TEXT("MuscleReturn="), Return);
			FParse::Value(Cmd, TEXT("MuscleLaunch="), Launch);
			FParse::Value(Cmd, TEXT("MusclePunch="), Punch);
			FParse::Value(Cmd, TEXT("MuscleFrontGrip="), FrontGrip);
			FParse::Value(Cmd, TEXT("MuscleRearGrip="), RearGrip);
			FParse::Value(Cmd, TEXT("MusclePowerLoss="), PowerLoss);
			FParse::Value(Cmd, TEXT("MuscleTorque="), Torque);
			FParse::Value(Cmd, TEXT("MuscleHandLoss="), HandLoss);
			FParse::Value(Cmd, TEXT("MuscleThrust="), Thrust);
			FParse::Value(Cmd, TEXT("MuscleYawDamp="), YawDamp);
			FParse::Value(Cmd, TEXT("MuscleAlign="), Align);
			FParse::Value(Cmd, TEXT("MuscleCatch="), Catch);
			FParse::Value(Cmd, TEXT("MuscleLimit="), LimitDeg);
		}
	};
	const FMuscleTune& Muscle() { static const FMuscleTune T; return T; }
	// 0 in the city, 1 on a fast road.
	float MusclePlanted(float Kmh) { return FMath::SmoothStep(Muscle().SlideKmh, Muscle().PlantKmh, Kmh); }
	// What makes each car its own. Shared feel lives in FMuscleTune above.
	struct FMuscleCar
	{
		float Torque;      // engine torque
		float Front, Rear; // tyre grip scale
		float Loose;       // how much of the shared power-slide grip loss it gets
		float Lock;        // cornering force the steering asks for
		float Rack;        // steering speed
		float Transfer;    // grip moved between axles per g of braking or acceleration
		float Lean;        // visible roll, squat and dive
		float Spring;      // body spring rate, lower is lazier
		float Brakes;      // brake torque scale
		float Regen;       // lift-off slowing, cm/s2
		float ShiftFill;   // drive kept through a gear change, 1 is seamless
		float Punch;       // low-rev torque, scales the shared value
		float Surge;       // extra pull in the car's own power band, cm/s2
		float Fade;        // torque lost by 170 km/h
		float Bite;        // launch grip, scales the shared value
		float Stop;        // extra braking, cm/s2. Tyre grip caps the sedan and coupe, so torque alone cannot add any
	};
	const FMuscleCar& MuscleCar(int32 V)
	{
		static const FMuscleCar Cars[] = {
			// Sports sedan: the balanced one. Neutral, strong brakes, steady mid-range.
			{900.f, 1.00f, 1.00f, 1.00f, 1.00f, 1.00f, 0.17f, 1.00f, 95.f, 1.00f, 0.f, 0.65f, 1.0f, 60.f, 0.f, 0.45f, 0.f},
			// Turbo coupe: light and nervous. Quick steering, loose tail, best brakes, comes alive at high revs.
			{940.f, 1.05f, 0.95f, 1.08f, 1.14f, 1.25f, 0.23f, 0.75f, 140.f, 1.08f, 0.f, 0.40f, 0.7f, 190.f, 0.f, 0.35f, 90.f},
			// Electric SUV: heavy. Instant seamless shove and lift-off slowing, more lean, slower to turn and stop.
			{920.f, 0.98f, 1.02f, 1.02f, 0.92f, 0.92f, 0.12f, 1.50f, 60.f, 0.52f, 95.f, 1.00f, 1.3f, 0.f, 0.30f, 0.90f, 0.f},
		};
		return Cars[FMath::Clamp(V, 0, 2)];
	}
	float MuscleEngineTorque(int32 V) { return MuscleCar(V).Torque * Muscle().Torque; }
	// Wheel angle that asks the tyres for a set cornering force. More than this only scrubs or spins the car.
	float MuscleLockForSpeed(float Kmh, float Scale)
	{
		static const FVector2D WantG[] = { {60.f, 2.8f}, {90.f, 2.3f}, {130.f, 1.75f}, {180.f, 1.35f} };
		float G = WantG[3].Y;
		for (int32 i = 0; i < 3; ++i)
		{
			if (Kmh < WantG[i + 1].X) { G = FMath::GetMappedRangeValueClamped(FVector2D(WantG[i].X, WantG[i + 1].X), FVector2D(WantG[i].Y, WantG[i + 1].Y), Kmh); break; }
		}
		const float Mps = FMath::Max(Kmh, 30.f) / 3.6f;
		return FMath::RadiansToDegrees(FMath::Atan(2.8f * G * Scale * 9.81f / (Mps * Mps))) + 1.f;
	}

	// Drive48 car meshes keep the source models' smooth normals, clear coat and wheel materials (Tools/PhotoAsset/export_vehicles48.py).
	const TCHAR* const kHeroTags[3] = { TEXT("HeroSedan"), TEXT("HeroCoupe"), TEXT("HeroSuv") };
	UStaticMesh* LoadHeroMesh(int32 Vehicle, const TCHAR* Part)
	{
		const TCHAR* Tag = kHeroTags[FMath::Clamp(Vehicle, 0, 2)];
		const FString Path = FString::Printf(TEXT("/Game/Yaletown/CustomProps/Vehicles48/%s_%s/StaticMeshes/%s_%s.%s_%s"), Tag, Part, Tag, Part, Tag, Part);
		return LoadObject<UStaticMesh>(nullptr, *Path, FStringView(), LOAD_Quiet | LOAD_NoWarn);
	}

	// Exact wheel-arch hub positions (UE cm, chassis root space) measured from each CC-BY 4.0 .glb model
	const FVector kHeroWheelHubs[3][4] = {
		// 0: HeroSedan (sport-sedan.glb)
		{ FVector(136.0f, -73.0f, 32.6f), FVector(136.0f, 73.0f, 32.6f), FVector(-134.0f, -75.5f, 32.6f), FVector(-134.0f, 75.5f, 32.6f) },
		// 1: HeroCoupe (rear-engine-sports-coupe.glb)
		{ FVector(136.8f, -82.2f, 36.8f), FVector(136.8f, 82.2f, 36.8f), FVector(-133.2f, -86.2f, 38.4f), FVector(-133.2f, 86.2f, 38.4f) },
		// 2: HeroSuv (luxury-suv.glb)
		{ FVector(136.0f, -74.3f, 35.5f), FVector(136.0f, 74.3f, 35.5f), FVector(-134.0f, -77.3f, 35.5f), FVector(-134.0f, 77.3f, 35.5f) }
	};

	// Extra cars on maps 57 and up. Only the look is new: each one drives and sounds like the car in Drive.
	// Lengths in cm in car space (x forward, y right, z up), taken from the models' manifests. The models face +Y, so they are drawn at yaw -90.
	// The physics axles stay at +136 and -134. Shift slides the whole drawn car so that the difference is shared by both ends:
	// 5 cm for the coupe, 11 cm for the sedan and 12.5 cm for the SUV at each axle.
	struct FDuetHero
	{
		const TCHAR* Mesh;
		const TCHAR* Label;
		int32 Drive;
		float Shift;
		float FrontAxle, RearAxle, HubY, HubZ;
		FVector Steer;
		float SteerTilt;  // degrees the top of the steering wheel leans to the windscreen
		FVector Eye, Hood;
		FVector Lamp;     // right headlamp
		float Rear;       // end of the rear bumper
		FLinearColor Paint[3];
		FLinearColor Rim, Caliper;
	};
	constexpr int32 kFirstDuetHero = 3;
	constexpr int32 kNumLooks = 6;
	const FDuetHero& DuetHero(int32 Look)
	{
		static const FDuetHero Cars[] = {
			{ TEXT("MuscleCoupe"), TEXT("V8 MUSCLE COUPE"), 1, -1.f, 142.f, -138.f, 82.f, 34.5f, FVector(2.f, -37.f, 80.f), 24.f,
				FVector(-20.f, -37.f, 106.f), FVector(80.f, 0.f, 104.f), FVector(240.9f, 65.8f, 61.3f), -240.7f,
				{ FLinearColor(.42f, .035f, .03f), FLinearColor(.045f, .048f, .055f), FLinearColor(.78f, .76f, .71f) }, FLinearColor(.55f, .56f, .58f), FLinearColor(.50f, .32f, .02f) },
			{ TEXT("SportSedan"), TEXT("SPORT SEDAN"), 0, 7.f, 140.f, -152.f, 80.f, 33.9f, FVector(17.f, -38.f, 87.f), 25.f,
				FVector(-22.f, -38.f, 116.f), FVector(84.f, 0.f, 113.f), FVector(243.5f, 67.3f, 64.1f), -245.4f,
				{ FLinearColor(.035f, .085f, .22f), FLinearColor(.46f, .48f, .50f), FLinearColor(.012f, .012f, .014f) }, FLinearColor(.50f, .51f, .53f), FLinearColor(.40f, .02f, .02f) },
			{ TEXT("PerfSUV"), TEXT("PERFORMANCE SUV"), 2, 3.5f, 145.f, -150.f, 85.f, 38.1f, FVector(13.f, -40.f, 108.f), 26.f,
				FVector(-10.f, -40.f, 140.f), FVector(100.f, 0.f, 133.f), FVector(242.f, 69.5f, 84.4f), -242.8f,
				{ FLinearColor(.035f, .12f, .075f), FLinearColor(.74f, .74f, .72f), FLinearColor(.42f, .12f, .025f) }, FLinearColor(.10f, .10f, .11f), FLinearColor(.40f, .02f, .02f) },
		};
		return Cars[FMath::Clamp(Look - kFirstDuetHero, 0, int32(UE_ARRAY_COUNT(Cars)) - 1)];
	}
	UStaticMesh* LoadDuetHero(int32 Look, const TCHAR* Part)
	{
		const FString Name = FString::Printf(TEXT("SM_Hero_%s%s_01"), DuetHero(Look).Mesh, Part);
		return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Yaletown/Duet/%s.%s"), *Name, *Name), FStringView(), LOAD_Quiet | LOAD_NoWarn);
	}
	FVector DuetHub(int32 Look, int32 Wheel)
	{
		const FDuetHero& H = DuetHero(Look);
		return FVector((Wheel < 2 ? H.FrontAxle : H.RearAxle) + H.Shift, (Wheel & 1) ? H.HubY : -H.HubY, H.HubZ);
	}
	// The outer face of these wheels is local -X. After the turn it looks right on the right side and left on the left side.
	FQuat DuetWheelSide(int32 Wheel) { return FQuat(FRotator(0.f, (Wheel & 1) ? -90.f : 90.f, 0.f)); }
	FQuat DuetFacing() { return FQuat(FRotator(0.f, -90.f, 0.f)); }
}

UYaletownVehicleRigComponent::UYaletownVehicleRigComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UYaletownVehicleRigComponent::SetupForPawn(APawn* PlayerPawn)
{
	if (!PlayerPawn || !PlayerPawn->GetRootComponent())
	{
		return;
	}
	if (ConfiguredPawn.Get() == PlayerPawn)
	{
		return;
	}

	// 1. Hide Epic's stock supercar shells, wheels & calipers (before attaching our HeroVehicle meshes!)
	TArray<UStaticMeshComponent*> ExistingSMs;
	PlayerPawn->GetComponents<UStaticMeshComponent>(ExistingSMs);
	for (UStaticMeshComponent* Comp : ExistingSMs)
	{
		if (!Comp) continue;
		const FString N = Comp->GetName();
		if (N.Contains(TEXT("Chasis_Main")) || N.Contains(TEXT("Chasis_Glass")) ||
			N.Contains(TEXT("Wheel")) || N.Contains(TEXT("Brake")) || N.Contains(TEXT("Caliper")))
		{
			Comp->SetVisibility(false, true);
			Comp->SetHiddenInGame(true, true);
		}
	}

	// The extra cars' own parts belong to the previous pawn.
	for (int32 wi = 0; wi < 4; ++wi) HeroDiscComps[wi] = HeroCaliperComps[wi] = nullptr;
	bDuetHeroShown = false;

	USkeletalMeshComponent* SkelMesh = PlayerPawn->FindComponentByClass<USkeletalMeshComponent>();
	USceneComponent* AttachParent = SkelMesh ? static_cast<USceneComponent*>(SkelMesh) : PlayerPawn->GetRootComponent();

	auto AttachSedanPart = [&](const TCHAR* PartName, const TCHAR* MeshPath, bool bCastShadow, bool bStartVisible) -> UStaticMeshComponent*
	{
		UStaticMesh* SM = LoadObject<UStaticMesh>(nullptr, MeshPath, FStringView(), LOAD_Quiet | LOAD_NoWarn);
		if (!SM)
		{
			return nullptr;
		}
		UStaticMeshComponent* Comp = NewObject<UStaticMeshComponent>(PlayerPawn, PartName);
		Comp->RegisterComponent();
		Comp->AttachToComponent(AttachParent, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
		Comp->SetStaticMesh(SM);
		Comp->bDisallowNanite = true;
		Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Comp->SetCastShadow(bCastShadow);
		Comp->SetVisibility(bStartVisible);
		return Comp;
	};

	// Prefer Drive43 CC-BY 4.0 showroom .glb vehicle rig (HeroSedan / HeroCoupe / HeroSuv) if cooked; gracefully fall back to procedural shells otherwise
	UStaticMesh* HeroBody0 = LoadHeroMesh(0, TEXT("Body"));
	UStaticMesh* HeroWheel0 = LoadHeroMesh(0, TEXT("WheelF"));
	bUsingHeroGlbRig = (HeroBody0 != nullptr && HeroWheel0 != nullptr);

	if (bUsingHeroGlbRig)
	{
		if (SkelMesh)
		{
			// Hide Epic's chunky stock supercar skeletal wheels while keeping Chaos bones spinning, steering & bouncing!
			SkelMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
			SkelMesh->SetVisibility(false, false);
		}
		SedanBodyComp = AttachSedanPart(TEXT("HeroVehicle_Body"), TEXT("/Game/Yaletown/CustomProps/Vehicles48/HeroSedan_Body/StaticMeshes/HeroSedan_Body.HeroSedan_Body"), true, true);
		HeroDefaultPaintMat = SedanBodyComp ? SedanBodyComp->GetMaterial(0) : nullptr;
		SedanSteerWheelComp = AttachSedanPart(TEXT("HeroVehicle_Steer"), TEXT("/Game/Yaletown/CustomProps/Vehicles48/HeroSedan_Steer/StaticMeshes/HeroSedan_Steer.HeroSedan_Steer"), false, true);
		if (SedanSteerWheelComp) { SedanSteerWheelComp->SetRelativeLocation(FVector(25.1f, -34.0f, 73.6f)); }

		// Attach 4 custom multi-spoke alloy wheels directly to chassis root at each model's exact wheel-arch hub
		// and drive spin, steering & suspension directly from UChaosVehicleWheel (immune to SKM bone reference poses!)
		static const TCHAR* WheelNames[4] = { TEXT("HeroWheel_FL"), TEXT("HeroWheel_FR"), TEXT("HeroWheel_BL"), TEXT("HeroWheel_BR") };
		for (int32 wi = 0; wi < 4; ++wi)
		{
			UStaticMeshComponent* WComp = NewObject<UStaticMeshComponent>(PlayerPawn, WheelNames[wi]);
			WComp->RegisterComponent();
			WComp->AttachToComponent(AttachParent, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
			WComp->SetStaticMesh(wi < 2 ? HeroWheel0 : LoadHeroMesh(0, TEXT("WheelR")));
			WComp->bDisallowNanite = true;
			WComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			WComp->SetCastShadow(true);
			const bool bRightSide = (wi == 1 || wi == 3);
			WComp->SetRelativeLocation(kHeroWheelHubs[0][wi]);
			WComp->SetRelativeRotation(FRotator(0.0f, bRightSide ? 180.0f : 0.0f, 0.0f));
			HeroWheelComps[wi] = WComp;
		}
		BindHeroLamps();
		// Soft dark patch under the car. Grounds it on roads too dark or too wet to show a real shadow.
		ContactShadowComp = AttachSedanPart(TEXT("HeroVehicle_ContactShadow"), TEXT("/Engine/BasicShapes/Plane.Plane"), false, true);
		if (ContactShadowComp)
		{
			ContactShadowComp->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Yaletown/CustomProps/Vehicles48/M_CarContact.M_CarContact"), FStringView(), LOAD_Quiet | LOAD_NoWarn));
			ContactShadowComp->bAffectDistanceFieldLighting = false;
			ContactShadowComp->SetRelativeLocation(FVector(-2.f, 0.f, 2.5f));
			ContactShadowComp->SetRelativeScale3D(FVector(5.0f, 2.35f, 1.f));
		}
		// Aimed back and down so it colours the road and whatever is behind, never the car itself.
		TailGlowLight = NewObject<USpotLightComponent>(PlayerPawn, TEXT("HeroVehicle_TailGlow"));
		TailGlowLight->RegisterComponent();
		TailGlowLight->AttachToComponent(AttachParent, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
		TailGlowLight->SetRelativeLocation(FVector(-246.f, 0.f, 72.f));
		TailGlowLight->SetRelativeRotation(FRotator(-30.f, 180.f, 0.f));
		TailGlowLight->SetInnerConeAngle(20.f);
		TailGlowLight->SetOuterConeAngle(68.f);
		TailGlowLight->SetIntensityUnits(ELightUnits::Lumens);
		TailGlowLight->SetAttenuationRadius(700.f);
		TailGlowLight->SetSourceRadius(30.f);
		TailGlowLight->SetCastShadows(false);
		TailGlowLight->SetIntensity(0.f);
		// Keep oscillating wipers for rainy cockpit view
		WiperLComp = AttachSedanPart(TEXT("CockpitWiper_L"), TEXT("/Game/Yaletown/Vehicle/SM_Garage_Wiper_Blade.SM_Garage_Wiper_Blade"), false, false);
		WiperRComp = AttachSedanPart(TEXT("CockpitWiper_R"), TEXT("/Game/Yaletown/Vehicle/SM_Garage_Wiper_Blade.SM_Garage_Wiper_Blade"), false, false);
		if (WiperLComp) WiperLComp->SetRelativeLocation(FVector(78.0f, -38.0f, 88.0f));
		if (WiperRComp) WiperRComp->SetRelativeLocation(FVector(78.0f, 12.0f, 88.0f));
	}
	else
	{
		SedanBodyComp = AttachSedanPart(TEXT("GermanSedan_Body"), TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_Body.SM_GermanSedan_Body"), true, true);
		SedanSteerWheelComp = AttachSedanPart(TEXT("GermanSedan_SteerWheel"), TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_SteerWheel.SM_GermanSedan_SteerWheel"), false, true);
		if (SedanSteerWheelComp) { SedanSteerWheelComp->SetRelativeLocation(FVector(21.0f, -38.0f, 102.0f)); }
		SedanDashGlowComp = AttachSedanPart(TEXT("GermanSedan_DashGlow"), TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_DashGlow.SM_GermanSedan_DashGlow"), false, true);
		SedanBrakeGlowComp = AttachSedanPart(TEXT("GermanSedan_BrakeGlow"), TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_BrakeGlow.SM_GermanSedan_BrakeGlow"), false, false);
		SedanGlassComp = AttachSedanPart(TEXT("GermanSedan_Glass"), TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_Glass.SM_GermanSedan_Glass"), false, true);
		SedanTrimComp = AttachSedanPart(TEXT("GermanSedan_Trim"), TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_Trim.SM_GermanSedan_Trim"), false, true);
		WiperLComp = AttachSedanPart(TEXT("CockpitWiper_L"), TEXT("/Game/Yaletown/Vehicle/SM_Garage_Wiper_Blade.SM_Garage_Wiper_Blade"), false, true);
		WiperRComp = AttachSedanPart(TEXT("CockpitWiper_R"), TEXT("/Game/Yaletown/Vehicle/SM_Garage_Wiper_Blade.SM_Garage_Wiper_Blade"), false, true);
		if (WiperLComp) WiperLComp->SetRelativeLocation(FVector(92.0f, -44.0f, 96.0f));
		if (WiperRComp) WiperRComp->SetRelativeLocation(FVector(92.0f, 12.0f, 96.0f));
		SedanHeadLightComp = AttachSedanPart(TEXT("GermanSedan_HeadLights"), TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_HeadLights.SM_GermanSedan_HeadLights"), false, bHeadlightsOn);
		AttachSedanPart(TEXT("GermanSedan_TailLights"), TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_TailLights.SM_GermanSedan_TailLights"), false, true);
		SedanBrakeLightComp = AttachSedanPart(TEXT("GermanSedan_BrakeLights"), TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_BrakeLights.SM_GermanSedan_BrakeLights"), false, false);
		SedanReverseLightComp = AttachSedanPart(TEXT("GermanSedan_ReverseLights"), TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_ReverseLights.SM_GermanSedan_ReverseLights"), false, false);
		SedanTurnLComp = AttachSedanPart(TEXT("GermanSedan_TurnL"), TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_TurnL.SM_GermanSedan_TurnL"), false, false);
		SedanTurnRComp = AttachSedanPart(TEXT("GermanSedan_TurnR"), TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_TurnR.SM_GermanSedan_TurnR"), false, false);
	}

	// 2. Attach dual non-clipping warm Xenon low-beam SpotLights at front sedan lens plane
	auto MakeBeam = [&](const TCHAR* Name, float SideY) -> USpotLightComponent*
	{
		USpotLightComponent* Beam = NewObject<USpotLightComponent>(PlayerPawn, Name);
		Beam->RegisterComponent();
		Beam->AttachToComponent(AttachParent, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
		Beam->SetRelativeLocation(FVector(235.0f, SideY, 67.0f));
		Beam->SetRelativeRotation(FRotator(-8.5f, 0.0f, 0.0f));
		Beam->bUseInverseSquaredFalloff = false;
		Beam->SetLightFalloffExponent(3.2f);
		Beam->SetIntensityUnits(ELightUnits::Unitless);
		Beam->SetIntensity(5.8f);
		Beam->SetAttenuationRadius(4800.0f);
		Beam->SetInnerConeAngle(18.0f);
		Beam->SetOuterConeAngle(48.0f);
		Beam->SetLightColor(FLinearColor(1.0f, 0.96f, 0.88f));
		Beam->SetCastShadows(false);
		Beam->SetVisibility(bHeadlightsOn);
		return Beam;
	};
	PlayerHeadlightL = MakeBeam(TEXT("YaletownHeadlightL"), -68.0f);
	PlayerHeadlightR = MakeBeam(TEXT("YaletownHeadlightR"), 68.0f);

	// 3. Locate & configure BackSpringArm (Forza chase) and FrontSpringArm (Hood/Cockpit)
	PlayerChaseArm = nullptr;
	PlayerFrontArm = nullptr;
	BackCamera = nullptr;
	FrontCamera = nullptr;

	TArray<USpringArmComponent*> Arms;
	PlayerPawn->GetComponents<USpringArmComponent>(Arms);
	for (USpringArmComponent* Arm : Arms)
	{
		if (!Arm) continue;
		const FString ArmName = Arm->GetName();
		if (!PlayerChaseArm && ArmName.Contains(TEXT("Back")))
		{
			PlayerChaseArm = Arm;
		}
		else if (!PlayerFrontArm && ArmName.Contains(TEXT("Front")))
		{
			PlayerFrontArm = Arm;
		}
	}

	if (PlayerChaseArm)
	{
		PlayerChaseArm->TargetArmLength = 540.0f;
		PlayerChaseArm->SocketOffset = FVector(0.0f, 0.0f, 96.0f);
		PlayerChaseArm->bEnableCameraLag = true;
		PlayerChaseArm->CameraLagSpeed = 9.5f;
		PlayerChaseArm->bEnableCameraRotationLag = true;
		PlayerChaseArm->CameraRotationLagSpeed = 6.5f;
		PlayerChaseArm->bDoCollisionTest = true;
		PlayerChaseArm->ProbeSize = 14.0f;
		PlayerChaseArm->SetRelativeRotation(FRotator(CamPitchOffset, CamYawOffset, 0.0f));
	}

	if (!PlayerFrontArm)
	{
		PlayerFrontArm = NewObject<USpringArmComponent>(PlayerPawn, TEXT("YaletownFrontSpringArm"));
		PlayerFrontArm->RegisterComponent();
		PlayerFrontArm->AttachToComponent(AttachParent, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	}
	if (PlayerFrontArm)
	{
		PlayerFrontArm->TargetArmLength = 0.0f;
		PlayerFrontArm->SocketOffset = FVector::ZeroVector;
		PlayerFrontArm->bDoCollisionTest = false;
		PlayerFrontArm->bEnableCameraLag = false;
		PlayerFrontArm->bEnableCameraRotationLag = true;
		PlayerFrontArm->CameraRotationLagSpeed = 18.0f;
	}

	TArray<UCameraComponent*> Cameras;
	PlayerPawn->GetComponents<UCameraComponent>(Cameras);
	for (UCameraComponent* Cam : Cameras)
	{
		if (!Cam) continue;
		const FString CamName = Cam->GetName();
		const USceneComponent* ParentComp = Cam->GetAttachParent();
		if (!BackCamera && (ParentComp == PlayerChaseArm || CamName.Contains(TEXT("Back"))))
		{
			BackCamera = Cam;
		}
		else if (!FrontCamera && (ParentComp == PlayerFrontArm || CamName.Contains(TEXT("Front"))))
		{
			FrontCamera = Cam;
		}
	}

	if (!FrontCamera && PlayerFrontArm)
	{
		FrontCamera = NewObject<UCameraComponent>(PlayerPawn, TEXT("YaletownFrontCamera"));
		FrontCamera->RegisterComponent();
		FrontCamera->AttachToComponent(PlayerFrontArm, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
		FrontCamera->SetActive(false);
	}
	if (FrontCamera)
	{
		FrontCamera->SetRelativeLocation(FVector::ZeroVector);
		FrontCamera->SetRelativeRotation(FRotator::ZeroRotator);
	}

	ConfiguredPawn = PlayerPawn;
	bIsCityTestRun = FParse::Param(FCommandLine::Get(), TEXT("CityTest"));
	bSteeringTest = FApp::IsUnattended() && FParse::Param(FCommandLine::Get(), TEXT("SteeringTest"));
	bSlideTest = FApp::IsUnattended() && FParse::Param(FCommandLine::Get(), TEXT("SlideTest"));
	SlideStage = -1;
	SlideTime = 0.f;
	int32 CliMode = 0;
	if (FParse::Value(FCommandLine::Get(), TEXT("Handling="), CliMode)) HandlingMode = FMath::Clamp(CliMode, 0, 3);
	bSteeringTrace = bSteeringTest || FParse::Param(FCommandLine::Get(), TEXT("SteeringTrace"));
	SteeringTestTime = 0.f;
	SteeringTestStage = -1;
	StockSteerRise = StockSteerFall = 0.f;
	bHasInitialGear = false;
	bGearShifted = false;
	GearShiftCooldown = 0.0f;
	PrevVerticalVel = PlayerPawn->GetVelocity().Z;
	PrevFwdSpeedCmS = 0.0f;
	SmoothedLongAccel = 0.0f;
	CamDriftLead = 0.0f;
	CamArmOffset = 0.0f;
	CamRollLean = 0.0f;
	CamPullDistance = 540.0f;
	CamObstacleLift = 0.0f;
	ImpactDriftCooldown = 0.0f;
	PrevDriftSpeedCmS = 0.0f;
	LastAppliedRainGrip = -1.0f;
	int32 CliVeh = 0;
	const bool bCliVeh = FParse::Value(FCommandLine::Get(), TEXT("Vehicle="), CliVeh);
	if (bCliVeh && CliVeh >= 0 && CliVeh <= 2)
	{
		LookIndex = VehicleModelIndex = CliVeh;
		ApplyVehicleModel();
	}
	else if (bCliVeh && CliVeh >= kFirstDuetHero && CliVeh < kNumLooks && UseStreetRules(GetWorld()))
	{
		LookIndex = HasLook(CliVeh) ? CliVeh : DuetHero(CliVeh).Drive;
		VehicleModelIndex = DuetHero(CliVeh).Drive;
		ApplyVehicleModel();
	}
	else if (LookIndex >= kFirstDuetHero)
	{
		ApplyVehicleModel(); // a new pawn starts with the sedan's parts
	}
	int32 CliCamera = 0;
	const bool bCliCamera = FParse::Value(FCommandLine::Get(), TEXT("CamMode="), CliCamera); // 0 chase, 1 hood, 2 driver's seat, for pictures
	if (bCliCamera) CameraMode = FMath::Clamp(CliCamera, 0, 2);
	ApplyHandlingMode(PlayerPawn);
	ApplyCameraMode(bCliCamera);
	if (AActor* Manager = GetOwner()) Manager->AddTickPrerequisiteActor(PlayerPawn); // so our damping below is the last word

	UE_LOG(LogTemp, Log, TEXT("YaletownVehicleRigComponent: Configured 4-door German Sports Sedan, tuned Chaos dynamics, Xenon beams & Forza chase camera"));
}

void UYaletownVehicleRigComponent::SetRainIntensity(float InRain)
{
	RainIntensity = FMath::Clamp(InRain, 0.0f, 1.0f);
	if (FMath::Abs(RainIntensity - LastAppliedRainGrip) > 0.12f)
	{
		if (APawn* P = ConfiguredPawn.Get())
		{
			ApplyHandlingMode(P);
		}
	}
}

void UYaletownVehicleRigComponent::TickRig(float DeltaTime, APlayerController* PC, APawn* PlayerPawn, bool bAutoLoopActive, float AutoSteer)
{
	if (!PlayerPawn)
	{
		return;
	}
	if (ConfiguredPawn.Get() != PlayerPawn)
	{
		SetupForPawn(PlayerPawn);
	}

	const float ClampedDt = FMath::Clamp(DeltaTime, 0.0f, 0.05f);
	UpdateTelemetryAndLights(ClampedDt, PC, PlayerPawn, bAutoLoopActive, AutoSteer);
	UpdateDrivingDynamics(ClampedDt, PC, PlayerPawn, bAutoLoopActive);
	UpdateCameraOrbit(ClampedDt, PC, PlayerPawn);
	const float TargetFovBoost = FMath::Clamp((SpeedKmh - 12.0f) / 115.0f, 0.0f, 1.0f) * 9.5f
		+ FMath::Clamp(SmoothedLongAccel / 900.0f, -0.35f, 0.65f) * 2.2f;
	SpeedFovBoost = FMath::FInterpTo(SpeedFovBoost, TargetFovBoost, ClampedDt, 4.8f);
	if (BackCamera) BackCamera->SetFieldOfView(90.f + ViewOffset + SpeedFovBoost);
	if (FrontCamera) FrontCamera->SetFieldOfView((CameraMode == 2 ? 88.f : 92.f) + ViewOffset + SpeedFovBoost * 0.35f);
	UpdateCameraJolt(ClampedDt);
	UpdateRumble(ClampedDt, PC, PlayerPawn->GetVelocity());
}

void UYaletownVehicleRigComponent::AddCameraJolt(float LostKmh, const FVector& LocalDir)
{
	const float Amp = FMath::Clamp((LostKmh - 2.0f) / 14.0f, 0.0f, 3.2f); // degrees
	if (Amp <= JoltAmp * FMath::Exp(-6.5f * JoltTime)) return;
	JoltAmp = Amp; JoltTime = 0.0f; JoltDir = LocalDir;
}

void UYaletownVehicleRigComponent::UpdateCameraJolt(float DeltaTime)
{
	UCameraComponent* Cams[2] = { BackCamera, FrontCamera };
	if (JoltAmp <= 0.0f) return;
	if (!bJolting)
	{
		bJolting = true;
		for (int32 i = 0; i < 2; ++i) if (Cams[i]) JoltBase[i] = Cams[i]->GetRelativeRotation();
	}
	JoltTime += DeltaTime;
	const float Now = JoltAmp * FMath::Exp(-6.5f * JoltTime);
	const bool bEnd = Now < 0.02f;
	const float Main = FMath::Cos(JoltTime * 44.0f), Rough = FMath::Sin(JoltTime * 71.0f);
	const FRotator Off = bEnd ? FRotator::ZeroRotator : FRotator(-Now * Main * FMath::Abs(JoltDir.X), Now * 0.6f * Main * JoltDir.Y, Now * (0.8f * Main * JoltDir.Y + 0.35f * Rough));
	for (int32 i = 0; i < 2; ++i) if (Cams[i]) Cams[i]->SetRelativeRotation(JoltBase[i] + Off);
	if (bEnd) { bJolting = false; JoltAmp = 0.0f; }
}

void UYaletownVehicleRigComponent::ToggleHeadlights()
{
	bHeadlightsOn = !bHeadlightsOn;
	if (IsValid(PlayerHeadlightL))
	{
		PlayerHeadlightL->SetVisibility(bHeadlightsOn);
	}
	if (IsValid(PlayerHeadlightR))
	{
		PlayerHeadlightR->SetVisibility(bHeadlightsOn);
	}
	if (IsValid(SedanHeadLightComp))
	{
		SedanHeadLightComp->SetVisibility(bHeadlightsOn);
	}
}

const TCHAR* UYaletownVehicleRigComponent::GetHandlingModeName() const
{
	static const TCHAR* Modes[] = { TEXT("TOURING"), TEXT("SPORT"), TEXT("DRIFT"), TEXT("MUSCLE") };
	return Modes[FMath::Clamp(HandlingMode, 0, 3)];
}

int32 UYaletownVehicleRigComponent::GetActiveMode() const
{
	const bool bAutomated = bAutoHandling || (FApp::IsUnattended() && !bSlideTest);
	return (HandlingMode == 3 && bAutomated) ? 1 : HandlingMode;
}

void UYaletownVehicleRigComponent::ApplyHandlingMode(APawn* PlayerPawn)
{
	if (!PlayerPawn) return;
	UChaosWheeledVehicleMovementComponent* VMC = PlayerPawn->FindComponentByClass<UChaosWheeledVehicleMovementComponent>();
	if (!VMC) return;

	LastAppliedRainGrip = RainIntensity;
	const int32 M = GetActiveMode();
	AppliedRearScale = 1.f;
	if (M != 3)
	{
		BodyLean = BodyLeanRate = FVector2D::ZeroVector;
		if (bUsingHeroGlbRig && IsValid(SedanBodyComp)) SetBodyRotation(FRotator::ZeroRotator);
	}

	// During deterministic automated CityTest, preserve the baseline Chaos tire/torque spec cleanly
	if (bIsCityTestRun)
	{
		for (int32 wi = 0; wi < VMC->GetNumWheels(); ++wi)
		{
			VMC->SetWheelFrictionMultiplier(wi, 3.00f);
		}
		return;
	}

	// Rain-aware surface grip: dry Dusk/Morning feels extra sticky (1.07x), heavy Rainy Night feels lively & slick (0.94x)
	const float RainFactor = FMath::Lerp(1.07f, 0.94f, FMath::Clamp(RainIntensity, 0.0f, 1.0f));

	// Per-vehicle drivetrain & chassis identity:
	//   0 = German Sports Sedan (Rear-biased Sport AWD, balanced & planted)
	//   1 = JDM Twin-Turbo Coupe (Pure RWD, lighter/sharper steer, eager tail rotation)
	//   2 = PNW Electric Touring SUV (Heavy Dual-Motor AWD, instant low-end punch, high wet grip)
	const int32 V = FMath::Clamp(VehicleModelIndex, 0, 2);
	const float VehGripScale = (V == 2) ? 1.12f : (V == 1 ? 0.95f : 1.00f);
	const float VehTorque    = (V == 2) ? 880.0f : (V == 1 ? 820.0f : 760.0f);
	const float VehDrag      = (V == 2) ? 0.34f  : (V == 1 ? 0.26f  : 0.28f);
	const float VehDownforce = (V == 2) ? 0.38f  : (V == 1 ? 0.58f  : 0.46f);
	const float DiffSplit    = (V == 1) ? 1.00f  : (V == 2 ? 0.54f  : 0.72f);

	VMC->SetMaxEngineTorque(VehTorque);
	VMC->SetDragCoefficient(VehDrag);
	VMC->SetDownforceCoefficient(VehDownforce);
	VMC->SetDifferentialFrontRearSplit(DiffSplit);

	if (M == 3)
	{
		// Big V8 character. Sedan and coupe drive the rear axle only. The SUV keeps some front drive.
		const FMuscleTune& T = Muscle();
		const float Wet = FMath::Lerp(1.0f, 0.86f, FMath::Clamp(RainIntensity, 0.0f, 1.0f));
		VMC->SetMaxEngineTorque(MuscleEngineTorque(V));
		AppliedPunch = AppliedFrontScale = 1.f;
		VMC->SetDragCoefficient(V == 2 ? 0.36f : 0.30f);
		VMC->SetDownforceCoefficient(0.30f);
		VMC->SetDifferentialFrontRearSplit(V == 2 ? 0.80f : 1.0f);
		for (int32 wi = 0; wi < VMC->GetNumWheels(); ++wi)
		{
			const bool bFront = (wi < 2);
			const float CarGrip = bFront ? MuscleCar(V).Front : MuscleCar(V).Rear;
			VMC->SetWheelFrictionMultiplier(wi, (bFront ? T.FrontGrip : T.RearGrip) * CarGrip * Wet);
			VMC->SetAffectedByEngine(wi, V == 2 || !bFront);
			VMC->SetTractionControlEnabled(wi, false);
			VMC->SetABSEnabled(wi, true);
			VMC->SetAffectedByBrake(wi, true);
			VMC->SetWheelMaxBrakeTorque(wi, (bFront ? 3600.0f : 1900.0f) * MuscleCar(V).Brakes);
			VMC->SetAffectedByHandbrake(wi, !bFront);
			VMC->SetWheelHandbrakeTorque(wi, bFront ? 0.0f : 5200.0f);
		}
		return;
	}

	// Mode-tuned tire friction, progressive slip graph, ABS & Traction Control
	const float BaseFrontGrip = (M == 0) ? 3.60f : (M == 2 ? 3.40f : 3.25f);
	const float BaseRearGrip  = (M == 0) ? 3.70f : (M == 2 ? 1.78f : 3.08f);
	const float FrontSlip     = (M == 0) ? 1.14f : (M == 2 ? 1.08f : 1.04f);
	const float RearSlip      = (M == 0) ? 1.16f : (M == 2 ? 0.84f : (V == 1 ? 0.92f : 1.00f));
	const bool bUseTC         = (M == 0);

	for (int32 wi = 0; wi < VMC->GetNumWheels(); ++wi)
	{
		const bool bFront = (wi < 2);
		const float Friction = (bFront ? BaseFrontGrip : BaseRearGrip) * VehGripScale * RainFactor;
		VMC->SetWheelFrictionMultiplier(wi, Friction);
		VMC->SetWheelSlipGraphMultiplier(wi, bFront ? FrontSlip : RearSlip);
		// True drivetrain layout: JDM Coupe is pure RWD (rear wheels driven); Sedan & EV SUV are AWD
		VMC->SetAffectedByEngine(wi, (V == 1) ? !bFront : true);
		VMC->SetTractionControlEnabled(wi, bUseTC);
		// ABS on front wheels (and rear in Touring/Sport) prevents front lockup so trail-braking stays razor sharp
		VMC->SetABSEnabled(wi, bFront || M != 2);
		// Progressive 64/36 front-biased foot brake; handbrake strictly rear wheels for crisp drift initiation
		VMC->SetAffectedByBrake(wi, true);
		VMC->SetWheelMaxBrakeTorque(wi, bFront ? 3900.0f : 2250.0f);
		VMC->SetAffectedByHandbrake(wi, !bFront);
		VMC->SetWheelHandbrakeTorque(wi, bFront ? 0.0f : (M == 2 ? 5600.0f : 4400.0f));
	}
}

void UYaletownVehicleRigComponent::UpdateDrivingDynamics(float DeltaTime, APlayerController* PC, APawn* PlayerPawn, bool bAutoLoopActive)
{
	if (!PlayerPawn || DeltaTime <= 0.0f || bIsCityTestRun)
	{
		return;
	}
	UChaosWheeledVehicleMovementComponent* VMC = PlayerPawn->FindComponentByClass<UChaosWheeledVehicleMovementComponent>();
	if (!VMC)
	{
		return;
	}

	const int32 V = FMath::Clamp(VehicleModelIndex, 0, 2);

	if (bAutoHandling != bAutoLoopActive)
	{
		bAutoHandling = bAutoLoopActive;
		ApplyHandlingMode(PlayerPawn);
	}
	if (bSlideTest) UpdateSlideTest(DeltaTime, VMC, PlayerPawn);

	// Save the actual pawn rates so switching to F8 restores its authored response.
	if (StockSteerRise == 0.f && StockSteerFall == 0.f)
	{
		StockSteerRise = VMC->SteeringInputRate.RiseRate;
		StockSteerFall = VMC->SteeringInputRate.FallRate;
		UE_LOG(LogTemp, Display, TEXT("Stock steering rise=%.2f fall=%.2f curve=%d"),
			StockSteerRise, StockSteerFall, int32(VMC->SteeringInputRate.InputCurveFunction));
	}
	// Opt-in stationary A/B sweep. Each pair runs the same input on the original and new settings.
	if (bSteeringTest && !bAutoLoopActive)
	{
		const int32 Stage = FMath::FloorToInt(SteeringTestTime / 2.f);
		const float T = SteeringTestTime - 2.f * Stage;
		if (Stage != SteeringTestStage && Stage < 6)
		{
			SteeringTestStage = Stage;
			HandlingMode = Stage / 2;
			ApplyHandlingMode(PlayerPawn);
		}
		VMC->SetSteeringInput(Stage >= 6 || T < 0.3f || T >= 1.55f ? 0.f : (T < 0.9f ? 1.f : -1.f));
		SteeringTestTime += DeltaTime;
	}
	const int32 M = GetActiveMode();
	const bool bManual = !bAutoLoopActive && (!FApp::IsUnattended() || bSlideTest || (bSteeringTest && SteeringTestStage % 2 == 1));
	// Keep the pawn's analog response curve. Unwind much faster than we build lock,
	// including when a keyboard input jumps straight from full left to full right.
	const float Fast = FMath::Clamp((SpeedKmh - 35.f) / 65.f, 0.f, 1.f);
	const float Rise = M == 3 ? 4.6f : M == 0 ? 4.4f : (M == 1 ? 5.0f : 5.5f);
	VMC->SteeringInputRate.RiseRate = bManual ? FMath::Max(StockSteerRise, Rise - Fast * 1.2f) : StockSteerRise;
	VMC->SteeringInputRate.FallRate = bManual ? FMath::Max(StockSteerFall, M == 2 ? 12.f : 10.f) : StockSteerFall;
	if (StockThrottleRise == 0.f) StockThrottleRise = VMC->ThrottleInputRate.RiseRate;
	VMC->ThrottleInputRate.RiseRate = bManual && M == 3 ? FMath::Max(StockThrottleRise, 12.f) : StockThrottleRise;
	if (M == 3 && bManual)
	{
		// A key is all or nothing, so feed it in more gently with speed. A stick is already progressive.
		const bool bKeys = bSlideTest || (PC && (PC->IsInputKeyDown(EKeys::A) || PC->IsInputKeyDown(EKeys::D) || PC->IsInputKeyDown(EKeys::Left) || PC->IsInputKeyDown(EKeys::Right)));
		VMC->SteeringInputRate.RiseRate = FMath::Lerp(bKeys ? 4.6f : 6.f, bKeys ? 3.4f : 5.f, MusclePlanted(SpeedKmh)) * MuscleCar(V).Rack;
	}

	// Extra steering lock for city corners tapers out completely by highway speed.
	const float SpeedAlpha = FMath::Clamp((SpeedKmh - 18.0f) / 122.0f, 0.0f, 1.0f);
	float LowSteerDeg  = (M == 2) ? 40.0f : (M == 0 ? 34.0f : 37.0f);
	float HighSteerDeg = (M == 2) ? 26.0f : (M == 0 ? 13.0f : 15.5f);
	if (V == 1) { LowSteerDeg += 2.5f; HighSteerDeg += 2.0f; }
	if (M == 3) { LowSteerDeg = (V == 1) ? 39.5f : 37.0f; HighSteerDeg = (V == 1) ? 13.0f : 12.0f; }
	const float ExtraLock = M == 3 ? 3.f : M == 0 ? 6.f : (M == 1 ? 5.f : 3.f);
	float DynamicSteerDeg = FMath::Lerp(LowSteerDeg, HighSteerDeg, FMath::Pow(SpeedAlpha, M == 3 ? 0.58f : 0.85f))
		+ (bManual ? ExtraLock * (1.f - FMath::SmoothStep(25.f, 85.f, SpeedKmh)) : 0.f);
	if (M == 3 && bManual) DynamicSteerDeg = FMath::Min(DynamicSteerDeg, MuscleLockForSpeed(SpeedKmh, MuscleCar(V).Lock));
	if (M == 3 && bManual && SpeedKmh > 15.f)
	{
		// Countersteering opens up the lock to follow the slide, so a held slide can be balanced at any speed.
		const FVector LocalVel = PlayerPawn->GetActorTransform().InverseTransformVectorNoScale(PlayerPawn->GetVelocity());
		const float Slip = FMath::RadiansToDegrees(FMath::Atan2(LocalVel.Y, FMath::Max(200.f, LocalVel.X)));
		if (Slip * VMC->GetSteeringInput() > 0.f)
		{
			DynamicSteerDeg = FMath::Max(DynamicSteerDeg, FMath::Min(FMath::Abs(Slip) + 4.f, 37.f));
		}
	}
	if (M == 3 && bManual)
	{
		// The pawn's own steering curve also cuts lock with speed (to 40% by 60 mph, its axis is mph). Undo it so the angle above is what the wheels reach.
		const FRichCurve* Curve = VMC->SteeringSetup.SteeringCurve.GetRichCurveConst();
		if (Curve && Curve->GetNumKeys() > 0) DynamicSteerDeg /= FMath::Clamp(Curve->Eval(FMath::Abs(VMC->GetForwardSpeedMPH())), 0.25f, 1.f);
	}
	for (int32 wi = 0; wi < FMath::Min(2, VMC->GetNumWheels()); ++wi)
	{
		VMC->SetWheelMaxSteerAngle(wi, DynamicSteerDeg);
	}

	if (bSteeringTrace && VMC->Wheels.Num() >= 2 && VMC->Wheels[0] && VMC->Wheels[1])
	{
		UE_LOG(LogTemp, Display, TEXT("STEER t=%.3f car=%d mode=%d tuned=%d kmh=%.2f input=%.2f lock=%.2f left=%.2f right=%.2f roll=%.2f brake=%.2f space=%d"),
			bSteeringTest ? SteeringTestTime : GetWorld()->GetTimeSeconds(), V, HandlingMode, int32(bManual), SpeedKmh,
			VMC->GetSteeringInput(), DynamicSteerDeg, VMC->Wheels[0]->GetSteerAngle(), VMC->Wheels[1]->GetSteerAngle(),
			PlayerPawn->GetActorRotation().Roll, VMC->GetBrakeInput(), int32(PC && PC->IsInputKeyDown(EKeys::SpaceBar)));
	}
	// Skip active rigid-body assists during automated benchmark/tour autopilot so telemetry stays pure
	if (bAutoLoopActive || (FApp::IsUnattended() && !bSlideTest))
	{
		return;
	}

	UPrimitiveComponent* BodyPrim = VMC->UpdatedPrimitive;
	if (!BodyPrim || !BodyPrim->IsSimulatingPhysics())
	{
		return;
	}

	const FVector Vel = PlayerPawn->GetVelocity();
	const FVector Fwd = PlayerPawn->GetActorForwardVector();
	const FVector Right = PlayerPawn->GetActorRightVector();
	const FVector Up = PlayerPawn->GetActorUpVector();
	const float FwdSpeed = FVector::DotProduct(Vel, Fwd);
	const float LatSpeed = FVector::DotProduct(Vel, Right);
	const float Speed2D = Vel.Size2D();
	const float RawThr = FMath::Clamp(VMC->GetThrottleInput(), 0.0f, 1.0f);
	const float RawBrk = FMath::Clamp(VMC->GetBrakeInput(), 0.0f, 1.0f);
	const float RawSteer = FMath::Clamp(VMC->GetSteeringInput(), -1.0f, 1.0f);
	const bool bHandbrake = VMC->GetHandbrakeInput() || (PC && PC->IsInputKeyDown(EKeys::SpaceBar));
	const bool bGrounded = (Up.Z > 0.65f) && (FMath::Abs(Vel.Z) < 420.0f);

	if (!bGrounded)
	{
		return;
	}

	if (M == 3)
	{
		UpdateMuscleDynamics(DeltaTime, VMC, PlayerPawn, bHandbrake);
		return;
	}

	// 2. Progressive Aero Downforce above 45 km/h (keeps tires glued across 11% Yaletown crests & Lions Gate / Burrard bridges!)
	if (SpeedKmh > 45.0f)
	{
		const float SpeedNorm = FMath::Clamp((SpeedKmh - 45.0f) / 145.0f, 0.0f, 1.35f);
		const float DownAccel = (V == 1 ? 540.0f : (V == 0 ? 440.0f : 360.0f)) * SpeedNorm * SpeedNorm;
		BodyPrim->AddForce(-Up * DownAccel, NAME_None, true);
	}

	// 3. Active Anti-Roll & Pitch Damping Torque (eliminates floaty Chaos body wobble while preserving natural lean & dive!)
	const FVector AngVelRad = BodyPrim->GetPhysicsAngularVelocityInRadians();
	const float RollRate  = FVector::DotProduct(AngVelRad, Fwd);
	const float PitchRate = FVector::DotProduct(AngVelRad, Right);
	const float YawRate   = FVector::DotProduct(AngVelRad, Up);

	const float AntiRollK  = (V == 2) ? FMath::Lerp(4.2f, 6.2f, Fast) : 5.4f;
	const float AntiPitchK = (V == 2) ? 3.6f : 4.6f;
	const FVector StabilizeTorque = (-Fwd * (RollRate * AntiRollK)) + (-Right * (PitchRate * AntiPitchK));
	BodyPrim->AddTorqueInRadians(StabilizeTorque, NAME_None, true);

	// 4. Smart Yaw Stability (Touring/Sport ESC) & Forza-Style Drift Catch Controller (Drift Mode!)
	if (SpeedKmh > 18.0f && FwdSpeed > 180.0f)
	{
		// Positive slip means velocity points right of the nose. Positive yaw
		// rotates the nose right, closing that gap. Opposite sign amplifies a slide.
		const float SignedSlipRad = FMath::Atan2(LatSpeed, FMath::Max(200.0f, FwdSpeed));
		const float SignedSlipDeg = FMath::RadiansToDegrees(SignedSlipRad);
		const float AbsSlipDeg = FMath::Abs(SignedSlipDeg);

		if (M == 0)
		{
			// TOURING: Confidence-inspiring wet-road ESC damping unwanted yaw & lateral slide
			const float YawDamp = -YawRate * 2.4f + SignedSlipRad * 3.2f;
			BodyPrim->AddTorqueInRadians(Up * FMath::Clamp(YawDamp, -5.0f, 5.0f), NAME_None, true);
		}
		else if (M == 1)
		{
			// SPORT: Allows playful 8-18 deg tail rotation, gently catches spinouts past 20 deg!
			float SportYawCorr = -YawRate * 0.95f;
			if (AbsSlipDeg > 18.0f && !bHandbrake)
			{
				const float Excess = FMath::Sign(SignedSlipRad) * FMath::DegreesToRadians(AbsSlipDeg - 18.0f);
				SportYawCorr += Excess * 4.5f;
			}
			// Crisp turn-in bite when steering into a corner cleanly
			if (FMath::Abs(RawSteer) > 0.15f && AbsSlipDeg < 14.0f)
			{
				SportYawCorr += RawSteer * FMath::Clamp(SpeedKmh / 65.0f, 0.35f, 1.0f) * 0.72f;
			}
			BodyPrim->AddTorqueInRadians(Up * FMath::Clamp(SportYawCorr, -5.5f, 5.5f), NAME_None, true);
		}
		else
		{
			// DRIFT MODE: Forza-style active drift-angle holder!
			// Initiating with steer + throttle or handbrake kicks the tail out smoothly; once sliding,
			// catches over-rotation past 36-42 deg and adds forward drive to carry buttery long powerslides!
			float DriftYawTorque = 0.0f;
			if (bHandbrake && FMath::Abs(RawSteer) > 0.12f)
			{
				DriftYawTorque += RawSteer * 3.4f;
			}
			else if (RawThr > 0.25f && FMath::Abs(RawSteer) > 0.15f && AbsSlipDeg < 26.0f)
			{
				// Easy progressive kick-out under throttle
				DriftYawTorque += RawSteer * (1.25f + 0.65f * RawThr);
			}
			// Active drift angle stabilizer: smoothly damps spinouts past 36 deg so drifts feel heroic & controllable
			if (AbsSlipDeg > 34.0f)
			{
				const float OverRad = FMath::Sign(SignedSlipRad) * FMath::DegreesToRadians(AbsSlipDeg - 34.0f);
				DriftYawTorque += OverRad * 6.2f - YawRate * 2.2f;
			}
			else
			{
				DriftYawTorque -= YawRate * 0.85f;
			}
			BodyPrim->AddTorqueInRadians(Up * FMath::Clamp(DriftYawTorque, -6.5f, 6.5f), NAME_None, true);

			// Forward slide momentum boost so holding a 15-40 deg drift carries smooth speed through corners
			if (AbsSlipDeg > 12.0f && AbsSlipDeg < 48.0f && RawThr > 0.35f && SpeedKmh < 135.0f)
			{
				const float SlideBoost = 240.0f * RawThr * FMath::Clamp((AbsSlipDeg - 10.0f) / 22.0f, 0.0f, 1.0f);
				BodyPrim->AddForce(Fwd * SlideBoost, NAME_None, true);
			}
		}
	}

	// 5. Distinct Per-Vehicle Powerband & Braking Character (manual driving only)
	if (RawThr > 0.15f && FwdSpeed > -50.0f && !bHandbrake)
	{
		float ExtraFwdAccel = 0.0f;
		if (V == 2 && SpeedKmh < 85.0f)
		{
			// PNW Electric Touring SUV: instant off-the-line dual-motor electric torque punch!
			ExtraFwdAccel = 290.0f * RawThr * (1.0f - SpeedKmh / 95.0f);
		}
		else if (V == 1 && SmoothedRpm > 3500.0f && SpeedKmh < 210.0f)
		{
			// JDM Twin-Turbo Coupe: exhilarating mid-to-top-end turbo spool surge!
			const float Boost = FMath::Clamp((SmoothedRpm - 3500.0f) / 2800.0f, 0.0f, 1.0f);
			ExtraFwdAccel = 260.0f * RawThr * Boost;
		}
		else if (V == 0 && SpeedKmh < 195.0f)
		{
			// German Sports Sedan: refined linear midrange autobahn pull!
			ExtraFwdAccel = 145.0f * RawThr;
		}
		if (ExtraFwdAccel > 1.0f)
		{
			BodyPrim->AddForce(Fwd * ExtraFwdAccel, NAME_None, true);
		}
	}
	else if (V == 2 && RawThr < 0.05f && RawBrk < 0.05f && FwdSpeed > 220.0f)
	{
		// Subtle EV one-pedal regenerative deceleration feel when coasting in the PNW Electric SUV
		BodyPrim->AddForce(-Fwd * 95.0f, NAME_None, true);
	}

	// Crisp progressive high-bite braking assist (shortens stopping distance into Yaletown/Granville lights without lockup)
	if (RawBrk > 0.12f && FwdSpeed > 140.0f)
	{
		BodyPrim->AddForce(-Fwd * (240.0f * RawBrk), NAME_None, true);
	}
}

void UYaletownVehicleRigComponent::UpdateMuscleDynamics(float DeltaTime, UChaosWheeledVehicleMovementComponent* VMC, APawn* PlayerPawn, bool bHandbrake)
{
	const FMuscleTune& T = Muscle();
	const FMuscleCar& Car = MuscleCar(VehicleModelIndex);
	UPrimitiveComponent* Body = VMC->UpdatedPrimitive;
	const int32 V = FMath::Clamp(VehicleModelIndex, 0, 2);
	const FVector Fwd = PlayerPawn->GetActorForwardVector();
	const FVector Right = PlayerPawn->GetActorRightVector();
	const FVector Up = PlayerPawn->GetActorUpVector();
	const FVector Vel = PlayerPawn->GetVelocity();
	const float FwdSpeed = FVector::DotProduct(Vel, Fwd);
	const float SlipRad = FMath::Atan2(FVector::DotProduct(Vel, Right), FMath::Max(200.f, FwdSpeed));
	const float AbsSlip = FMath::Abs(FMath::RadiansToDegrees(SlipRad));
	const float Thr = FMath::Clamp(VMC->GetThrottleInput(), 0.f, 1.f);
	const float Steer = FMath::Clamp(VMC->GetSteeringInput(), -1.f, 1.f);
	const float Brk = FMath::Clamp(VMC->GetBrakeInput(), 0.f, 1.f);

	// 1. Power oversteer. Stamping on the throttle mid-corner spins up the rear tyres and they give up
	// sideways grip. Easing the throttle in keeps them hooked up. Lifting off lets them bite again.
	const float ThrRate = (Thr - LastMuscleThrottle) / DeltaTime;
	LastMuscleThrottle = Thr;
	ThrottleStab = FMath::Clamp(ThrottleStab + FMath::Max(0.f, ThrRate) * DeltaTime - DeltaTime * 1.4f, 0.f, 1.f);
	const float Planted = MusclePlanted(SpeedKmh) * T.Plant;
	const float Sliding = FMath::SmoothStep(8.f, 18.f, AbsSlip);
	const float Turning = FMath::Max(FMath::SmoothStep(0.25f, 0.85f, FMath::Abs(Steer)), Sliding);
	// Stamping on it, or already sliding, breaks the tyres loose. Holding a steady throttle into a bend mostly grips,
	// which matters on a keyboard where the throttle is always all or nothing.
	// A slide only feeds itself once the driver has asked for it with a stab of throttle or the handbrake.
	if (bHandbrake || (ThrottleStab > 0.35f && (FMath::Abs(Steer) > 0.4f || Sliding > 0.3f))) bSlideArmed = true;
	else if (AbsSlip < 5.f && ThrottleStab < 0.05f) bSlideArmed = false;
	const float Intent = FMath::Clamp(0.15f + 0.95f * ThrottleStab + (bSlideArmed ? 0.65f * Sliding : 0.f), 0.f, 1.f);
	const float Target = (VMC->GetCurrentGear() > 0) ? FMath::Pow(Thr, 1.8f) * Intent * Turning * FMath::Lerp(1.f, 0.08f, Planted) : 0.f;
	PowerBreak = FMath::FInterpTo(PowerBreak, Target, DeltaTime, Target > PowerBreak ? 4.5f : 3.6f);
	// A locked or spinning tyre has little sideways hold. Chaos keeps nearly all of it, so take it away here.
	HandBreak = FMath::FInterpTo(HandBreak, bHandbrake && SpeedKmh > 6.f ? 1.f : 0.f, DeltaTime, bHandbrake ? 14.f : 4.5f);
	// Pulling away straight, weight sits on the rear tyres and they bite. Steering or sliding gives that up.
	const float Straight = (1.f - FMath::SmoothStep(0.10f, 0.45f, FMath::Abs(Steer))) * (1.f - Sliding);
	const float Bite = T.Launch * Car.Bite * Thr * Straight * (1.f - 0.6f * FMath::SmoothStep(70.f, 140.f, SpeedKmh));
	LaunchBite = FMath::FInterpTo(LaunchBite, Bite, DeltaTime, Bite > LaunchBite ? 20.f : 6.f);
	// Weight transfer. Braking or lifting loads the nose, which then turns in harder while the tail goes light.
	// Power does the reverse. Fast cars move less of it so hard braking stays straight.
	const float LongG = FMath::Clamp(FVector::DotProduct(LeanAccel, Fwd) / 980.f, -0.8f, 0.8f);
	const float Shift = Car.Transfer * LongG * (1.f - 0.55f * Planted);
	if (FMath::Abs(1.f - Shift - AppliedFrontScale) > 0.004f)
	{
		AppliedFrontScale = 1.f - Shift;
		const float Wet = FMath::Lerp(1.0f, 0.86f, FMath::Clamp(LastAppliedRainGrip, 0.0f, 1.0f));
		for (int32 wi = 0; wi < FMath::Min(2, VMC->GetNumWheels()); ++wi)
		{
			VMC->SetWheelFrictionMultiplier(wi, T.FrontGrip * Car.Front * Wet * AppliedFrontScale);
		}
	}
	// Tyres already spinning cannot use the extra load, so a power slide keeps its freedom.
	const float RearShift = Shift > 0.f ? Shift * (1.f - PowerBreak) : Shift;
	const float RearScale = (1.f + 0.20f * Planted + LaunchBite + RearShift)
		* (1.f - FMath::Max(T.PowerLoss * Car.Loose * PowerBreak, T.HandLoss * FMath::Lerp(1.f, 0.85f, Planted) * HandBreak));
	const float Punch = (1.f + T.Punch * Car.Punch * Thr * (1.f - FMath::SmoothStep(1200.f, 4200.f, VMC->GetEngineRotationSpeed())))
		* (1.f - Car.Fade * FMath::SmoothStep(80.f, 170.f, SpeedKmh));
	if (FMath::Abs(Punch - AppliedPunch) > 0.01f)
	{
		AppliedPunch = Punch;
		VMC->SetMaxEngineTorque(MuscleEngineTorque(V) * Punch);
	}
	if (FMath::Abs(RearScale - AppliedRearScale) > 0.004f)
	{
		AppliedRearScale = RearScale;
		const float Wet = FMath::Lerp(1.0f, 0.86f, FMath::Clamp(LastAppliedRainGrip, 0.0f, 1.0f));
		for (int32 wi = 2; wi < VMC->GetNumWheels(); ++wi)
		{
			VMC->SetWheelFrictionMultiplier(wi, T.RearGrip * Car.Rear * Wet * RearScale);
		}
	}

	// The template pawn applies its mid-air angular damping (3.0) every tick, even on the road, which holds
	// the car straight. Keep it for jumps only.
	int32 Contacts = 0;
	for (int32 wi = 0; wi < VMC->GetNumWheels(); ++wi) Contacts += VMC->GetWheelState(wi).bInContact ? 1 : 0;
	Body->SetAngularDamping(Contacts >= 2 ? 0.05f : 3.0f);

	UpdateBodyLean(DeltaTime, Vel, Fwd, Right);

	// 2. Weight. Light damping lets the body lean, squat and dive without wallowing.
	const FVector W = Body->GetPhysicsAngularVelocityInRadians();
	const float YawRate = FVector::DotProduct(W, Up);
	Body->AddTorqueInRadians(-Fwd * FVector::DotProduct(W, Fwd) * 5.0f - Right * FVector::DotProduct(W, Right) * 4.4f, NAME_None, true);
	if (SpeedKmh > 60.f)
	{
		Body->AddForce(-Up * 260.f * FMath::Square(FMath::Clamp((SpeedKmh - 60.f) / 140.f, 0.f, 1.2f)), NAME_None, true);
	}

	if (!bHandbrake && PowerBreak > 0.05f && AbsSlip > 6.f && FwdSpeed > 100.f)
	{
		// Spinning rear tyres still push the car along its nose, which is what carries a slide through a corner.
		const float InSlide = FMath::SmoothStep(6.f, 22.f, AbsSlip) * (1.f - FMath::SmoothStep(50.f, 75.f, AbsSlip));
		Body->AddForce(Fwd * T.Thrust * PowerBreak * InSlide, NAME_None, true);
	}

	// Quicker shifts. The gearbox drops all drive for 0.2 s, so carry most of the pull across the gap.
	if (VMC->GetCurrentGear() == 0 && Thr > 0.5f && !bHandbrake && FwdSpeed > 800.f && AbsSlip < 8.f)
	{
		Body->AddForce(Fwd * ShiftPull * Car.ShiftFill, NAME_None, true);
	}
	else if (VMC->GetCurrentGear() > 0)
	{
		ShiftPull = FMath::FInterpTo(ShiftPull, FMath::Clamp(FVector::DotProduct(LeanAccel, Fwd), 0.f, 1000.f), DeltaTime, 6.f);
	}

	// Each car's own power band: the coupe surges at high revs, the sedan pulls evenly through the middle.
	if (Car.Surge > 0.f && Thr > 0.3f && !bHandbrake && VMC->GetCurrentGear() > 0 && FwdSpeed > 300.f)
	{
		const float Band = V == 1 ? FMath::SmoothStep(4000.f, 5400.f, VMC->GetEngineRotationSpeed()) : FMath::SmoothStep(35.f, 70.f, SpeedKmh);
		Body->AddForce(Fwd * Car.Surge * Thr * Band * (1.f - FMath::SmoothStep(170.f, 230.f, SpeedKmh)) * (1.f - Sliding), NAME_None, true);
	}
	if (Car.Regen > 0.f && Thr < 0.05f && Brk < 0.05f && FwdSpeed > 220.f)
	{
		Body->AddForce(-Fwd * Car.Regen, NAME_None, true);
	}

	if (Car.Stop > 0.f && Brk > 0.1f && FwdSpeed > 200.f)
	{
		Body->AddForce(-Fwd * Car.Stop * Brk, NAME_None, true);
	}

	// 3. Slide control. No torque ever starts a slide. These terms only settle one.
	if (SpeedKmh < 14.f || FwdSpeed < 100.f) return;
	float Yaw = -YawRate * (T.YawDamp + 1.1f * Planted);
	if (!bHandbrake && AbsSlip > 2.f)
	{
		// At speed the car always wants to point where it is going, whatever the pedals are doing.
		Yaw += SlipRad * T.Hold * Planted;
	}
	if (!bHandbrake && Brk > 0.1f && AbsSlip > 4.f)
	{
		// Braking mid-corner tightens the line. Past a few degrees, hold the tail so it cannot come round.
		Yaw += (FMath::Sign(SlipRad) * FMath::DegreesToRadians(AbsSlip - 4.f) * 10.f - YawRate * 0.8f) * Brk;
	}
	if (!bSlideArmed && !bHandbrake && AbsSlip > 6.f)
	{
		// Nobody asked for this slide, so ease the car back in line. Mostly felt in heavy rain.
		Yaw += FMath::Sign(SlipRad) * FMath::DegreesToRadians(AbsSlip - 6.f) * 9.f;
	}
	if (AbsSlip > 3.f && YawRate * SlipRad > 0.f)
	{
		// The tail is coming back into line. Slow it down so it settles straight.
		Yaw -= YawRate * T.Return;
	}
	const bool bCounter = Steer * SlipRad > 0.f && FMath::Abs(Steer) > 0.1f;
	if (!bHandbrake && AbsSlip > 3.f && (bCounter || FMath::Abs(Steer) <= 0.1f))
	{
		// Front tyres self-align with the direction of travel once the wheel is released or countersteered.
		const float Ease = bCounter ? FMath::Lerp(1.f, 0.45f, Thr) : 1.f;
		Yaw += (SlipRad * T.Align - YawRate * 1.1f) * Ease;
	}
	if (!bHandbrake && AbsSlip > T.LimitDeg)
	{
		// Soft limit. Backing off helps a lot. Keeping the throttle pinned can still spin the car.
		Yaw += FMath::Sign(SlipRad) * FMath::DegreesToRadians(AbsSlip - T.LimitDeg) * T.Catch * FMath::Lerp(1.4f, 1.f, Thr) - YawRate * 1.6f;
	}
	Body->AddTorqueInRadians(Up * FMath::Clamp(Yaw, -6.5f, 6.5f), NAME_None, true);
}

// The stock chassis barely moves on its springs, so the visible shell leans, squats and dives on top of it.
void UYaletownVehicleRigComponent::UpdateBodyLean(float DeltaTime, const FVector& Vel, const FVector& Fwd, const FVector& Right)
{
	const FVector Accel = ((Vel - LeanPrevVel) / FMath::Max(DeltaTime, 0.001f)).GetClampedToMaxSize(2200.f);
	LeanPrevVel = Vel;
	LeanAccel = FMath::VInterpTo(LeanAccel, Accel, DeltaTime, 9.f);
	const FMuscleCar& Car = MuscleCar(VehicleModelIndex);
	const float Soft = Car.Lean;
	const bool bShow = CameraMode != 2;
	const float RollTo = bShow ? FMath::Clamp(-FVector::DotProduct(LeanAccel, Right) / 980.f * 2.6f * Soft, -3.4f * Soft, 3.4f * Soft) : 0.f;
	const float PitchTo = bShow ? FMath::Clamp(FVector::DotProduct(LeanAccel, Fwd) / 980.f * 2.3f * Soft, -2.2f * Soft, 1.9f * Soft) : 0.f;
	// Slightly underdamped, so the body takes a set and settles instead of snapping.
	const FVector2D Force = (FVector2D(RollTo, PitchTo) - BodyLean) * Car.Spring - BodyLeanRate * 1.33f * FMath::Sqrt(Car.Spring);
	BodyLeanRate += Force * DeltaTime;
	BodyLean += BodyLeanRate * DeltaTime;
	if (bUsingHeroGlbRig && IsValid(SedanBodyComp)) SetBodyRotation(FRotator(BodyLean.Y, 0.f, BodyLean.X));
}

// Skid-pad check, enabled only with -unattended -SlideTest. Runs scripted inputs with the player's physics.
void UYaletownVehicleRigComponent::UpdateSlideTest(float DeltaTime, UChaosWheeledVehicleMovementComponent* VMC, APawn* PlayerPawn)
{
	struct FStage { const TCHAR* Name; float Kmh; float Length; };
	static const FStage Stages[] = {
		{TEXT("settle"),0,2}, {TEXT("launch"),0,10}, {TEXT("corner"),60,5}, {TEXT("kick"),45,5}, {TEXT("hold"),45,8},
		{TEXT("lift"),45,6}, {TEXT("counter"),45,6}, {TEXT("handbrake"),70,6}, {TEXT("brake"),100,6}, {TEXT("lane"),130,5}, {TEXT("donut"),0,6}, {TEXT("ease"),45,5}, {TEXT("fast"),90,6},
		{TEXT("floored"),50,5}, {TEXT("s100"),100,5}, {TEXT("s130"),130,5}, {TEXT("s160"),160,5}, {TEXT("liftoff"),130,5}, {TEXT("tap"),130,4}, {TEXT("hand100"),100,5},
		{TEXT("brake160"),160,7}, {TEXT("trail"),100,5}, {TEXT("coast"),80,4} };
	// -SlideAt=x,y,z,yaw -SlideStage=n repeats one stage on a real street, for pictures and frame-rate checks.
	static FVector PadPos(0.f, 0.f, 60000.f);
	static FRotator PadRot = FRotator::ZeroRotator;
	static int32 OnlyStage = -1;
	static FString At;
	static const bool bStreet = [] {
		if (!FParse::Value(FCommandLine::Get(), TEXT("SlideAt="), At, false)) return false;
		TArray<FString> N; At.ParseIntoArray(N, TEXT(","));
		if (N.Num() < 4) return false;
		PadPos = FVector(FCString::Atof(*N[0]), FCString::Atof(*N[1]), FCString::Atof(*N[2])); PadRot.Yaw = FCString::Atof(*N[3]);
		OnlyStage = 4; FParse::Value(FCommandLine::Get(), TEXT("SlideStage="), OnlyStage);
		OnlyStage = FMath::Clamp(OnlyStage, 1, int32(UE_ARRAY_COUNT(Stages)) - 1);
		return true; }();
	UPrimitiveComponent* Body = VMC->UpdatedPrimitive;
	if (!Body || SlideStage >= int32(UE_ARRAY_COUNT(Stages))) return;
	SlideTime += DeltaTime;
	if (SlideStage < 0 || SlideTime >= Stages[SlideStage].Length)
	{
		if (bStreet) SlideStage = OnlyStage - 1;
		else if (SlideStage < 0)
		{
			AActor* Pad = GetWorld()->SpawnActor<AActor>();
			UBoxComponent* Box = NewObject<UBoxComponent>(Pad);
			Pad->SetRootComponent(Box);
			Box->InitBoxExtent(FVector(150000.f, 150000.f, 100.f));
			Box->SetCollisionProfileName(TEXT("BlockAll"));
			Box->SetWorldLocation(PadPos - FVector(0.f, 0.f, 100.f));
			Box->RegisterComponent();
			UE_LOG(LogTemp, Display, TEXT("SLIDE_SETUP mass=%.0f com=%s inertia=%s"), Body->GetMass(),
				*PlayerPawn->GetActorTransform().InverseTransformPosition(Body->GetCenterOfMass()).ToString(), *Body->GetInertiaTensor().ToString());
		}
		if (++SlideStage >= int32(UE_ARRAY_COUNT(Stages)))
		{
			UE_LOG(LogTemp, Display, TEXT("SLIDE_DONE"));
			VMC->SetThrottleInput(0.f); VMC->SetSteeringInput(0.f); VMC->SetHandbrakeInput(false);
			return;
		}
		SlideTime = 0.f;
		bSlideCue = bSlideCaught = false;
		PowerBreak = ThrottleStab = LastMuscleThrottle = HandBreak = LaunchBite = ShiftPull = 0.f;
		bSlideArmed = false;
		PlayerPawn->SetActorLocationAndRotation(PadPos + FVector(0.f, 0.f, SlideStage && !bStreet ? 3.f : 60.f), PadRot, false, nullptr, ETeleportType::TeleportPhysics);
		Body->SetPhysicsLinearVelocity(PadRot.RotateVector(FVector(Stages[SlideStage].Kmh / 0.036f, 0.f, 0.f)));
		Body->SetPhysicsAngularVelocityInRadians(FVector::ZeroVector);
		VMC->SetTargetGear(Stages[SlideStage].Kmh > 85.f ? 3 : (Stages[SlideStage].Kmh > 30.f ? 2 : 1), true);
	}

	const FVector Local = PlayerPawn->GetActorTransform().InverseTransformVectorNoScale(PlayerPawn->GetVelocity());
	const float Slip = FMath::RadiansToDegrees(FMath::Atan2(Local.Y, Local.X));
	const float AbsSlip = SpeedKmh > 8.f ? FMath::Abs(Slip) : 0.f;
	const float T = SlideTime;
	float Thr = 0.25f, Str = 0.f, Brk = 0.f;
	bool bHand = false;
	const bool bGo = T > 0.7f;
	const float Balance = FMath::Clamp((Slip + 26.f) / 16.f, -1.f, 1.f) * -1.f; // hold about 26 degrees in a right-hand slide
	switch (SlideStage)
	{
	case 0: Thr = 0.f; break;
	case 1: Thr = bGo ? 1.f : 0.f; break;
	case 2: Str = bGo ? 0.35f : 0.f; Thr = 0.35f; break;
	case 3: Str = bGo ? 1.f : 0.f; Thr = T > 1.f ? 1.f : 0.2f; break;
	case 4: Str = bGo ? 1.f : 0.f; Thr = T > 1.f ? 1.f : 0.2f; if (AbsSlip > 16.f) bSlideCue = true; if (bSlideCue) { Str = -Balance; Thr = 0.85f; } break;
	case 5: Str = bGo ? 1.f : 0.f; Thr = T > 1.f ? 1.f : 0.2f; if (AbsSlip > 22.f) bSlideCue = true; if (bSlideCue) { Str = 0.f; Thr = 0.f; } break;
	case 6: Str = bGo ? 1.f : 0.f; Thr = T > 1.f ? 1.f : 0.2f; if (AbsSlip > 25.f) bSlideCue = true; if (bSlideCue) { bSlideCaught |= AbsSlip < 9.f; Str = bSlideCaught ? 0.f : FMath::Sign(Slip); Thr = 0.3f; } break;
	case 7: Str = bGo ? 1.f : 0.f; bHand = bGo && T < 1.4f; Thr = 0.f; if (T > 1.4f) { bSlideCaught |= AbsSlip < 9.f; Str = bSlideCaught ? 0.f : FMath::Sign(Slip); Thr = 0.4f; } break;
	case 8: Thr = 0.f; Brk = bGo ? 1.f : 0.f; if (bGo && SpeedKmh < 3.f) Brk = 0.f; break;
	case 9: Thr = 0.4f; Str = !bGo ? 0.f : (T < 1.1f ? 0.6f : (T < 1.5f ? -0.6f : 0.f)); break;
	case 10: Str = 1.f; Thr = bGo ? 1.f : 0.f; break;
	case 11: Str = bGo ? 0.7f : 0.f; Thr = T > 1.f ? 0.4f : 0.2f; break;
	case 12: Str = bGo && T < 4.5f ? 0.8f : 0.f; Thr = T > 1.f && T < 4.5f ? 1.f : 0.3f; if (AbsSlip > 18.f) bSlideCue = true; if (bSlideCue) { bSlideCaught |= AbsSlip < 9.f; Str = bSlideCaught ? 0.f : FMath::Sign(Slip); Thr = 0.3f; } break;
	case 13: Str = T > 1.2f ? 1.f : 0.f; Thr = 1.f; break; // throttle already down before turning in
	case 14: case 15: case 16: Str = bGo && T < 3.2f ? 1.f : 0.f; Thr = T < 0.9f ? 0.3f : (T < 3.2f ? 1.f : 0.3f); break;
	case 17: Str = bGo && T < 3.5f ? 0.6f : 0.f; Thr = T < 2.f ? 0.8f : 0.f; break;
	case 18: Str = bGo && T < 0.9f ? 1.f : 0.f; Thr = 0.4f; break;
	case 19: Str = bGo && T < 1.4f ? 0.7f : 0.f; bHand = bGo && T < 1.2f; Thr = 0.f; break;
	case 20: Thr = 0.f; Brk = bGo && SpeedKmh > 3.f ? 1.f : 0.f; break;
	case 21: Str = bGo ? 0.6f : 0.f; Thr = T < 1.1f ? 0.3f : 0.f; Brk = T > 1.1f && SpeedKmh > 3.f ? 1.f : 0.f; break; // braking hard mid-corner
	case 22: Thr = bGo ? 0.f : 0.4f; break;
	}
	VMC->SetThrottleInput(Thr); VMC->SetSteeringInput(Str); VMC->SetBrakeInput(Brk); VMC->SetHandbrakeInput(bHand);
	const FWheelStatus& RL = VMC->GetWheelState(2);
	const FRotator Rot = PlayerPawn->GetActorRotation();
	const FVector Pos = PlayerPawn->GetActorLocation() - PadPos;
	UE_LOG(LogTemp, Display, TEXT("SLIDE stage=%s adamp=%.2f ground=%d t=%.3f kmh=%.2f slip=%.2f yaw=%.2f steer=%.2f wheel=%.1f thr=%.2f brk=%.2f gear=%d rpm=%.0f roll=%.2f pitch=%.2f x=%.2f y=%.2f z=%.2f spin=%.0f drive=%.0f load=%.0f loose=%.2f lean=%.2f squat=%.2f"),
		Stages[SlideStage].Name, Body->GetAngularDamping(), int32(VMC->IsMovingOnGround()), T, SpeedKmh, Slip, FMath::RadiansToDegrees(Body->GetPhysicsAngularVelocityInRadians().Z), Str,
		VMC->Wheels.Num() ? VMC->Wheels[0]->GetSteerAngle() : 0.f, Thr, Brk, VMC->GetCurrentGear(), VMC->GetEngineRotationSpeed(), Rot.Roll, Rot.Pitch,
		Pos.X / 100.f, Pos.Y / 100.f, Pos.Z / 100.f, RL.SlipMagnitude, RL.DriveTorque, RL.SpringForce, FMath::Max(PowerBreak, HandBreak), BodyLean.X, BodyLean.Y);
}

void UYaletownVehicleRigComponent::CycleHandlingMode(APawn* PlayerPawn)
{
	HandlingMode = (HandlingMode + 1) % 4;
	ApplyHandlingMode(PlayerPawn);
	UE_LOG(LogTemp, Display, TEXT("Handling mode -> %s"), GetHandlingModeName());
}

const TCHAR* UYaletownVehicleRigComponent::GetVehicleModelName() const
{
	if (LookIndex >= kFirstDuetHero) return DuetHero(LookIndex).Label;
	static const TCHAR* Names[] = { TEXT("GERMAN SPORTS SEDAN"), TEXT("JDM TWIN-TURBO COUPE"), TEXT("PNW ELECTRIC SUV") };
	return Names[FMath::Clamp(VehicleModelIndex, 0, 2)];
}

void UYaletownVehicleRigComponent::BindHeroLamps()
{
	static const TCHAR* const Slots[NumLamps] = { TEXT("Lamp_Tail"), TEXT("Lamp_TailL"), TEXT("Lamp_TailR"), TEXT("Lamp_TurnL"), TEXT("Lamp_TurnR"), TEXT("Lamp_DrlL"), TEXT("Lamp_DrlR"), TEXT("Lamp_Drl"), TEXT("Lamp_Beam") };
	if (!IsValid(SedanBodyComp)) return;
	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Yaletown/CustomProps/Vehicles48/M_CarLamp.M_CarLamp"), FStringView(), LOAD_Quiet | LOAD_NoWarn);
	if (!Base) return;
	int32 Bound = 0;
	for (int32 i = 0; i < NumLamps; ++i)
	{
		if (!LampMids[i])
		{
			LampMids[i] = UMaterialInstanceDynamic::Create(Base, this);
			LampMids[i]->SetScalarParameterValue(TEXT("Glow"), 1.f);
		}
		LampNow[i] = FLinearColor(-1.f, 0.f, 0.f);
		const int32 Slot = SedanBodyComp->GetMaterialIndex(Slots[i]);
		if (Slot != INDEX_NONE) { SedanBodyComp->SetMaterial(Slot, LampMids[i]); ++Bound; }
	}
	if (!GlassMid)
	{
		if (UMaterialInterface* Glass = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Yaletown/FX49/M_CarGlass49.M_CarGlass49"), FStringView(), LOAD_Quiet | LOAD_NoWarn))
			GlassMid = UMaterialInstanceDynamic::Create(Glass, this);
	}
	for (const TCHAR* Name : { TEXT("Glass"), TEXT("Glass_Dark") })
	{
		const int32 Slot = SedanBodyComp->GetMaterialIndex(Name);
		if (GlassMid && Slot != INDEX_NONE) SedanBodyComp->SetMaterial(Slot, GlassMid);
	}
	UE_LOG(LogTemp, Display, TEXT("HeroLamps bound=%d vehicle=%d"), Bound, VehicleModelIndex);
}

void UYaletownVehicleRigComponent::UpdateHeroLamps(float DeltaTime, bool bBraking, bool bReversing, int32 Turn, bool bBlinkOn)
{
	if (!bUsingHeroGlbRig) return;
	// Dark tint from outside, nearly clear from the driver's seat.
	if (GlassMid) GlassMid->SetScalarParameterValue(TEXT("Tint"), CameraMode == 0 ? .62f : .06f);
#if !UE_BUILD_SHIPPING
	static FString Force;
	static const bool bForce = FParse::Value(FCommandLine::Get(), TEXT("GfxLamps="), Force);
	if (bForce)
	{
		bBraking = Force == TEXT("brake"); bReversing = Force == TEXT("reverse");
		Turn = Force == TEXT("left") ? -1 : (Force == TEXT("right") ? 1 : 0); bBlinkOn = true;
	}
#endif
	// Lamps are physical lights, so they need more output to read in daylight. The Color parameter carries colour times brightness.
	const float Day = 1.f + 5.f * (1.f - LampNightScale);
	const FLinearColor RedLamp(1.f, .02f, .012f), Amber(1.f, .27f, .01f), White(.9f, .95f, 1.f);
	const FLinearColor TailC = RedLamp * (bBraking ? 26.f * Day : (bHeadlightsOn ? 2.2f * Day : .05f));
	const FLinearColor FrontC = White * (bHeadlightsOn ? 9.f : 5.f) * Day;
	const FLinearColor Off = Amber * .04f, Blink = Amber * 15.f * Day;
	const bool bL = Turn < 0, bR = Turn > 0;
	const FLinearColor Want[NumLamps] = {
		bReversing && !bBraking ? White * 12.f * Day : TailC,
		bL ? (bBlinkOn ? Blink : Off) : TailC, bR ? (bBlinkOn ? Blink : Off) : TailC,
		bL && bBlinkOn ? Blink : Off, bR && bBlinkOn ? Blink : Off,
		bL ? (bBlinkOn ? Blink : Off) : FrontC, bR ? (bBlinkOn ? Blink : Off) : FrontC, FrontC, White * (bHeadlightsOn ? 14.f * Day : 0.05f) };
	for (int32 i = 0; i < NumLamps; ++i)
	{
		// A few frames of ramp so TSR does not smear a hard flash.
		const FLinearColor Next = LampNow[i].R < 0.f ? Want[i] : FMath::CInterpTo(LampNow[i], Want[i], DeltaTime, 28.f);
		if (LampMids[i] && !Next.Equals(LampNow[i], .004f)) { LampMids[i]->SetVectorParameterValue(TEXT("Color"), Next); LampNow[i] = Next; }
	}
	if (bDuetHeroShown) UpdateDuetHeroLamps(bReversing && !bBraking ? 12.f * Day : 0.f, Day);
	if (IsValid(TailGlowLight))
	{
		const FLinearColor C = bReversing && !bBraking ? FLinearColor(.95f, .97f, 1.f) : FLinearColor(1.f, .035f, .02f);
		TailGlowLight->SetLightColor(C);
		const float Lumens = bBraking ? 260.f : (bReversing ? 220.f : (bHeadlightsOn ? 26.f : 0.f));
		TailGlowLight->SetIntensity(Lumens);
		TailGlowLight->SetVisibility(Lumens > 0.f);
	}
	if (IsValid(ContactShadowComp)) ContactShadowComp->SetVisibility(bHeroGrounded);
}

void UYaletownVehicleRigComponent::SetBodyRotation(const FRotator& Lean)
{
	if (bDuetHeroShown) SedanBodyComp->SetRelativeRotation(FQuat(Lean) * DuetFacing());
	else SedanBodyComp->SetRelativeRotation(Lean);
}

// Whether a car can be chosen here. The extra cars need map 57 or newer and their models.
bool UYaletownVehicleRigComponent::HasLook(int32 Look) const
{
	if (Look < kFirstDuetHero) return Look >= 0;
	if (Look >= kNumLooks || !bUsingHeroGlbRig || !UseStreetRules(GetWorld())) return false;
	if (LoadDuetHero(Look, TEXT("")) && LoadDuetHero(Look, TEXT("Wheel"))) return true;
	UE_LOG(LogTemp, Warning, TEXT("Garage: SM_Hero_%s_01 or its wheel is missing, car %d is left out"), DuetHero(Look).Mesh, Look);
	return false;
}

// Gives every slot of a part its own parameters. Parts that share a tint share the material copies.
void UYaletownVehicleRigComponent::BindDuetHeroPart(UStaticMeshComponent* Comp, const FLinearColor& Tint, TMap<UMaterialInterface*, UMaterialInstanceDynamic*>& Shared)
{
	if (!IsValid(Comp)) return;
	Comp->EmptyOverrideMaterials();
	const int32 NumSlots = Comp->GetNumMaterials();
	for (int32 i = 0; i < NumSlots; ++i)
	{
		UMaterialInterface* Base = Comp->GetMaterial(i);
		if (!Base) continue;
		UMaterialInstanceDynamic* Mid = Shared.FindRef(Base);
		if (!Mid)
		{
			Mid = UMaterialInstanceDynamic::Create(Base, this);
			if (!Mid) continue;
			Mid->SetVectorParameterValue(TEXT("Tint"), Tint);
			Shared.Add(Base, Mid);
			DuetHeroMids.Add(Mid);
		}
		Comp->SetMaterial(i, Mid);
	}
}

// Draws one of the extra cars with the same components the first three use, plus brake discs and calipers.
bool UYaletownVehicleRigComponent::ApplyDuetHero(int32 Look)
{
	UStaticMesh* Body = LoadDuetHero(Look, TEXT(""));
	UStaticMesh* Wheel = LoadDuetHero(Look, TEXT("Wheel"));
	APawn* Pawn = IsValid(SedanBodyComp) ? Cast<APawn>(SedanBodyComp->GetOwner()) : nullptr;
	if (!Body || !Wheel || !Pawn) return false;
	const FDuetHero& H = DuetHero(Look);
	UStaticMesh* Disc = LoadDuetHero(Look, TEXT("BrakeDisc"));
	UStaticMesh* Caliper = LoadDuetHero(Look, TEXT("Caliper"));
	UStaticMesh* Steer = LoadDuetHero(Look, TEXT("SteeringWheel"));
	if (!Disc || !Caliper || !Steer) UE_LOG(LogTemp, Warning, TEXT("Garage: a brake or steering wheel model of SM_Hero_%s is missing"), H.Mesh);

	bDuetHeroShown = true;
	DuetHeroMids.Reset();
	TMap<UMaterialInterface*, UMaterialInstanceDynamic*> BodyMids, RimMids, CaliperMids;
	SedanBodyComp->SetStaticMesh(Body);
	SedanBodyComp->SetRelativeLocation(FVector(H.Shift, 0.f, 0.f));
	SetBodyRotation(FRotator(BodyLean.Y, 0.f, BodyLean.X));
	BindDuetHeroPart(SedanBodyComp, H.Paint[DuetPaint[Look - kFirstDuetHero]], BodyMids);

	auto MakePart = [&](const TCHAR* Name, int32 wi, USceneComponent* Parent) -> UStaticMeshComponent*
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Pawn, *FString::Printf(TEXT("%s_%d"), Name, wi));
		C->RegisterComponent();
		C->AttachToComponent(Parent, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCastShadow(false);
		return C;
	};
	for (int32 wi = 0; wi < 4; ++wi)
	{
		UStaticMeshComponent* W = HeroWheelComps[wi];
		if (!IsValid(W)) continue;
		W->SetStaticMesh(Wheel);
		W->SetRelativeLocation(DuetHub(Look, wi));
		W->SetRelativeRotation(DuetWheelSide(wi));
		BindDuetHeroPart(W, H.Rim, RimMids);
		// The disc hangs on the wheel and spins with it. The caliper hangs on the car and only steers.
		if (!IsValid(HeroDiscComps[wi])) HeroDiscComps[wi] = MakePart(TEXT("HeroDisc"), wi, W);
		HeroDiscComps[wi]->SetStaticMesh(Disc);
		HeroDiscComps[wi]->SetVisibility(Disc != nullptr);
		BindDuetHeroPart(HeroDiscComps[wi], H.Rim, RimMids);
		if (!IsValid(HeroCaliperComps[wi])) HeroCaliperComps[wi] = MakePart(TEXT("HeroCaliper"), wi, W->GetAttachParent());
		HeroCaliperComps[wi]->SetStaticMesh(Caliper);
		HeroCaliperComps[wi]->SetVisibility(Caliper != nullptr);
		HeroCaliperComps[wi]->SetRelativeLocation(DuetHub(Look, wi));
		HeroCaliperComps[wi]->SetRelativeRotation(DuetWheelSide(wi));
		BindDuetHeroPart(HeroCaliperComps[wi], H.Caliper, CaliperMids);
	}
	if (IsValid(SedanSteerWheelComp))
	{
		SedanSteerWheelComp->SetVisibility(Steer != nullptr);
		if (Steer)
		{
			SedanSteerWheelComp->SetStaticMesh(Steer);
			SedanSteerWheelComp->SetRelativeLocation(H.Steer + FVector(H.Shift, 0.f, 0.f));
			BindDuetHeroPart(SedanSteerWheelComp, FLinearColor::White, BodyMids);
		}
	}
	const FVector Lamp(H.Lamp.X + H.Shift + 4.f, H.Lamp.Y, H.Lamp.Z);
	if (IsValid(PlayerHeadlightL)) PlayerHeadlightL->SetRelativeLocation(FVector(Lamp.X, -Lamp.Y, Lamp.Z));
	if (IsValid(PlayerHeadlightR)) PlayerHeadlightR->SetRelativeLocation(Lamp);
	if (IsValid(TailGlowLight)) TailGlowLight->SetRelativeLocation(FVector(H.Rear + H.Shift - 5.f, 0.f, 72.f));
	ApplyCameraMode(false);
	UE_LOG(LogTemp, Display, TEXT("HeroCar look=%d %s drives as car %d, %d materials"), Look, H.Mesh, H.Drive, DuetHeroMids.Num());
	return true;
}

// Puts the shared components back as the first three cars expect them.
void UYaletownVehicleRigComponent::HideDuetHero()
{
	bDuetHeroShown = false;
	DuetHeroMids.Reset();
	for (int32 wi = 0; wi < 4; ++wi)
	{
		if (IsValid(HeroWheelComps[wi])) HeroWheelComps[wi]->EmptyOverrideMaterials();
		if (IsValid(HeroDiscComps[wi])) HeroDiscComps[wi]->SetVisibility(false);
		if (IsValid(HeroCaliperComps[wi])) HeroCaliperComps[wi]->SetVisibility(false);
	}
	if (IsValid(SedanBodyComp))
	{
		SedanBodyComp->SetRelativeLocation(FVector::ZeroVector);
		SetBodyRotation(FRotator(BodyLean.Y, 0.f, BodyLean.X));
	}
	if (IsValid(SedanSteerWheelComp))
	{
		SedanSteerWheelComp->EmptyOverrideMaterials();
		SedanSteerWheelComp->SetVisibility(true);
	}
	if (IsValid(PlayerHeadlightL)) PlayerHeadlightL->SetRelativeLocation(FVector(235.f, -68.f, 67.f));
	if (IsValid(PlayerHeadlightR)) PlayerHeadlightR->SetRelativeLocation(FVector(235.f, 68.f, 67.f));
	if (IsValid(TailGlowLight)) TailGlowLight->SetRelativeLocation(FVector(-246.f, 0.f, 72.f));
}

// The lamps follow the colours the other cars use. The materials pick the side and the amber parts themselves.
void UYaletownVehicleRigComponent::UpdateDuetHeroLamps(float ReverseGlow, float Day)
{
	const float Dash = 1.2f * Day;
	for (UMaterialInstanceDynamic* Mid : DuetHeroMids)
	{
		if (!IsValid(Mid)) continue;
		Mid->SetScalarParameterValue(TEXT("Wetness"), RainIntensity);
		const FString Name = Mid->Parent ? Mid->Parent->GetName() : FString();
		if (Name == TEXT("M_Hero_GlowFront") || Name == TEXT("M_Hero_GlowRear"))
		{
			const bool bFront = Name == TEXT("M_Hero_GlowFront");
			Mid->SetVectorParameterValue(TEXT("ColL"), LampNow[bFront ? 5 : 1]);
			Mid->SetVectorParameterValue(TEXT("ColR"), LampNow[bFront ? 6 : 2]);
			Mid->SetVectorParameterValue(TEXT("TurnL"), LampNow[3]);
			Mid->SetVectorParameterValue(TEXT("TurnR"), LampNow[4]);
			Mid->SetScalarParameterValue(TEXT("Reverse"), bFront ? 0.f : ReverseGlow);
		}
		else if (Name == TEXT("M_Hero_GlowDash")) Mid->SetScalarParameterValue(TEXT("Dash"), Dash);
	}
}

void UYaletownVehicleRigComponent::ApplyVehicleModel()
{
	const int32 V = FMath::Clamp(VehicleModelIndex, 0, 2);
	if (LookIndex >= kFirstDuetHero)
	{
		if (ApplyDuetHero(LookIndex)) return;
		UE_LOG(LogTemp, Warning, TEXT("Garage: car %d could not be drawn, showing car %d"), LookIndex, V);
		LookIndex = V;
	}
	if (bDuetHeroShown) HideDuetHero();
	if (bUsingHeroGlbRig)
	{
		static const FVector SteerLocs[3] = {
			FVector(25.1f, -34.0f, 73.6f),
			FVector(11.7f, -37.3f, 75.7f),
			FVector(33.3f, -37.3f, 84.5f)
		};
		if (IsValid(SedanBodyComp))
		{
			if (UStaticMesh* M = LoadHeroMesh(V, TEXT("Body")))
			{
				SedanBodyComp->EmptyOverrideMaterials();
				SedanBodyComp->SetStaticMesh(M);
				BindHeroLamps();
				HeroDefaultPaintMat = SedanBodyComp->GetMaterial(0);
				if (PaintIndex > 0)
				{
					const FString MatP = FString::Printf(TEXT("/Game/Yaletown/Vehicle/M_Sedan_Paint_%d.M_Sedan_Paint_%d"), PaintIndex, PaintIndex);
					if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, *MatP, FStringView(), LOAD_Quiet | LOAD_NoWarn))
					{
						SedanBodyComp->SetMaterial(0, Mat);
					}
				}
			}
		}
		UStaticMesh* WheelF = LoadHeroMesh(V, TEXT("WheelF"));
		UStaticMesh* WheelR = LoadHeroMesh(V, TEXT("WheelR"));
		if (WheelF && WheelR)
		{
			for (int32 wi = 0; wi < 4; ++wi)
			{
				if (IsValid(HeroWheelComps[wi]))
				{
					HeroWheelComps[wi]->SetStaticMesh(wi < 2 ? WheelF : WheelR);
					const bool bRightSide = (wi == 1 || wi == 3);
					HeroWheelComps[wi]->SetRelativeLocation(kHeroWheelHubs[V][wi]);
					HeroWheelComps[wi]->SetRelativeRotation(FRotator(0.0f, bRightSide ? 180.0f : 0.0f, 0.0f));
				}
			}
		}
		if (IsValid(SedanSteerWheelComp))
		{
			if (UStaticMesh* SM = LoadHeroMesh(V, TEXT("Steer")))
			{
				SedanSteerWheelComp->SetStaticMesh(SM);
				SedanSteerWheelComp->SetRelativeLocation(SteerLocs[V]);
			}
		}
		ApplyCameraMode(false);
		return;
	}

	static const TCHAR* BodyP[]  = { TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_Body.SM_GermanSedan_Body"),  TEXT("/Game/Yaletown/Vehicle/SM_Garage_Coupe_Body.SM_Garage_Coupe_Body"),  TEXT("/Game/Yaletown/Vehicle/SM_Garage_Suv_Body.SM_Garage_Suv_Body") };
	static const TCHAR* GlassP[] = { TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_Glass.SM_GermanSedan_Glass"), TEXT("/Game/Yaletown/Vehicle/SM_Garage_Coupe_Glass.SM_Garage_Coupe_Glass"), TEXT("/Game/Yaletown/Vehicle/SM_Garage_Suv_Glass.SM_Garage_Suv_Glass") };
	static const TCHAR* TrimP[]  = { TEXT("/Game/Yaletown/Vehicle/SM_GermanSedan_Trim.SM_GermanSedan_Trim"),  TEXT("/Game/Yaletown/Vehicle/SM_Garage_Coupe_Trim.SM_Garage_Coupe_Trim"),  TEXT("/Game/Yaletown/Vehicle/SM_Garage_Suv_Trim.SM_Garage_Suv_Trim") };
	if (IsValid(SedanBodyComp))
	{
		if (UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, BodyP[V], FStringView(), LOAD_Quiet | LOAD_NoWarn))
		{
			SedanBodyComp->SetStaticMesh(M);
			const FString MatP = FString::Printf(TEXT("/Game/Yaletown/Vehicle/M_Sedan_Paint_%d.M_Sedan_Paint_%d"), PaintIndex, PaintIndex);
			if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, *MatP, FStringView(), LOAD_Quiet | LOAD_NoWarn))
				SedanBodyComp->SetMaterial(0, Mat);
		}
	}
	if (IsValid(SedanGlassComp))
		if (UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, GlassP[V], FStringView(), LOAD_Quiet | LOAD_NoWarn)) SedanGlassComp->SetStaticMesh(M);
	if (IsValid(SedanTrimComp))
		if (UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, TrimP[V], FStringView(), LOAD_Quiet | LOAD_NoWarn)) SedanTrimComp->SetStaticMesh(M);
	ApplyCameraMode(false);
}

void UYaletownVehicleRigComponent::ToggleManualTransmission(APawn* PlayerPawn)
{
	bManualTransmission = !bManualTransmission;
	if (PlayerPawn)
	{
		if (auto* VMC = PlayerPawn->FindComponentByClass<UChaosWheeledVehicleMovementComponent>())
		{
			VMC->SetUseAutomaticGears(!bManualTransmission);
			if (bManualTransmission) ManualGear = FMath::Clamp(VMC->GetCurrentGear(), 1, 6);
		}
	}
}

void UYaletownVehicleRigComponent::ShiftManualGear(APawn* PlayerPawn, int32 DeltaGear)
{
	if (!PlayerPawn) return;
	if (auto* VMC = PlayerPawn->FindComponentByClass<UChaosWheeledVehicleMovementComponent>())
	{
		if (!bManualTransmission)
		{
			bManualTransmission = true;
			VMC->SetUseAutomaticGears(false);
			ManualGear = FMath::Clamp(VMC->GetCurrentGear(), -1, 6);
		}
		ManualGear = FMath::Clamp(ManualGear + DeltaGear, -1, 6);
		if (ManualGear == 0) ManualGear = (DeltaGear > 0) ? 1 : -1;
		VMC->SetTargetGear(ManualGear, true);
		bGearShifted = true;
	}
}

void UYaletownVehicleRigComponent::CycleVehicleModel(APawn* PlayerPawn)
{
	// Cars 0-2 come first, in the old order. The extra cars follow on maps 57 and up.
	int32 Next = LookIndex + 1;
	while (Next >= kFirstDuetHero && Next < kNumLooks && !HasLook(Next)) ++Next;
	LookIndex = Next < kNumLooks ? Next : 0;
	VehicleModelIndex = LookIndex >= kFirstDuetHero ? DuetHero(LookIndex).Drive : LookIndex;
	ApplyVehicleModel();
	ApplyHandlingMode(PlayerPawn);
	UE_LOG(LogTemp, Display, TEXT("Garage vehicle -> %s (%s)"), GetVehicleModelName(), GetHandlingModeName());
}

float UYaletownVehicleRigComponent::GetTyreSlip() const
{
	const float Side = FMath::Clamp((FMath::Abs(LateralSlipCmS) - 170.f) / 620.f, 0.f, 1.f);
	return FMath::Max3(Side, FMath::Clamp(PowerBreak, 0.f, 1.f), FMath::Clamp(HandBreak, 0.f, 1.f));
}

bool UYaletownVehicleRigComponent::GetRearContact(int32 Side, FVector& OutPoint, FVector& OutUp) const
{
	const APawn* Pawn = ConfiguredPawn.Get();
	const UChaosWheeledVehicleMovementComponent* VMC = Pawn ? Pawn->FindComponentByClass<UChaosWheeledVehicleMovementComponent>() : nullptr;
	if (!VMC || VMC->GetNumWheels() < 4) return false;
	const FWheelStatus& W = VMC->GetWheelState(2 + Side);
	if (!W.bInContact) return false;
	OutPoint = W.ContactPoint;
	OutUp = Pawn->GetActorUpVector();
	return true;
}

void UYaletownVehicleRigComponent::CyclePaint()
{
	if (bDuetHeroShown)
	{
		// The extra cars have three colours each and leave the choice for the other cars alone.
		int32& Paint = DuetPaint[LookIndex - kFirstDuetHero];
		Paint = (Paint + 1) % 3;
		const int32 Slot = IsValid(SedanBodyComp) ? SedanBodyComp->GetMaterialIndex(TEXT("Body")) : INDEX_NONE;
		if (UMaterialInstanceDynamic* Mid = Slot != INDEX_NONE ? Cast<UMaterialInstanceDynamic>(SedanBodyComp->GetMaterial(Slot)) : nullptr)
			Mid->SetVectorParameterValue(TEXT("Tint"), DuetHero(LookIndex).Paint[Paint]);
		return;
	}
	PaintIndex = (PaintIndex + 1) % 6;
	if (!IsValid(SedanBodyComp)) return;
	if (bUsingHeroGlbRig && PaintIndex == 0 && IsValid(HeroDefaultPaintMat))
	{
		SedanBodyComp->SetMaterial(0, HeroDefaultPaintMat);
		return;
	}
	const FString Path = FString::Printf(TEXT("/Game/Yaletown/Vehicle/M_Sedan_Paint_%d.M_Sedan_Paint_%d"), PaintIndex, PaintIndex);
	if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, *Path, FStringView(), LOAD_Quiet | LOAD_NoWarn))
	{
		SedanBodyComp->SetMaterial(0, Mat);
	}
}

void UYaletownVehicleRigComponent::CycleCameraMode(APawn* PlayerPawn)
{
	if (PlayerPawn && ConfiguredPawn.Get() != PlayerPawn)
	{
		SetupForPawn(PlayerPawn);
	}

	CameraMode = (CameraMode + 1) % 3;
	FrontYawOffset = 0.0f;
	FrontPitchOffset = 0.0f;
	CamIdleTimer = 0.0f;
	ApplyCameraMode(true);
}

void UYaletownVehicleRigComponent::ResetCameraOffsets()
{
	CamYawOffset = 0.0f;
	CamPitchOffset = kDefaultChasePitch;
	FrontYawOffset = 0.0f;
	FrontPitchOffset = 0.0f;
	CamIdleTimer = 0.0f;

	if (IsValid(PlayerChaseArm))
	{
		PlayerChaseArm->SetRelativeRotation(FRotator(CamPitchOffset, CamYawOffset, 0.0f));
	}
	if (IsValid(PlayerFrontArm))
	{
		const float BasePitch = (CameraMode == 2) ? kCockpitCamPitch : kHoodCamPitch;
		PlayerFrontArm->SetRelativeRotation(FRotator(BasePitch, 0.0f, 0.0f));
	}
}

bool UYaletownVehicleRigComponent::ConsumeGearShifted()
{
	const bool bWasShifted = bGearShifted;
	bGearShifted = false;
	return bWasShifted;
}

void UYaletownVehicleRigComponent::ApplyCameraMode(bool bSwitchActiveCamera)
{
	// Configure FrontSpringArm placement for Hood (1) or Cockpit (2) even if user later hits Tab
	if (IsValid(PlayerFrontArm))
	{
		const int32 V = FMath::Clamp(VehicleModelIndex, 0, 2);
		if (CameraMode == 2)
		{
			// Cockpit Dash Cam: LHD driver eye position above steering wheel & binnacle looking out windshield
			const FVector CockpitLoc = bDuetHeroShown ? DuetHero(LookIndex).Eye + FVector(DuetHero(LookIndex).Shift, 0.f, 0.f) : bUsingHeroGlbRig
				? (V == 2 ? FVector(2.0f, -37.0f, 134.0f) : (V == 1 ? FVector(-14.0f, -37.0f, 108.0f) : FVector(-8.0f, -34.0f, 110.0f)))
				: FVector(-2.0f, -38.0f, 124.0f);
			PlayerFrontArm->SetRelativeLocation(CockpitLoc);
			PlayerFrontArm->SetRelativeRotation(FRotator(kCockpitCamPitch + FrontPitchOffset, FrontYawOffset, 0.0f));
			if (IsValid(FrontCamera))
			{
				FrontCamera->SetFieldOfView(88.0f);
			}
		}
		else
		{
			// Low Wet-Hood Cam: right above cowl looking over sculpted hood
			const FVector HoodLoc = bDuetHeroShown ? DuetHero(LookIndex).Hood + FVector(DuetHero(LookIndex).Shift, 0.f, 0.f) : bUsingHeroGlbRig
				? (V == 2 ? FVector(84.0f, 0.0f, 126.0f) : FVector(82.0f, 0.0f, 102.0f))
				: FVector(88.0f, 0.0f, 108.0f);
			PlayerFrontArm->SetRelativeLocation(HoodLoc);
			PlayerFrontArm->SetRelativeRotation(FRotator(kHoodCamPitch + FrontPitchOffset, FrontYawOffset, 0.0f));
			if (IsValid(FrontCamera))
			{
				FrontCamera->SetFieldOfView(92.0f);
			}
		}
	}

	if (!bSwitchActiveCamera)
	{
		return;
	}

	const bool bUseFront = (CameraMode != 0);
	if (IsValid(BackCamera))
	{
		BackCamera->SetActive(!bUseFront);
	}
	if (IsValid(FrontCamera))
	{
		FrontCamera->SetActive(bUseFront);
	}
}

void UYaletownVehicleRigComponent::UpdateCameraOrbit(float DeltaTime, APlayerController* PC, APawn* PlayerPawn)
{
	if (!PC || FApp::IsUnattended())
	{
		return;
	}

	float MouseDX = 0.0f;
	float MouseDY = 0.0f;
	PC->GetInputMouseDelta(MouseDX, MouseDY);
	const bool bHasMouseInput = (FMath::Abs(MouseDX) > 0.01f || FMath::Abs(MouseDY) > 0.01f);

	// Compute velocity-aligned drift swing & longitudinal G-pull for tactile Forza-style chase camera feel
	float TargetDriftLead = 0.0f;
	float TargetArmOffset = 0.0f;
	float TargetRollLean = 0.0f;
	if (PlayerPawn)
	{
		const FVector Vel = PlayerPawn->GetVelocity();
		const FVector Fwd = PlayerPawn->GetActorForwardVector();
		const FVector Right = PlayerPawn->GetActorRightVector();
		const float FwdSpd = FVector::DotProduct(Vel, Fwd);
		const float LatSpd = FVector::DotProduct(Vel, Right);

		const float InstAccel = (DeltaTime > 0.001f) ? ((FwdSpd - PrevFwdSpeedCmS) / DeltaTime) : 0.0f;
		PrevFwdSpeedCmS = FwdSpd;
		SmoothedLongAccel = FMath::FInterpTo(SmoothedLongAccel, FMath::Clamp(InstAccel, -1600.0f, 1600.0f), DeltaTime, 5.5f);

		// Pull chase cam back smoothly under hard launch, lean closer under braking
		TargetArmOffset = FMath::Clamp(SmoothedLongAccel / 700.0f, -0.85f, 1.0f) * 38.0f
			+ FMath::Clamp((SpeedKmh - 40.0f) / 140.0f, 0.0f, 1.0f) * 26.0f;

		// Swing chase cam gently toward velocity vector during drifts so you see around corners & admire the slide!
		if (SpeedKmh > 22.0f && FwdSpd > 180.0f)
		{
			const float SlipDeg = FMath::RadiansToDegrees(FMath::Atan2(LatSpd, FMath::Max(220.0f, FwdSpd)));
			TargetDriftLead = GetActiveMode() == 3
				? FMath::Clamp(SlipDeg * 0.55f, -24.0f, 24.0f)
				: FMath::Clamp(SlipDeg * 0.42f, -15.0f, 15.0f);
			TargetRollLean = FMath::Clamp(-LatSpd / 550.0f, -1.0f, 1.0f) * 2.2f;
		}
	}
	CamDriftLead = FMath::FInterpTo(CamDriftLead, TargetDriftLead, DeltaTime, 5.2f);
	CamArmOffset = FMath::FInterpTo(CamArmOffset, TargetArmOffset, DeltaTime, 4.5f);
	CamRollLean  = FMath::FInterpTo(CamRollLean,  TargetRollLean,  DeltaTime, 6.0f);

	// Respect whichever camera is currently active so Tab toggle is never fought
	const bool bFrontActive = (IsValid(FrontCamera) && FrontCamera->IsActive());

	if (!bFrontActive)
	{
		if (!IsValid(PlayerChaseArm))
		{
			return;
		}
		if (bHasMouseInput)
		{
			CamYawOffset = FMath::Clamp(CamYawOffset + MouseDX * 2.1f, -145.0f, 145.0f);
			CamPitchOffset = FMath::Clamp(CamPitchOffset + MouseDY * 1.4f, -24.0f, -1.5f);
			CamIdleTimer = 0.0f;
		}
		else
		{
			CamIdleTimer += DeltaTime;
			if (CamIdleTimer > 1.5f && SpeedKmh > 10.0f)
			{
				CamYawOffset = FMath::FInterpTo(CamYawOffset, 0.0f, DeltaTime, 3.2f);
				CamPitchOffset = FMath::FInterpTo(CamPitchOffset, kDefaultChasePitch, DeltaTime, 2.5f);
			}
		}

		// Two-ray smart occlusion guard (upper car-body ray + lower parapet/railing ray):
		// prevents bridge parapets (Burrard/Causeway), seawall railings (Pacific), and Mainland canopies from hiding the car.
		const float DesiredArmLen = 540.0f + CamArmOffset;
		float TargetPullLen = DesiredArmLen;
		float TargetLift = 0.0f;
		const FRotator DesiredRelRot(CamPitchOffset, CamYawOffset + CamDriftLead, 0.0f);
		PlayerChaseArm->SetRelativeRotation(DesiredRelRot);

		if (PlayerPawn && PlayerPawn->GetWorld())
		{
			const UWorld* W = PlayerPawn->GetWorld();
			const FVector ArmWorldOrigin = PlayerChaseArm->GetComponentLocation();
			const FRotator ArmWorldRot = PlayerChaseArm->GetComponentRotation();
			const FVector CamBackDir = -ArmWorldRot.Vector();
			const FVector BaseCamPos = ArmWorldOrigin + CamBackDir * DesiredArmLen + FVector(0.0f, 0.0f, 96.0f);

			const FVector CarMid = PlayerPawn->GetActorLocation() + FVector(0.0f, 0.0f, 88.0f);
			const FVector CarLow = PlayerPawn->GetActorLocation() + FVector(0.0f, 0.0f, 44.0f);

			FCollisionQueryParams QParams(SCENE_QUERY_STAT(ChaseCamGuard), false, PlayerPawn);
			const FCollisionShape Probe = FCollisionShape::MakeSphere(16.0f);
			FHitResult HitUpper, HitLower;
			const bool bUpperBlocked = W->SweepSingleByChannel(HitUpper, CarMid, BaseCamPos, FQuat::Identity, ECC_Camera, Probe, QParams);
			const bool bLowerBlocked = W->SweepSingleByChannel(HitLower, CarLow, BaseCamPos, FQuat::Identity, ECC_Camera, Probe, QParams);

			if (bUpperBlocked)
			{
				// Solid wall or tall parapet directly between camera and car roof/body -> pull smoothly inward
				TargetPullLen = FMath::Clamp(HitUpper.Distance - 24.0f, 215.0f, DesiredArmLen);
				if (bLowerBlocked && HitLower.Distance < HitUpper.Distance)
				{
					TargetLift = 32.0f;
				}
			}
			else if (bLowerBlocked)
			{
				// Low parapet or seawall railing hides lower car while upper sightline is open -> lift smoothly over rail
				TargetLift = 62.0f;
				if (HitLower.Distance < 280.0f)
				{
					TargetPullLen = FMath::Clamp(HitLower.Distance + 35.0f, 260.0f, DesiredArmLen);
				}
			}
		}

		// Fast pull-in, smooth eased pull-out to eliminate jitter past thin posts/poles
		const float PullRate = (TargetPullLen < CamPullDistance) ? 16.0f : 4.0f;
		const float LiftRate = (TargetLift > CamObstacleLift) ? 11.0f : 3.5f;
		CamPullDistance = FMath::FInterpTo(CamPullDistance, TargetPullLen, DeltaTime, PullRate);
		CamObstacleLift = FMath::FInterpTo(CamObstacleLift, TargetLift, DeltaTime, LiftRate);

		PlayerChaseArm->TargetArmLength = CamPullDistance;
		PlayerChaseArm->SocketOffset = FVector(0.0f, 0.0f, 96.0f + CamObstacleLift);
	}
	else if (IsValid(PlayerFrontArm))
	{
		if (bHasMouseInput)
		{
			FrontYawOffset = FMath::Clamp(FrontYawOffset + MouseDX * 1.6f, -65.0f, 65.0f);
			FrontPitchOffset = FMath::Clamp(FrontPitchOffset + MouseDY * 1.0f, -12.0f, 10.0f);
			CamIdleTimer = 0.0f;
		}
		else
		{
			CamIdleTimer += DeltaTime;
			if (CamIdleTimer > 1.5f && SpeedKmh > 10.0f)
			{
				FrontYawOffset = FMath::FInterpTo(FrontYawOffset, 0.0f, DeltaTime, 3.8f);
				FrontPitchOffset = FMath::FInterpTo(FrontPitchOffset, 0.0f, DeltaTime, 3.2f);
			}
		}
		const float BasePitch = (CameraMode == 2) ? kCockpitCamPitch : kHoodCamPitch;
		PlayerFrontArm->SetRelativeRotation(FRotator(BasePitch + FrontPitchOffset, FrontYawOffset + CamDriftLead * 0.22f, CamRollLean));
	}
}

void UYaletownVehicleRigComponent::UpdateTelemetryAndLights(
	float DeltaTime, APlayerController* PC, APawn* PlayerPawn, bool bAutoLoopActive, float AutoSteer)
{
	const FVector Vel = PlayerPawn->GetVelocity();
	const FVector FwdV = PlayerPawn->GetActorForwardVector();
	const FVector RightV = PlayerPawn->GetActorRightVector();

	SpeedKmh = Vel.Size2D() * 0.036f;
	LateralSlipCmS = FMath::Abs(FVector::DotProduct(Vel, RightV));
	const float FwdSpeedCmS = FVector::DotProduct(Vel, FwdV);

	// Phase 1C impact/airborne drift-score guard: prevent curb bounces or wall scrapes from awarding fake drift points
	const float CurSpeed2D = Vel.Size2D();
	const float SuddenSpeedDrop = PrevDriftSpeedCmS - CurSpeed2D;
	PrevDriftSpeedCmS = CurSpeed2D;
	if (SuddenSpeedDrop > 360.0f || FMath::Abs(Vel.Z) > 195.0f)
	{
		ImpactDriftCooldown = 0.80f;
	}
	else
	{
		ImpactDriftCooldown = FMath::Max(0.0f, ImpactDriftCooldown - DeltaTime);
	}

	bool bChassisGrounded = (PlayerPawn->GetActorUpVector().Z > 0.92f) && (FMath::Abs(Vel.Z) < 130.0f);
	if (bChassisGrounded && PlayerPawn->GetWorld())
	{
		FHitResult GroundHit;
		FCollisionQueryParams GroundParams(SCENE_QUERY_STAT(DriftGroundCheck), false, PlayerPawn);
		const FVector TraceStart = PlayerPawn->GetActorLocation() + FVector(0.0f, 0.0f, 30.0f);
		const FVector TraceEnd = TraceStart - FVector(0.0f, 0.0f, 88.0f);
		bChassisGrounded = PlayerPawn->GetWorld()->LineTraceSingleByChannel(GroundHit, TraceStart, TraceEnd, ECC_Visibility, GroundParams);
	}

	bHeroGrounded = bChassisGrounded;
	DriftAngleDeg = (bChassisGrounded && SpeedKmh > 18.0f)
		? FMath::RadiansToDegrees(FMath::Atan2(LateralSlipCmS, FMath::Max(120.0f, FMath::Abs(FwdSpeedCmS))))
		: 0.0f;
	if (bChassisGrounded && ImpactDriftCooldown <= 0.0f && SpeedKmh > 24.0f && DriftAngleDeg > 11.0f && FwdSpeedCmS > 120.0f)
	{
		CurrentDriftScore += DriftAngleDeg * SpeedKmh * DeltaTime * (HandlingMode >= 2 ? 0.55f : 0.42f);
		DriftDisplayTimer = 1.6f;
	}
	else if (DriftDisplayTimer > 0.0f)
	{
		DriftDisplayTimer = FMath::Max(0.0f, DriftDisplayTimer - DeltaTime);
		if (DriftDisplayTimer <= 0.0f)
		{
			BestDriftScore = FMath::Max(BestDriftScore, CurrentDriftScore);
			CurrentDriftScore = 0.0f;
		}
	}

	GearShiftCooldown = FMath::Max(0.0f, GearShiftCooldown - DeltaTime);

	UChaosWheeledVehicleMovementComponent* VMC = PlayerPawn->FindComponentByClass<UChaosWheeledVehicleMovementComponent>();
	bool bIsBraking = false;
	bool bIsReversing = false;

	if (VMC)
	{
		const float RawRpm = FMath::Clamp(VMC->GetEngineRotationSpeed(), 780.0f, 7500.0f);
		const float RawThr = FMath::Clamp(VMC->GetThrottleInput(), 0.0f, 1.0f);
		SmoothedRpm = FMath::FInterpTo(SmoothedRpm, RawRpm, DeltaTime, 12.0f);
		SmoothedThrottle = FMath::FInterpTo(SmoothedThrottle, RawThr, DeltaTime, 9.0f);
		const float RawSteer = FMath::Clamp(bAutoLoopActive ? AutoSteer : VMC->GetSteeringInput(), -1.0f, 1.0f);
		SmoothedSteer = FMath::FInterpTo(SmoothedSteer, RawSteer, DeltaTime, 10.0f);
		if (PrevRawThrottle > 0.65f && RawThr < 0.20f && SmoothedRpm > 3200.0f && GearShiftCooldown <= 0.0f)
		{
			bGearShifted = true;
			GearShiftCooldown = 0.45f;
		}
		PrevRawThrottle = RawThr;

		const int32 NewGear = VMC->GetCurrentGear();
		if (bHasInitialGear && NewGear != CurrentGear && GearShiftCooldown <= 0.0f && (CurrentGear > 0 || NewGear > 0))
		{
			bGearShifted = true;
			GearShiftCooldown = 0.25f;
		}
		CurrentGear = NewGear;
		bHasInitialGear = true;

		const float BrakeIn = VMC->GetBrakeInput();
		const bool bHandbrake = (PC && PC->IsInputKeyDown(EKeys::SpaceBar));
		bIsReversing = (CurrentGear < 0) || (FwdSpeedCmS < -45.0f);
		bIsBraking = bHandbrake || (BrakeIn > 0.08f && !bIsReversing);
	}
	else
	{
		SmoothedRpm = FMath::FInterpTo(SmoothedRpm, 900.0f + FMath::Fmod(SpeedKmh, 30.0f) * 160.0f, DeltaTime, 8.0f);
		SmoothedThrottle = FMath::Clamp(SpeedKmh / 60.0f, 0.08f, 1.0f);
		CurrentGear = (FwdSpeedCmS < -45.0f) ? -1 : FMath::Clamp(1 + FMath::FloorToInt(SpeedKmh / 28.0f), 1, 6);
		bIsReversing = (CurrentGear < 0);
		bIsBraking = (PC && PC->IsInputKeyDown(EKeys::SpaceBar));
	}

	if (IsValid(SedanBrakeLightComp))
	{
		SedanBrakeLightComp->SetVisibility(bIsBraking);
	}
	if (IsValid(SedanBrakeGlowComp))
	{
		SedanBrakeGlowComp->SetVisibility(bIsBraking && SpeedKmh > 25.0f);
	}
	if (IsValid(SedanSteerWheelComp))
	{
		if (bDuetHeroShown) SedanSteerWheelComp->SetRelativeRotation(FQuat(FRotator(-DuetHero(LookIndex).SteerTilt, 0.f, 0.f)) * FQuat(FRotator(0.f, 0.f, SmoothedSteer * 135.f)) * DuetFacing());
		else SedanSteerWheelComp->SetRelativeRotation(FRotator(0.0f, 0.0f, SmoothedSteer * 135.0f));
	}
	if (bUsingHeroGlbRig)
	{
		const int32 V = FMath::Clamp(VehicleModelIndex, 0, 2);
		for (int32 wi = 0; wi < 4; ++wi)
		{
			UStaticMeshComponent* WComp = HeroWheelComps[wi];
			if (!IsValid(WComp)) continue;
			float SteerDeg = 0.0f;
			float SpinDeg = 0.0f;
			float SuspZ = 0.0f;
			if (VMC && VMC->Wheels.IsValidIndex(wi) && VMC->Wheels[wi])
			{
				SteerDeg = (wi < 2) ? VMC->Wheels[wi]->GetSteerAngle() : 0.0f;
				SpinDeg = VMC->Wheels[wi]->GetRotationAngle();
				SuspZ = FMath::Clamp(VMC->Wheels[wi]->GetSuspensionOffset(), -9.0f, 9.0f);
			}
			const bool bRightSide = (wi == 1 || wi == 3);
			FVector Hub = bDuetHeroShown ? DuetHub(LookIndex, wi) : kHeroWheelHubs[V][wi];
			if (bDuetHeroShown) SuspZ = FMath::Min(SuspZ, 3.f); // the tyre has 3.5 cm of room under the arch
			Hub.Z += SuspZ;
			if (wi < 2)
			{
				// Drawing only. The model's hubs sit at the fender edge, so tuck the turned wheel into the arch.
				Hub.Y -= FMath::Sign(Hub.Y) * (bDuetHeroShown ? 13.f : 17.f) * FMath::Abs(FMath::Sin(FMath::DegreesToRadians(SteerDeg)));
				SteerDeg *= 0.82f;
			}
			WComp->SetRelativeLocation(Hub);
			const FQuat QSteer(FRotator(0.0f, SteerDeg, 0.0f));
			const FQuat QSpin(FRotator(-SpinDeg, 0.0f, 0.0f));
			const FQuat QSide = bDuetHeroShown ? DuetWheelSide(wi) : FQuat(FRotator(0.0f, bRightSide ? 180.0f : 0.0f, 0.0f));
			WComp->SetRelativeRotation((QSteer * QSpin * QSide).Rotator());
			if (bDuetHeroShown && IsValid(HeroCaliperComps[wi]))
			{
				HeroCaliperComps[wi]->SetRelativeLocation(Hub);
				HeroCaliperComps[wi]->SetRelativeRotation(QSteer * QSide);
			}
		}
	}
	if (IsValid(WiperLComp) && IsValid(WiperRComp))
	{
		const bool bShowWiper = (CameraMode >= 1) && !bDuetHeroShown; // the extra cars have their own, parked on the glass
		WiperLComp->SetVisibility(bShowWiper);
		WiperRComp->SetVisibility(bShowWiper);
		if (RainIntensity > 0.05f)
		{
			WiperPhase = FMath::Fmod(WiperPhase + DeltaTime * (2.2f + RainIntensity * 3.8f), 6.283185f);
			const float Sweep = 12.f + (0.5f - 0.5f * FMath::Cos(WiperPhase)) * 68.f;
			WiperLComp->SetRelativeRotation(FRotator(28.f, 0.f, Sweep));
			WiperRComp->SetRelativeRotation(FRotator(28.f, 0.f, Sweep));
		}
		else
		{
			WiperLComp->SetRelativeRotation(FRotator(28.f, 0.f, 6.f));
			WiperRComp->SetRelativeRotation(FRotator(28.f, 0.f, 6.f));
		}
	}
	if (IsValid(SedanReverseLightComp))
	{
		SedanReverseLightComp->SetVisibility(bIsReversing);
	}

	// Manual Q/E turn signal toggle
	if (PC && !FApp::IsUnattended())
	{
		if (PC->WasInputKeyJustPressed(EKeys::Q))
		{
			ManualTurnSignal = (ManualTurnSignal == -1) ? 0 : -1;
			BlinkTimer = 0.0f;
		}
		if (PC->WasInputKeyJustPressed(EKeys::E))
		{
			ManualTurnSignal = (ManualTurnSignal == 1) ? 0 : 1;
			BlinkTimer = 0.0f;
		}
	}

	const int32 ActiveTurn = bAutoLoopActive
		? (AutoSteer < -0.22f ? -1 : (AutoSteer > 0.22f ? 1 : 0))
		: ManualTurnSignal;

	bool bBlinkOn = false;
	if (ActiveTurn != 0)
	{
		BlinkTimer = FMath::Fmod(BlinkTimer + DeltaTime, kBlinkPeriodSec);
		bBlinkOn = (BlinkTimer < kBlinkOnSec);
	}
	else
	{
		BlinkTimer = 0.0f;
	}

	if (IsValid(SedanTurnLComp))
	{
		SedanTurnLComp->SetVisibility(ActiveTurn == -1 && bBlinkOn);
	}
	if (IsValid(SedanTurnRComp))
	{
		SedanTurnRComp->SetVisibility(ActiveTurn == 1 && bBlinkOn);
	}
	UpdateHeroLamps(DeltaTime, bIsBraking, bIsReversing, ActiveTurn, bBlinkOn);
}

void UYaletownVehicleRigComponent::UpdateRumble(float DeltaTime, APlayerController* PC, const FVector& Vel)
{
	RumbleCooldown = FMath::Max(0.0f, RumbleCooldown - DeltaTime);
	const float DeltaVz = FMath::Abs(Vel.Z - PrevVerticalVel);
	PrevVerticalVel = Vel.Z;

	if (!PC || FApp::IsUnattended() || RumbleCooldown > 0.0f)
	{
		return;
	}

	if (DeltaVz > 240.0f)
	{
		const float BumpStrength = FMath::Clamp((DeltaVz - 200.0f) / 600.0f, 0.15f, 0.85f);
		PC->PlayDynamicForceFeedback(BumpStrength, 0.14f, true, true, true, true);
		RumbleCooldown = 0.16f;
	}
	else if (LateralSlipCmS > 240.0f && Vel.Size2D() > 500.0f)
	{
		const float SlideStrength = FMath::Clamp((LateralSlipCmS - 220.0f) / 700.0f, 0.08f, 0.45f);
		PC->PlayDynamicForceFeedback(SlideStrength, 0.10f, false, true, false, true);
		RumbleCooldown = 0.10f;
	}
}
