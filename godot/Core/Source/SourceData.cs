#nullable enable
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Xml.Linq;

namespace Saganrpg.Core.Source
{
    public static class SourceData
    {
        const int DefaultSpeed = 5;

        // From the original src/Spell.as.
        public static IReadOnlyList<SpellDef> Spells { get; } = new[]
        {
            new SpellDef("Millions and Millions!", "damage", 500, 10),
            new SpellDef("Full Heal", "full_heal", 0, 10),
        };

        public static IReadOnlyList<CharacterDef> LoadCharacters(string xml)
        {
            var result = new List<CharacterDef>();
            foreach (var c in XDocument.Parse(xml).Root!.Elements("character"))
            {
                var id = (string?)c.Attribute("id") ?? "";
                var fullName = c.Element("full_name")?.Value;
                // Skip stubs; keep collision-only props (seats, trolley) which have no full_name.
                if (fullName == null && c.Element("collision") == null && c.Element("frames") == null) continue;
                fullName ??= id;
                var def = ParseCharacter(c, id, fullName);
                if (id == "carl") def = def with { Str = 8 };
                else if (id == "townsman") def = def with { Dex = 10 };
                result.Add(def);
            }
            return result;
        }

        static CharacterDef ParseCharacter(XElement c, string id, string fullName)
        {
            var portrait = c.Element("portrait");
            var col = c.Element("collision");
            RectI? collision = col == null ? null
                : new RectI(Int(col, "x"), Int(col, "y"), Int(col, "width"), Int(col, "height"));

            var frames = (c.Element("frames")?.Elements("frame") ?? Enumerable.Empty<XElement>())
                .Select(f => new FrameDef(
                    AttrInt(f, "index") ?? 0,
                    (string?)f.Attribute("label") ?? "",
                    (string?)f.Attribute("default") ?? "",
                    AttrInt(f, "speed"),
                    (string?)f.Attribute("replace"))).ToList();

            var spells = (c.Element("spells")?.Elements("spell") ?? Enumerable.Empty<XElement>())
                .Select(s => (string?)s.Attribute("name") ?? "").ToList();

            var conditions = (c.Element("conditions")?.Elements("condition") ?? Enumerable.Empty<XElement>())
                .Select(cond => new ConditionDef(
                    (string?)cond.Attribute("type") ?? "",
                    (string?)cond.Attribute("comparison") ?? "",
                    (string?)cond.Attribute("value") ?? "",
                    cond.Elements("action").Select(a => new ConditionActionDef(
                        (string?)a.Attribute("type") ?? "",
                        (string?)a.Attribute("value") ?? "",
                        AttrInt(a, "duration"))).ToList())).ToList();

            return new CharacterDef(
                id, fullName, c.Element("type")?.Value ?? "",
                Int(c, "width"), Int(c, "height"), Int(c, "hp"), Int(c, "mp"), Int(c, "dex"), Int(c, "str"),
                c.Element("speed") == null ? DefaultSpeed : Int(c, "speed"),
                Int(c, "level"), Int(c, "head_y"),
                portrait == null ? null : AttrInt(portrait, "index"),
                portrait == null ? null : AttrInt(portrait, "width"),
                portrait == null ? null : AttrInt(portrait, "height"),
                collision, frames, spells, ParseDialog(c.Element("dialog")), conditions);
        }

        static DialogDef? ParseDialog(XElement? d)
        {
            if (d == null) return null;
            var prompts = d.Elements("prompt").Select(p => new PromptDef(
                AttrInt(p, "id") ?? 0,
                (string?)p.Attribute("type") ?? "",
                string.Concat(p.Nodes().OfType<XText>().Select(t => t.Value)).Trim(),
                ((string?)p.Attribute("choiceIds") ?? "")
                    .Split(',', System.StringSplitOptions.RemoveEmptyEntries)
                    .Select(s => int.Parse(s.Trim(), CultureInfo.InvariantCulture)).ToList(),
                (string?)p.Attribute("action"),
                p.Elements("random").Select(r => r.Value.Trim()).ToList(),
                AttrInt(p, "promptId"))).ToList();
            var choices = d.Elements("choice").Select(ch => new ChoiceDef(
                AttrInt(ch, "id") ?? 0,
                (string?)ch.Attribute("type") ?? "",
                ch.Value,
                (string?)ch.Attribute("action") ?? "",
                AttrInt(ch, "promptId"))).ToList();
            return new DialogDef(prompts, choices);
        }

        public static IReadOnlyList<ItemDef> LoadItems(string xml)
        {
            var items = new List<ItemDef>();
            foreach (var i in XDocument.Parse(xml).Root!.Elements("item"))
            {
                var icons = i.Element("icons");
                var frames = (i.Element("frames")?.Elements("frame") ?? Enumerable.Empty<XElement>())
                    .Select(f => new ItemFrameDef(
                        AttrInt(f, "index") ?? 0,
                        (string?)f.Attribute("label") ?? "",
                        AttrInt(f, "origin_x") ?? 0, AttrInt(f, "origin_y") ?? 0,
                        AttrInt(f, "width") ?? 0, AttrInt(f, "height") ?? 0,
                        (string?)f.Attribute("offset_x") ?? "0",
                        (string?)f.Attribute("offset_y") ?? "0",
                        string.Equals((string?)f.Attribute("hide"), "true", System.StringComparison.OrdinalIgnoreCase))).ToList();
                items.Add(new ItemDef(
                    AttrInt(i, "id") ?? 0, (string?)i.Attribute("name") ?? "",
                    icons?.Element("small") == null ? null : Int(icons, "small"),
                    icons?.Element("big") == null ? null : Int(icons, "big"),
                    false, frames));
            }
            int next = items.Count == 0 ? 1 : items.Max(x => x.Id) + 1;
            items.Add(new ItemDef(next++, "Fists", null, null, true, new List<ItemFrameDef>()));
            items.Add(new ItemDef(next++, "Bomb", null, null, false, new List<ItemFrameDef>()));
            items.Add(new ItemDef(next, "Chip", null, null, false, new List<ItemFrameDef>()));
            return items;
        }

        static int Int(XElement parent, string child) =>
            int.TryParse(parent.Element(child)?.Value.Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out var v) ? v : 0;

        static int? AttrInt(XElement e, string attr) =>
            int.TryParse((string?)e.Attribute(attr), NumberStyles.Integer, CultureInfo.InvariantCulture, out var v) ? v : null;
    }
}
