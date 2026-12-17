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

        /// <summary>Every sprite cut out of a sheet must clip to its own region. At a fractional scale (the 1280x720
        /// window is 1.5x) nearest sampling at a region's edge otherwise picks up the next tile's edge: the red and white
        /// lines over the combat selector and the menu arrow.</summary>
        void SheetCutOutsClip()
        {
            Check(Saganrpg.Ui.UiGraphics.Tile48(335).FilterClip, "UiGraphics.Tile48 does not clip");
            Check(Saganrpg.Ui.UiGraphics.Tile24(0).FilterClip, "UiGraphics.Tile24 does not clip");
            int checkedCount = 0;
            foreach (var dir in new[] { "res://data/frames", "res://maps" })
                foreach (var file in ResourceLoader.ListDirectory(dir))
                {
                    if (!file.EndsWith(".tres") && !file.EndsWith(".tscn")) continue;
                    var path = $"{dir}/{file}";
                    var text = FileAccess.GetFileAsString(path);
                    foreach (var block in text.Split("[sub_resource").Skip(1).Where(b => b.StartsWith(" type=\"AtlasTexture\"")))
                    {
                        checkedCount++;
                        var body = block.Split("\n[")[0];
                        Check(body.Contains("filter_clip = true"), $"{path}: an AtlasTexture without filter_clip");
                    }
                }
            Check(checkedCount > 50, $"only {checkedCount} AtlasTextures found in data/frames and maps");
        }

        T? Load<T>(string path) where T : Resource
        {
            if (!ResourceLoader.Exists(path)) { Fail("missing " + path); return null; }
            var r = ResourceLoader.Load<T>(path);
            if (r == null) Fail("cannot load " + path);
            return r;
        }

        void Run()
        {
            SheetCutOutsClip();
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

            var joshua = Load<CharacterData>(DataPaths.Character("joshua"));
            if (joshua != null)
                Check(joshua.Dialog?.Prompts.Count > 0 && joshua.Dialog.Prompts[0].RandomTexts.Length == 3,
                    "joshua prompt 1 should have 3 RandomTexts");
            if (carl != null) Check(carl.PortraitSize == new Vector2I(150, 150), $"carl PortraitSize {carl.PortraitSize} != (150,150)");

            Check(Saganrpg.World.ItemCatalog.ByName("chip")?.Name == "Chip", "ItemCatalog.ByName(chip)");
            Check(Saganrpg.World.ItemCatalog.ById(1)?.Name == "Rare Shoes", "ItemCatalog.ById(1) == Rare Shoes");
            var itemFiles = System.IO.Directory.GetFiles(ProjectSettings.GlobalizePath("res://data/items"), "*.tres").Length;
            Check(Saganrpg.World.ItemCatalog.All.Count == itemFiles,
                $"ItemCatalog.All.Count {Saganrpg.World.ItemCatalog.All.Count} != {itemFiles}");

            foreach (var n in new[] { "nunchucks", "pistol", "fists", "bomb", "chip" })
                Load<ItemData>(DataPaths.Item(n));

            foreach (var item in Saganrpg.World.ItemCatalog.All)
                Check(item.Effect is "" or "damage" or "full_heal", $"item {item.Name} Effect '{item.Effect}'");
            var bomb = Saganrpg.World.ItemCatalog.ByName("Bomb");
            Check(bomb is { CombatUsable: true, Effect: "damage", Amount: 50 }, $"Bomb: usable {bomb?.CombatUsable}, effect '{bomb?.Effect}', amount {bomb?.Amount}");
            foreach (var path in System.IO.Directory.GetFiles(ProjectSettings.GlobalizePath("res://data/spells"), "*.tres"))
            {
                var sp = ResourceLoader.Load<SpellData>("res://data/spells/" + System.IO.Path.GetFileName(path));
                Check(sp != null && sp.Effect is "" or "damage" or "full_heal", $"spell {path} Effect '{sp?.Effect}'");
            }

            var spell = Load<SpellData>(DataPaths.Spell("Millions and Millions!"));
            if (spell != null) Check(spell.Amount == 500, $"spell Amount {spell.Amount} != 500");
        }
    }
}
