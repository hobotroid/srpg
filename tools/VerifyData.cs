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

        /// <summary>The seven enemies load with their names and types, their combat (and attack) animations, regions that
        /// clip and cover pixels, and the bosses a dialog that can start the fight.</summary>
        void NewEnemiesLoad()
        {
            var expected = new (string Id, string Name, string Type)[]
            {
                ("tvrtle", "TVrtle", "random"), ("chickitten", "Chickitten", "random"), ("dogs", "Weener Weeners", "random"),
                ("maymum", "Maymum Bebek", "boss"), ("chickitten_purple", "Chickitten", "random"),
                ("flitch", "Flitch", "boss"), ("moon_pig", "Moon Pig", "boss"),
            };
            foreach (var (id, name, type) in expected)
            {
                var c = Load<CharacterData>(DataPaths.Character(id));
                if (c == null) continue;
                Check(c.FullName == name, $"{id} FullName '{c.FullName}' != '{name}'");
                Check(c.Type == type, $"{id} Type '{c.Type}' != '{type}'");
                var f = c.Frames;
                if (f == null) { Fail($"{id} has no frames"); continue; }
                Check(f.HasAnimation("combat"), $"{id} has no combat animation");
                Check(f.HasAnimation("attack") == (id is "tvrtle" or "flitch"), $"{id} attack animation presence wrong");
                foreach (var anim in f.GetAnimationNames())
                    for (int i = 0; i < f.GetFrameCount(anim); i++)
                    {
                        if (f.GetFrameTexture(anim, i) is not AtlasTexture at) { Fail($"{id} {anim}/{i} is not an AtlasTexture"); continue; }
                        Check(at.FilterClip, $"{id} {anim}/{i} does not clip");
                        var img = at.Atlas.GetImage();
                        var r = new Rect2I((Vector2I)at.Region.Position, (Vector2I)at.Region.Size);
                        bool any = false;
                        for (int y = r.Position.Y; y < r.End.Y && !any; y++)
                            for (int x = r.Position.X; x < r.End.X && !any; x++)
                                any = img.GetPixel(x, y).A > 0;
                        Check(any, $"{id} {anim}/{i} covers only transparent pixels");
                    }
                if (type == "boss")
                {
                    Check(c.HasCollision && c.Collision.Size.X > 0, $"{id} has no collision box");
                    Check(c.Dialog?.Prompts.Any(p => p.Action == "encounter") == true, $"{id} dialog has no encounter action");
                }
            }
        }

        /// <summary>Carl's and Phillip's portraits are their own 150x150 textures with something drawn in them (pixel identity
        /// with the old tileset rects is tools/art/check_split.py's job); the townsman and Joshua have none.</summary>
        void PortraitsAreTextures()
        {
            foreach (var id in new[] { "carl", "phillip_lasko" })
            {
                var c = Load<CharacterData>(DataPaths.Character(id));
                if (c == null) continue;
                if (c.Portrait == null) { Fail($"{id} has no Portrait"); continue; }
                Check(c.Portrait.GetSize() == new Vector2(150, 150), $"{id} Portrait size {c.Portrait.GetSize()} != (150,150)");
                var img = c.Portrait.GetImage();
                bool any = false;
                for (int py = 0; py < img.GetHeight() && !any; py++)
                    for (int px = 0; px < img.GetWidth() && !any; px++)
                        any = img.GetPixel(px, py).A > 0;
                Check(any, $"{id} Portrait is fully transparent");
            }
            foreach (var id in new[] { "townsman", "joshua" })
            {
                var c = Load<CharacterData>(DataPaths.Character(id));
                if (c != null) Check(c.Portrait == null, $"{id} should have no Portrait");
            }
        }

        /// <summary>Each character's frames are cut from its own sheet, assets/characters/&lt;stem&gt;.png; nothing under
        /// data/frames or data/characters points at the tileset any more, and the tileset is 816 wide and at least 2352
        /// high in whole 48-px rows (new tiles, such as the ship's bridge, are appended below y=2352).</summary>
        void CharactersOwnTheirSheets()
        {
            int atlases = 0;
            foreach (var file in ResourceLoader.ListDirectory("res://data/frames"))
            {
                if (!file.EndsWith(".tres")) continue;
                var stem = file[..^".tres".Length];
                var text = FileAccess.GetFileAsString($"res://data/frames/{file}");
                var sheet = $"res://assets/characters/{stem}.png";
                foreach (var block in text.Split("[sub_resource").Skip(1).Where(b => b.StartsWith(" type=\"AtlasTexture\"")))
                {
                    atlases++;
                    var atlas = System.Text.RegularExpressions.Regex.Match(block, "atlas = ExtResource\\(\"([^\"]+)\"\\)");
                    var ext = System.Text.RegularExpressions.Regex.Match(text,
                        "\\[ext_resource [^\\]]*?path=\"([^\"]+)\"[^\\]]*?id=\"" + System.Text.RegularExpressions.Regex.Escape(atlas.Groups[1].Value) + "\"");
                    Check(atlas.Success && ext.Success && ext.Groups[1].Value == sheet,
                        $"{file}: an AtlasTexture whose atlas is '{(ext.Success ? ext.Groups[1].Value : "?")}', not {sheet}");
                }
            }
            Check(atlases > 100, $"only {atlases} AtlasTextures found in data/frames");
            foreach (var dir in new[] { "res://data/frames", "res://data/characters" })
                foreach (var file in ResourceLoader.ListDirectory(dir))
                    if (file.EndsWith(".tres"))
                        Check(!FileAccess.GetFileAsString($"{dir}/{file}").Contains("tileset.png"), $"{dir}/{file} references tileset.png");
            var tileset = ResourceLoader.Load<Texture2D>("res://assets/tileset.png");
            var size = tileset?.GetSize() ?? Vector2.Zero;
            Check(tileset != null && size.X == 816 && size.Y >= 2352 && (int)size.Y % 48 == 0,
                $"tileset.png size {size} is not 816 wide and at least 2352 high in 48-px rows");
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
            PortraitsAreTextures();
            CharactersOwnTheirSheets();
            NewEnemiesLoad();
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
