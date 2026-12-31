#include "YaletownDrivingFxComponent.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "YaletownVehicleRigComponent.h"

namespace
{
	const FTransform kHidden(FRotator::ZeroRotator, FVector(0.f, 0.f, -90000.f), FVector(.001f));
	UMaterialInterface* LoadFx(const TCHAR* Name)
	{
		return LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/Yaletown/FX49/%s.%s"), Name, Name), nullptr, LOAD_Quiet | LOAD_NoWarn);
	}
}

FSkyClouds FSkyClouds::Mix(const FSkyClouds& A, const FSkyClouds& B, float T)
{
	FSkyClouds R;
	R.Cover = FMath::Lerp(A.Cover, B.Cover, T); R.Soft = FMath::Lerp(A.Soft, B.Soft, T); R.Opacity = FMath::Lerp(A.Opacity, B.Opacity, T);
	R.Stars = FMath::Lerp(A.Stars, B.Stars, T); R.HazeMix = FMath::Lerp(A.HazeMix, B.HazeMix, T);
	R.Lit = FMath::Lerp(A.Lit, B.Lit, T); R.Shade = FMath::Lerp(A.Shade, B.Shade, T); R.Glow = FMath::Lerp(A.Glow, B.Glow, T); R.Haze = FMath::Lerp(A.Haze, B.Haze, T);
	R.AtmosMix = FMath::Lerp(A.AtmosMix, B.AtmosMix, T); R.Zenith = FMath::Lerp(A.Zenith, B.Zenith, T);
	return R;
}

UYaletownDrivingFxComponent::UYaletownDrivingFxComponent() { PrimaryComponentTick.bCanEverTick = false; }

UInstancedStaticMeshComponent* UYaletownDrivingFxComponent::MakePool(const TCHAR* Name, UStaticMesh* Mesh, const TCHAR* Material, int32 Count, int32 DataFloats)
{
	UMaterialInterface* Mat = LoadFx(Material);
	if (!Mesh || !Mat) return nullptr;
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(GetOwner(), Name);
	C->SetMobility(EComponentMobility::Movable);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCastShadow(false);
	C->bAffectDistanceFieldLighting = false;
	C->bAffectDynamicIndirectLighting = false;
	C->NumCustomDataFloats = DataFloats;
	C->SetStaticMesh(Mesh);
	C->SetMaterial(0, Mat);
	C->RegisterComponent();
	C->SetWorldTransform(FTransform::Identity);
	TArray<FTransform> Start; Start.Init(kHidden, Count);
	C->AddInstances(Start, false, true);
	return C;
}

void UYaletownDrivingFxComponent::Setup()
{
	if (SmokeISM || SkyMat) return;
	UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	SmokeISM = MakePool(TEXT("Fx_Smoke"), Plane, TEXT("M_Smoke49"), NumSmoke, 1);
	SprayISM = MakePool(TEXT("Fx_Spray"), Plane, TEXT("M_Spray49"), NumSpray, 1);
	SkidISM = MakePool(TEXT("Fx_Skid"), Plane, TEXT("M_Skid49"), NumSkid, 2);
	RainISM = MakePool(TEXT("Fx_Rain"), Cube, TEXT("M_Rain49"), NumRain, 0);
	SparkISM = MakePool(TEXT("Fx_Sparks"), Cube, TEXT("M_Spark62"), NumSparks, 0);
	GlassISM = MakePool(TEXT("Fx_Glass"), Cube, TEXT("M_Shard62"), NumGlass, 0);
	Sparks.SetNum(NumSparks); Glass.SetNum(NumGlass);
	Smoke.SetNum(NumSmoke); Spray.SetNum(NumSpray);
	for (int32 i = 0; i < NumRain; ++i) Drops.Add(FVector(Rng.FRandRange(-1500.f, 1500.f), Rng.FRandRange(-1500.f, 1500.f), Rng.FRandRange(-300.f, 900.f)));

	UStaticMesh* Sphere = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (UMaterialInterface* Sky = LoadFx(TEXT("M_Sky49")); Sky && Sphere)
	{
		SkyDome = NewObject<UStaticMeshComponent>(GetOwner(), TEXT("Fx_SkyDome"));
		SkyDome->SetMobility(EComponentMobility::Movable);
		SkyDome->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		SkyDome->SetCastShadow(false);
		SkyDome->bAffectDistanceFieldLighting = false;
		SkyDome->bAffectDynamicIndirectLighting = false;
		SkyDome->SetStaticMesh(Sphere);
		SkyMat = UMaterialInstanceDynamic::Create(Sky, this);
		SkyDome->SetMaterial(0, SkyMat);
		SkyDome->RegisterComponent();
		SkyDome->SetWorldTransform(FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector(60000.f)));
	}
	UE_LOG(LogTemp, Display, TEXT("DrivingFx ready sky=%d smoke=%d spray=%d skid=%d rain=%d sparks=%d glass=%d"), SkyDome != nullptr, SmokeISM != nullptr, SprayISM != nullptr, SkidISM != nullptr, RainISM != nullptr, SparkISM != nullptr, GlassISM != nullptr);
}

void UYaletownDrivingFxComponent::SetSky(const FSkyClouds& C, const FVector& SunDirection)
{
	Setup();
	if (!SkyMat) return;
	SkyMat->SetScalarParameterValue(TEXT("Cover"), C.Cover);
	SkyMat->SetScalarParameterValue(TEXT("Soft"), C.Soft);
	SkyMat->SetScalarParameterValue(TEXT("Opacity"), C.Opacity);
	SkyMat->SetScalarParameterValue(TEXT("Stars"), C.Stars);
	SkyMat->SetScalarParameterValue(TEXT("HazeMix"), C.HazeMix);
	SkyMat->SetVectorParameterValue(TEXT("Lit"), C.Lit);
	SkyMat->SetScalarParameterValue(TEXT("AtmosMix"), C.AtmosMix);
	SkyMat->SetVectorParameterValue(TEXT("Zenith"), C.Zenith);
	SkyMat->SetVectorParameterValue(TEXT("Shade"), C.Shade);
	SkyMat->SetVectorParameterValue(TEXT("Glow"), C.Glow);
	SkyMat->SetVectorParameterValue(TEXT("Haze"), C.Haze);
	SkyMat->SetVectorParameterValue(TEXT("SunDir"), FLinearColor(SunDirection.X, SunDirection.Y, SunDirection.Z));
}

void UYaletownDrivingFxComponent::Emit(TArray<FPuff>& Pool, int32& Next, const FVector& Pos, const FVector& Vel, float Life, float Size, float Alpha)
{
	FPuff& P = Pool[Next];
	Next = (Next + 1) % Pool.Num();
	P.Pos = Pos; P.Vel = Vel; P.Age = 0.f; P.Life = Life; P.Size = Size; P.Alpha = Alpha; P.Roll = Rng.FRandRange(0.f, 360.f);
}

void UYaletownDrivingFxComponent::DrawPuffs(TArray<FPuff>& Pool, UInstancedStaticMeshComponent* ISM, float Dt, const FVector& Eye, float Grow, float Rise, float Drag)
{
	if (!ISM) return;
	bool bAny = false;
	Xf.Reset(Pool.Num());
	for (int32 i = 0; i < Pool.Num(); ++i)
	{
		FPuff& P = Pool[i];
		if (P.Age >= P.Life) { Xf.Add(kHidden); continue; }
		bAny = true;
		P.Age += Dt;
		P.Vel *= FMath::Exp(-Drag * Dt);
		P.Vel.Z += Rise * Dt;
		P.Pos += P.Vel * Dt;
		const float T = FMath::Clamp(P.Age / P.Life, 0.f, 1.f);
		const FVector ToEye = Eye - P.Pos;
		// Fade sprites that drift close to the camera, so none ever fills the screen.
		const float Near = FMath::SmoothStep(120.f, 330.f, static_cast<float>(ToEye.Size()));
		const float Alpha = P.Alpha * FMath::Min(T * 9.f, 1.f) * FMath::Square(1.f - T) * Near;
		const FQuat Face = FRotationMatrix::MakeFromZX(ToEye.GetSafeNormal(), FVector::UpVector).ToQuat() * FQuat(FVector::UpVector, FMath::DegreesToRadians(P.Roll + 30.f * T));
		Xf.Add(FTransform(Face, P.Pos, FVector(P.Size * (1.f + Grow * FMath::Sqrt(T)) / 100.f)));
		ISM->SetCustomDataValue(i, 0, Alpha, false);
	}
	if (ISM->IsVisible() != bAny) ISM->SetVisibility(bAny);
	if (!bAny) return;
	ISM->BatchUpdateInstancesTransforms(0, Xf, true, false, true);
	ISM->MarkRenderStateDirty(); // opacity values only reach the GPU with a full refresh
}

void UYaletownDrivingFxComponent::UpdateSkids(const UYaletownVehicleRigComponent* Rig, float Slip, float Wetness)
{
	if (!SkidISM) return;
	const float Strength = FMath::Clamp((Slip - .25f) / .5f, 0.f, 1.f) * (1.f - FMath::SmoothStep(.15f, .5f, Wetness)) * .78f;
	bool bDirty = false;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		FVector P, Up;
		if (Strength < .05f || !Rig->GetRearContact(Side, P, Up)) { bSkidding[Side] = false; continue; }
		if (!bSkidding[Side]) { bSkidding[Side] = true; LastSkid[Side] = P; continue; }
		const FVector D = P - LastSkid[Side];
		const float Len = D.Size();
		if (Len < 28.f) continue;
		LastSkid[Side] = P;
		if (Len > 320.f) continue; // respawn or teleport
		const FQuat Rot = FRotationMatrix::MakeFromZX(Up, D / Len).ToQuat();
		SkidISM->UpdateInstanceTransform(NextSkid, FTransform(Rot, P - D * .5f + Up * 1.6f, FVector(Len / 100.f, .235f, 1.f)), true, false, true);
		SkidISM->SetCustomDataValue(NextSkid, 0, Strength, false);
		SkidISM->SetCustomDataValue(NextSkid, 1, GetWorld()->GetTimeSeconds(), false);
		NextSkid = (NextSkid + 1) % NumSkid;
		bDirty = true;
	}
	if (bDirty) SkidISM->MarkRenderStateDirty();
}

void UYaletownDrivingFxComponent::UpdateRain(float Dt, const FVector& Eye, const FVector& CarVel, float Rain)
{
	if (!RainISM) return;
	const bool bShow = Rain > .04f;
	if (RainISM->IsVisible() != bShow) RainISM->SetVisibility(bShow);
	if (!bShow) return;
	const int32 Active = FMath::RoundToInt(float(NumRain) * FMath::Clamp(Rain, .15f, 1.f));
	// Speed of a drop as seen from the car: it falls, and the car drives into it.
	const FVector Fall(90.f, -60.f, -1450.f);
	const FVector Rel = Fall - CarVel * .85f;
	const FQuat Rot = FRotationMatrix::MakeFromZ(-Rel.GetSafeNormal()).ToQuat();
	const float Streak = FMath::Clamp(Rel.Size() / 1450.f, 1.f, 2.4f) * .62f;
	Xf.Reset(NumRain);
	auto Wrap = [](double V, double Lo, double Hi) { const double S = Hi - Lo; V = FMath::Fmod(V - Lo, S); return (V < 0 ? V + S : V) + Lo; };
	for (int32 i = 0; i < NumRain; ++i)
	{
		if (i >= Active) { Xf.Add(kHidden); continue; }
		FVector& D = Drops[i];
		D += Rel * Dt * (.85f + .3f * (i % 7) / 6.f);
		D.X = Wrap(D.X, -1500., 1500.); D.Y = Wrap(D.Y, -1500., 1500.); D.Z = Wrap(D.Z, -300., 900.);
		const double Near = D.Size2D();
		if (Near < 230.) { Xf.Add(kHidden); continue; }
		const float W = Near > 900. ? .0062f : .0038f; // far drops a little wider so they survive TSR
		Xf.Add(FTransform(Rot, Eye + D, FVector(W, W, Streak)));
	}
	RainISM->BatchUpdateInstancesTransforms(0, Xf, true, false, true);
}

void UYaletownDrivingFxComponent::Throw(TArray<FBit>& Pool, int32& Next, const FVector& Pos, const FVector& Vel, float Life, float Size)
{
	FBit& B = Pool[Next];
	Next = (Next + 1) % Pool.Num();
	B.Pos = Pos; B.Vel = Vel; B.Age = 0.f; B.Life = Life; B.Size = Size; B.Spin = Rng.FRandRange(200.f, 900.f);
}

void UYaletownDrivingFxComponent::DrawBits(TArray<FBit>& Pool, UInstancedStaticMeshComponent* ISM, float Dt, bool bGlass, const FVector& Eye)
{
	if (!ISM) return;
	bool bAny = false;
	Xf.Reset(Pool.Num());
	for (FBit& B : Pool)
	{
		if (B.Age >= B.Life) { Xf.Add(kHidden); continue; }
		bAny = true;
		B.Age += Dt;
		B.Vel.Z -= 981.f * Dt;
		B.Pos += B.Vel * Dt;
		if (B.Pos.Z < BitFloor + 1.f)
		{
			B.Pos.Z = BitFloor + 1.f;
			const float Keep = bGlass ? .3f : .5f;
			B.Vel = FVector(B.Vel.X * Keep, B.Vel.Y * Keep, FMath::Abs(B.Vel.Z) < 60.f ? 0.f : FMath::Abs(B.Vel.Z) * .3f);
		}
		const float Left = 1.f - B.Age / B.Life;
		if (bGlass)
		{
			const bool bLying = B.Pos.Z <= BitFloor + 1.5f;
			const FRotator R(bLying ? 0.f : B.Spin * B.Age, B.Spin, bLying ? 0.f : B.Spin * .7f * B.Age);
			Xf.Add(FTransform(R, B.Pos, FVector(B.Size, B.Size * .7f, .5f) / 100.f * FMath::Min(1.f, Left * 5.f)));
		}
		else
		{
			const float Away = float((Eye - B.Pos).Size());
			const float Len = FMath::Clamp(float(B.Vel.Size()) * .028f, 3.f, 34.f) * FMath::Clamp(Away / 550.f, .25f, 1.f);
			const float W = FMath::Min(B.Size * Left, Away * .0036f); // thin near the camera
			Xf.Add(FTransform(FRotationMatrix::MakeFromX(B.Vel.GetSafeNormal(1.e-4, FVector::ForwardVector)).ToQuat(), B.Pos, FVector(Len, W, W) / 100.f));
		}
	}
	if (ISM->IsVisible() != bAny) ISM->SetVisibility(bAny);
	if (bAny) ISM->BatchUpdateInstancesTransforms(0, Xf, true, false, true);
}

// A hit is a jump in speed no tyre can make. Read only: nothing here pushes the car.
void UYaletownDrivingFxComponent::UpdateCrash(float Dt, APlayerController* PC, APawn* Car, UYaletownVehicleRigComponent* Rig)
{
	const FVector Vel = Car->GetVelocity(), Pos = Car->GetActorLocation();
	const bool bJumped = !bHaveLast || (Pos - LastPos).Size() > FMath::Max(Vel.Size(), LastVel.Size()) * Dt + 150.f; // respawn or travel
	const FVector DV = FVector(Vel.X - LastVel.X, Vel.Y - LastVel.Y, 0.f);
	const float Was = float(LastVel.Size2D());
	LastVel = Vel; LastPos = Pos; bHaveLast = true;
	const float Lost = float(DV.Size());
	if (!bJumped && Lost > FMath::Max(90.f, 3500.f * Dt) && Was > 150.f)
	{
		const FVector Dir = -DV / Lost; // towards what was hit
		const FVector From = Pos + FVector(0.f, 0.f, 55.f);
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(CrashFx), false, Car);
		const bool bHit = GetWorld()->SweepSingleByChannel(Hit, From, From + Dir * 330.f, FQuat::Identity, ECC_Vehicle, FCollisionShape::MakeSphere(35.f), Q);
		if (bHit || Lost > 280.f)
		{
			const float Kmh = Lost * .036f, Hard = FMath::Clamp(Kmh / 60.f, 0.f, 1.f);
			const FVector Local = Car->GetActorTransform().InverseTransformVectorNoScale(Dir);
			const float Edge = FMath::Min(235.f / FMath::Max(.01f, FMath::Abs(float(Local.X))), 98.f / FMath::Max(.01f, FMath::Abs(float(Local.Y))));
			const FVector At = bHit ? FVector(Hit.ImpactPoint) : From + Dir * Edge;
			FHitResult Ground;
			BitFloor = GetWorld()->LineTraceSingleByChannel(Ground, At - Dir * 40.f + FVector(0.f, 0.f, 60.f), At - Dir * 40.f - FVector(0.f, 0.f, 250.f), ECC_Vehicle, Q) ? float(Ground.ImpactPoint.Z) : float(Pos.Z);
			const FVector Side = FVector::CrossProduct(FVector::UpVector, Dir);
			auto Fly = [&](float Out, float Wide, float Up) { return Vel * .5f - Dir * Rng.FRandRange(.15f, 1.f) * Out + Side * Rng.FRandRange(-Wide, Wide) + FVector(0.f, 0.f, Rng.FRandRange(.1f, 1.f) * Up); };
			for (int32 i = FMath::RoundToInt(8.f + 110.f * FMath::Sqrt(Hard)); i > 0; --i)
				Throw(Sparks, NextSpark, At + Side * Rng.FRandRange(-85.f, 85.f), Fly(520.f, 950.f, 760.f) * (.55f + .6f * Hard), Rng.FRandRange(.3f, 1.1f), Rng.FRandRange(1.2f, 2.6f));
			if (Kmh > 20.f)
				for (int32 i = FMath::RoundToInt(16.f + 90.f * Hard); i > 0; --i)
					Throw(Glass, NextGlass, At + Side * Rng.FRandRange(-80.f, 80.f) + FVector(0.f, 0.f, 15.f), Fly(330.f, 520.f, 430.f), Rng.FRandRange(6.f, 10.f), Rng.FRandRange(2.4f, 6.5f));
			if (Kmh > 14.f && Smoke.Num())
				for (int32 i = 0; i < 2 + int32(7.f * Hard); ++i)
					Emit(Smoke, NextSmoke, At + Side * Rng.FRandRange(-60.f, 60.f), Fly(70.f, 90.f, 60.f), Rng.FRandRange(.7f, 1.4f), 60.f, .2f + .25f * Hard);
			Rig->AddCameraJolt(Kmh, Local);
			if (Kmh > 6.f && !FApp::IsUnattended()) PC->PlayDynamicForceFeedback(FMath::Clamp(.25f + Hard, 0.f, 1.f), .12f + .25f * Hard, true, true, true, true);
			PendingCrash = FMath::Max(PendingCrash, Kmh);
			UE_LOG(LogTemp, Display, TEXT("CRASH lost_kmh=%.1f from_kmh=%.1f dir=(%.2f,%.2f) hit=%s"), Kmh, Was * .036f, Local.X, Local.Y, bHit && Hit.GetActor() ? *Hit.GetActor()->GetName() : TEXT("-"));
		}
	}
	CrashTest(Dt, Car);
	FVector Eye; FRotator EyeRot;
	PC->GetPlayerViewPoint(Eye, EyeRot);
	DrawBits(Sparks, SparkISM, Dt, false, Eye);
	DrawBits(Glass, GlassISM, Dt, true, Eye);
}

// -CrashTest=kmh drives the car into a block after six seconds, for pictures and checks.
void UYaletownDrivingFxComponent::CrashTest(float Dt, APawn* Car)
{
#if !UE_BUILD_SHIPPING
	static float Kmh = 0.f;
	static const bool bTest = FParse::Value(FCommandLine::Get(), TEXT("CrashTest="), Kmh);
	static bool bDone = false;
	if (!bTest || bDone || GetWorld()->GetTimeSeconds() < 6.) return;
	bDone = true;
	UPrimitiveComponent* Body = Cast<UPrimitiveComponent>(Car->GetRootComponent());
	if (!Body) return;
	const FVector F = Car->GetActorForwardVector().GetSafeNormal2D();
	AActor* Block = GetWorld()->SpawnActor<AActor>();
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Block);
	Block->SetRootComponent(C);
	C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
	C->SetCollisionProfileName(TEXT("BlockAll"));
	C->SetWorldScale3D(FVector(1.f, 6.f, 1.2f));
	C->SetWorldLocationAndRotation(Car->GetActorLocation() + F * (400.f + Kmh / .036f * .5f) + FVector(0.f, 0.f, 40.f), F.Rotation());
	C->RegisterComponent();
	Body->SetPhysicsLinearVelocity(F * (Kmh / .036f));
#endif
}

void UYaletownDrivingFxComponent::UpdateFx(float Dt, APlayerController* PC, APawn* Car, UYaletownVehicleRigComponent* Rig, float Wetness, float Rain)
{
	if (!PC || !Car || !Rig || !GetWorld() || Dt <= 0.f) return;
	FVector Eye; FRotator EyeRot;
	PC->GetPlayerViewPoint(Eye, EyeRot);
	const FVector Vel = Car->GetVelocity();
	const float Slip = Rig->GetTyreSlip();
	const bool bOutside = Rig->GetCameraMode() == 0;

	// The physics contact trails the drawn car at speed, so sprites start from the car itself.
	auto TyreNow = [Rig, Car](int32 Side, FVector& P, FVector& Up)
	{
		if (!Rig->GetRearContact(Side, P, Up)) return false;
		const FVector Local = Car->GetActorTransform().InverseTransformPosition(P);
		P = Car->GetActorTransform().TransformPosition(FVector(-150.f, Side ? 82.f : -82.f, FMath::Clamp(static_cast<float>(Local.Z), -60.f, 20.f)));
		return true;
	};

	UpdateCrash(Dt, PC, Car, Rig);
	UpdateSkids(Rig, Slip, Wetness);

	const float Dry = 1.f - FMath::SmoothStep(.12f, .45f, Wetness);
	const float SmokeRate = bOutside && Slip > .3f ? (Slip - .2f) * Dry * 46.f : 0.f;
	SmokeDebt = SmokeRate > 0.f ? FMath::Min(SmokeDebt + SmokeRate * Dt, 4.f) : 0.f;
	while (SmokeDebt >= 1.f)
	{
		SmokeDebt -= 1.f;
		FVector P, Up;
		if (!TyreNow(NextSmoke & 1, P, Up)) break;
		const FVector Jit(Rng.FRandRange(-16.f, 16.f), Rng.FRandRange(-16.f, 16.f), 12.f);
		Emit(Smoke, NextSmoke, P + Jit, Vel * .32f + Up * Rng.FRandRange(20.f, 75.f) + Jit * 3.f, Rng.FRandRange(.9f, 1.6f), 62.f, FMath::Clamp(Slip, .3f, 1.f) * .62f);
	}
	DrawPuffs(Smoke, SmokeISM, Dt, Eye, 3.4f, 26.f, 1.5f);

	const float Fwd = FVector::DotProduct(Vel, Car->GetActorForwardVector());
	const float Water = FMath::SmoothStep(.3f, .75f, Wetness);
	const float Kick = FMath::Clamp((Fwd - 380.f) / 1700.f, 0.f, 1.f) * Water;
	SprayDebt = bOutside && Kick > .02f ? FMath::Min(SprayDebt + (14.f + 66.f * Kick) * Dt, 4.f) : 0.f;
	while (SprayDebt >= 1.f)
	{
		SprayDebt -= 1.f;
		FVector P, Up;
		if (!TyreNow(NextSpray & 1, P, Up)) break;
		const FVector Back = -Car->GetActorForwardVector() * Rng.FRandRange(25.f, 60.f);
		const FVector Fan(Rng.FRandRange(-60.f, 60.f), Rng.FRandRange(-60.f, 60.f), Rng.FRandRange(60.f, 190.f) * (.5f + Kick));
		Emit(Spray, NextSpray, P + Back + Up * 14.f, Vel * .93f + Fan, Rng.FRandRange(.40f, .75f), 46.f + 40.f * Kick, .11f + .21f * Kick);
	}
	DrawPuffs(Spray, SprayISM, Dt, Eye, 2.8f, -190.f, .12f);

	UpdateRain(Dt, Eye, bOutside || Fwd > 0.f ? Vel : FVector::ZeroVector, Rain);
}
