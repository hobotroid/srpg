#nullable enable
using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;
using Saganrpg.Data;

namespace Saganrpg.World.Objects
{
    /// <summary>Where an NPC (or enemy) party leader appears; the runtime spawns the character here.</summary>
    public partial class NpcSpawn : MapObject
    {
        [Export] public CharacterData? Character { get; set; }
        /// <summary>Tiled "movement" property (e.g. "wander"); empty = stands still.</summary>
        [Export] public string Movement { get; set; } = "";
        /// <summary>Tiled "chase_range"; 0 = never chases.</summary>
        [Export] public int ChaseRange { get; set; }
        /// <summary>Tiled "items": shop stock as item ids.</summary>
        [Export] public Godot.Collections.Array<int> ShopItemIds { get; set; } = new();

        /// <summary>A won fight against this NPC drops one ATOMIC ENERGY DISC.</summary>
        [Export] public bool DropsDisc { get; set; }

        /// <summary>The character the runtime spawned for this spawn point (set by GameMap.Activate).</summary>
        public MapCharacter? Spawned { get; set; }

        public override BlockerKind? Blocker => BlockerKind.Npc;
        public override RectI BlockerRect =>
            Character != null && Character.HasCollision ? Rect(Character.Collision) : base.BlockerRect;
    }
}
