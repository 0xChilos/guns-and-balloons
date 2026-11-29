#include "FirstPersonCameraGameMode.h"

#include "CrosshairHUD.h"
#include "BalloonPlayerController.h"
#include "EngineUtils.h"
#include "FirstPersonCameraPawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/ConstructorHelpers.h"

AFirstPersonCameraGameMode::AFirstPersonCameraGameMode()
{
	PlayerControllerClass = ABalloonPlayerController::StaticClass();
	HUDClass = ACrosshairHUD::StaticClass();

	// The player is its own Blueprint (its item meshes and settings live there), spawned onto the balloon.
	static ConstructorHelpers::FClassFinder<APawn> BalloonPlayer(TEXT("/Game/Assets/Balloon/BP_BalloonPlayer"));
	DefaultPawnClass = BalloonPlayer.Succeeded() ? BalloonPlayer.Class : TSubclassOf<APawn>(AFirstPersonCameraPawn::StaticClass());
}

void AFirstPersonCameraGameMode::RestartPlayer(AController* NewPlayer)
{
	// Prefer a pawn placed in the level that is set to auto-possess this player,
	// so we don't spawn a second (default) pawn next to it.
	if (APlayerController* PC = Cast<APlayerController>(NewPlayer); PC && !PC->GetPawn())
	{
		for (APawn* Pawn : TActorRange<APawn>(GetWorld()))
		{
			if (Pawn->AutoPossessPlayer == EAutoReceiveInput::Disabled || Pawn->GetController() != nullptr)
			{
				continue;
			}

			const int32 PlayerIndex = int32(Pawn->AutoPossessPlayer.GetValue()) - 1;
			if (UGameplayStatics::GetPlayerController(this, PlayerIndex) == PC)
			{
				PC->Possess(Pawn);
				return;
			}
		}
	}

	// Spawn the player straight onto the balloon's seat (no PlayerStart needed); it attaches itself in BeginPlay.
	if (NewPlayer && !NewPlayer->GetPawn())
	{
		if (const AActor* Balloon = AFirstPersonCameraPawn::FindBalloon(GetWorld(), FVector::ZeroVector))
		{
			const UClass* PawnClass = GetDefaultPawnClassForController(NewPlayer);
			const AFirstPersonCameraPawn* PawnDefaults = PawnClass ? Cast<AFirstPersonCameraPawn>(PawnClass->GetDefaultObject()) : nullptr;
			const FVector Fallback = PawnDefaults ? PawnDefaults->GetFallbackSeatOffset() : FVector(30.f, 0.f, 160.f);
			RestartPlayerAtTransform(NewPlayer, AFirstPersonCameraPawn::GetBalloonSeatTransform(Balloon, Fallback));
			if (NewPlayer->GetPawn())
			{
				return;
			}
		}
	}

	Super::RestartPlayer(NewPlayer);
}
