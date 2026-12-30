#include "NemesisCropDuster.h"

#include "Components/StaticMeshComponent.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"
#include "NemesisTargetSubsystem.h"
#include "NemesisBullet.h"
#include "NemesisPlaceholder.h"
#include "NemesisFx.h"
#include "GunSmoke.h"
#include "UObject/ConstructorHelpers.h"

ANemesisCropDuster::ANemesisCropDuster()
{
	BulletClass = ANemesisBullet::StaticClass();
	MaxSpeed = 2500.f;

	// Model (Content/Assets/Enemies/CropDuster.blend). Pivots from the Blender file (Blender +Y = Unreal -Y).
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BodyMesh(TEXT("/Game/Assets/Enemies/FBX/SM_CropDuster_Body.SM_CropDuster_Body"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> EngineMesh(TEXT("/Game/Assets/Enemies/FBX/SM_CropDuster_Engine.SM_CropDuster_Engine"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PropMesh(TEXT("/Game/Assets/Enemies/FBX/SM_CropDuster_Prop.SM_CropDuster_Prop"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> GunMesh(TEXT("/Game/Assets/Enemies/FBX/SM_CropDuster_Gun.SM_CropDuster_Gun"));
	if (NemesisModel::Use(Fuselage, BodyMesh.Object))
	{
		NemesisModel::Use(Engine, EngineMesh.Object);
		NemesisCollision::None(Wings); // the body mesh has the wings
		Wings->SetVisibility(false);
		// The prop's pivot in CropDuster.blend (3.4 m, then 4.0 m and 4.5 m as the engine got longer, 2026-12-06).
		if (UStaticMeshComponent* P = MakePart(TEXT("Prop"), PropMesh.Object, FVector(450.f, 0.f, 0.f)))
		{
			Props.Add(P);
			EngineZones.Add(P);
		}
		Turret = MakePart(TEXT("Turret"), GunMesh.Object, FVector(-90.f, 0.f, 80.f));
	}
	else
	{
		static ConstructorHelpers::FObjectFinder<UMaterialInterface> Red(TEXT("/Game/Assets/Nemesis/MI_Nemesis_Red.MI_Nemesis_Red"));
		Fuselage->SetMaterial(0, Red.Object); // cube fallback: red body tells it apart from the bomber
	}
}

void ANemesisCropDuster::Launch(ANemesisAirship* InAirship)
{
	Super::Launch(InAirship);
	BurstTimer = BurstCooldown * 0.5f;
}

FVector ANemesisCropDuster::GetSlotLocation() const
{
	UNemesisTargetSubsystem* T = UNemesisTargetSubsystem::Get(this);
	const AActor* B = T ? T->GetBalloon() : nullptr;
	if (!B) return GetActorLocation();
	const FVector Fwd = GetBalloonForward();
	const FVector Right = FVector::CrossProduct(FVector::UpVector, Fwd);
	// Rank among the flying crop dusters on this side (older first): 0 takes the normal slot,
	// the next ones sit behind it, ahead of it, further behind...
	int32 Rank = 0;
	for (TActorIterator<ANemesisCropDuster> It(GetWorld()); It; ++It)
	{
		if (*It != this && !It->IsDown() && It->GetSide() == Side && It->GetUniqueID() < GetUniqueID()) ++Rank;
	}
	const float Step = Rank == 0 ? 0.f : ((Rank % 2 == 1) ? -1.f : 1.f) * ((Rank + 1) / 2);
	return B->GetActorLocation() + Fwd * (AheadDistance + Step * SlotSpacing) + Right * (SideDistance * Side);
}

void ANemesisCropDuster::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	TickExhaust(DeltaSeconds);
	// The automatic turret keeps its barrels on the basket.
	UNemesisTargetSubsystem* T = UNemesisTargetSubsystem::Get(this);
	if (Turret && !IsDown() && T && T->GetBalloon())
	{
		const FVector To = T->GetBasketLocation() - Turret->GetComponentLocation();
		const FRotator Want(FMath::Clamp(To.Rotation().Pitch, -30.f, 45.f), To.Rotation().Yaw, 0.f);
		Turret->SetWorldRotation(FMath::RInterpTo(Turret->GetComponentRotation(), Want, DeltaSeconds, 6.f));
	}
}

namespace
{
	// Tops of the exhaust stacks in SM_CropDuster_Engine (CropDuster.blend, 2026-12-06), engine space, cm;
	// three per side, bent pipes from the lower casing that curve out and up, 40 cm apart.
	// Index 0..2: left (-Y), 3..5: right (+Y).
	const FVector ExhaustTips[] = {
		FVector(265.f, -170.f, 17.f), FVector(305.f, -172.f, 15.f), FVector(345.f, -173.f, 14.f),
		FVector(265.f, 170.f, 17.f), FVector(305.f, 172.f, 15.f), FVector(345.f, 173.f, 14.f) };
}

void ANemesisCropDuster::TickExhaust(float DeltaSeconds)
{
	if (IsDown() || !Engine || !Engine->GetStaticMesh() || Props.IsEmpty()) return; // cube fallback: no stacks
	ExhaustTimer -= DeltaSeconds;
	if (ExhaustTimer > 0.f) return;
	ExhaustTimer = FMath::FRandRange(ExhaustIntervalMin, FMath::Max(ExhaustIntervalMin, ExhaustIntervalMax));
	AGunSmoke* Flame = ExhaustFlame.Get();
	if (!Flame) { Flame = NemesisFx::Spawn(GetWorld(), NemesisFx::EKind::ExhaustFlame); ExhaustFlame = Flame; }
	if (!Flame) return;
	const FGunSmokePuffs F = NemesisFx::Puffs(NemesisFx::EKind::ExhaustFlame);
	const FTransform& T = Engine->GetComponentTransform();
	for (const FVector& Tip : ExhaustTips)
	{
		// A cough: a tongue of flame out of every stack (no smoke: the stacks only burn, 2026-12-06).
		const FVector Dir = T.TransformVectorNoScale(FVector(0.f, Tip.Y > 0.f ? 0.27f : -0.27f, 0.96f));
		const FVector At = T.TransformPosition(Tip);
		Flame->Emit(F, 3, At + Dir * 5.f, Dir, Velocity);
	}
}

void ANemesisCropDuster::EndPlay(const EEndPlayReason::Type Reason)
{
	// The last flames fade on their own, then the effect actor goes.
	if (AGunSmoke* Flame = ExhaustFlame.Get()) Flame->SetLifeSpan(NemesisFx::Puffs(NemesisFx::EKind::ExhaustFlame).LifeMax + 0.5f);
	Super::EndPlay(Reason);
}

void ANemesisCropDuster::TickAttack(float DeltaSeconds)
{
	if (ShotsLeft > 0)
	{
		ShotTimer -= DeltaSeconds;
		if (ShotTimer <= 0.f)
		{
			FireBullet();
			--ShotsLeft;
			ShotTimer = BulletInterval;
		}
		return;
	}

	// Holds its side for good (design). Overshot (the balloon braked or turned): no attacks until
	// back in the slot.
	if (!IsInSlot(SlotTolerance)) return;

	BurstTimer -= DeltaSeconds;
	if (!bWarned && BurstTimer <= BurstWarningTime)
	{
		bWarned = true;
		OnBurstWarning();
	}
	if (BurstTimer <= 0.f)
	{
		ShotsLeft = BulletsPerBurst;
		ShotTimer = 0.f;
		BurstTimer = BurstCooldown;
		bWarned = false;
	}
}

void ANemesisCropDuster::FireBullet()
{
	UNemesisTargetSubsystem* A = UNemesisTargetSubsystem::Get(this);
	if (!A || !BulletClass) return;
	// From the turret's barrels when the model is in, else from the nose.
	const FVector Muzzle = Turret ? Turret->GetComponentLocation() + Turret->GetForwardVector() * 120.f + FVector(0.f, 0.f, 30.f)
		: Engine->GetComponentLocation();
	// Straight at the basket, no lead and no drop compensation (team decision), plus spread.
	const FVector Aim = (A->GetBasketLocation() - Muzzle).GetSafeNormal();
	const FVector Dir = FMath::VRandCone(Aim, FMath::DegreesToRadians(SpreadDegrees));

	FActorSpawnParameters Params;
	Params.Owner = this;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (ANemesisBullet* Bullet = GetWorld()->SpawnActor<ANemesisBullet>(BulletClass, Muzzle, Dir.Rotation(), Params))
	{
		Bullet->Fire(Dir);
	}
}
