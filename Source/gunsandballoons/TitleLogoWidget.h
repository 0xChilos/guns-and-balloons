#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "TitleLogoAsset.h"
#include "TitleLogoWidget.generated.h"

class UCanvasPanel;
class UImage;
class UTexture2D;

/**
 * The game's title logo on the main menu (docs/tech/title-logo.md): "Guns / and / Balloons" in heavy
 * gothic lettering on a gothic-industrial emblem, with "Director's Cut". Everything about it (layers,
 * placement, look, animation) is in a UTitleLogoAsset (/Game/UI/TitleLogo/DA_TitleLogo).
 *
 * A screen-space widget over the 3D menu panel, so the scene's grading and the PS1 filter
 * (MI_OilyDepths) never tint or darken it; its PS1 look is baked into its textures
 * (Scripts/Art/title_logo). Every layer is drawn as a plain texture at full opacity, with no
 * material in between, so the colours on screen are the baked ones.
 *
 * Placement: the canvas is fitted, aspect kept, into the asset's box (fractions of the viewport), its
 * visual centre over the menu column (bCentreOnMenuColumn), with whole screen pixels per texel where
 * that is close enough, and its corner on a whole pixel.
 * Sizes go through the widget's own pixel scale (DPI and OS display scaling), so they are exact.
 *
 * Animation, all cheap and baked: each gear is a flipbook of pre-lit frames (the light stays put
 * while the teeth move), stepped at a few frames a second; the emblem fades in once in steps while it
 * settles into place, then the subtitle. The lettering never moves.
 */
UCLASS(Blueprintable)
class GUNSANDBALLOONS_API UTitleLogoWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	UTitleLogoWidget(const FObjectInitializer& ObjectInitializer);

	/** The logo to show (layers and settings). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Logo")
	TSoftObjectPtr<UTitleLogoAsset> Logo;

	/** Plays the reveal again from the start. */
	UFUNCTION(BlueprintCallable, Category = "Logo")
	void PlayReveal();

	/**
	 * Where the logo's bottom edge sits once it has been placed (without the reveal's drop), as a
	 * fraction of the viewport height; false before its first placement.
	 */
	bool GetPlacedBottom(float& OutFraction) const;

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	void BuildTree();
	void UpdatePlacement(const FGeometry& Geometry);
	void UpdateLayers();
	float RevealOpacity(ETitleLogoLayerKind Kind) const;

	UPROPERTY(Transient)
	TObjectPtr<UTitleLogoAsset> Asset;

	UPROPERTY(Transient)
	TObjectPtr<UCanvasPanel> Root;

	UPROPERTY(Transient)
	TObjectPtr<UCanvasPanel> Canvas;

	/** One image per layer of the asset (null where a layer has no texture). */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UImage>> Images;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTexture2D>> Textures;

	/** Flipbook frame each image shows (-1 = not set yet). */
	TArray<int32> Frames;

	/** Screen pixels per texel and slate units per pixel of the last placement (to skip unchanged updates). */
	float PlacedTexelPx = 0.f;
	float PlacedPixelsPerUnit = 0.f;

	/** Bottom edge of the placed logo, fraction of the viewport height (-1 = not placed yet). */
	float PlacedBottom = -1.f;

	/** Seconds since the reveal started. */
	float Age = 0.f;
};
