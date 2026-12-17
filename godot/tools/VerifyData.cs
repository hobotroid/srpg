#nullable enable
using System;
using System.Linq;
using Godot;
using Saganrpg.Data;

namespace Saganrpg.Tools
{
    public partial class VerifyData : Node
    {
        int _failures;

        public override void _Ready()
        {
            try { Run(); }
            catch (Exception e) { Fail("exception: " + e); }
            GD.Print(_failures == 0 ? "VERIFY OK" : $"VERIFY FAILED ({_failures})");
            GetTree().Quit(_failures == 0 ? 0 : 1);
        }

        void Fail(string msg) { _failures++; GD.PrintErr("FAIL: " + msg); }
        void Check(bool ok, string msg) { if (!ok) Fail(msg); }

        T? Load<T>(string path) where T : Resource
        {
            if (!ResourceLoader.Exists(path)) { Fail("missing " + path); return null; }
            var r = ResourceLoader.Load<T>(path);
            if (r == null) Fail("cannot load " + path);
            return r;
        }

        void Run()
        {
            var carl = Load<CharacterData>(DataPaths.Character("carl"));
            if (carl != null)
            {
                Check(carl.Str == 8, $"carl Str {carl.Str} != 8");
                Check(carl.Speed == 3, $"carl Speed {carl.Speed} != 3");
                var f = carl.Frames;
                if (f == null) Fail("carl has no frames");
                else
                {
                    foreach (var a in new[] { "downstill", "downwalk", "upstill", "upwalk", "leftstill", "leftwalk",
                                              "rightstill", "rightwalk", "combat", "dead" })
                        Check(f.HasAnimation(a), "carl missing animation " + a);
                    Check(f.HasAnimation("downwalk") && f.GetFrameCount("downwalk") == 4, "carl downwalk should have 4 frames");
                }
            }

            var town = Load<CharacterData>(DataPaths.Character("townsman"));
            if (town != null)
            {
                Check(town.Dex == 10, $"townsman Dex {town.Dex} != 10");
                var p = town.Dialog?.Prompts.FirstOrDefault(x => x.Id == 3);
                Check(p != null && p.Action == "encounter", "townsman dialog prompt 3 Action should be 'encounter'");
                Check(town.FrameTicks.TryGetValue("leftblink", out var ft) && ft == 2,
                    "townsman FrameTicks leftblink == 2");
                Check(town.FrameReplacements.TryGetValue("leftblink", out var r) && r == "leftstill",
                    "townsman FrameReplacements leftblink -> leftstill");
            }

            var ghost = Load<CharacterData>(DataPaths.Character("file ghost"));
            if (ghost != null)
            {
                Check(ghost.Conditions.Count == 1, $"file_ghost conditions {ghost.Conditions.Count} != 1");
                if (ghost.Conditions.Count == 1)
                    Check(ghost.Conditions[0].Actions.Count == 3, "file_ghost condition should have 3 actions");
            }

            foreach (var n in new[] { "nunchucks", "pistol", "fists", "bomb", "chip" })
                Load<ItemData>(DataPaths.Item(n));

            var spell = Load<SpellData>(DataPaths.Spell("Millions and Millions!"));
            if (spell != null) Check(spell.Amount == 500, $"spell Amount {spell.Amount} != 500");
        }
    }
}
