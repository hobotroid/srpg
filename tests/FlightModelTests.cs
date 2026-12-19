using System;
using Saganrpg.Core;
using Saganrpg.Core.World;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class FlightModelTests
    {
        private static FlightModel Model(float x = 500, float y = 500) => new FlightModel(x, y, 2400, 2400);

        [Fact]
        public void StartsAtMinAltitudeFacingNorth()
        {
            var m = Model();
            Assert.Equal(100, m.Altitude);
            Assert.Equal(0, m.Heading);
        }

        [Fact]
        public void OnTheGroundRisesToMinAltitudeIgnoringKeys()
        {
            var m = FlightModel.OnTheGround(500, 500, 2400, 2400);
            Assert.Equal(FlightPhase.TakingOff, m.Phase);
            Assert.Equal(0, m.Altitude);
            float last = 0;
            for (int i = 0; i < FlightModel.TakeOffTicks - 1; i++)
            {
                m.Tick(true, false, true, false, false, true);
                Assert.Equal(FlightPhase.TakingOff, m.Phase);
                Assert.True(m.Altitude > last && m.Altitude < FlightModel.MinAltitude, $"tick {i}: {m.Altitude}");
                last = m.Altitude;
            }
            m.Tick(true, false, true, false, false, true);
            Assert.Equal(FlightPhase.Flying, m.Phase);
            Assert.Equal(FlightModel.MinAltitude, m.Altitude);
            Assert.Equal(500, m.X);
            Assert.Equal(500, m.Y);
            Assert.Equal(0, m.Heading);
        }

        [Fact]
        public void LandingSinksToTheGroundSlowingDown()
        {
            var m = new FlightModel(500, 500, 2400, 2400, 0, 400);
            Assert.True(m.StartLanding());
            Assert.Equal(FlightPhase.Landing, m.Phase);
            float last = 400, lastDrop = float.MaxValue;
            for (int i = 0; i < FlightModel.LandTicks - 1; i++)
            {
                m.Tick(true, false, false, true, true, false);
                float drop = last - m.Altitude;
                Assert.True(drop > 0 && drop <= lastDrop, $"tick {i}: drop {drop} after {lastDrop}");
                Assert.Equal(FlightPhase.Landing, m.Phase);
                last = m.Altitude;
                lastDrop = drop;
            }
            m.Tick(false, false, false, false, false, false);
            Assert.Equal(FlightPhase.Landed, m.Phase);
            Assert.Equal(0, m.Altitude);
            Assert.Equal(500, m.X);
            Assert.Equal(500, m.Y);
            Assert.Equal(0, m.Heading);
        }

        [Fact]
        public void LandingTakesTheSameTimeFromAnyHeight()
        {
            foreach (var alt in new[] { FlightModel.MinAltitude, FlightModel.MaxAltitude })
            {
                var m = new FlightModel(500, 500, 2400, 2400, 0, alt);
                m.StartLanding();
                for (int i = 0; i < FlightModel.LandTicks; i++) m.Tick(false, false, false, false, false, false);
                Assert.Equal(FlightPhase.Landed, m.Phase);
            }
        }

        [Fact]
        public void LandingStartsOnlyWhileFlying()
        {
            var m = FlightModel.OnTheGround(500, 500, 2400, 2400);
            Assert.False(m.StartLanding());
            Assert.Equal(FlightPhase.TakingOff, m.Phase);
            for (int i = 0; i < FlightModel.TakeOffTicks; i++) m.Tick(false, false, false, false, false, false);
            Assert.True(m.StartLanding());
            Assert.False(m.StartLanding());
        }

        [Fact]
        public void ForwardMovesNorthAtSpeed()
        {
            var m = Model();
            m.Tick(true, false, false, false, false, false);
            Assert.Equal(500, m.X, 3);
            Assert.Equal(490, m.Y, 3);
        }

        [Fact]
        public void RightTurnsClockwise()
        {
            var m = Model();
            for (int i = 0; i < 30; i++) m.Tick(false, false, false, true, false, false);
            Assert.Equal(MathF.PI / 2, m.Heading, 3);
            m.Tick(true, false, false, false, false, false);
            Assert.Equal(510, m.X, 2);
            Assert.Equal(500, m.Y, 2);
        }

        [Fact]
        public void BackMovesAgainstHeading()
        {
            var m = Model();
            m.Tick(false, true, false, false, false, false);
            Assert.Equal(500, m.X, 3);
            Assert.Equal(510, m.Y, 3);
        }

        [Fact]
        public void AltitudeClampsTo100And400()
        {
            var m = Model();
            m.Tick(false, false, false, false, false, true);
            Assert.Equal(100, m.Altitude);
            for (int i = 0; i < 50; i++) m.Tick(false, false, false, false, true, false);
            Assert.Equal(400, m.Altitude);
        }

        [Fact]
        public void CentreClampsInsideMap()
        {
            var m = Model(500, 30);
            m.Tick(true, false, false, false, false, false);
            Assert.Equal(24, m.Y, 3);
        }

        [Fact]
        public void AirshipRectRounds()
        {
            Assert.Equal(new RectI(76, 177, 48, 48), Model(100.4f, 200.6f).AirshipRect);
        }

        [Fact]
        public void LeaderTopLeftPutsFeetUnderAirship()
        {
            var pos = FlightModel.LeaderTopLeft(new RectI(76, 177, 48, 48), new RectI(6, 25, 36, 15), 48);
            Assert.Equal((76, 200), pos);
        }

        private static readonly FlightObstacle Tree = new FlightObstacle(500, 400, 100, 432);

        private static void Forward(FlightModel m, int n, params FlightObstacle[] obs)
        {
            for (int i = 0; i < n; i++) m.Tick(true, false, false, false, false, false, obs);
        }

        [Fact]
        public void TallObstacleStopsTheMove()
        {
            var m = Model(500, 600);
            Forward(m, 20, Tree);
            Assert.Equal(530, m.Y, 3);
        }

        [Fact]
        public void LowObstacleIsFlownOver()
        {
            var m = Model(500, 600);
            Forward(m, 20, new FlightObstacle(500, 400, 100, 48));
            Assert.Equal(400, m.Y, 3);
        }

        [Fact]
        public void BlockingUsesTheAirshipBottom()
        {
            var low = new FlightModel(500, 600, 2400, 2400, 0, 310);
            Forward(low, 20, new FlightObstacle(500, 400, 100, 290));
            Assert.Equal(530, low.Y, 3);

            var high = new FlightModel(500, 600, 2400, 2400, 0, 320);
            Forward(high, 20, new FlightObstacle(500, 400, 100, 290));
            Assert.Equal(400, high.Y, 3);
        }

        [Fact]
        public void BlockedTickStillTurnsAndClimbs()
        {
            var m = Model(500, 600);
            Forward(m, 20, Tree);
            m.Tick(true, false, false, true, true, false, new[] { Tree });
            Assert.Equal(500, m.X, 3);
            Assert.Equal(530, m.Y, 3);
            Assert.Equal(FlightModel.TurnRate, m.Heading, 5);
            Assert.Equal(110, m.Altitude, 3);
        }

        [Fact]
        public void StartingInsideCanFlyOut()
        {
            var m = Model(500, 450);
            m.Tick(false, true, false, false, false, false, new[] { Tree });
            Assert.Equal(460, m.Y, 3);
            m.Tick(true, false, false, false, false, false, new[] { Tree });
            Assert.Equal(460, m.Y, 3);
        }

        [Fact]
        public void ConstructorTakesHeadingAndAltitude()
        {
            var m = new FlightModel(500, 500, 2400, 2400, MathF.PI / 2, 250);
            Assert.Equal(MathF.PI / 2, m.Heading, 5);
            Assert.Equal(250, m.Altitude, 3);
            Assert.Equal(400, new FlightModel(500, 500, 2400, 2400, 0, 999).Altitude, 3);
        }

        private static readonly RectI Feet = new RectI(6, 25, 36, 15);

        [Fact]
        public void CanLandOnClearGround()
        {
            Assert.True(Model(100, 200).CanLand(new CollisionWorld(), Feet, 48));
        }

        [Fact]
        public void CannotLandOnABlocker()
        {
            var m = Model(100, 200);
            var ship = m.AirshipRect;

            var underShip = new CollisionWorld();
            underShip.Add(new RectI(ship.X + 10, ship.Y + 10, 8, 8), BlockerKind.Solid, null);
            Assert.False(m.CanLand(underShip, Feet, 48));

            var (lx, ly) = FlightModel.LeaderTopLeft(ship, Feet, 48);
            var underFeet = new CollisionWorld();
            underFeet.Add(new RectI(lx + Feet.X + 5, ly + Feet.Y + 5, 8, 8), BlockerKind.Box, null);
            Assert.False(m.CanLand(underFeet, Feet, 48));
        }

        [Fact]
        public void NoLandingZonesBlockOnlyWhereTheyAre()
        {
            var zones = new[] { new RectI(400, 400, 100, 100), new RectI(600, 400, 40, 40) };
            Assert.False(Model(450, 450).CanLand(new CollisionWorld(), Feet, 48, zones));
            Assert.False(Model(620, 380).CanLand(new CollisionWorld(), Feet, 48, zones));   // the second zone, under the corner
            Assert.True(Model(375, 450).CanLand(new CollisionWorld(), Feet, 48, zones));    // right beside the first, not touching
            Assert.True(Model(550, 450).CanLand(new CollisionWorld(), Feet, 48, zones));    // between the two
        }

        [Fact]
        public void CannotLandPastTheMapEdge()
        {
            // Airship fits (bottom at 2400) but the feet rect lands below the map bottom.
            var m = Model(500, 2376);
            Assert.False(m.CanLand(new CollisionWorld(), Feet, 48));
        }

        private static readonly FlightObstacle BigTree = new FlightObstacle(984, 336, 120, 288);

        private static FlightModel Descend(float x, float y, float alt, bool up, int n)
        {
            var m = new FlightModel(x, y, 2400, 2400, 0, alt);
            for (int i = 0; i < n; i++)
                m.Tick(false, false, false, false, up, !up, new[] { BigTree });
            return m;
        }

        [Fact]
        public void DescendingOntoATallThingIsRefused() => Assert.Equal(320, Descend(984, 396, 320, false, 10).Altitude);

        [Fact]
        public void DescendingBesideATallThingIsFine() => Assert.Equal(220, Descend(984, 600, 320, false, 10).Altitude);

        [Fact]
        public void ClimbingOutOfATallThingIsFine() => Assert.Equal(200, Descend(984, 396, 100, true, 10).Altitude);
    }
}
