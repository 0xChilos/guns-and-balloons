#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "TitleLogoAsset.generated.h"

class UTexture2D;

/** What a logo layer is: which look settings apply to it and when it shows in the reveal. */
UENUM(BlueprintType)
enum class ETitleLogoLayerKind : uint8
{
	/** The emblem's dark backing (BackplateOpacity). */
	Backing,
	/** Still ornaments: gothic window and spires, static gears, pipes, spear rods, skull (bShowOrnaments). */
	Decoration,
	/** A turning gear, drawn as a flipbook (bShowOrnaments, GearSpeedScale). */
	Gear,
	/** The letters' drop shadow on the machinery behind them. */
	Shadow,
	/** "Guns and Balloons" (TitleTint). */
	Title,
	/** "Director's Cut" with its rods (SubtitleTint, SubtitleOffset, SubtitleScale). */
	Subtitle
};

/** One texture of the layered logo, placed on the shared canvas in texels. */
USTRUCT(BlueprintType)
struct FTitleLogoLayer
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Logo")
	FName Name;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Logo")
	TSoftObjectPtr<UTexture2D> Texture;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Logo")
	ETitleLogoLayerKind Kind = ETitleLogoLayerKind::Decoration;

	/** Top-left corner on the canvas (texels). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Logo")
	FIntPoint Offset = FIntPoint::ZeroValue;

	/** Size on the canvas (texels): the texture, or one frame of a flipbook. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Logo")
	FIntPoint Size = FIntPoint(1, 1);

	/** Flipbook frames, laid out in rows of Columns on the texture (1 = a still image). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Logo", meta = (ClampMin = "1"))
	int32 Frames = 1;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Logo", meta = (ClampMin = "1"))
	int32 Columns = 1;

	/** Flipbook frames per second at GearSpeedScale 1 (the generator derives it from the gear's turn speed). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Logo", meta = (ClampMin = "0.0"))
	float FramesPerSecond = 0.f;
};

/**
 * The main menu's title logo (docs/tech/title-logo.md): its layers and every setting of its look,
 * placement and animation, kept apart from gameplay rendering. /Game/UI/TitleLogo/DA_TitleLogo.
 *
 * Canvas and Layers are written by Scripts/Editor/import_title_logo.py from the generator's
 * layout.json (Scripts/Art/title_logo); the other settings are the designers' and the import keeps them.
 */
UCLASS(BlueprintType)
class GUNSANDBALLOONS_API UTitleLogoAsset : public UDataAsset
{
	GENERATED_BODY()

public:
	// --- Content (from the generator) ----------------------------------------------------------------

	/** Size of the shared canvas in texels. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Content")
	FIntPoint Canvas = FIntPoint(307, 236);

	/** Back to front. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Content")
	TArray<FTitleLogoLayer> Layers;

	/** The logo's visual centre on the canvas (texels): the middle of "Guns" / "Balloons". */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Content")
	FVector2D VisualCentre = FVector2D(140.f, 110.f);

	// --- Placement -----------------------------------------------------------------------------------

	/**
	 * Top-left corner of the logo's box: x as a fraction of the viewport width, y of its height. y is
	 * the top margin; x is the least left margin.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Placement")
	FVector2D BoxMin = FVector2D(0.025f, 0.03f);

	/**
	 * Bottom-right corner of the logo's box. y stops above the first menu item (AMainMenuScreen::
	 * ListTopWithLogo 610: its capitals start at ~0.574 of the height at any aspect, the menu panel being
	 * 1080 rows over the view's height).
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Placement")
	FVector2D BoxMax = FVector2D(0.5f, 0.556f);

	/**
	 * Line the logo's VisualCentre up with the menu column below it (horizontally), instead of placing
	 * it in the box by Align.X. The box still limits its size and its least left margin.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Placement")
	bool bCentreOnMenuColumn = true;

	/**
	 * Centre of the menu column (from the items' left edge to the widest item's right edge), from the
	 * viewport's left edge, as a fraction of the viewport HEIGHT (the menu panel scales with the height).
	 * Measured in game: 0.30.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Placement", meta = (EditCondition = "bCentreOnMenuColumn"))
	float MenuColumnCentre = 0.30f;

	/** How much of the box the logo fills along its tighter side (overall logo scale). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Placement", meta = (ClampMin = "0.1", ClampMax = "2.0"))
	float Fill = 1.f;

	/** Where the logo sits inside its box when it does not fill it (0 = left / top, 0.5 = centred). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Placement")
	FVector2D Align = FVector2D(0.f, 0.f);

	/**
	 * Whole screen pixels per texel, so every texel is the same square: the nearest whole number when
	 * it is within IntegerScaleTolerance of the fitted size, otherwise the whole number below it when
	 * that shrinks the logo by no more than MaxIntegerShrink; otherwise the fitted (fractional) size.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Placement")
	bool bIntegerTexelScale = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Placement", meta = (ClampMin = "0.0", ClampMax = "0.5"))
	float IntegerScaleTolerance = 0.06f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Placement", meta = (ClampMin = "0.0", ClampMax = "0.9"))
	float MaxIntegerShrink = 0.35f;

	/** Shift of "Director's Cut" (texels). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Placement")
	FVector2D SubtitleOffset = FVector2D::ZeroVector;

	/** Scale of "Director's Cut" around its own centre (whole numbers keep its texels square). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Placement", meta = (ClampMin = "0.25"))
	float SubtitleScale = 1.f;

	// --- Look ----------------------------------------------------------------------------------------

	/** Multiplies the title lettering (white keeps the baked colours; typography colours are baked by the generator). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Look")
	FLinearColor TitleTint = FLinearColor::White;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Look")
	FLinearColor SubtitleTint = FLinearColor::White;

	/** Multiplies the ornaments (gears, window, pipes, rods, skull). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Look")
	FLinearColor OrnamentTint = FLinearColor::White;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Look", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float BackplateOpacity = 1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Look", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float ShadowOpacity = 1.f;

	/** The mechanical and gothic ornaments; off leaves the lettering on its dark backing. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Look")
	bool bShowOrnaments = true;

	// --- Animation -----------------------------------------------------------------------------------

	/** Multiplies every gear's flipbook rate (0 stops the gears). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Animation", meta = (ClampMin = "0.0"))
	float GearSpeedScale = 1.f;

	/** Wait before the reveal starts (s), so it plays after the level has settled. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Animation", meta = (ClampMin = "0.0"))
	float RevealDelay = 0.3f;

	/** Length of the whole reveal (s); 0 shows the logo at once. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Animation", meta = (ClampMin = "0.0"))
	float RevealTime = 1.6f;

	/** Opacity steps of each fade in the reveal (a stepped, period-style fade). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Animation", meta = (ClampMin = "1"))
	int32 RevealSteps = 6;

	/** How far the emblem settles down into place while it fades in (texels, whole texels). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Animation", meta = (ClampMin = "0.0"))
	float RevealDrop = 6.f;

	/** Longest frame step the animation takes (s): a loading hitch must not skip the reveal. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Animation", meta = (ClampMin = "0.01"))
	float MaxFrameStep = 0.066f;
};
