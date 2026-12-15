#include "AI/Police/DTPoliceDispatchSubsystem.h"
#include "Downtown.h"
#include "AI/Traffic/DTTrafficLane.h"
#include "Wanted/DTWantedSubsystem.h"
#include "Wanted/DTWantedConfig.h"
#include "Character/DTCharacterBase.h"
#include "Vehicle/DTVehicleBase.h"
#include "NavigationSystem.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Components/SplineComponent.h"
#include "Camera/PlayerCameraManager.h"

bool UDTPoliceDispatchSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

void UDTPoliceDispatchSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	if (UDTWantedSubsystem* Wanted = InWorld.GetSubsystem<UDTWantedSubsystem>())
	{
		Wanted->OnWantedLevelChanged.AddDynamic(this, &UDTPoliceDispatchSubsystem::HandleWantedLevelChanged);
	}
}

void UDTPoliceDispatchSubsystem::HandleWantedLevelChanged(int32 NewLevel, int32 OldLevel)
{
	bWarnedNoOfficerSpot = false;
	bWarnedNoRoadSpot = false;
	DispatchTimer = DispatchInterval; // dispatch on next tick
}

bool UDTPoliceDispatchSubsystem::FindSpawnPoint(FVector& OutLocation, bool bOnRoad) const
{
	const UDTWantedSubsystem* Wanted = GetWorld()->GetSubsystem<UDTWantedSubsystem>();
	const UDTWantedConfig* Config = Wanted ? Wanted->GetConfig() : nullptr;
	const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(GetWorld(), 0);
	if (!Config || !Camera)
	{
		return false;
	}

	const FVector Center = Wanted->GetLastKnownLocation();
	const FVector ViewLoc = Camera->GetCameraLocation();
	const FVector ViewDir = Camera->GetCameraRotation().Vector();
	const double MinDist = Config->SpawnDistanceMin;
	const double MaxDist = Config->SpawnDistanceMax;

	auto IsHidden = [&](const FVector& P)
	{
		const FVector ToP = P - ViewLoc;
		return FVector::DotProduct(ToP.GetSafeNormal(), ViewDir) < 0.3f || ToP.Size() > MaxDist * 0.8;
	};
	auto InRing = [&](const FVector& P)
	{
		const double Dist = FVector::Dist2D(P, Center);
		return Dist >= MinDist && Dist <= MaxDist;
	};

	if (bOnRoad)
	{
		// Sample only lanes near the player (the whole map has thousands), every 20 m along each lane.
		TArray<FVector> Candidates;
		const FBox2D Area(FVector2D(Center.X - MaxDist, Center.Y - MaxDist), FVector2D(Center.X + MaxDist, Center.Y + MaxDist));
		for (TActorIterator<ADTTrafficLane> It(GetWorld()); It; ++It)
		{
			const USplineComponent* Spline = It->GetSpline();
			const FBox Bounds = Spline->Bounds.GetBox();
			if (!Area.Intersect(FBox2D(FVector2D(Bounds.Min.X, Bounds.Min.Y), FVector2D(Bounds.Max.X, Bounds.Max.Y))))
			{
				continue;
			}
			const float Length = Spline->GetSplineLength();
			for (float D = 0.f; D <= Length; D += 2000.f)
			{
				const FVector P = Spline->GetLocationAtDistanceAlongSpline(D, ESplineCoordinateSpace::World);
				if (InRing(P) && IsHidden(P))
				{
					Candidates.Add(P);
				}
			}
		}
		if (Candidates.Num() == 0)
		{
			return false;
		}
		OutLocation = Candidates[FMath::RandRange(0, Candidates.Num() - 1)];
		return true;
	}

	// On foot: a reachable NavMesh point in the ring ...
	if (const UNavigationSystemV1* Nav = UNavigationSystemV1::GetCurrent(GetWorld()))
	{
		for (int32 Attempt = 0; Attempt < 16; ++Attempt)
		{
			FNavLocation NavLoc;
			if (Nav->GetRandomReachablePointInRadius(Center, MaxDist, NavLoc) && InRing(NavLoc.Location) && IsHidden(NavLoc.Location))
			{
				OutLocation = NavLoc.Location;
				return true;
			}
		}
	}

	// ... or, without a NavMesh, any ground point in the ring (officers will not be able to path-find, so warn).
	if (!bWarnedNoNavMesh)
	{
		UE_LOG(LogDowntown, Warning, TEXT("[Police] No NavMesh point found around the player - officers spawn on the ground but cannot chase. Build it: Build > Build Paths (P shows it), then save the level."));
		const_cast<UDTPoliceDispatchSubsystem*>(this)->bWarnedNoNavMesh = true;
	}
	for (int32 Attempt = 0; Attempt < 16; ++Attempt)
	{
		const double Angle = FMath::FRandRange(0.0, 2.0 * PI);
		const double Dist = FMath::FRandRange(MinDist, MaxDist);
		const FVector Probe(Center.X + FMath::Cos(Angle) * Dist, Center.Y + FMath::Sin(Angle) * Dist, Center.Z);
		if (!IsHidden(Probe))
		{
			continue;
		}
		FHitResult Hit;
		if (GetWorld()->LineTraceSingleByChannel(Hit, Probe + FVector(0, 0, 50000.0), Probe - FVector(0, 0, 50000.0), ECC_WorldStatic))
		{
			OutLocation = Hit.ImpactPoint;
			return true;
		}
	}
	return false;
}

void UDTPoliceDispatchSubsystem::SpawnOfficer()
{
	const UDTWantedConfig* Config = GetWorld()->GetSubsystem<UDTWantedSubsystem>()->GetConfig();
	if (!Config->PoliceOfficerClass)
	{
		UE_LOG(LogDowntown, Warning, TEXT("[Police] DA_WantedConfig has no PoliceOfficerClass - no police officer. Re-run setup_police.py."));
		return;
	}
	FVector Location;
	if (!FindSpawnPoint(Location, false))
	{
		if (!bWarnedNoOfficerSpot)
		{
			UE_LOG(LogDowntown, Warning, TEXT("[Police] No spawn point for an officer %.0f-%.0f m from the player, out of sight."), Config->SpawnDistanceMin / 100.f, Config->SpawnDistanceMax / 100.f);
			bWarnedNoOfficerSpot = true;
		}
		return;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	if (ADTCharacterBase* Officer = GetWorld()->SpawnActor<ADTCharacterBase>(Config->PoliceOfficerClass, Location + FVector(0, 0, 100), FRotator::ZeroRotator, Params))
	{
		if (!Officer->GetController())
		{
			Officer->SpawnDefaultController();
		}
		Officers.Add(Officer);
		UE_LOG(LogDowntown, Display, TEXT("[Police] Officer dispatched %.0f m from the player (%d on foot)"),
			FVector::Dist2D(Location, GetWorld()->GetSubsystem<UDTWantedSubsystem>()->GetLastKnownLocation()) / 100.f, Officers.Num());
	}
}

void UDTPoliceDispatchSubsystem::SpawnCruiser()
{
	const UDTWantedConfig* Config = GetWorld()->GetSubsystem<UDTWantedSubsystem>()->GetConfig();
	if (!Config->PoliceVehicleClass)
	{
		UE_LOG(LogDowntown, Warning, TEXT("[Police] DA_WantedConfig has no PoliceVehicleClass - no police car. Re-run setup_police.py."));
		return;
	}
	FVector Location;
	if (!FindSpawnPoint(Location, true))
	{
		if (!bWarnedNoRoadSpot)
		{
			UE_LOG(LogDowntown, Warning, TEXT("[Police] No road (traffic lane) %.0f-%.0f m from the player out of sight - no police car this time."), Config->SpawnDistanceMin / 100.f, Config->SpawnDistanceMax / 100.f);
			bWarnedNoRoadSpot = true;
		}
		return;
	}
	const FRotator Facing = (GetWorld()->GetSubsystem<UDTWantedSubsystem>()->GetLastKnownLocation() - Location).Rotation();
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButDontSpawnIfColliding;
	if (ADTVehicleBase* Cruiser = GetWorld()->SpawnActor<ADTVehicleBase>(Config->PoliceVehicleClass, Location + FVector(0, 0, 80), FRotator(0, Facing.Yaw, 0), Params))
	{
		Cruiser->SetHasAIDriver(true);
		Cruiser->SpawnDefaultController(); // AIControllerClass = ADTPoliceVehicleAIController in BP
		Cruisers.Add(Cruiser);
		UE_LOG(LogDowntown, Display, TEXT("[Police] Police car dispatched %.0f m from the player (%d cars)"),
			FVector::Dist2D(Location, GetWorld()->GetSubsystem<UDTWantedSubsystem>()->GetLastKnownLocation()) / 100.f, Cruisers.Num());
	}
}

void UDTPoliceDispatchSubsystem::Cleanup(bool bForceAll)
{
	Officers.RemoveAll([](const TWeakObjectPtr<ADTCharacterBase>& P) { return !P.IsValid() || P->IsDead(); });
	Cruisers.RemoveAll([](const TWeakObjectPtr<ADTVehicleBase>& P) { return !P.IsValid(); });

	if (!bForceAll)
	{
		return;
	}

	const UDTWantedConfig* Config = GetWorld()->GetSubsystem<UDTWantedSubsystem>()->GetConfig();
	const APawn* Player = UGameplayStatics::GetPlayerPawn(GetWorld(), 0);
	auto FarAway = [&](const AActor* A) { return !Player || FVector::Dist(A->GetActorLocation(), Player->GetActorLocation()) > Config->DespawnDistance; };

	for (int32 i = Officers.Num() - 1; i >= 0; --i)
	{
		if (FarAway(Officers[i].Get())) { Officers[i]->Destroy(); Officers.RemoveAt(i); }
	}
	for (int32 i = Cruisers.Num() - 1; i >= 0; --i)
	{
		if (FarAway(Cruisers[i].Get()) && !Cruisers[i]->IsPlayerControlled()) { Cruisers[i]->Destroy(); Cruisers.RemoveAt(i); }
	}
}

void UDTPoliceDispatchSubsystem::Tick(float DeltaTime)
{
	DispatchTimer += DeltaTime;
	if (DispatchTimer < DispatchInterval)
	{
		return;
	}
	DispatchTimer = 0.f;

	const UDTWantedSubsystem* Wanted = GetWorld()->GetSubsystem<UDTWantedSubsystem>();
	if (!Wanted || !Wanted->GetConfig())
	{
		return;
	}

	const int32 Level = Wanted->GetWantedLevel();
	Cleanup(Level == 0);
	if (Level == 0)
	{
		return;
	}

	// Top up one unit per interval so reinforcements trickle in rather than popping in at once.
	const FDTWantedLevelRule& Rule = Wanted->GetConfig()->Levels[Level - 1];
	if (Officers.Num() < Rule.OfficersOnFoot)
	{
		SpawnOfficer();
	}
	if (Cruisers.Num() < Rule.PoliceVehicles)
	{
		SpawnCruiser();
	}
}
