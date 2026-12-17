#nullable enable
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Godot;
using Saganrpg.Core.Source;
using Saganrpg.Core;
using Saganrpg.Data;

namespace Saganrpg.Tools
{
    // ARCHIVAL, ONE-TIME TOOL: the .tres resources under res://data are the source of truth once generated.
    // Re-running refuses to overwrite existing files unless the user arg --force is given
    // (godot ... res://tools/ConvertData.tscn -- --force).
    /// <summary>One-time conversion of the original characters.xml / items.xml into .tres resources.</summary>
    public partial class ConvertData : Node
    {
        const int Cell = 48, Columns = 17;
        // The original advanced a character's frame once per 24px tile walked, at 30 ticks/s.
        const float TickRate = 30f, TileSize = 24f;

        public override void _Ready()
        {
            int code = 0;
            try { Run(); }
            catch (Exception e) { GD.PrintErr("CONVERT FAILED: " + e); code = 1; }
            GetTree().Quit(code);
        }

        static void Save(Resource r, string path)
        {
            if (!ToolPaths.ShouldWrite(path)) return;
            var err = ResourceSaver.Save(r, path);
            if (err != Error.Ok) throw new IOException($"save {path}: {err}");
            // Re-point at the file so later references are external, not embedded.
            r.TakeOverPath(path);
        }

        void Run()
        {
            foreach (var d in new[] { "characters", "items", "spells", "frames" })
                ToolPaths.EnsureDir("res://data/" + d);

            var spells = new Dictionary<string, SpellData>();
            foreach (var s in SourceData.Spells)
            {
                var sd = new SpellData { Name = s.Name, Effect = s.Effect, Amount = s.Amount, MpCost = s.MpCost };
                Save(sd, DataPaths.Spell(s.Name));
                spells[s.Name] = sd;
            }

            var tileset = GD.Load<Texture2D>("res://assets/tileset.png")
                ?? throw new FileNotFoundException("res://assets/tileset.png not imported");

            int chars = 0, withFrames = 0;
            var charXml = File.ReadAllText(Path.Combine(ToolPaths.RepoRoot, "characters.xml"));
            foreach (var def in SourceData.LoadCharacters(charXml))
            {
                var data = new CharacterData
                {
                    Id = def.Id, FullName = def.FullName, Type = def.Type,
                    Width = def.Width, Height = def.Height, Hp = def.Hp, Mp = def.Mp, Dex = def.Dex, Str = def.Str,
                    Speed = def.Speed, Level = def.Level, HeadY = def.HeadY,
                    PortraitIndex = def.PortraitIndex ?? -1,
                    PortraitSize = new Vector2I(def.PortraitWidth ?? 0, def.PortraitHeight ?? 0),
                    HasCollision = def.Collision != null,
                    Collision = def.Collision is { } c ? new Rect2I(c.X, c.Y, c.W, c.H) : default,
                    Dialog = def.Dialog == null ? null : ConvertDialog(def.Dialog),
                    Conditions = new Godot.Collections.Array<ConditionRule>(def.Conditions.Select(ConvertCondition)),
                };
                foreach (var sn in def.Spells)
                    if (spells.TryGetValue(sn, out var sp)) data.Spells.Add(sp);
                    else throw new InvalidDataException($"{def.Id}: unknown spell '{sn}'");

                foreach (var f in def.Frames)
                {
                    if (!string.IsNullOrEmpty(f.Replace)) data.FrameReplacements[f.Label] = f.Replace!;
                    if (f.Speed is { } ticks) data.FrameTicks[f.Label] = ticks;
                }

                if (def.Frames.Count > 0)
                {
                    var frames = BuildFrames(def, tileset);
                    Save(frames, DataPaths.Frames(def.Id));
                    data.Frames = frames;
                    withFrames++;
                }
                Save(data, DataPaths.Character(def.Id));
                chars++;
            }

            int items = 0;
            var itemXml = File.ReadAllText(Path.Combine(ToolPaths.RepoRoot, "items.xml"));
            foreach (var def in SourceData.LoadItems(itemXml))
            {
                var item = new ItemData
                {
                    Id = def.Id, Name = def.Name, IconSmall = def.IconSmall ?? -1, IconBig = def.IconBig ?? -1,
                    CombatUsable = def.CombatUsable,
                };
                foreach (var f in def.Frames)
                    item.Frames.Add(new ItemFrameData
                    {
                        Index = f.Index, Label = f.Label, Origin = new Vector2I(f.OriginX, f.OriginY),
                        Size = new Vector2I(f.Width, f.Height), OffsetX = f.OffsetX, OffsetY = f.OffsetY, Hide = f.Hide,
                    });
                Save(item, DataPaths.Item(def.Name));
                items++;
            }

            GD.Print($"Converted {chars} characters ({withFrames} with frames), {items} items, {spells.Count} spells.");
        }

        static SpriteFrames BuildFrames(CharacterDef def, Texture2D tileset)
        {
            // 96/144-wide (and other multiple-of-48) sprites cut a larger region from the same starting cell.
            int w = def.Width > Cell && def.Width % Cell == 0 ? def.Width : Cell;
            int h = def.Height > Cell && def.Height % Cell == 0 ? def.Height : Cell;
            float fps = Math.Max(0.5f, def.Speed * TickRate / TileSize);

            var sf = new SpriteFrames();
            sf.RemoveAnimation("default");
            foreach (var f in def.Frames)
            {
                if (!sf.HasAnimation(f.Label))
                {
                    sf.AddAnimation(f.Label);
                    sf.SetAnimationLoopMode(f.Label, SpriteFrames.LoopMode.Linear);
                    sf.SetAnimationSpeed(f.Label, fps);
                }
                var atlas = new AtlasTexture
                {
                    Atlas = tileset,
                    Region = new Rect2((f.Index % Columns) * Cell, (f.Index / Columns) * Cell, w, h),
                };
                sf.AddFrame(f.Label, atlas);
            }
            return sf;
        }

        static DialogData ConvertDialog(DialogDef d)
        {
            var dd = new DialogData();
            foreach (var p in d.Prompts)
                dd.Prompts.Add(new DialogPromptData
                {
                    Id = p.Id, Type = p.Type, Text = p.Text, Action = p.Action ?? "", ChoiceIds = p.ChoiceIds.ToArray(),
                    RandomTexts = p.RandomTexts.ToArray(), PromptId = p.PromptId ?? -1,
                });
            foreach (var c in d.Choices)
                dd.Choices.Add(new DialogChoiceData
                {
                    Id = c.Id, Type = c.Type, Text = c.Text, Action = c.Action, PromptId = c.PromptId ?? -1,
                });
            return dd;
        }

        static ConditionRule ConvertCondition(ConditionDef c)
        {
            var r = new ConditionRule { Stat = c.Stat, Comparison = c.Comparison, Value = c.Value };
            foreach (var a in c.Actions)
                r.Actions.Add(new ConditionActionData { Type = a.Type, Value = a.Value, Duration = a.Duration ?? -1 });
            return r;
        }
    }
}
