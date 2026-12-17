using System;
using System.IO;

namespace Saganrpg.Core.Tests
{
    public static class Repo
    {
        static readonly string Root = FindRoot();

        static string FindRoot()
        {
            var dir = new DirectoryInfo(AppContext.BaseDirectory);
            while (dir != null)
            {
                if (File.Exists(System.IO.Path.Combine(dir.FullName, "characters.xml"))) return dir.FullName;
                dir = dir.Parent;
            }
            throw new DirectoryNotFoundException("Repo root (folder containing characters.xml) not found above " + AppContext.BaseDirectory);
        }

        public static string Path(string relative) => System.IO.Path.Combine(Root, relative);
    }
}
