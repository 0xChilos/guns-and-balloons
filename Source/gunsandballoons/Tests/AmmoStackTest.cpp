#include "../AmmoSupplyComponent.h"
#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAmmoStackLevelsTest, "GunsAndBalloons.Ammo.StackLevels", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FAmmoStackLevelsTest::RunTest(const FString& Parameters)
{
	// The ammo box's sight slot: 7 states (0..6 levels of 10 rounds), docs/features/weapons.md.
	TestEqual(TEXT("Empty box: no level"), UAmmoSupplyComponent::StackLevelsFor(0, 10, 6), 0);
	TestEqual(TEXT("1 round: first level"), UAmmoSupplyComponent::StackLevelsFor(1, 10, 6), 1);
	TestEqual(TEXT("10 rounds: one level"), UAmmoSupplyComponent::StackLevelsFor(10, 10, 6), 1);
	TestEqual(TEXT("11 rounds: two levels"), UAmmoSupplyComponent::StackLevelsFor(11, 10, 6), 2);
	TestEqual(TEXT("30 rounds: three levels"), UAmmoSupplyComponent::StackLevelsFor(30, 10, 6), 3);
	TestEqual(TEXT("60 rounds: full stack"), UAmmoSupplyComponent::StackLevelsFor(60, 10, 6), 6);
	TestEqual(TEXT("More than fits: full stack"), UAmmoSupplyComponent::StackLevelsFor(75, 10, 6), 6);
	TestEqual(TEXT("Unlimited: full stack"), UAmmoSupplyComponent::StackLevelsFor(-1, 10, 6), 6);
	TestEqual(TEXT("Zero rounds per level is treated as 1"), UAmmoSupplyComponent::StackLevelsFor(3, 0, 6), 3);
	return true;
}
#endif
