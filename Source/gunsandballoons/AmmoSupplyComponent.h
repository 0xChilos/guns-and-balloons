#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AmmoSupplyComponent.generated.h"

class UAmmoSupplyComponent;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnAmmoRoundTaken, UAmmoSupplyComponent*, Supply, APawn*, InstigatorPawn);

/**
 * Hands out ammo one round per click. Add it to any actor the player can aim at (an ammo crate,
 * the ammo pouch on the basket wall, ...): RMB on that actor, or any actor it owns, gives the
 * player's equipped gun a single round (UGunComponent::LoadRound). There is no reload key.
 * Every gun takes the same rounds for now: ammo types are not designed yet.
 *
 * Works on its own or alongside IInteractable on the same actor (e.g. AInteractSwap opens the
 * crate on the first click and the same click already takes a round).
 *
 * On a big actor only part of it is the supply: HitBones limits it to those bones of the actor's skinned
 * mesh (BP_Balloon: the ammo box on the weapon wall, bones ammo_box and ammo_lid).
 */
UCLASS(ClassGroup = (Weapon), meta = (BlueprintSpawnableComponent))
class GUNSANDBALLOONS_API UAmmoSupplyComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	/** True while there is ammo left to take. */
	UFUNCTION(BlueprintPure, Category = "Ammo")
	bool HasRounds() const { return Rounds != 0; }

	/** Rounds left; -1 means unlimited. */
	UFUNCTION(BlueprintPure, Category = "Ammo")
	int32 GetRounds() const { return Rounds; }

	/** Sets the rounds left; -1 = unlimited (the run's ammo, UBalloonRunSubsystem). Updates the stack display. */
	UFUNCTION(BlueprintCallable, Category = "Ammo")
	void SetRounds(int32 NewRounds);

	/**
	 * How many stack levels to show for Rounds: every started RoundsPerLevel shows one more level (1..10 rounds = 1,
	 * 11..20 = 2, ...), capped at Levels. Unlimited (-1) shows them all, empty shows none.
	 */
	static int32 StackLevelsFor(int32 InRounds, int32 InRoundsPerLevel, int32 Levels);

	/** Stack levels shown now (0..StackLevels). */
	UFUNCTION(BlueprintPure, Category = "Ammo|Display")
	int32 GetShownStackLevels() const { return StackLevelsFor(Rounds, RoundsPerLevel, StackLevels); }

	/**
	 * Give one round to the pawn's equipped gun. Returns false, taking nothing, if the supply is empty
	 * or the gun cannot take another round (every chamber live or already queued).
	 */
	UFUNCTION(BlueprintCallable, Category = "Ammo")
	bool GiveRound(APawn* InstigatorPawn);

	/** Whether aiming at this hit means aiming at the supply (always, unless HitBones limits it). */
	bool AcceptsHit(const FHitResult& Hit) const;

	/** The supply the hit actor (or an actor owning it) has, if it takes this hit; null otherwise. */
	static UAmmoSupplyComponent* FindForHit(const FHitResult& Hit);

	/** A round left the supply and went into the gun's loading queue. */
	UPROPERTY(BlueprintAssignable, Category = "Ammo")
	FOnAmmoRoundTaken OnRoundTaken;

	/** Click was ignored because the gun is full (hook a "no" sound here). */
	UPROPERTY(BlueprintAssignable, Category = "Ammo")
	FOnAmmoRoundTaken OnRoundRefused;

protected:
	virtual void BeginPlay() override;

	/** Rounds this supply holds; -1 = unlimited. Needs tuning: the design value is TBD (weapons.md). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ammo", meta = (ClampMin = "-1"))
	int32 Rounds = -1;

	/** Empty: the whole actor is the supply. Otherwise only hits on these bones of the actor's skinned mesh. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ammo")
	TArray<FName> HitBones;

	/**
	 * Cartridge stack seen through the ammo box's sight slot (docs/features/weapons.md): bones <Prefix>1..StackLevels,
	 * bottom to top, on the owner's skinned meshes. Levels above GetShownStackLevels() are hidden. Owners without
	 * these bones are left alone.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Ammo|Display")
	FString StackBonePrefix = TEXT("ammo_stack_");

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Ammo|Display", meta = (ClampMin = "1"))
	int32 StackLevels = 6;

	/** Rounds per stack level (60 rounds in 6 levels). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Ammo|Display", meta = (ClampMin = "1"))
	int32 RoundsPerLevel = 10;

private:
	/** Shows stack levels 1..GetShownStackLevels() and hides the rest. */
	void UpdateStackDisplay() const;
};
