#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Fonts/SlateFontInfo.h"
#include "Vehicle/DTVehicleEntryComponent.h"
#include "World/Province/DTProvinceTypes.h"
#include "DTHUDWidget.generated.h"

class ADTPlayerCharacter;
class ADTWeaponBase;
class ADTVehicleBase;
class UDTHealthComponent;

/**
 * Base class for WBP_HUD. Binds to gameplay delegates once and forwards them as
 * BlueprintImplementableEvents, so the widget never polls with property bindings.
 * Also draws a built-in "entered province" banner (no widget layout needed); turn it off with
 * bShowProvinceBanner if WBP_HUD implements its own OnProvinceEntered.
 */
UCLASS(Abstract)
class DOWNTOWN_API UDTHUDWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HUD|Province Banner") bool bShowProvinceBanner = true;

	/** Needs a font with Thai glyphs (setup_downtown.py assigns the font from _Downtown/UI/Shared/Fonts). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HUD|Province Banner") FSlateFontInfo BannerFont;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HUD|Province Banner", meta = (ClampMin = "0.5")) float BannerSeconds = 4.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HUD|Province Banner") FLinearColor BannerTextColor = FLinearColor(1.f, 0.85f, 0.35f, 1.f);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HUD|Province Banner") FLinearColor BannerBackColor = FLinearColor(0.f, 0.f, 0.f, 0.55f);

	/** Built-in status display: wanted stars (top right), health bar (bottom left), ammo / speed (bottom right). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HUD|Status") bool bShowStatus = true;

	/** Shows the banner for any text (also used for province changes). */
	UFUNCTION(BlueprintCallable, Category = "HUD|Province Banner")
	void ShowBanner(const FText& Title, const FText& Subtitle);

protected:
	virtual int32 NativePaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
		FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override;

	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

	// --- Events implemented in WBP_HUD ---
	UFUNCTION(BlueprintImplementableEvent, Category = "HUD") void OnHealthUpdated(float Percent);
	UFUNCTION(BlueprintImplementableEvent, Category = "HUD") void OnAmmoUpdated(int32 Magazine, int32 Reserve);
	UFUNCTION(BlueprintImplementableEvent, Category = "HUD") void OnWantedLevelUpdated(int32 Stars);
	/** Stars flash while police have lost sight of the player. */
	UFUNCTION(BlueprintImplementableEvent, Category = "HUD") void OnWantedFlashingChanged(bool bFlashing);
	UFUNCTION(BlueprintImplementableEvent, Category = "HUD") void OnInteractionPromptChanged(const FText& Prompt, bool bVisible);
	UFUNCTION(BlueprintImplementableEvent, Category = "HUD") void OnVehicleModeChanged(bool bInVehicle);
	/** Entered a new province (after the border hysteresis). Show the "Welcome to <province>" banner. */
	UFUNCTION(BlueprintImplementableEvent, Category = "HUD")
	void OnProvinceEntered(const FText& NameTH, const FText& NameEN, EDTThaiRegion Region, bool bFirstVisit, int32 VisitedCount, int32 TotalCount);

	/** Called every frame while driving. */
	UFUNCTION(BlueprintImplementableEvent, Category = "HUD") void OnSpeedUpdated(float SpeedKmh);

	UFUNCTION(BlueprintPure, Category = "HUD")
	ADTPlayerCharacter* GetPlayerCharacter() const { return PlayerCharacter.Get(); }

private:
	UFUNCTION() void HandleHealthChanged(UDTHealthComponent* Health, float NewHealth, float Delta);
	UFUNCTION() void HandleAmmoChanged(ADTWeaponBase* Weapon, int32 Magazine, int32 Reserve);
	UFUNCTION() void HandleWantedChanged(int32 NewLevel, int32 OldLevel);
	UFUNCTION() void HandleVisibilityChanged(bool bSeen);
	UFUNCTION() void HandleFocusChanged(AActor* NewFocus, FText Prompt);
	UFUNCTION() void HandleVehicleState(EDTVehicleEntryState NewState, ADTVehicleBase* Vehicle);
	UFUNCTION() void HandlePawnChanged(APawn* OldPawn, APawn* NewPawn);
	UFUNCTION() void HandleProvinceChanged(FName NewProvince, FName OldProvince, bool bFirstVisit);

	void BindToCharacter(ADTPlayerCharacter* Character);

	TWeakObjectPtr<ADTPlayerCharacter> PlayerCharacter;

	void PaintStatus(const FGeometry& AllottedGeometry, FSlateWindowElementList& OutDrawElements, int32 Layer) const;

	float HudHealthPercent = 1.f;
	int32 HudAmmoMagazine = -1;   // -1 = no weapon
	int32 HudAmmoReserve = 0;
	int32 HudWantedStars = 0;
	bool bHudWantedFlashing = false;
	float HudSpeedKmh = -1.f;     // -1 = on foot

	FText BannerTitle;
	FText BannerSubtitle;
	double BannerStartTime = -1000.0;
};
