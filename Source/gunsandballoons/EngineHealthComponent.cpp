#include "EngineHealthComponent.h"

#include "BalloonFlightComponent.h"
#include "BalloonPlayerController.h"
#include "BalloonRunSubsystem.h"
#include "HealthComponent.h"
#include "NemesisAirship.h"
#include "NemesisBirdFlock.h"
#include "NemesisBomber.h"
#include "NemesisBullet.h"
#include "NemesisCropDuster.h"
#include "NemesisFlak.h"
#include "NemesisHomingMissile.h"
#include "NemesisMine.h"
#include "NemesisRocket.h"
#include "NemesisTowerCannon.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Kismet/GameplayStatics.h"
#include "TimerManager.h"
#include "HAL/IConsoleManager.h"
#include "Engine/GameViewportClient.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

#if !UE_BUILD_SHIPPING
// Testing only (2026-12-06): an on-screen readout of the engine health, to check that hits lower it and
// wrench repairs raise it. Compiled out of Shipping builds; turn it off with "gb.ShowEngineHealth 0".
static TAutoConsoleVariable<int32> CVarShowEngineHealth(TEXT("gb.ShowEngineHealth"), 1,
	TEXT("Debug: show the engine health and its last change on screen (1 = on, 0 = off). Not in Shipping builds."));
#endif

namespace
{
#if !UE_BUILD_SHIPPING
	// Slate text on top of the game viewport (the engine's on-screen debug messages are drawn under the
	// game's full-screen view, so they don't show). Three lines: the health, the last hit, the last repair
	// (each kept until the next one, so a repair stays readable under enemy fire). Added again when the world
	// changes (a level change clears it). Weak pointers: the viewport owns the widgets.
	TWeakPtr<SWidget> GEngineHealthDebugRoot;
	TWeakPtr<STextBlock> GEngineHealthDebugLines[3];
	TWeakObjectPtr<UGameViewportClient> GEngineHealthDebugViewport;
	TWeakObjectPtr<UWorld> GEngineHealthDebugWorld;

	TSharedRef<STextBlock> MakeEngineHealthDebugLine(const FLinearColor& Color)
	{
		return SNew(STextBlock)
			.Font(FCoreStyle::GetDefaultFontStyle("Bold", 22))
			.ColorAndOpacity(FSlateColor(Color))
			.ShadowOffset(FVector2D(2.f, 2.f))
			.ShadowColorAndOpacity(FLinearColor::Black);
	}
#endif

	void ShowEngineHealthDebug(const UObject* Context, float Health, float MaxHealth, float Delta)
	{
#if !UE_BUILD_SHIPPING
		UGameViewportClient* OldViewport = GEngineHealthDebugViewport.Get();
		TSharedPtr<SWidget> OldRoot = GEngineHealthDebugRoot.Pin();
		if (CVarShowEngineHealth.GetValueOnGameThread() == 0)
		{
			if (OldViewport && OldRoot) OldViewport->RemoveViewportWidgetContent(OldRoot.ToSharedRef());
			GEngineHealthDebugWorld = nullptr;
			return;
		}
		UWorld* World = Context ? Context->GetWorld() : nullptr;
		UGameViewportClient* Viewport = World ? World->GetGameViewport() : nullptr;
		if (!Viewport) return;
		TSharedPtr<STextBlock> Lines[3] = { GEngineHealthDebugLines[0].Pin(), GEngineHealthDebugLines[1].Pin(), GEngineHealthDebugLines[2].Pin() };
		if (GEngineHealthDebugWorld.Get() != World || OldViewport != Viewport || !Lines[0] || !Lines[1] || !Lines[2])
		{
			if (OldViewport && OldRoot) OldViewport->RemoveViewportWidgetContent(OldRoot.ToSharedRef());
			const FLinearColor Colors[3] = { FLinearColor::White, FLinearColor(1.f, 0.25f, 0.2f), FLinearColor(0.3f, 1.f, 0.3f) };
			TSharedRef<SVerticalBox> Box = SNew(SVerticalBox);
			for (int32 i = 0; i < 3; ++i)
			{
				Lines[i] = MakeEngineHealthDebugLine(Colors[i]);
				Box->AddSlot().AutoHeight()[Lines[i].ToSharedRef()];
				GEngineHealthDebugLines[i] = Lines[i];
			}
			TSharedRef<SWidget> Root = SNew(SBox).HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(FMargin(40.f, 40.f))[Box];
			Viewport->AddViewportWidgetContent(Root, 10000);
			GEngineHealthDebugRoot = Root;
			GEngineHealthDebugViewport = Viewport;
			GEngineHealthDebugWorld = World;
			Lines[1]->SetText(FText::FromString(TEXT("LAST HIT: -")));
			Lines[2]->SetText(FText::FromString(TEXT("LAST REPAIR: -")));
		}
		Lines[0]->SetText(FText::FromString(FString::Printf(TEXT("[DEBUG] ENGINE HEALTH %.0f / %.0f"), Health, MaxHealth)));
		if (Delta < 0.f) Lines[1]->SetText(FText::FromString(FString::Printf(TEXT("LAST HIT: %.0f  (to %.0f)"), Delta, Health)));
		if (Delta > 0.f) Lines[2]->SetText(FText::FromString(FString::Printf(TEXT("LAST REPAIR: +%.0f  (to %.0f)"), Delta, Health)));
#endif
	}
}

UEngineHealthComponent::UEngineHealthComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UEngineHealthComponent::BeginPlay()
{
	Super::BeginPlay();
	Health = MaxHealth;
	AActor* Owner = GetOwner();
	if (!Owner) return;
	// Always listen: with a shared health this only records who did the damage (the shared health takes it).
	Owner->OnTakeAnyDamage.AddUniqueDynamic(this, &UEngineHealthComponent::HandleTakeAnyDamage);
	if (UHealthComponent* H = Owner->FindComponentByClass<UHealthComponent>())
	{
		Shared = H;
		MaxHealth = H->MaxHealth;
		Health = H->GetHealth() > 0.f ? H->GetHealth() : MaxHealth; // 0 = its BeginPlay hasn't run yet
		H->OnHealthChanged.AddUniqueDynamic(this, &UEngineHealthComponent::HandleSharedHealthChanged);
		UE_LOG(LogTemp, Log, TEXT("Engine health follows %s's shared health (%.0f / %.0f)"), *Owner->GetName(), Health, MaxHealth);
	}
	ShowEngineHealthDebug(this, Health, MaxHealth, 0.f);
}

void UEngineHealthComponent::HandleTakeAnyDamage(AActor* DamagedActor, float Damage, const UDamageType* DamageType, AController* InstigatedBy, AActor* DamageCauser)
{
	if (Damage > 0.f && !IsDead())
	{
		if (DamageCauser) LastCauser = DamageCauser;
		LastDamageEventFrame = GFrameCounter;
	}
	if (!Shared.IsValid()) ApplyEngineDamage(Damage);
}

void UEngineHealthComponent::HandleSharedHealthChanged(UHealthComponent* SharedHealth, float NewHealth, float Delta)
{
	if (IsDead() || bDeathQueued) return; // the run is already over
	if (Delta < 0.f && bInvulnerable)
	{
		// Testing/demo: put the health back (the bullet hole closes again at once).
		UE_LOG(LogTemp, Log, TEXT("Engine hit for %.0f (invulnerable)"), -Delta);
		if (SharedHealth) SharedHealth->Repair(-Delta, GetOwner());
		return;
	}
	Health = NewHealth;
	if (Delta < 0.f) LastDropFrame = GFrameCounter;
	OnHealthChanged.Broadcast(Health, Delta);
	UE_LOG(LogTemp, Log, TEXT("Engine health %.0f / %.0f (%+.0f)"), Health, MaxHealth, Delta);
	ShowEngineHealthDebug(this, Health, MaxHealth, Delta);
	if (Health <= 0.f) QueueDeath();
}

void UEngineHealthComponent::QueueDeath()
{
	if (bDeathQueued) return;
	bDeathQueued = true;
	GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]()
	{
		// No damage event in the frame the health ran out: the stove overheated, no enemy to blame.
		if (LastDropFrame != LastDamageEventFrame) LastCauser = nullptr;
		Die();
	}));
}

#define LOCTEXT_NAMESPACE "EngineHealth"

FText UEngineHealthComponent::GetDeathCause() const
{
	// Walk up the owners: a bullet is owned by the tower or crop duster that fired it.
	for (const AActor* A = LastCauser.Get(); A; A = A->GetOwner())
	{
		if (A->IsA<ANemesisRocket>()) return LOCTEXT("Rocket", "HIT BY THE AIRSHIP'S ROCKET");
		if (A->IsA<ANemesisHomingMissile>()) return LOCTEXT("Missile", "HIT BY AN AA MISSILE");
		if (A->IsA<ANemesisMine>()) return LOCTEXT("Mine", "BLOWN UP BY A PARACHUTE MINE");
		if (A->IsA<ANemesisBirdFlock>()) return LOCTEXT("Birds", "BROUGHT DOWN BY A FLOCK OF BIRDS");
		if (A->IsA<ANemesisTowerCannon>()) return LOCTEXT("Tower", "SHOT DOWN BY A TOWER CANNON");
		if (A->IsA<ANemesisCropDuster>()) return LOCTEXT("CropDuster", "SHOT DOWN BY A CROP DUSTER");
		if (A->IsA<ANemesisBomber>()) return LOCTEXT("Bomber", "BOMBED BY THE AIRSHIP'S BOMBER");
		if (A->IsA<ANemesisFlak>()) return LOCTEXT("Flak", "SHOT DOWN BY AN AA GUN");
		if (A->IsA<ANemesisAirship>()) return LOCTEXT("Airship", "CAUGHT BY THE NEMESIS AIRSHIP");
		if (A->IsA<ANemesisBullet>()) continue; // its owner is checked next
	}
	return LOCTEXT("Unknown", "THE ENGINE GAVE OUT");
}

#undef LOCTEXT_NAMESPACE

void UEngineHealthComponent::ApplyEngineDamage(float Amount)
{
	if (Amount <= 0.f || IsDead()) return;
	if (UHealthComponent* H = Shared.Get())
	{
		H->ApplyDamage(Amount, nullptr); // HandleSharedHealthChanged follows it
		return;
	}
	if (bInvulnerable)
	{
		UE_LOG(LogTemp, Log, TEXT("Engine hit for %.0f (invulnerable)"), Amount);
		return;
	}
	const float Old = Health;
	Health = FMath::Max(0.f, Health - Amount);
	OnHealthChanged.Broadcast(Health, Health - Old);
	UE_LOG(LogTemp, Log, TEXT("Engine health %.0f / %.0f (-%.0f)"), Health, MaxHealth, Old - Health);
	ShowEngineHealthDebug(this, Health, MaxHealth, Health - Old);
	if (IsDead()) Die();
}

void UEngineHealthComponent::Kill(AActor* Causer)
{
	if (IsDead()) return;
	if (bInvulnerable)
	{
		UE_LOG(LogTemp, Log, TEXT("Engine kill ignored (invulnerable)"));
		return;
	}
	if (Causer) LastCauser = Causer;
	LastDamageEventFrame = GFrameCounter; // the death screen blames Causer
	if (UHealthComponent* H = Shared.Get())
	{
		H->SetHealth(0.f); // HandleSharedHealthChanged queues the death
		return;
	}
	const float Old = Health;
	Health = 0.f;
	OnHealthChanged.Broadcast(Health, -Old);
	ShowEngineHealthDebug(this, Health, MaxHealth, -Old);
	Die();
}

void UEngineHealthComponent::Die()
{
	UE_LOG(LogTemp, Warning, TEXT("Engine destroyed: run over"));
	OnDestroyed.Broadcast();

	if (UBalloonFlightComponent* Flight = GetOwner()->FindComponentByClass<UBalloonFlightComponent>())
	{
		Flight->SetComponentTickEnabled(false);
	}
	// The player controller plays the death sequence and shows the death screen.
	if (ABalloonPlayerController* Player = Cast<ABalloonPlayerController>(GetWorld()->GetFirstPlayerController()))
	{
		Player->ShowDeath(GetDeathCause());
		return;
	}
	if (bRestartLevelOnDeath)
	{
		if (GEngine) GEngine->AddOnScreenDebugMessage(-1, RestartDelay, FColor::Red, TEXT("ENGINE DESTROYED"), true, FVector2D(3.f, 3.f));
		GetWorld()->GetTimerManager().SetTimer(RestartTimer, FTimerDelegate::CreateWeakLambda(this, [this]()
		{
			// During a run: back to the shop at the last checkpoint. Otherwise (a level played on its own) restart it.
			UBalloonRunSubsystem* Run = UBalloonRunSubsystem::Get(this);
			if (!Run || !Run->FailLevel(this))
			{
				UGameplayStatics::OpenLevel(this, FName(*UGameplayStatics::GetCurrentLevelName(this)));
			}
		}), RestartDelay, false);
	}
}
