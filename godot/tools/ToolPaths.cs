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

        /// <summary>True when the tool was started with the user arg <c>--force</c> (after <c>--</c> on the command line).</summary>
        public static bool Force => System.Array.IndexOf(OS.GetCmdlineUserArgs(), "--force") >= 0;

        /// <summary>The one-time import tools must not clobber editor edits: true if <paramref name="resPath"/> doesn't
        /// exist yet or <c>--force</c> was given; otherwise prints that it was skipped.</summary>
        public static bool ShouldWrite(string resPath)
        {
            if (Force || !File.Exists(ProjectSettings.GlobalizePath(resPath))) return true;
            GD.Print($"SKIPPED existing {resPath} (pass --force after -- to overwrite)");
            return false;
        }

        /// <summary>Make sure the directory behind a res:// path exists.</summary>
        public static void EnsureDir(string resDir) =>
            Directory.CreateDirectory(ProjectSettings.GlobalizePath(resDir));
    }
}
