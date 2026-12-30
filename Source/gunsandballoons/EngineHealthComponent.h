#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "EngineHealthComponent.generated.h"

class UHealthComponent;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnEngineHealthChanged, float, Health, float, Delta);
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FOnEngineDestroyed);

/**
 * Balloon health and death. Enemy attacks hit the basket, but the damage is taken by the engine
 * (engine-stove.md: "the engine body is the balloon's health"). Lives on the balloon actor.
 *
 * When the balloon has the shared UHealthComponent (BP_Balloon: the stove's health, whose bullet holes the
 * wrench closes), this component follows it instead of counting hits itself (2026-12-06): every hit, the
 * stove's overheating and every wrench repair move the same health, and the run ends when it reaches 0.
 * Without one it listens to the actor's OnTakeAnyDamage and keeps its own health, as before.
 * Either way it remembers the last damage causer for the death screen.
 */
UCLASS(ClassGroup = (Balloon), meta = (BlueprintSpawnableComponent))
class GUNSANDBALLOONS_API UEngineHealthComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UEngineHealthComponent();

	UFUNCTION(BlueprintCallable, Category = "Balloon|Health")
	void ApplyEngineDamage(float Amount);

	/** Instant death (nemesis turrets). Causer: who did it, for the death screen. */
	UFUNCTION(BlueprintCallable, Category = "Balloon|Health")
	void Kill(AActor* Causer = nullptr);

	/** What destroyed the engine, as the death screen shows it ("SHOT DOWN BY A TOWER CANNON"),
	 *  from the last hit's damage causer (a bullet counts as whoever fired it). */
	UFUNCTION(BlueprintPure, Category = "Balloon|Health")
	FText GetDeathCause() const;

	UFUNCTION(BlueprintPure, Category = "Balloon|Health")
	float GetHealth() const { return Health; }

	UFUNCTION(BlueprintPure, Category = "Balloon|Health")
	float GetHealth01() const { return MaxHealth > 0.f ? Health / MaxHealth : 0.f; }

	UFUNCTION(BlueprintPure, Category = "Balloon|Health")
	bool IsDead() const { return Health <= 0.f; }

	/** Testing/demo: hits are logged but take no health, Kill() is ignored. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Balloon|Health|Debug")
	bool bInvulnerable = false;

	UPROPERTY(BlueprintAssignable, Category = "Balloon|Health")
	FOnEngineHealthChanged OnHealthChanged;

	UPROPERTY(BlueprintAssignable, Category = "Balloon|Health")
	FOnEngineDestroyed OnDestroyed;

protected:
	virtual void BeginPlay() override;

	/** Own health when the balloon has no shared UHealthComponent (else that one's MaxHealth is used).
	 *  TBD: prototype value. */
	UPROPERTY(EditAnywhere, Category = "Balloon|Health", meta = (ClampMin = "1"))
	float MaxHealth = 100.f;

	/** Fallback when the player controller is not an ABalloonPlayerController (which shows the death
	 *  screen): show a message, then go back to the shop at the run's last checkpoint
	 *  (UBalloonRunSubsystem::FailLevel); without a run, reload the level. */
	UPROPERTY(EditAnywhere, Category = "Balloon|Health")
	bool bRestartLevelOnDeath = true;

	UPROPERTY(EditAnywhere, Category = "Balloon|Health", meta = (EditCondition = "bRestartLevelOnDeath"))
	float RestartDelay = 3.f;

private:
	UFUNCTION()
	void HandleTakeAnyDamage(AActor* DamagedActor, float Damage, const UDamageType* DamageType, AController* InstigatedBy, AActor* DamageCauser);

	/** The shared health changed (a hit, overheating or a repair): follow it; at 0 the run ends. */
	UFUNCTION()
	void HandleSharedHealthChanged(UHealthComponent* SharedHealth, float NewHealth, float Delta);

	/** Runs Die on the next tick, so the same frame's damage event has named its causer first. */
	void QueueDeath();
	void Die();

	float Health = 0.f;
	/** The last thing that damaged the engine (a bullet, rocket, mine, flock, the airship). */
	TWeakObjectPtr<AActor> LastCauser;
	/** The balloon's shared health this component follows, if it has one. */
	TWeakObjectPtr<UHealthComponent> Shared;
	/** Frames of the last actor damage event and of the last drop in health: a drop with no damage
	 *  event that frame (the stove overheating) has no enemy to blame. */
	uint64 LastDamageEventFrame = 0;
	uint64 LastDropFrame = 0;
	bool bDeathQueued = false;
	FTimerHandle RestartTimer;
};
