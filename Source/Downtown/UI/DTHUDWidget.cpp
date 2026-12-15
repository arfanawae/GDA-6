#include "UI/DTHUDWidget.h"
#include "Character/DTPlayerCharacter.h"
#include "Combat/DTHealthComponent.h"
#include "Combat/DTWeaponComponent.h"
#include "Combat/DTWeaponBase.h"
#include "Interaction/DTInteractionComponent.h"
#include "Vehicle/DTVehicleEntryComponent.h"
#include "Vehicle/DTVehicleBase.h"
#include "Wanted/DTWantedSubsystem.h"
#include "World/Province/DTProvinceSubsystem.h"
#include "World/Province/DTProvinceGeometry.h"
#include "Engine/World.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/DrawElements.h"
#include "Rendering/SlateRenderer.h"
#include "Styling/CoreStyle.h"
#include "GameFramework/PlayerController.h"

void UDTHUDWidget::NativeConstruct()
{
	Super::NativeConstruct();

	if (UDTWantedSubsystem* Wanted = GetWorld()->GetSubsystem<UDTWantedSubsystem>())
	{
		Wanted->OnWantedLevelChanged.AddUniqueDynamic(this, &UDTHUDWidget::HandleWantedChanged);
		Wanted->OnPlayerVisibilityChanged.AddUniqueDynamic(this, &UDTHUDWidget::HandleVisibilityChanged);
		OnWantedLevelUpdated(Wanted->GetWantedLevel());
		HudWantedStars = Wanted->GetWantedLevel();
	}

	if (UDTProvinceSubsystem* Provinces = GetWorld()->GetSubsystem<UDTProvinceSubsystem>())
	{
		Provinces->OnProvinceChanged.AddUniqueDynamic(this, &UDTHUDWidget::HandleProvinceChanged);
	}

	if (APlayerController* PC = GetOwningPlayer())
	{
		PC->OnPossessedPawnChanged.AddUniqueDynamic(this, &UDTHUDWidget::HandlePawnChanged);
		BindToCharacter(Cast<ADTPlayerCharacter>(PC->GetPawn()));
	}
}

void UDTHUDWidget::NativeDestruct()
{
	if (UDTWantedSubsystem* Wanted = GetWorld() ? GetWorld()->GetSubsystem<UDTWantedSubsystem>() : nullptr)
	{
		Wanted->OnWantedLevelChanged.RemoveAll(this);
		Wanted->OnPlayerVisibilityChanged.RemoveAll(this);
	}
	if (UDTProvinceSubsystem* Provinces = GetWorld() ? GetWorld()->GetSubsystem<UDTProvinceSubsystem>() : nullptr)
	{
		Provinces->OnProvinceChanged.RemoveAll(this);
	}
	Super::NativeDestruct();
}

void UDTHUDWidget::HandlePawnChanged(APawn* OldPawn, APawn* NewPawn)
{
	// Only rebind when a *new* character is possessed (respawn). Entering a vehicle keeps the character.
	if (ADTPlayerCharacter* Character = Cast<ADTPlayerCharacter>(NewPawn); Character && Character != PlayerCharacter.Get())
	{
		BindToCharacter(Character);
	}
}

void UDTHUDWidget::BindToCharacter(ADTPlayerCharacter* Character)
{
	if (!Character)
	{
		return;
	}
	PlayerCharacter = Character;

	UDTHealthComponent* Health = Character->GetHealthComponent();
	Health->OnHealthChanged.AddUniqueDynamic(this, &UDTHUDWidget::HandleHealthChanged);
	OnHealthUpdated(Health->GetHealthPercent());
	HudHealthPercent = Health->GetHealthPercent();

	UDTWeaponComponent* Weapons = Character->GetWeaponComponent();
	Weapons->OnAmmoChanged.AddUniqueDynamic(this, &UDTHUDWidget::HandleAmmoChanged);
	if (const ADTWeaponBase* Weapon = Weapons->GetCurrentWeapon())
	{
		OnAmmoUpdated(Weapon->GetAmmoInMagazine(), Weapon->GetReserveAmmo());
		HudAmmoMagazine = Weapon->GetAmmoInMagazine();
		HudAmmoReserve = Weapon->GetReserveAmmo();
	}

	Character->GetInteractionComponent()->OnFocusChanged.AddUniqueDynamic(this, &UDTHUDWidget::HandleFocusChanged);
	Character->GetVehicleEntryComponent()->OnStateChanged.AddUniqueDynamic(this, &UDTHUDWidget::HandleVehicleState);
}

void UDTHUDWidget::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	HudSpeedKmh = -1.f;
	if (const ADTPlayerCharacter* Character = PlayerCharacter.Get())
	{
		if (const ADTVehicleBase* Vehicle = Character->GetVehicleEntryComponent()->GetCurrentVehicle())
		{
			HudSpeedKmh = FMath::Abs(Vehicle->GetSpeedKmh());
			OnSpeedUpdated(HudSpeedKmh);
		}
	}
}

void UDTHUDWidget::HandleHealthChanged(UDTHealthComponent* Health, float NewHealth, float Delta) { HudHealthPercent = Health->GetHealthPercent(); OnHealthUpdated(HudHealthPercent); }
void UDTHUDWidget::HandleAmmoChanged(ADTWeaponBase* Weapon, int32 Magazine, int32 Reserve)       { HudAmmoMagazine = Magazine; HudAmmoReserve = Reserve; OnAmmoUpdated(Magazine, Reserve); }
void UDTHUDWidget::HandleWantedChanged(int32 NewLevel, int32 OldLevel)                           { HudWantedStars = NewLevel; OnWantedLevelUpdated(NewLevel); }
void UDTHUDWidget::HandleVisibilityChanged(bool bSeen)                                            { bHudWantedFlashing = !bSeen; OnWantedFlashingChanged(!bSeen); }
void UDTHUDWidget::HandleFocusChanged(AActor* NewFocus, FText Prompt)                             { OnInteractionPromptChanged(Prompt, NewFocus != nullptr); }

void UDTHUDWidget::HandleProvinceChanged(FName NewProvince, FName OldProvince, bool bFirstVisit)
{
	const UDTProvinceSubsystem* Provinces = GetWorld()->GetSubsystem<UDTProvinceSubsystem>();
	FDTProvinceRow Row;
	if (Provinces && Provinces->GetProvinceRow(NewProvince, Row))
	{
		OnProvinceEntered(Row.NameTH, Row.NameEN, Row.Region, bFirstVisit, Provinces->GetVisitedCount(), Provinces->GetProvinceCount());

		// "Nonthaburi  |  Central  |  NEW 3/77"
		FString Subtitle = FString::Printf(TEXT("%s  |  %s"), *Row.NameEN.ToString(), *FDTProvinceGeometry::RegionToString(Row.Region));
		if (bFirstVisit)
		{
			Subtitle += FString::Printf(TEXT("  |  NEW %d/%d"), Provinces->GetVisitedCount(), Provinces->GetProvinceCount());
		}
		ShowBanner(Row.NameTH, FText::FromString(Subtitle));
	}
}

void UDTHUDWidget::HandleVehicleState(EDTVehicleEntryState NewState, ADTVehicleBase* Vehicle)
{
	if (NewState == EDTVehicleEntryState::Seated || NewState == EDTVehicleEntryState::None)
	{
		OnVehicleModeChanged(NewState == EDTVehicleEntryState::Seated);
	}
}

void UDTHUDWidget::ShowBanner(const FText& Title, const FText& Subtitle)
{
	BannerTitle = Title;
	BannerSubtitle = Subtitle;
	const UWorld* World = GetWorld();
	BannerStartTime = World ? World->GetRealTimeSeconds() : 0.0;
}

int32 UDTHUDWidget::NativePaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
	FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const
{
	const int32 MaxLayer = Super::NativePaint(Args, AllottedGeometry, MyCullingRect, OutDrawElements, LayerId, InWidgetStyle, bParentEnabled);
	if (bShowStatus)
	{
		PaintStatus(AllottedGeometry, OutDrawElements, MaxLayer + 3);
	}

	const UWorld* World = GetWorld();
	if (!bShowProvinceBanner || !World || BannerTitle.IsEmpty())
	{
		return MaxLayer + 4;
	}
	const double Age = World->GetRealTimeSeconds() - BannerStartTime;
	if (Age < 0.0 || Age > BannerSeconds)
	{
		return MaxLayer + 4;
	}

	// Fade in 0.3 s, hold, fade out over the last 0.8 s.
	const float Alpha = static_cast<float>(FMath::Min(FMath::Clamp(Age / 0.3, 0.0, 1.0), FMath::Clamp((BannerSeconds - Age) / 0.8, 0.0, 1.0)));

	FSlateFontInfo TitleFont = BannerFont;
	if (!TitleFont.HasValidFont())
	{
		TitleFont = FCoreStyle::GetDefaultFontStyle("Bold", 36);
	}
	FSlateFontInfo SubFont = TitleFont;
	SubFont.Size = FMath::Max(10, FMath::RoundToInt(static_cast<float>(TitleFont.Size) * 0.45f));

	const TSharedRef<FSlateFontMeasure> Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
	const FVector2D TitleSize = Measure->Measure(BannerTitle, TitleFont);
	const FVector2D SubSize = Measure->Measure(BannerSubtitle, SubFont);

	const FVector2D Screen = AllottedGeometry.GetLocalSize();
	const double BannerPad = 24.0;
	const FVector2D BoxSize(FMath::Max(TitleSize.X, SubSize.X) + BannerPad * 2.0, TitleSize.Y + SubSize.Y + BannerPad * 1.5);
	const FVector2D BoxPos((Screen.X - BoxSize.X) * 0.5, Screen.Y * 0.12);

	FLinearColor Back = BannerBackColor;
	Back.A *= Alpha;
	FSlateDrawElement::MakeBox(OutDrawElements, MaxLayer + 1,
		AllottedGeometry.ToPaintGeometry(FVector2f(BoxSize), FSlateLayoutTransform(FVector2f(BoxPos))),
		FCoreStyle::Get().GetBrush("GenericWhiteBox"), ESlateDrawEffect::None, Back);

	FLinearColor TitleColor = BannerTextColor;
	TitleColor.A *= Alpha;
	const FVector2D TitlePos(BoxPos.X + (BoxSize.X - TitleSize.X) * 0.5, BoxPos.Y + BannerPad * 0.5);
	FSlateDrawElement::MakeText(OutDrawElements, MaxLayer + 2,
		AllottedGeometry.ToPaintGeometry(FVector2f(TitleSize), FSlateLayoutTransform(FVector2f(TitlePos))),
		BannerTitle, TitleFont, ESlateDrawEffect::None, TitleColor);

	const FLinearColor SubColor(1.f, 1.f, 1.f, 0.9f * Alpha);
	const FVector2D SubPos(BoxPos.X + (BoxSize.X - SubSize.X) * 0.5, TitlePos.Y + TitleSize.Y + BannerPad * 0.25);
	FSlateDrawElement::MakeText(OutDrawElements, MaxLayer + 2,
		AllottedGeometry.ToPaintGeometry(FVector2f(SubSize), FSlateLayoutTransform(FVector2f(SubPos))),
		BannerSubtitle, SubFont, ESlateDrawEffect::None, SubColor);

	return MaxLayer + 4;
}

void UDTHUDWidget::PaintStatus(const FGeometry& AllottedGeometry, FSlateWindowElementList& OutDrawElements, int32 Layer) const
{
	const FVector2D Screen = AllottedGeometry.GetLocalSize();
	const FSlateBrush* White = FCoreStyle::Get().GetBrush("GenericWhiteBox");
	const FSlateFontInfo SmallFont = FCoreStyle::GetDefaultFontStyle("Bold", 14);
	const FSlateFontInfo BigFont = FCoreStyle::GetDefaultFontStyle("Bold", 22);
	const double Edge = 24.0;

	auto Box = [&](const FVector2D& Pos, const FVector2D& BoxSize, const FLinearColor& Color, int32 L)
	{
		FSlateDrawElement::MakeBox(OutDrawElements, L, AllottedGeometry.ToPaintGeometry(FVector2f(BoxSize), FSlateLayoutTransform(FVector2f(Pos))),
			White, ESlateDrawEffect::None, Color);
	};
	auto Text = [&](const FString& String, const FVector2D& Pos, const FSlateFontInfo& Font, const FLinearColor& Color)
	{
		FSlateDrawElement::MakeText(OutDrawElements, Layer + 1, AllottedGeometry.ToPaintGeometry(FVector2f(1.f, 1.f), FSlateLayoutTransform(FVector2f(Pos))),
			String, Font, ESlateDrawEffect::None, Color);
	};

	// Wanted stars (top right). They blink while the police have lost sight of the player.
	if (HudWantedStars > 0)
	{
		const UWorld* World = GetWorld();
		const double Time = World ? World->GetRealTimeSeconds() : 0.0;
		const float Blink = bHudWantedFlashing ? (FMath::Fmod(Time, 0.8) < 0.4 ? 1.f : 0.25f) : 1.f;
		const double StarSize = 26.0;
		const double Gap = 8.0;
		const double Left = Screen.X - Edge - 3.0 * StarSize - 2.0 * Gap;
		Text(TEXT("WANTED"), FVector2D(Left, Edge - 2.0), SmallFont, FLinearColor(1.f, 1.f, 1.f, 0.9f));
		for (int32 i = 0; i < 3; ++i)
		{
			const FVector2D Pos(Left + i * (StarSize + Gap), Edge + 22.0);
			Box(Pos, FVector2D(StarSize, StarSize), FLinearColor(0.f, 0.f, 0.f, 0.5f), Layer);
			if (i < HudWantedStars)
			{
				Box(Pos + FVector2D(4.0, 4.0), FVector2D(StarSize - 8.0, StarSize - 8.0), FLinearColor(1.f, 0.78f, 0.1f, Blink), Layer + 1);
			}
		}
	}

	// Health bar (bottom left).
	const FVector2D BarSize(240.0, 14.0);
	const FVector2D BarPos(Edge, Screen.Y - Edge - BarSize.Y);
	const float Health = FMath::Clamp(HudHealthPercent, 0.f, 1.f);
	Box(BarPos - FVector2D(2.0, 2.0), BarSize + FVector2D(4.0, 4.0), FLinearColor(0.f, 0.f, 0.f, 0.55f), Layer);
	Box(BarPos, FVector2D(BarSize.X * Health, BarSize.Y), FLinearColor::LerpUsingHSV(FLinearColor(0.9f, 0.15f, 0.1f), FLinearColor(0.2f, 0.85f, 0.3f), Health), Layer + 1);

	// Speed in a vehicle, otherwise ammo (bottom right).
	FString Right;
	if (HudSpeedKmh >= 0.f)
	{
		Right = FString::Printf(TEXT("%d km/h"), FMath::RoundToInt(HudSpeedKmh));
	}
	else if (HudAmmoMagazine >= 0)
	{
		Right = FString::Printf(TEXT("%d / %d"), HudAmmoMagazine, HudAmmoReserve);
	}
	if (!Right.IsEmpty())
	{
		const TSharedRef<FSlateFontMeasure> Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
		const FVector2D TextSize = Measure->Measure(Right, BigFont);
		Text(Right, FVector2D(Screen.X - Edge - TextSize.X, Screen.Y - Edge - TextSize.Y), BigFont, FLinearColor::White);
	}
}
