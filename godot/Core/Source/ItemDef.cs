#nullable enable
using System.Collections.Generic;

namespace Saganrpg.Core.Source
{
    public sealed record ItemFrameDef(int Index, string Label, int OriginX, int OriginY, int Width, int Height,
        string OffsetX, string OffsetY, bool Hide);

    public sealed record ItemDef(int Id, string Name, int? IconSmall, int? IconBig, bool CombatUsable,
        IReadOnlyList<ItemFrameDef> Frames);
}
