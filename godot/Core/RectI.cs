namespace Saganrpg.Core
{
    public readonly record struct RectI(int X, int Y, int W, int H)
    {
        // Edge-touching rectangles do not intersect.
        public bool Intersects(RectI o) =>
            X < o.X + o.W && o.X < X + W && Y < o.Y + o.H && o.Y < Y + H;

        public RectI Offset(int dx, int dy) => new RectI(X + dx, Y + dy, W, H);
    }
}
