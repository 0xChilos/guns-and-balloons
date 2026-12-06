#include "NemesisPlane.h"

#include "NemesisRadarSubsystem.h"
#include "Components/PointLightComponent.h"
#include "EngineUtils.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "FirstPersonCameraPawn.h"
#include "NemesisAirship.h"
#include "NemesisBeacon.h"
#include "NemesisFlak.h"
#include "NemesisTowerCannon.h"
#include "NemesisPlaceholder.h"
#include "NemesisTargetSubsystem.h"
#include "RevolverComponent.h"
#include "RifleComponent.h"
#include "ShotgunComponent.h"
#include "UObject/ConstructorHelpers.h"
#include "Engine/StaticMesh.h"
#include "GunSmoke.h"

ANemesisPlane::ANemesisPlane()
{
	PrimaryActorTick.bCanEverTick = true;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Iron(TEXT("/Game/Assets/Nemesis/MI_Nemesis_Iron.MI_Nemesis_Iron"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Canvas(TEXT("/Game/Assets/Nemesis/MI_Nemesis_Canvas.MI_Nemesis_Canvas"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Glow(TEXT("/Game/Assets/Nemesis/MI_Nemesis_Glow.MI_Nemesis_Glow"));

	// Placeholder: 4 m fuselage, 8 m wings, glowing engine cube on the nose (separate hit zone).
	Fuselage = MakeCube(TEXT("Fuselage"), FVector::ZeroVector, FVector(4.f, 0.9f, 0.9f), Iron.Object);
	Wings = MakeCube(TEXT("Wings"), FVector(30.f, 0.f, 20.f), FVector(1.2f, 8.f, 0.15f), Canvas.Object);
	// Wider and taller than the fuselage, so it shows around it even from behind.
	Engine = MakeCube(TEXT("Engine"), FVector(240.f, 0.f, 0.f), FVector(0.8f, 1.5f, 1.3f), Glow.Object);
	EngineZones.Add(Engine);

	FireLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FireLight"));
	FireLight->SetupAttachment(Root);
	FireLight->SetRelativeLocation(FVector(0.f, 0.f, 80.f));
	FireLight->SetLightColor(FLinearColor(1.f, 0.45f, 0.1f));
	FireLight->SetAttenuationRadius(1500.f);
	FireLight->SetCastShadows(false);
	FireLight->SetVisibility(false);
}

UStaticMeshComponent* ANemesisPlane::MakePart(const TCHAR* Name, UStaticMesh* Mesh, const FVector& Location)
{
	if (!Mesh) return nullptr;
	UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
	C->SetupAttachment(Root);
	C->SetStaticMesh(Mesh);
	C->SetRelativeLocation(Location);
	NemesisCollision::Shootable(C);
	return C;
}

UStaticMeshComponent* ANemesisPlane::MakeCube(const TCHAR* Name, const FVector& Location, const FVector& SizeM, UMaterialInterface* Material)
{
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
	C->SetupAttachment(Root);
	C->SetStaticMesh(Cube.Object);
	if (Material) C->SetMaterial(0, Material);
	C->SetRelativeLocation(Location);
	C->SetRelativeScale3D(SizeM); // the engine cube is 1 m
	// Bullets (Visibility traces) hit it; nothing else collides.
	C->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	C->SetCollisionObjectType(ECC_WorldDynamic);
	C->SetCollisionResponseToAllChannels(ECR_Ignore);
	C->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	C->SetGenerateOverlapEvents(false);
	C->SetCanEverAffectNavigation(false);
	return C;
}

void ANemesisPlane::Launch(ANemesisAirship* InAirship)
{
	Airship = InAirship;
	FixedZ = GetActorLocation().Z;
	EngineHealth = 1.f;
	FuselageHealth = 1.f;
	Velocity = GetBalloonForward() * MaxSpeed * 0.5f; // leaves the hangar already moving
	// Size for avoidance: a circle around all parts about the actor's origin (whatever the yaw),
	// and the half height around its altitude.
	const FBox Local = CalculateComponentsBoundingBoxInLocalSpace(true);
	double R = 100.0, H = 50.0;
	for (const double X : { Local.Min.X, Local.Max.X })
	{
		for (const double Y : { Local.Min.Y, Local.Max.Y }) R = FMath::Max(R, FMath::Sqrt(X * X + Y * Y));
	}
	H = FMath::Max3(H, FMath::Abs(Local.Min.Z), FMath::Abs(Local.Max.Z));
	BodyRadius = static_cast<float>(R);
	BodyHalfHeight = static_cast<float>(H);
	bClearOfAirship = InAirship == nullptr; // a plane from the hangar starts inside the airship
	OnTakePointDamage.AddUniqueDynamic(this, &ANemesisPlane::HandlePointDamage);
}

FVector ANemesisPlane::GetBalloonForward() const
{
	UNemesisTargetSubsystem* T = UNemesisTargetSubsystem::Get(this);
	return T && T->GetBalloon() ? T->GetBalloonForward() : GetActorForwardVector();
}

void ANemesisPlane::SetRouteTarget(const FVector& Point)
{
	bOnRoute = true;
	RouteTarget = Point;
}

void ANemesisPlane::ClearRouteTarget()
{
	bOnRoute = false;
}

bool ANemesisPlane::IsInSlot(float Tolerance) const
{
	return FVector::DistXY(GetActorLocation(), GetSlotLocation()) <= Tolerance;
}

void ANemesisPlane::Leave()
{
	if (bLeaving || bDown) return;
	bLeaving = true;
	StateTime = 0.f;
}

void ANemesisPlane::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	StateTime += DeltaSeconds;

	UNemesisTargetSubsystem* T = UNemesisTargetSubsystem::Get(this);
	if (!T || !T->GetBalloon())
	{
		Destroy();
		return;
	}
	if (bDown)
	{
		Fall(DeltaSeconds);
		return;
	}
	Fly(DeltaSeconds);
	TickBodySmoke(DeltaSeconds);
	if (bLeaving)
	{
		if (StateTime > LeaveTime) Destroy();
		return;
	}
	if (!bOnRoute) TickAttack(DeltaSeconds);
}

void ANemesisPlane::Fly(float DeltaSeconds)
{
	for (UStaticMeshComponent* P : Props)
	{
		if (P) P->AddLocalRotation(FRotator(0.f, 0.f, PropSpinSpeed * DeltaSeconds));
	}
	UNemesisTargetSubsystem* A = UNemesisTargetSubsystem::Get(this);
	const FVector Pos = GetActorLocation();
	FVector DesiredVel;
	if (bLeaving)
	{
		DesiredVel = GetActorForwardVector() * MaxSpeed;
	}
	else if (bOnRoute)
	{
		const FVector ToPoint = FVector(RouteTarget.X - Pos.X, RouteTarget.Y - Pos.Y, 0.f);
		DesiredVel = ToPoint.GetSafeNormal() * FMath::Min(PatrolSpeed, ToPoint.Size() * 2.f);
	}
	else
	{
		// Match the balloon's velocity and close the slot error; only XY (fixed altitude).
		const FVector Error = GetSlotLocation() - Pos;
		DesiredVel = A->GetBalloonVelocity() + FVector(Error.X, Error.Y, 0.f) * SlotGain;
		DesiredVel.Z = 0.f;
		DesiredVel = DesiredVel.GetClampedToMaxSize(MaxSpeed);
	}
	if (!bClearOfAirship)
	{
		// Out of the hangar yet? Until then the airship is not an obstacle (it would throw it out).
		FVector Centre, Extent;
		ANemesisAirship* Air = Airship.Get();
		if (!Air) bClearOfAirship = true;
		else
		{
			Air->GetActorBounds(true, Centre, Extent);
			const bool bInside = FMath::Abs(Pos.X - Centre.X) < Extent.X + BodyRadius && FMath::Abs(Pos.Y - Centre.Y) < Extent.Y + BodyRadius
				&& FMath::Abs(Pos.Z - Centre.Z) < Extent.Z + BodyHalfHeight;
			bClearOfAirship = !bInside;
		}
	}
	DesiredVel = Avoid(Pos, DesiredVel);
	Velocity = FMath::VInterpConstantTo(Velocity, DesiredVel, DeltaSeconds, Acceleration);
	Velocity.Z = 0.f;

	FVector NewPos = Pos + Velocity * DeltaSeconds;
	// A body hit's jink: a sideways kick that fades out, on top of the flight (the slot pulls it back after).
	// The wobble: a damped rocking, like a plane shoved by a gust. It banks into the jink, then roll and
	// yaw swing back and forth at one slow rate (yaw a quarter swing behind roll), each swing smaller.
	FRotator Wobble = FRotator::ZeroRotator;
	if (DodgeLeft > 0.f)
	{
		const float Done01 = 1.f - DodgeLeft / DodgeTime;
		// Sideways push eases in and out over the first ~70% of the wobble.
		NewPos += DodgeVelocity * FMath::Sin(PI * FMath::Min(1.f, Done01 * 1.4f)) * DeltaSeconds;
		const float Phase = 2.f * PI * DodgeWobbles * Done01;
		const float Fade = FMath::SmoothStep(0.f, 0.05f, Done01) * FMath::Square(1.f - Done01);
		Wobble.Roll = DodgeSign * DodgeBank * FMath::Cos(Phase) * Fade;
		Wobble.Yaw = DodgeSign * DodgeYaw * FMath::Sin(Phase) * Fade;
		Wobble.Pitch = DodgePitch * FMath::Sin(2.f * Phase) * Fade;
		DodgeLeft -= DeltaSeconds;
	}
	// Ease towards the target attitude, so a new hit mid-wobble (or the wobble's end) never snaps.
	Wobble = FMath::RInterpTo(LastWobble, Wobble, DeltaSeconds, 10.f);
	NewPos.Z = FixedZ;
	NewPos = KeepClear(NewPos);

	// Nose follows the flight direction; when hovering in the slot, the balloon's heading.
	// Planes never turn around (design): drifting back or sideways keeps the nose forward.
	const FVector Fwd = GetBalloonForward();
	FVector Face = Velocity.SizeSquared() > FMath::Square(150.f) ? Velocity : Fwd;
	if (bOnRoute) Face = Velocity.SizeSquared() > 1.f ? Velocity : GetActorForwardVector(); // patrolling: nose along the route
	else if (!bLeaving && FVector::DotProduct(Face.GetSafeNormal(), Fwd) < 0.5f) Face = Fwd;
	FRotator Steady = GetActorRotation();
	Steady.Yaw -= LastWobble.Yaw;
	FRotator Rot = FMath::RInterpTo(FRotator(0.f, Steady.Yaw, 0.f), FRotator(0.f, Face.Rotation().Yaw, 0.f), DeltaSeconds, 2.f);
	LastWobble = Wobble;
	Rot.Yaw += Wobble.Yaw;
	Rot.Pitch = Wobble.Pitch;
	Rot.Roll = Wobble.Roll;
	SetActorLocationAndRotation(NewPos, Rot);
}

namespace
{
	/** XY distance from P to a bounds box grown by Margin: > 0 outside, < 0 inside (depth to the
	 *  nearest side). OutAway points out of the box. */
	float PlaneBoxDistanceXY(const FVector& P, const FVector& Centre, const FVector& Extent, float Margin, FVector& OutAway)
	{
		const double Dx = P.X - Centre.X, Dy = P.Y - Centre.Y;
		const double Qx = FMath::Abs(Dx) - (Extent.X + Margin), Qy = FMath::Abs(Dy) - (Extent.Y + Margin);
		const double Sx = Dx >= 0.0 ? 1.0 : -1.0, Sy = Dy >= 0.0 ? 1.0 : -1.0;
		if (Qx > 0.0 || Qy > 0.0)
		{
			const FVector Out(FMath::Max(Qx, 0.0) * Sx, FMath::Max(Qy, 0.0) * Sy, 0.0);
			const double Len = Out.Size();
			OutAway = Out / Len;
			return static_cast<float>(Len);
		}
		OutAway = Qx > Qy ? FVector(Sx, 0.0, 0.0) : FVector(0.0, Sy, 0.0);
		return static_cast<float>(FMath::Max(Qx, Qy));
	}

	void AddPlaneObstacle(const AActor* A, TArray<TPair<FVector, FVector>>& Out)
	{
		if (!A) return;
		FVector Centre, Extent;
		A->GetActorBounds(true, Centre, Extent); // colliding parts: skips searchlight beams and the like
		if (Extent.IsNearlyZero()) A->GetActorBounds(false, Centre, Extent);
		if (!Extent.IsNearlyZero()) Out.Emplace(Centre, Extent);
	}
}

void ANemesisPlane::GetObstacles(TArray<TPair<FVector, FVector>>& Out) const
{
	if (UNemesisTargetSubsystem* T = UNemesisTargetSubsystem::Get(this))
	{
		if (const AActor* B = T->GetBalloon())
		{
			FVector Centre, Extent;
			B->GetActorBounds(false, Centre, Extent);
			Out.Emplace(Centre, Extent);
		}
	}
	UWorld* World = GetWorld();
	for (TActorIterator<ANemesisAirship> It(World); It; ++It)
	{
		if (bClearOfAirship || *It != Airship.Get()) AddPlaneObstacle(*It, Out);
	}
	for (TActorIterator<ANemesisTowerCannon> It(World); It; ++It) AddPlaneObstacle(*It, Out);
	for (TActorIterator<ANemesisBeacon> It(World); It; ++It) AddPlaneObstacle(*It, Out);
	for (TActorIterator<ANemesisFlak> It(World); It; ++It) AddPlaneObstacle(*It, Out);
}

FVector ANemesisPlane::Avoid(const FVector& Pos, FVector DesiredVel) const
{
	// Around obstacles: only when the plane's altitude overlaps them (bombers fly above the balloon).
	TArray<TPair<FVector, FVector>> Obstacles;
	GetObstacles(Obstacles);
	for (const TPair<FVector, FVector>& O : Obstacles)
	{
		const FVector& Centre = O.Key;
		const FVector& Extent = O.Value;
		if (FMath::Abs(Pos.Z - Centre.Z) >= Extent.Z + BodyHalfHeight + ObstacleClearance) continue;
		FVector Away;
		const float Dist = PlaneBoxDistanceXY(Pos, Centre, Extent, BodyRadius + ObstacleClearance, Away);
		if (Dist >= ObstacleAvoidDistance) continue;
		const float Inward = FVector::DotProduct(DesiredVel, Away);
		if (Inward < 0.f)
		{
			// Drop the part of the course that goes into the obstacle and slide round it instead,
			// on the side the plane was already heading for, keeping its speed.
			DesiredVel -= Away * Inward;
			FVector Tangent = FVector::CrossProduct(FVector::UpVector, Away);
			if (FVector::DotProduct(Tangent, DesiredVel) < 0.f) Tangent = -Tangent;
			DesiredVel += Tangent * -Inward;
		}
		if (Dist < 0.f) DesiredVel += Away * AvoidGain * -Dist;
	}
	// Away from other flying planes at a similar altitude.
	for (TActorIterator<ANemesisPlane> It(GetWorld()); It; ++It)
	{
		const ANemesisPlane* Other = *It;
		if (Other == this || Other->IsDown()) continue;
		const FVector OtherPos = Other->GetActorLocation();
		if (FMath::Abs(Pos.Z - OtherPos.Z) > BodyHalfHeight + Other->BodyHalfHeight + PlaneClearance) continue;
		FVector Away(Pos.X - OtherPos.X, Pos.Y - OtherPos.Y, 0.f);
		const float Dist = Away.Size();
		const float Keep = BodyRadius + Other->BodyRadius + PlaneClearance;
		if (Dist >= Keep) continue;
		// Exactly on top of each other: split sideways, by id so the two pick opposite sides.
		Away = Dist > 1.f ? Away / Dist
			: FVector::CrossProduct(FVector::UpVector, GetBalloonForward()) * (GetUniqueID() < Other->GetUniqueID() ? 1.f : -1.f);
		DesiredVel += Away * AvoidGain * (Keep - Dist);
	}
	return DesiredVel.GetClampedToMaxSize(MaxSpeed);
}

FVector ANemesisPlane::KeepClear(FVector NewPos) const
{
	// Never inside an obstacle, whatever the steering did: out to its edge.
	TArray<TPair<FVector, FVector>> Obstacles;
	GetObstacles(Obstacles);
	for (const TPair<FVector, FVector>& O : Obstacles)
	{
		if (FMath::Abs(NewPos.Z - O.Key.Z) >= O.Value.Z + BodyHalfHeight) continue;
		FVector Away;
		const float Dist = PlaneBoxDistanceXY(NewPos, O.Key, O.Value, BodyRadius, Away);
		if (Dist < 0.f) NewPos += Away * -Dist;
	}
	for (TActorIterator<ANemesisPlane> It(GetWorld()); It; ++It)
	{
		const ANemesisPlane* Other = *It;
		if (Other == this || Other->IsDown()) continue;
		const FVector OtherPos = Other->GetActorLocation();
		if (FMath::Abs(NewPos.Z - OtherPos.Z) > BodyHalfHeight + Other->BodyHalfHeight) continue;
		FVector Away(NewPos.X - OtherPos.X, NewPos.Y - OtherPos.Y, 0.f);
		const float Dist = Away.Size();
		const float Touch = BodyRadius + Other->BodyRadius;
		if (Dist >= Touch) continue;
		// Each of the two moves half the overlap.
		Away = Dist > 1.f ? Away / Dist
			: FVector::CrossProduct(FVector::UpVector, GetBalloonForward()) * (GetUniqueID() < Other->GetUniqueID() ? 1.f : -1.f);
		NewPos += Away * (Touch - Dist) * 0.5f;
	}
	return NewPos;
}

void ANemesisPlane::Fall(float DeltaSeconds)
{
	Velocity.Z -= 980.f * DeltaSeconds;
	SetActorLocationAndRotation(GetActorLocation() + Velocity * DeltaSeconds,
		GetActorRotation() + FRotator(-25.f * DeltaSeconds, 0.f, 90.f * DeltaSeconds));

	// Black smoke pours from the dead engine; a burning plane trails flames from the fuselage too.
	const FVector Up = FVector::UpVector;
	SmokeStream.Tick(DeltaSeconds, (FireStream.IsActive() ? Fuselage : Engine)->Bounds.Origin, Up, Velocity);
	if (FireStream.IsActive())
	{
		FireStream.Tick(DeltaSeconds, Fuselage->Bounds.Origin + FVector(0.f, 0.f, 40.f), Up, Velocity);
		FireLight->SetIntensity(FMath::FRandRange(25000.f, 70000.f));
	}

	if (StateTime > FallTime)
	{
		NemesisFx::Explosion(GetWorld(), GetActorLocation(), 1.6f);
		Destroy();
	}
}

void ANemesisPlane::GoDown(bool bEngine)
{
	bDown = true;
	UNemesisRadarSubsystem::RemoveFromRadar(this); // it still falls for FallTime, but is no threat
	StateTime = 0.f;
	BodySmokeStream.Stop(); // the falling plane's smoke and fire take over
	DodgeLeft = 0.f;
	SmokeStream.Start(GetWorld(), NemesisFx::EKind::EngineSmoke, bEngine ? 32.f : 20.f); // dense: the plane falls fast
	if (!bEngine)
	{
		FireStream.Start(GetWorld(), NemesisFx::EKind::Fire, 40.f);
		FireLight->SetVisibility(true);
		NemesisFx::Explosion(GetWorld(), Fuselage->Bounds.Origin, 0.8f); // the fuel catching
	}
	OnPlaneDowned(bEngine);
}

void ANemesisPlane::EndPlay(const EEndPlayReason::Type Reason)
{
	SmokeStream.Stop();
	FireStream.Stop();
	BodySmokeStream.Stop();
	Super::EndPlay(Reason);
}

int32 ANemesisPlane::FuselageHitsFor(AActor* DamageCauser)
{
	// Gun bullets name the shooter as the causer; the gun is the one in the shooter's hand.
	const AFirstPersonCameraPawn* Pawn = Cast<AFirstPersonCameraPawn>(DamageCauser);
	const UGunComponent* Gun = Pawn ? Pawn->GetActiveGun() : nullptr;
	if (Cast<URevolverComponent>(Gun)) return RevolverFuselageHits;
	if (Cast<URifleComponent>(Gun)) return RifleFuselageHits;
	if (Cast<UShotgunComponent>(Gun))
	{
		const double Now = GetWorld()->GetTimeSeconds();
		const bool bSameShot = LastShotgunHitTime >= 0.0 && Now - LastShotgunHitTime <= ShotgunPelletWindow;
		LastShotgunHitTime = Now;
		return bSameShot ? 0 : ShotgunFuselageHits;
	}
	return OtherFuselageHits;
}

void ANemesisPlane::HandlePointDamage(AActor* DamagedActor, float Damage, AController* InstigatedBy, FVector HitLocation,
	UPrimitiveComponent* HitComponent, FName BoneName, FVector ShotFromDirection, const UDamageType* DamageType, AActor* DamageCauser)
{
	if (bDown || Damage <= 0.f) return;
	if (EngineZones.Contains(HitComponent))
	{
		// One hit on any engine, from any weapon.
		EngineHealth = 0.f;
		UE_LOG(LogTemp, Log, TEXT("%s engine hit: down"), *GetName());
		GoDown(true);
		return;
	}

	const int32 Hits = FuselageHitsFor(DamageCauser);
	// Every bullet or pellet leaves its hole and splinters (feedback: the body was hit, not the engine).
	ReactToBodyHit(HitComponent, HitLocation, ShotFromDirection);
	if (Hits <= 0) return; // another pellet of the same shotgun shot
	FuselageHealth = FMath::Max(0.f, FuselageHealth - 1.f / Hits);
	UE_LOG(LogTemp, Log, TEXT("%s fuselage hit (1/%d): %.2f left"), *GetName(), Hits, FuselageHealth);
	if (FuselageHealth <= KINDA_SMALL_NUMBER)
	{
		UE_LOG(LogTemp, Log, TEXT("%s fuselage destroyed: on fire"), *GetName());
		GoDown(false);
		return;
	}
	// Still flying: it jinks to one side, banking, then flies back to its slot.
	DodgeSign = FMath::RandBool() ? 1.f : -1.f;
	const FVector Right = FVector::CrossProduct(FVector::UpVector, GetBalloonForward()).GetSafeNormal();
	DodgeVelocity = Right * DodgeSign * DodgeSpeed;
	DodgeLeft = DodgeTime;
}

void ANemesisPlane::ReactToBodyHit(UPrimitiveComponent* HitComponent, const FVector& HitLocation, const FVector& ShotDirection)
{
	UWorld* World = GetWorld();
	if (!World) return;
	// The surface at the hit: trace the hit part along the shot both ways and keep the face nearest the hit.
	FVector Point = HitLocation;
	FVector Normal = -ShotDirection.GetSafeNormal();
	if (Normal.IsNearlyZero()) Normal = (HitLocation - GetActorLocation()).GetSafeNormal();
	if (HitComponent)
	{
		const FVector D = ShotDirection.GetSafeNormal();
		FCollisionQueryParams Params(SCENE_QUERY_STAT(PlaneHole), true);
		double Best = 80.0;
		for (const double Sign : { 1.0, -1.0 })
		{
			FHitResult Hit;
			if (!D.IsNearlyZero() && HitComponent->LineTraceComponent(Hit, HitLocation - D * Sign * 60.0, HitLocation + D * Sign * 60.0, Params))
			{
				const double Dist = FVector::Dist(Hit.ImpactPoint, HitLocation);
				if (Dist < Best) { Best = Dist; Point = Hit.ImpactPoint; Normal = Hit.ImpactNormal; }
			}
		}
	}

	// The hole: a thin dark disc on the surface, carried by the part that was hit.
	static TWeakObjectPtr<UStaticMesh> DiscMesh;
	static TWeakObjectPtr<UMaterialInterface> DarkMaterial;
	if (!DiscMesh.IsValid()) DiscMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (!DarkMaterial.IsValid()) DarkMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Assets/Nemesis/MI_Nemesis_Dark.MI_Nemesis_Dark"));
	USceneComponent* Carrier = HitComponent ? static_cast<USceneComponent*>(HitComponent) : Root.Get();
	UStaticMeshComponent* HoleMark = nullptr;
	if (Holes.Num() < MaxHoles)
	{
		HoleMark = NewObject<UStaticMeshComponent>(this);
		HoleMark->SetStaticMesh(DiscMesh.Get());
		if (DarkMaterial.IsValid()) HoleMark->SetMaterial(0, DarkMaterial.Get());
		HoleMark->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		HoleMark->SetGenerateOverlapEvents(false);
		HoleMark->SetCastShadow(false);
		HoleMark->SetCanEverAffectNavigation(false);
		HoleMark->SetMobility(EComponentMobility::Movable);
		HoleMark->RegisterComponent();
		AddInstanceComponent(HoleMark);
		Holes.Add(HoleMark);
	}
	else
	{
		HoleMark = Holes[NextHole];
		NextHole = (NextHole + 1) % Holes.Num();
		HoleMark->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
	}
	if (HoleMark)
	{
		const float Size = HoleSize * FMath::FRandRange(0.8f, 1.2f);
		HoleMark->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(Normal).Rotator(), Point + Normal * 1.f,
			FVector(Size / 100.f, Size / 100.f, 0.03f))); // the basic cylinder is 1 m across, 1 m tall
		HoleMark->AttachToComponent(Carrier, FAttachmentTransformRules::KeepWorldTransform);
	}

	// Splinters and dust thrown out of the hole.
	if (AGunSmoke* Dust = NemesisFx::Spawn(World, NemesisFx::EKind::HitDust))
	{
		const FGunSmokePuffs P = NemesisFx::Puffs(NemesisFx::EKind::HitDust);
		Dust->Emit(P, 6, Point + Normal * 10.f, Normal, Velocity);
		Dust->SetLifeSpan(P.LifeMax + 0.5f);
	}
}

void ANemesisPlane::TickBodySmoke(float DeltaSeconds)
{
	if (bDown || Holes.IsEmpty() || FuselageHealth >= 1.f) return;
	if (!BodySmokeStream.IsActive()) BodySmokeStream.Start(GetWorld(), NemesisFx::EKind::BodySmoke, 0.f);
	// From the newest hole; thin after one hit, thick just before the body gives out.
	BodySmokeStream.Rate = BodySmokeRate * (1.f - FuselageHealth);
	const UStaticMeshComponent* Newest = Holes.Num() < MaxHoles ? Holes.Last().Get() : Holes[(NextHole + Holes.Num() - 1) % Holes.Num()].Get();
	if (!Newest) return;
	const FVector Out = Newest->GetUpVector();
	BodySmokeStream.Tick(DeltaSeconds, Newest->GetComponentLocation() + Out * 15.f, (Out + FVector::UpVector).GetSafeNormal(), Velocity);
}
