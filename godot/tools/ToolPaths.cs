using System.IO;
using Godot;

namespace Saganrpg.Tools
{
    public static class ToolPaths
    {
        /// <summary>Absolute path of the Godot project directory (godot/).</summary>
        public static string ProjectDir => ProjectSettings.GlobalizePath("res://").TrimEnd('/', '\\');

        /// <summary>Absolute path of the repository root (the original source files live here).</summary>
        public static string RepoRoot => Path.GetFullPath(Path.Combine(ProjectDir, ".."));

        /// <summary>Make sure the directory behind a res:// path exists.</summary>
        public static void EnsureDir(string resDir) =>
            Directory.CreateDirectory(ProjectSettings.GlobalizePath(resDir));
    }
}
