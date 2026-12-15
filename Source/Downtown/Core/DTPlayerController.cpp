#include "Core/DTPlayerController.h"
#include "Character/DTPlayerCharacter.h"
#include "Vehicle/DTVehicleBase.h"
#include "Downtown.h"
#include "Core/DTDefaultAssets.h"
#include "InputAction.h"
#include "UI/DTWorldMapWidget.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputMappingContext.h"
#include "Kismet/GameplayStatics.h"

void ADTPlayerController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);

	if (ADTPlayerCharacter* PlayerChar = Cast<ADTPlayerCharacter>(InPawn))
	{
		PlayerCharacter = PlayerChar;
	}
	ApplyMappingContexts(InPawn);
}

void ADTPlayerController::ApplyMappingContexts(APawn* InPawn)
{
	UEnhancedInputLocalPlayerSubsystem* Subsystem = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer());
	if (!Subsystem)
	{
		return;
	}

	DTDefaultAssets::Fill(OnFootContext, DTDefaultAssets::Contexts, TEXT("IMC_OnFoot"), this);
	DTDefaultAssets::Fill(VehicleContext, DTDefaultAssets::Contexts, TEXT("IMC_Vehicle"), this);
	DTDefaultAssets::Fill(GlobalContext, DTDefaultAssets::Contexts, TEXT("IMC_Global"), this);

	Subsystem->ClearAllMappings();
	UE_LOG(LogDowntown, Display, TEXT("[Input] %s possessed %s -> contexts: global=%s, %s=%s"), *GetName(), InPawn ? *InPawn->GetName() : TEXT("none"),
		GlobalContext ? *GlobalContext->GetName() : TEXT("-"),
		(InPawn && InPawn->IsA<ADTVehicleBase>()) ? TEXT("vehicle") : TEXT("on-foot"),
		(InPawn && InPawn->IsA<ADTVehicleBase>()) ? (VehicleContext ? *VehicleContext->GetName() : TEXT("MISSING")) : (OnFootContext ? *OnFootContext->GetName() : TEXT("MISSING")));
	if (GlobalContext)
	{
		Subsystem->AddMappingContext(GlobalContext, 1);
	}
	if (InPawn && InPawn->IsA<ADTVehicleBase>())
	{
		if (VehicleContext)
		{
			Subsystem->AddMappingContext(VehicleContext, 0);
		}
		else
		{
			UE_LOG(LogDowntown, Warning, TEXT("%s: VehicleContext is not set - no driving controls. Set it to IMC_Vehicle in Class Defaults."), *GetClass()->GetName());
		}
	}
	else
	{
		if (OnFootContext)
		{
			Subsystem->AddMappingContext(OnFootContext, 0);
		}
		else
		{
			UE_LOG(LogDowntown, Warning, TEXT("%s: OnFootContext is not set - no walking controls. Set it to IMC_OnFoot in Class Defaults."), *GetClass()->GetName());
		}
	}
}

void ADTPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();
	DTDefaultAssets::Fill(MapAction, DTDefaultAssets::Actions, TEXT("IA_Map"), this);
	if (UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(InputComponent))
	{
		if (MapAction)
		{
			Input->BindAction(MapAction, ETriggerEvent::Started, this, &ADTPlayerController::ToggleWorldMap);
		}
	}
}

void ADTPlayerController::ToggleWorldMap()
{
	if (bWorldMapOpen)
	{
		bWorldMapOpen = false;
		if (WorldMap)
		{
			WorldMap->RemoveFromParent();
		}
		SetInputMode(FInputModeGameOnly());
		SetShowMouseCursor(false);
		if (bPauseWhileMapOpen)
		{
			UGameplayStatics::SetGamePaused(this, false);
		}
		return;
	}

	if (!WorldMapClass)
	{
		UE_LOG(LogDTGeo, Warning, TEXT("[WorldMap] WorldMapClass is not set on %s - create WBP_WorldMap (parent DTWorldMapWidget) and assign it."), *GetClass()->GetName());
		return;
	}
	if (!WorldMap)
	{
		WorldMap = CreateWidget<UDTWorldMapWidget>(this, WorldMapClass);
	}
	if (!WorldMap)
	{
		return;
	}
	WorldMap->AddToViewport(50);
	bWorldMapOpen = true;
	WorldMap->CenterOnPlayer();

	// Game input stays active so the same key closes the map again.
	FInputModeGameAndUI Mode;
	Mode.SetWidgetToFocus(WorldMap->TakeWidget());
	Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
	Mode.SetHideCursorDuringCapture(false);
	SetInputMode(Mode);
	SetShowMouseCursor(true);
	if (bPauseWhileMapOpen)
	{
		UGameplayStatics::SetGamePaused(this, true);
	}
}
