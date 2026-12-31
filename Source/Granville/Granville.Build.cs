using UnrealBuildTool;

public class Granville : ModuleRules
{
	public Granville(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicDependencyModuleNames.AddRange(new string[] {
			"Core",
			"CoreUObject",
			"Engine",
			"InputCore",
			"Json",
			"JsonUtilities",
			"UMG",
			"ChaosVehicles",
			"AudioMixer"
		});
	}
}
