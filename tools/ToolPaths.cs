using Godot;

namespace Saganrpg.Tools
{
    public static class ToolPaths
    {
        /// <summary>The value after user arg <paramref name="name"/> (e.g. <c>-- --out D:/shots</c>), or null.</summary>
        public static string UserArg(string name)
        {
            var args = OS.GetCmdlineUserArgs();
            int i = System.Array.IndexOf(args, name);
            return i >= 0 && i + 1 < args.Length ? args[i + 1] : null;
        }
    }
}
