using System.IO;
using System.Linq;
using Saganrpg.Core;
using Saganrpg.Core.Source;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class SourceDataTests
    {
        static CharacterDef[] Chars() =>
            SourceData.LoadCharacters(File.ReadAllText(Repo.Path("characters.xml"))).ToArray();
        static ItemDef[] LoadAllItems() =>
            SourceData.LoadItems(File.ReadAllText(Repo.Path("items.xml"))).ToArray();

        [Fact]
        public void Joshua_InitialPrompt_HasThreeRandomTexts()
        {
            var p = Chars().Single(x => x.Id == "joshua").Dialog!.Prompts.Single(x => x.Id == 1);
            Assert.Equal(3, p.RandomTexts.Count);
            Assert.Equal("I'm so proud of my stock. Here, take a look.", p.RandomTexts[0]);
            Assert.Equal("", p.Text);
        }

        [Fact]
        public void Townsman_Prompt_HasNoRandomTexts()
        {
            var p = Chars().Single(x => x.Id == "townsman").Dialog!.Prompts.Single(x => x.Id == 1);
            Assert.Equal("I intend to murder you.", p.Text);
            Assert.Empty(p.RandomTexts);
        }

        [Fact]
        public void Carl_PortraitSize_Is150()
        {
            var c = Chars().Single(x => x.Id == "carl");
            Assert.Equal(774, c.PortraitIndex);
            Assert.Equal(150, c.PortraitWidth);
            Assert.Equal(150, c.PortraitHeight);
        }

        [Fact]
        public void Carl()
        {
            var c = Chars().Single(x => x.Id == "carl");
            Assert.Equal("Carl", c.FullName);
            Assert.Equal("primary", c.Type);
            Assert.Equal(100, c.Hp);
            Assert.Equal(10, c.Dex);
            Assert.Equal(8, c.Str);
            Assert.Equal(50, c.Mp);
            Assert.Equal(3, c.Speed);
            Assert.Equal(774, c.PortraitIndex);
            Assert.Equal(new RectI(15, 45, 16, 3), c.Collision);
            Assert.Equal(new FrameDef(42, "downstill", "downstill", null, null), c.Frames[0]);
            Assert.Equal(new[] { "Millions and Millions!", "Full Heal" }, c.Spells);
        }

        [Fact]
        public void Phil_NoDuplicate()
        {
            var p = Chars().Single(x => x.Id == "phillip lasko");
            Assert.Equal(10, p.Dex);
            Assert.Equal(8, p.Str);
            Assert.Equal(40, p.Mp);
            Assert.DoesNotContain(Chars(), x => x.Id == "dad cat");
        }

        [Fact]
        public void Townsman()
        {
            var t = Chars().Single(x => x.Id == "townsman");
            Assert.Equal(10, t.Dex);
            Assert.Equal(1, t.Speed);
            Assert.Equal(new RectI(17, 35, 17, 13), t.Collision);
            var p1 = t.Dialog.Prompts.Single(p => p.Id == 1);
            Assert.Equal("I intend to murder you.", p1.Text);
            Assert.Equal(new[] { 1, 2 }, p1.ChoiceIds);
            var c2 = t.Dialog.Choices.Single(c => c.Id == 2);
            Assert.Equal("prompt", c2.Action);
            Assert.Equal(3, c2.PromptId);
            Assert.Equal("encounter", t.Dialog.Prompts.Single(p => p.Id == 3).Action);
        }

        [Fact]
        public void CollisionProps_Kept()
        {
            var t = Chars().Single(x => x.Id == "plane_trolly");
            Assert.Equal(new RectI(0, 38, 14, 11), t.Collision);
            Assert.Equal("plane_trolly", t.FullName);
            Assert.Equal(new RectI(0, 33, 24, 15), Chars().Single(x => x.Id == "plane_seat").Collision);
        }

        [Fact]
        public void Townsman_BlinkFrameReplace()
        {
            var f = Chars().Single(x => x.Id == "townsman").Frames.Single(x => x.Label == "leftblink");
            Assert.Equal("leftstill", f.Replace);
            Assert.Equal("", f.DefaultLabel);
            Assert.Equal(2, f.Speed);
        }

        [Fact]
        public void FileGhost_Condition()
        {
            var g = Chars().Single(x => x.Id == "file ghost");
            var cond = Assert.Single(g.Conditions);
            Assert.Equal("hp", cond.Stat);
            Assert.Equal("lte", cond.Comparison);
            Assert.Equal("20%", cond.Value);
            Assert.Equal(new[]
            {
                new ConditionActionDef("change_state", "invulnerable", 2),
                new ConditionActionDef("change_frame", "invulnerable", 2),
                new ConditionActionDef("cast_spell", "Full Heal", null),
            }, cond.Actions);
        }

        [Fact]
        public void Items()
        {
            var items = LoadAllItems();
            var n = items.Single(i => i.Name == "Nunchucks");
            Assert.Equal(3, n.Frames.Count);
            Assert.All(n.Frames, f => Assert.Equal("swing", f.Label));
            Assert.Equal(new ItemFrameDef(341, "swing", 30, 85, 96, 96, "map.tileWidth/4", "map.tileHeight/2", false), n.Frames[0]);
            var pistol = items.Single(i => i.Name == "Pistol");
            var pf = Assert.Single(pistol.Frames);
            Assert.Equal("shoot", pf.Label);
            Assert.True(pf.Hide);
            Assert.True(items.Single(i => i.Name == "Fists").CombatUsable);
            Assert.False(items.Single(i => i.Name == "Bomb").CombatUsable);
            Assert.False(items.Single(i => i.Name == "Chip").CombatUsable);
            Assert.Equal(items.Length, items.Select(i => i.Id).Distinct().Count());
        }

        [Fact]
        public void Spells()
        {
            Assert.Equal(new SpellDef("Millions and Millions!", "damage", 500, 10), SourceData.Spells[0]);
            Assert.Equal(new SpellDef("Full Heal", "full_heal", 0, 10), SourceData.Spells[1]);
        }
    }
}
