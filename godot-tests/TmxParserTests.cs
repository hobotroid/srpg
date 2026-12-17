using System.IO;
using System.Linq;
using Saganrpg.Core;
using Saganrpg.Core.Tmx;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class TmxParserTests
    {
        static TmxMap Load(string name) => TmxParser.Parse(File.ReadAllText(Repo.Path("maps/" + name + ".tmx")));

        static TmxObject Find(TmxMap m, string type) =>
            m.ObjectGroups.SelectMany(g => g.Objects).First(o => o.Type == type);

        [Fact]
        public void Plane2_Header()
        {
            var m = Load("plane2");
            Assert.Equal(80, m.Width);
            Assert.Equal(100, m.Height);
            Assert.Equal(24, m.TileWidth);
            Assert.Equal(2, m.Tilesets.Count);
            Assert.Equal(new TmxTileset("tileset24", 1, 24, 24, "tileset24.png", 816, 2352), m.Tilesets[0]);
            Assert.Equal(new TmxTileset("tileset48", 3333, 48, 48, "tileset.png", 816, 2352), m.Tilesets[1]);
            var names = m.Layers.Select(l => l.Name).ToList();
            foreach (var n in new[] { "Sky", "Wings", "Floor", "Over Player" }) Assert.Contains(n, names);
            Assert.True(names.IndexOf("Sky") < names.IndexOf("Floor"));
            Assert.Contains(m.ObjectGroups, g => g.Name == "Player Layer");
        }

        [Fact]
        public void Plane2_Door()
        {
            var d = Find(Load("plane2"), "door");
            Assert.Equal(3794, d.Gid);
            Assert.Equal(624, d.X);
            Assert.Equal(552, d.Y);
            Assert.Equal(48, d.Width);
            Assert.Equal(48, d.Height);
        }

        [Fact]
        public void Object_HasExplicitSize_ReflectsRawAttributes()
        {
            var objs = Load("plane2").ObjectGroups.SelectMany(g => g.Objects).ToList();
            Assert.True(Find(Load("plane2"), "door").HasExplicitSize);
            var gidOnly = objs.First(o => o.Gid == 3792);
            Assert.False(gidOnly.HasExplicitSize);
            Assert.Equal(48, gidOnly.Width); // size still filled from the tileset
        }

        [Fact]
        public void Plane2_TilesetForGid()
        {
            var m = Load("plane2");
            Assert.Equal("tileset48", m.TilesetForGid(3794)!.Name);
            Assert.Equal("tileset24", m.TilesetForGid(2)!.Name);
        }

        [Fact]
        public void Mode7_Portal()
        {
            var m = Load("mode7");
            var objs = m.ObjectGroups.SelectMany(g => g.Objects).ToList();
            Assert.Equal("moon", objs.First(o => o.Type == "portal").Properties["destination"]);
            var npc = objs.First(o => o.Type == "npc" && o.Properties.ContainsKey("party"));
            Assert.Equal("joshua", npc.Properties["party"]);
            Assert.Equal("1,2", npc.Properties["items"]);
        }

        [Fact]
        public void Moon_SingleTileset()
        {
            var m = Load("moon");
            var t = Assert.Single(m.Tilesets);
            Assert.Equal(1, t.FirstGid);
            Assert.Equal(48, t.TileWidth);
        }

        [Fact]
        public void Test_NoTileset()
        {
            Assert.Empty(Load("test").Tilesets);
        }

        [Theory]
        [InlineData("plane2")]
        [InlineData("mode7")]
        [InlineData("moon")]
        [InlineData("airplane")]
        [InlineData("castle")]
        [InlineData("dungeon")]
        [InlineData("dungeon2")]
        [InlineData("test")]
        public void AllRealMaps_Parse(string name)
        {
            var m = Load(name);
            Assert.All(m.Layers, l => Assert.Equal(l.Width * l.Height, l.Gids.Length));
        }

        [Theory]
        [InlineData("<tile gid=\"1\"/><tile gid=\"1\"/><tile gid=\"1\"/>")]
        [InlineData("<tile gid=\"1\"/><tile gid=\"1\"/><tile gid=\"1\"/><tile gid=\"1\"/><tile gid=\"1\"/>")]
        public void Layer_WrongTileCount_Throws(string tiles)
        {
            var xml = "<map width=\"2\" height=\"2\" tilewidth=\"24\" tileheight=\"24\"><layer name=\"L\" width=\"2\" height=\"2\"><data>" + tiles + "</data></layer></map>";
            Assert.Throws<System.FormatException>(() => TmxParser.Parse(xml));
        }

        [Fact]
        public void Layer_MissingData_Throws()
        {
            var xml = "<map width=\"2\" height=\"2\" tilewidth=\"24\" tileheight=\"24\"><layer name=\"L\" width=\"2\" height=\"2\"/></map>";
            Assert.Throws<System.FormatException>(() => TmxParser.Parse(xml));
        }

        [Fact]
        public void RectI_EdgeTouch_NoIntersect()
        {
            Assert.False(new RectI(0, 0, 10, 10).Intersects(new RectI(10, 0, 5, 5)));
            Assert.True(new RectI(0, 0, 10, 10).Intersects(new RectI(9, 0, 5, 5)));
        }
    }
}
