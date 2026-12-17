#nullable enable
using System.Collections.Generic;
using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;
using Saganrpg.World.Objects;

namespace Saganrpg.World
{
    /// <summary>Autoload "Game": party state, the current map and map changes.</summary>
    public partial class Game : Node
    {
        public static Game? Instance { get; private set; }

        /// <summary>Asks for an interaction with an NPC, box or airship (handled by later plans).</summary>
        [Signal] public delegate void InteractRequestedEventHandler(MapObject target);
        [Signal] public delegate void MapChangedEventHandler(string mapName);

        public PartyState Party { get; private set; } = null!;
        public GameMap? CurrentMap { get; private set; }
        /// <summary>When true the player can't move or interact (dialog, combat).</summary>
        public bool InputLocked { get; set; }
        bool _unlockPending;

        /// <summary>Release the input lock, but only after the current physics tick has finished, so an
        /// accept key-up that closed a dialog can't also be seen as a fresh interaction in the same tick.</summary>
        public void UnlockInput() => _unlockPending = true;

        /// <summary>Called by the PlayerController at the end of every physics tick.</summary>
        public void EndTick()
        {
            if (!_unlockPending) return;
            _unlockPending = false;
            InputLocked = false;
        }

        /// <summary>Node new maps are added under (Main's MapHost).</summary>
        public Node? MapHost { get; set; }

        /// <summary>The party's characters on the map, leader first (same order as Party.Members).</summary>
        public List<MapCharacter> PartyActors { get; } = new();
        public MapCharacter? Leader => PartyActors.Count > 0 ? PartyActors[0] : null;
        /// <summary>The leader's recent positions; followers walk along it.</summary>
        public FollowTrail Trail { get; } = new();

        public override void _EnterTree() => Instance = this;

        public override void _ExitTree()
        {
            if (Instance == this) Instance = null;
            foreach (var a in PartyActors)
                if (a.GetParent() == null) a.Free();
        }

        public override void _Ready() => Party = PartyState.Boot();

        public void ChangeMap(string mapName, string? arrivalId = null)
        {
            var path = $"res://maps/{mapName}.tscn";
            if (MapHost == null) { GD.PushError("Game.ChangeMap: no MapHost"); return; }
            if (!ResourceLoader.Exists(path)) { GD.PushError($"Game.ChangeMap: no map {path}"); return; }

            EnsurePartyActors();
            foreach (var a in PartyActors) a.GetParent()?.RemoveChild(a);
            if (CurrentMap != null)
            {
                CurrentMap.GetParent()?.RemoveChild(CurrentMap);
                CurrentMap.QueueFree();
            }

            var map = GD.Load<PackedScene>(path).Instantiate<GameMap>();
            MapHost.AddChild(map);
            map.Activate();
            CurrentMap = map;

            var leader = PartyActors[0];
            var arrival = map.ArrivalPoint(arrivalId, leader.FeetLocal, new Vector2I(leader.Data.Width, leader.Data.Height));
            foreach (var a in PartyActors)
            {
                a.World = map.Collision;
                a.CollisionHandle = 0;
                map.Actors!.AddChild(a);
            }
            // Everyone starts on the same pixel and Actors y-sorts (ties go to tree order): keep the leader last
            // so it draws over its followers.
            map.Actors!.MoveChild(leader, -1);
            leader.Position = arrival;
            leader.CollisionHandle = map.Collision.Add(leader.FeetRect, BlockerKind.Solid, leader);
            PlaceParty(arrival, leader.Facing);

            EmitSignal(SignalName.MapChanged, mapName);
        }

        /// <summary>Put the leader at <paramref name="pos"/> facing <paramref name="facing"/>, with every
        /// follower on top of it (FollowTrail.Reset).</summary>
        public void PlaceParty(Vector2I pos, Direction facing)
        {
            foreach (var a in PartyActors)
            {
                a.Place(pos);
                a.Facing = facing;
                a.Stop();
            }
            Trail.Reset(pos.X, pos.Y, facing);
        }

        void EnsurePartyActors()
        {
            if (PartyActors.Count > 0) return;
            foreach (var member in Party.Members)
                PartyActors.Add(MapCharacter.Create(member));
        }
    }
}
