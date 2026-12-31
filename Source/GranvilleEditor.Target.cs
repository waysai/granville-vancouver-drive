using UnrealBuildTool;

public class GranvilleEditorTarget : TargetRules
{
	public GranvilleEditorTarget(TargetInfo Target) : base(Target)
	{
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		Type = TargetType.Editor;
		ExtraModuleNames.Add("Granville");
	}
}
