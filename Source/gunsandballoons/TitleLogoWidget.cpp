#include "TitleLogoWidget.h"

#include "Blueprint/WidgetTree.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Engine/Texture2D.h"

namespace
{
	/** Stepped fade: Steps equal opacity steps over [Start, Start + Length]. */
	float SteppedFade(float Age, float Start, float Length, int32 Steps)
	{
		if (Length <= 0.f)
		{
			return Age >= Start ? 1.f : 0.f;
		}
		const float Linear = FMath::Clamp((Age - Start) / Length, 0.f, 1.f);
		return FMath::FloorToFloat(Linear * Steps) / FMath::Max(1, Steps);
	}

	bool IsOrnament(ETitleLogoLayerKind Kind)
	{
		return Kind == ETitleLogoLayerKind::Decoration || Kind == ETitleLogoLayerKind::Gear;
	}
}

UTitleLogoWidget::UTitleLogoWidget(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	// Soft, so the editor can create the asset after the module has loaded.
	Logo = TSoftObjectPtr<UTitleLogoAsset>(FSoftObjectPath(TEXT("/Game/UI/TitleLogo/DA_TitleLogo.DA_TitleLogo")));
}

bool UTitleLogoWidget::GetPlacedBottom(float& OutFraction) const
{
	OutFraction = PlacedBottom;
	return PlacedBottom >= 0.f;
}

void UTitleLogoWidget::PlayReveal()
{
	Age = 0.f;
	UpdateLayers();
}

TSharedRef<SWidget> UTitleLogoWidget::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildTree();
	}
	return Super::RebuildWidget();
}

void UTitleLogoWidget::NativeConstruct()
{
	Super::NativeConstruct();
	// Decoration only: never takes the mouse from the menu panel behind it.
	SetVisibility(ESlateVisibility::HitTestInvisible);
	// Placement needs the geometry, so it starts on the first tick; the reveal starts transparent.
	UpdateLayers();
}

void UTitleLogoWidget::BuildTree()
{
	Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("Root"));
	WidgetTree->RootWidget = Root;
	Canvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("Canvas"));
	Root->AddChildToCanvas(Canvas);

	Asset = Logo.LoadSynchronous();
	if (!Asset)
	{
		UE_LOG(LogTemp, Warning, TEXT("TitleLogo: %s is missing (run Scripts/Editor/import_title_logo.py)."), *Logo.ToString());
		return;
	}
	Images.Reset();
	Textures.Reset();
	Frames.Reset();
	for (const FTitleLogoLayer& Layer : Asset->Layers)
	{
		UTexture2D* Texture = Layer.Texture.LoadSynchronous();
		Textures.Add(Texture);
		Frames.Add(-1);
		if (!Texture)
		{
			UE_LOG(LogTemp, Warning, TEXT("TitleLogo: texture %s of layer %s is missing."), *Layer.Texture.ToString(), *Layer.Name.ToString());
			Images.Add(nullptr);
			continue;
		}
		UImage* Image = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass());
		FSlateBrush Brush;
		Brush.SetResourceObject(Texture);
		Brush.ImageSize = FVector2D(Layer.Size);
		Brush.DrawAs = ESlateBrushDrawType::Image;
		Image->SetBrush(Brush);
		Image->SetVisibility(ESlateVisibility::HitTestInvisible);
		Image->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
		UCanvasPanelSlot* LayerSlot = Canvas->AddChildToCanvas(Image);
		LayerSlot->SetAnchors(FAnchors(0.f, 0.f));
		LayerSlot->SetAlignment(FVector2D::ZeroVector);
		Images.Add(Image);
	}
}

void UTitleLogoWidget::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	if (!Asset)
	{
		return;
	}
	// Clamped, so the frames that carry the level's loading hitch cannot skip the reveal.
	Age += FMath::Min(InDeltaTime, Asset->MaxFrameStep);
	UpdatePlacement(MyGeometry);
	UpdateLayers();
}

void UTitleLogoWidget::UpdatePlacement(const FGeometry& Geometry)
{
	if (!Canvas || !Asset || Asset->Canvas.X <= 0 || Asset->Canvas.Y <= 0)
	{
		return;
	}
	// The widget fills the viewport: its absolute size is the viewport in real pixels, and absolute
	// over local size is the whole slate-unit-to-pixel scale (the DPI curve and the OS display scaling
	// alike; UWidgetLayoutLibrary::GetViewportScale misses the latter in the editor).
	const FVector2D LocalSize = Geometry.GetLocalSize();
	const FVector2D ViewportPx = Geometry.GetAbsoluteSize();
	if (LocalSize.Y <= 0.f || ViewportPx.Y <= 0.f)
	{
		return;
	}
	const float PixelsPerUnit = float(ViewportPx.Y / LocalSize.Y);
	const FVector2D CanvasTexels(Asset->Canvas);

	// Fit the canvas into the box, aspect kept (one scale for both axes), filling Fill of it.
	const FVector2D BoxMinPx(Asset->BoxMin.X * ViewportPx.X, Asset->BoxMin.Y * ViewportPx.Y);
	const FVector2D BoxSizePx((Asset->BoxMax.X - Asset->BoxMin.X) * ViewportPx.X, (Asset->BoxMax.Y - Asset->BoxMin.Y) * ViewportPx.Y);
	if (BoxSizePx.X <= 0.f || BoxSizePx.Y <= 0.f)
	{
		return;
	}
	const float Fitted = float(FMath::Min(BoxSizePx.X / CanvasTexels.X, BoxSizePx.Y / CanvasTexels.Y)) * Asset->Fill;
	float TexelPx = Fitted;
	if (Asset->bIntegerTexelScale)
	{
		// Whole screen pixels per texel: every texel the same square, every outline one even width.
		const float Nearest = FMath::RoundToFloat(Fitted);
		const float Down = FMath::FloorToFloat(Fitted);
		if (Nearest >= 1.f && FMath::Abs(Nearest - Fitted) <= Fitted * Asset->IntegerScaleTolerance)
		{
			TexelPx = Nearest;
		}
		else if (Down >= 1.f && Down >= Fitted * (1.f - Asset->MaxIntegerShrink))
		{
			TexelPx = Down;
		}
	}
	const FVector2D SizePx = CanvasTexels * TexelPx;

	// Reveal: the emblem settles down into place while it fades in, eased out, in whole texels.
	float DropTexels = 0.f;
	if (Asset->RevealTime > 0.f && Asset->RevealDrop > 0.f)
	{
		const float T = FMath::Clamp((Age - Asset->RevealDelay) / (Asset->RevealTime * 0.55f), 0.f, 1.f);
		DropTexels = FMath::RoundToFloat(Asset->RevealDrop * FMath::Pow(1.f - T, 3.f));
	}
	// Horizontally: the logo's visual centre over the menu column's centre (never left of the box),
	// or placed in the box by Align.
	double CornerX = BoxMinPx.X + (BoxSizePx.X - SizePx.X) * Asset->Align.X;
	if (Asset->bCentreOnMenuColumn)
	{
		CornerX = FMath::Max(BoxMinPx.X, Asset->MenuColumnCentre * ViewportPx.Y - Asset->VisualCentre.X * TexelPx);
	}
	const FVector2D CornerPx(
		FMath::RoundToFloat(CornerX),
		FMath::RoundToFloat(BoxMinPx.Y + (BoxSizePx.Y - SizePx.Y) * Asset->Align.Y - DropTexels * TexelPx));
	if (UCanvasPanelSlot* CanvasSlot = Cast<UCanvasPanelSlot>(Canvas->Slot))
	{
		CanvasSlot->SetPosition(CornerPx / PixelsPerUnit);
		CanvasSlot->SetSize(SizePx / PixelsPerUnit);
	}
	PlacedBottom = float((CornerPx.Y + DropTexels * TexelPx + SizePx.Y) / ViewportPx.Y);

	// Each layer at its texel offset and size. Only when the scale changed.
	if (TexelPx != PlacedTexelPx || PixelsPerUnit != PlacedPixelsPerUnit)
	{
		PlacedTexelPx = TexelPx;
		PlacedPixelsPerUnit = PixelsPerUnit;
		for (int32 Index = 0; Index < Asset->Layers.Num() && Index < Images.Num(); ++Index)
		{
			if (UImage* Image = Images[Index])
			{
				const FTitleLogoLayer& Layer = Asset->Layers[Index];
				if (UCanvasPanelSlot* LayerSlot = Cast<UCanvasPanelSlot>(Image->Slot))
				{
					LayerSlot->SetPosition(FVector2D(Layer.Offset) * TexelPx / PixelsPerUnit);
					LayerSlot->SetSize(FVector2D(Layer.Size) * TexelPx / PixelsPerUnit);
				}
				if (Layer.Kind == ETitleLogoLayerKind::Subtitle)
				{
					Image->SetRenderTranslation(Asset->SubtitleOffset * TexelPx / PixelsPerUnit);
					Image->SetRenderScale(FVector2D(Asset->SubtitleScale));
				}
			}
		}
		UE_LOG(LogTemp, Log, TEXT("TitleLogo: viewport %.0fx%.0f px, %.2f px per texel (fitted %.2f), logo %.0fx%.0f px at %.0f,%.0f"),
			ViewportPx.X, ViewportPx.Y, TexelPx, Fitted, SizePx.X, SizePx.Y, CornerPx.X, CornerPx.Y + DropTexels * TexelPx);
	}
}

float UTitleLogoWidget::RevealOpacity(ETitleLogoLayerKind Kind) const
{
	if (!Asset || Asset->RevealTime <= 0.f)
	{
		return 1.f;
	}
	// After RevealDelay: the emblem and its gears together, then the subtitle; each fades in steps.
	const float Time = Age - Asset->RevealDelay;
	const float FadeLength = Asset->RevealTime * 0.55f;
	if (Kind == ETitleLogoLayerKind::Subtitle)
	{
		return SteppedFade(Time, Asset->RevealTime * 0.5f, FadeLength * 0.9f, Asset->RevealSteps);
	}
	return SteppedFade(Time, 0.f, FadeLength, Asset->RevealSteps);
}

void UTitleLogoWidget::UpdateLayers()
{
	if (!Asset)
	{
		return;
	}
	for (int32 Index = 0; Index < Asset->Layers.Num() && Index < Images.Num(); ++Index)
	{
		UImage* Image = Images[Index];
		if (!Image)
		{
			continue;
		}
		const FTitleLogoLayer& Layer = Asset->Layers[Index];
		const bool bHidden = IsOrnament(Layer.Kind) && !Asset->bShowOrnaments;
		Image->SetVisibility(bHidden ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);

		float Opacity = RevealOpacity(Layer.Kind);
		FLinearColor Tint = FLinearColor::White;
		switch (Layer.Kind)
		{
		case ETitleLogoLayerKind::Backing: Opacity *= Asset->BackplateOpacity; break;
		case ETitleLogoLayerKind::Shadow: Opacity *= Asset->ShadowOpacity; break;
		case ETitleLogoLayerKind::Title: Tint = Asset->TitleTint; break;
		case ETitleLogoLayerKind::Subtitle: Tint = Asset->SubtitleTint; break;
		case ETitleLogoLayerKind::Decoration:
		case ETitleLogoLayerKind::Gear: Tint = Asset->OrnamentTint; break;
		default: break;
		}
		Image->SetColorAndOpacity(Tint);
		Image->SetRenderOpacity(Opacity);

		// Flipbook: the frame for the current time, shown through the brush's UV region.
		if (Layer.Frames > 1 && Layer.Columns > 0)
		{
			const float Rate = Layer.FramesPerSecond * Asset->GearSpeedScale;
			const int32 Frame = int32(FMath::FloorToDouble(double(Age) * Rate)) % Layer.Frames;
			if (Frames.IsValidIndex(Index) && Frames[Index] != Frame)
			{
				Frames[Index] = Frame;
				const int32 Rows = FMath::DivideAndRoundUp(Layer.Frames, Layer.Columns);
				const FVector2f Cell(1.f / Layer.Columns, 1.f / Rows);
				const FVector2f Min(float(Frame % Layer.Columns) * Cell.X, float(Frame / Layer.Columns) * Cell.Y);
				FSlateBrush Brush = Image->GetBrush();
				Brush.SetUVRegion(FBox2f(Min, Min + Cell));
				Image->SetBrush(Brush);
			}
		}
	}
}
