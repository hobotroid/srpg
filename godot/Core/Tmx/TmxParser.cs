#nullable enable
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Xml.Linq;

namespace Saganrpg.Core.Tmx
{
    public static class TmxParser
    {
        public static TmxMap Parse(string xml)
        {
            var map = XDocument.Parse(xml).Root ?? throw new FormatException("TMX has no root element");
            int width = Int(map, "width"), height = Int(map, "height");
            int tw = Int(map, "tilewidth"), th = Int(map, "tileheight");

            var tilesets = new List<TmxTileset>();
            foreach (var ts in map.Elements("tileset"))
            {
                var img = ts.Element("image");
                tilesets.Add(new TmxTileset(
                    (string?)ts.Attribute("name") ?? "",
                    Int(ts, "firstgid"),
                    Int(ts, "tilewidth"), Int(ts, "tileheight"),
                    (string?)img?.Attribute("source") ?? "",
                    img == null ? 0 : Int(img, "width"),
                    img == null ? 0 : Int(img, "height")));
            }

            var layers = new List<TmxLayer>();
            var groups = new List<TmxObjectGroup>();
            int order = 0;
            foreach (var el in map.Elements())
            {
                if (el.Name == "layer")
                {
                    layers.Add(ParseLayer(el, order++));
                }
                else if (el.Name == "objectgroup")
                {
                    var objs = el.Elements("object").Select(o => ParseObject(o, tilesets)).ToList();
                    groups.Add(new TmxObjectGroup((string?)el.Attribute("name") ?? "", objs, order++));
                }
            }

            return new TmxMap(width, height, tw, th, tilesets, layers, groups, Props(map));
        }

        static TmxLayer ParseLayer(XElement el, int order)
        {
            int w = Int(el, "width"), h = Int(el, "height");
            var data = el.Element("data");
            if (data != null && (data.Attribute("encoding") != null || data.Attribute("compression") != null))
                throw new NotSupportedException("Only uncompressed <tile gid=...> layer data is supported");
            var name = (string?)el.Attribute("name") ?? "";
            if (data == null) throw new FormatException($"Layer '{name}' has no <data>");
            var tiles = data.Elements("tile").ToList();
            if (tiles.Count != w * h)
                throw new FormatException($"Layer '{name}' has {tiles.Count} tiles, expected {w * h}");
            var gids = new int[w * h];
            for (int i = 0; i < gids.Length; i++) gids[i] = Int(tiles[i], "gid");
            return new TmxLayer((string?)el.Attribute("name") ?? "", w, h, gids, Props(el), order);
        }

        static TmxObject ParseObject(XElement o, List<TmxTileset> tilesets)
        {
            int gid = Int(o, "gid");
            int w = Int(o, "width"), h = Int(o, "height");
            if (gid != 0 && o.Attribute("width") == null && o.Attribute("height") == null)
            {
                var best = TmxTileset.ForGid(tilesets, gid);
                if (best != null) { w = best.TileWidth; h = best.TileHeight; }
            }
            return new TmxObject((string?)o.Attribute("name"), (string?)o.Attribute("type"),
                gid, Int(o, "x"), Int(o, "y"), w, h, Props(o))
            {
                HasExplicitSize = o.Attribute("width") != null && o.Attribute("height") != null,
            };
        }

        static IReadOnlyDictionary<string, string> Props(XElement el)
        {
            var d = new Dictionary<string, string>();
            var props = el.Element("properties");
            if (props != null)
                foreach (var p in props.Elements("property"))
                {
                    var name = (string?)p.Attribute("name");
                    if (name != null) d[name] = (string?)p.Attribute("value") ?? p.Value;
                }
            return d;
        }

        static int Int(XElement el, string attr)
        {
            var s = (string?)el.Attribute(attr);
            if (string.IsNullOrEmpty(s)) return 0;
            return (int)Math.Round(double.Parse(s, CultureInfo.InvariantCulture));
        }
    }
}
