#include "AmmoSupplyComponent.h"

#include "Components/SkinnedMeshComponent.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"
#include "GunComponent.h"

void UAmmoSupplyComponent::BeginPlay()
{
	Super::BeginPlay();
	UpdateStackDisplay();
}

void UAmmoSupplyComponent::SetRounds(int32 NewRounds)
{
	Rounds = FMath::Max(-1, NewRounds);
	UpdateStackDisplay();
}

int32 UAmmoSupplyComponent::StackLevelsFor(int32 InRounds, int32 InRoundsPerLevel, int32 Levels)
{
	if (InRounds < 0)
	{
		return Levels;
	}
	return FMath::Clamp(FMath::DivideAndRoundUp(InRounds, FMath::Max(1, InRoundsPerLevel)), 0, Levels);
}

void UAmmoSupplyComponent::UpdateStackDisplay() const
{
	const AActor* Owner = GetOwner();
	if (!Owner || StackBonePrefix.IsEmpty())
	{
		return;
	}
	const int32 Shown = GetShownStackLevels();
	// Part meshes that follow BP_Balloon's Mesh (leader pose) take its bone visibility and ignore their own,
	// so hiding on every skinned mesh that has the bones reaches the one that draws the stack either way.
	TInlineComponentArray<USkinnedMeshComponent*> Meshes(Owner);
	for (USkinnedMeshComponent* Mesh : Meshes)
	{
		for (int32 Level = 1; Level <= StackLevels; ++Level)
		{
			const FName Bone(*FString::Printf(TEXT("%s%d"), *StackBonePrefix, Level));
			if (Mesh->GetBoneIndex(Bone) == INDEX_NONE)
			{
				break;   // this mesh has no stack
			}
			if (Level <= Shown)
			{
				Mesh->UnHideBoneByName(Bone);
			}
			else
			{
				Mesh->HideBoneByName(Bone, PBO_None);
			}
		}
	}
}

bool UAmmoSupplyComponent::AcceptsHit(const FHitResult& Hit) const
{
	return HitBones.IsEmpty() || (Hit.GetActor() == GetOwner() && HitBones.Contains(Hit.BoneName));
}

UAmmoSupplyComponent* UAmmoSupplyComponent::FindForHit(const FHitResult& Hit)
{
	// The hit actor itself, or whoever owns it (e.g. an AInteractSwap owns the meshes it swaps).
	for (AActor* Actor = Hit.GetActor(); Actor; Actor = Actor->GetOwner())
	{
		UAmmoSupplyComponent* Supply = Actor->FindComponentByClass<UAmmoSupplyComponent>();
		if (Supply && Supply->AcceptsHit(Hit)) return Supply;
	}
	return nullptr;
}

bool UAmmoSupplyComponent::GiveRound(APawn* InstigatorPawn)
{
	if (!HasRounds() || !InstigatorPawn)
	{
		return false;
	}

	// The gun in the player's hand takes it (a holstered gun keeps what it has).
	UGunComponent* Gun = nullptr;
	TInlineComponentArray<UGunComponent*> Guns(InstigatorPawn);
	for (UGunComponent* Candidate : Guns)
	{
		if (Candidate->IsEquipped())
		{
			Gun = Candidate;
			break;
		}
	}

	if (!Gun || !Gun->LoadRound())
	{
		OnRoundRefused.Broadcast(this, InstigatorPawn);
		return false;
	}

	if (Rounds > 0)
	{
		--Rounds;
		UpdateStackDisplay();
	}
	OnRoundTaken.Broadcast(this, InstigatorPawn);
	return true;
}
