#include "MenuCursorWidget.h"

#include "Blueprint/WidgetTree.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Engine/Texture2D.h"

void UMenuCursorWidget::SetArrow(UTexture2D* InTexture, FIntPoint InPixels)
{
	Texture = InTexture;
	Pixels = InPixels;
	if (Arrow && Texture)
	{
		Arrow->SetBrushFromTexture(Texture, false);
	}
}

void UMenuCursorWidget::ShowAt(const FVector2D& ViewportPosition, float PixelSize, bool bVisible)
{
	Position = ViewportPosition;
	Pixel = PixelSize;
	bShown = bVisible;
}

TSharedRef<SWidget> UMenuCursorWidget::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("Root"));
		WidgetTree->RootWidget = Root;
		Arrow = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Arrow"));
		if (Texture)
		{
			Arrow->SetBrushFromTexture(Texture, false);
		}
		Arrow->SetVisibility(ESlateVisibility::Collapsed);
		UCanvasPanelSlot* ArrowSlot = Root->AddChildToCanvas(Arrow);
		ArrowSlot->SetAnchors(FAnchors(0.f, 0.f));
		ArrowSlot->SetAlignment(FVector2D::ZeroVector);
	}
	return Super::RebuildWidget();
}

void UMenuCursorWidget::NativeConstruct()
{
	Super::NativeConstruct();
	// Drawing only: never takes the mouse from the menu panel behind it.
	SetVisibility(ESlateVisibility::HitTestInvisible);
}

void UMenuCursorWidget::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	Apply(MyGeometry);
}

void UMenuCursorWidget::Apply(const FGeometry& Geometry)
{
	if (!Arrow)
	{
		return;
	}
	const FVector2D LocalSize = Geometry.GetLocalSize();
	const FVector2D ViewportPx = Geometry.GetAbsoluteSize();
	if (!bShown || !Texture || LocalSize.Y <= 0.f || ViewportPx.Y <= 0.f)
	{
		Arrow->SetVisibility(ESlateVisibility::Collapsed);
		return;
	}
	// The widget fills the viewport: absolute over local size is the slate-unit-to-pixel scale.
	const float PixelsPerUnit = float(ViewportPx.Y / LocalSize.Y);
	const float PixelPx = FMath::Max(1.f, FMath::RoundToFloat(Pixel));
	const FVector2D TipPx(FMath::RoundToFloat(Position.X), FMath::RoundToFloat(Position.Y));
	if (UCanvasPanelSlot* ArrowSlot = Cast<UCanvasPanelSlot>(Arrow->Slot))
	{
		ArrowSlot->SetPosition(TipPx / PixelsPerUnit);
		ArrowSlot->SetSize(FVector2D(Pixels) * PixelPx / PixelsPerUnit);
	}
	Arrow->SetVisibility(ESlateVisibility::HitTestInvisible);
}
