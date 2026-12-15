#pragma once

#include "CoreMinimal.h"
#include "Downtown.h"
#include "UObject/UObjectGlobals.h"

/**
 * Fallbacks for input assets that blueprints should reference. Blueprint defaults set by the editor scripts
 * have been seen to come back empty after a rebuild on some machines; instead of silently losing all
 * controls, fill an empty field from the standard asset path at runtime and say so once in the log.
 */
namespace DTDefaultAssets
{
	template <typename T>
	T* Fill(TObjectPtr<T>& Field, const TCHAR* Folder, const TCHAR* Name, const UObject* Owner)
	{
		if (!Field)
		{
			const FString Path = FString::Printf(TEXT("%s/%s.%s"), Folder, Name, Name);
			Field = LoadObject<T>(nullptr, *Path);
			if (Field)
			{
				UE_LOG(LogDowntown, Display, TEXT("%s: %s was empty in Class Defaults - using %s"), Owner ? *Owner->GetClass()->GetName() : TEXT("?"), Name, *Path);
			}
			else
			{
				UE_LOG(LogDowntown, Warning, TEXT("%s: %s is empty and %s was not found"), Owner ? *Owner->GetClass()->GetName() : TEXT("?"), Name, *Path);
			}
		}
		return Field.Get();
	}

	static constexpr const TCHAR* Actions = TEXT("/Game/_Downtown/Input/Actions");
	static constexpr const TCHAR* Contexts = TEXT("/Game/_Downtown/Input/Contexts");
}
