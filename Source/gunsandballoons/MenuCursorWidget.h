#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "MenuCursorWidget.generated.h"

class UCanvasPanel;
class UImage;
class UTexture2D;

/**
 * The main menu's pixel arrow cursor drawn in screen space, in its own layer above the title logo
 * (docs/features/ui-menus.md). The menu panel is in the 3D scene, so its own cursor would pass under
 * the screen-space logo; AMainMenuScreen hides that one and moves this one to the mouse instead.
 * Hover and clicks are unchanged (the panel's pointer still does them); this widget only draws.
 */
UCLASS()
class GUNSANDBALLOONS_API UMenuCursorWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	/** The arrow's pixels (hotspot = top-left pixel). */
	void SetArrow(UTexture2D* InTexture, FIntPoint InPixels);

	/**
	 * Puts the arrow's tip on ViewportPosition (viewport pixels), each arrow pixel PixelSize screen
	 * pixels (rounded to whole pixels); hides it when bVisible is false.
	 */
	void ShowAt(const FVector2D& ViewportPosition, float PixelSize, bool bVisible);

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	void Apply(const FGeometry& Geometry);

	UPROPERTY(Transient)
	TObjectPtr<UCanvasPanel> Root;

	UPROPERTY(Transient)
	TObjectPtr<UImage> Arrow;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Texture;

	FIntPoint Pixels = FIntPoint(7, 10);
	FVector2D Position = FVector2D::ZeroVector;
	float Pixel = 4.f;
	bool bShown = false;
};
