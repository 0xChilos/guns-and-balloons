#include "../EngineHealthComponent.h"
#include "../HealthComponent.h"

#if WITH_DEV_AUTOMATION_TESTS
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/AutomationTest.h"
#include "Misc/ScopeExit.h"

// The engine health (what ends the run) follows the balloon's shared health (what the wrench repairs):
// a hit lowers both once, a repair restores both (2026-12-06 fix: repairs used to leave the engine health down).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FEngineHealthSharedTest, "GunsAndBalloons.Health.EngineFollowsShared",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FEngineHealthSharedTest::RunTest(const FString& Parameters)
{
	UWorld* World = GWorld;
	if (!TestNotNull(TEXT("Editor world available"), World)) return false;
	AActor* Owner = World->SpawnActor<AActor>();
	if (!TestNotNull(TEXT("Owner spawned"), Owner)) return false;
	ON_SCOPE_EXIT { World->DestroyActor(Owner); };
	AActor* Enemy = World->SpawnActor<AActor>();
	ON_SCOPE_EXIT { if (Enemy) World->DestroyActor(Enemy); };

	auto* Shared = NewObject<UHealthComponent>(Owner);
	Shared->RegisterComponentWithWorld(World);
	Shared->MaxHealth = 100.f;
	static_cast<UActorComponent*>(Shared)->BeginPlay();
	ON_SCOPE_EXIT { static_cast<UActorComponent*>(Shared)->EndPlay(EEndPlayReason::Destroyed); Shared->UnregisterComponent(); };
	auto* Engine = NewObject<UEngineHealthComponent>(Owner);
	Engine->RegisterComponentWithWorld(World);
	static_cast<UActorComponent*>(Engine)->BeginPlay();
	ON_SCOPE_EXIT { Engine->UnregisterComponent(); };

	TestEqual(TEXT("Starts at the shared health"), Engine->GetHealth(), 100.f);

	UGameplayStatics::ApplyDamage(Owner, 30.f, nullptr, Enemy, nullptr);
	TestEqual(TEXT("A hit lowers the shared health"), Shared->GetHealth(), 70.f);
	TestEqual(TEXT("... and the engine health once, not twice"), Engine->GetHealth(), 70.f);

	TestEqual(TEXT("The wrench repairs the shared health"), Shared->Repair(20.f, nullptr), 20.f);
	TestEqual(TEXT("... and the engine health comes back with it"), Engine->GetHealth(), 90.f);

	Engine->ApplyEngineDamage(10.f);
	TestEqual(TEXT("Direct engine damage goes through the shared health"), Shared->GetHealth(), 80.f);
	TestEqual(TEXT("... and is followed"), Engine->GetHealth(), 80.f);

	Engine->bInvulnerable = true;
	UGameplayStatics::ApplyDamage(Owner, 30.f, nullptr, Enemy, nullptr);
	TestEqual(TEXT("Invulnerable: the shared health is put back"), Shared->GetHealth(), 80.f);
	TestEqual(TEXT("Invulnerable: the engine health is unchanged"), Engine->GetHealth(), 80.f);
	TestFalse(TEXT("Not dead"), Engine->IsDead());
	return true;
}
#endif
