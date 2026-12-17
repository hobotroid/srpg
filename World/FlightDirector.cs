#nullable enable
using Godot;
using Saganrpg.World.Objects;

namespace Saganrpg.World
{
    /// <summary>Answers Fly at the airship: opens the flight screen inside the FlightRequested callback, so the
    /// dialog's pending unlock is cancelled and map input stays locked.</summary>
    public partial class FlightDirector : Node
    {
        Game? _game;

        public override void _Ready()
        {
            _game = Game.Instance;
            if (_game == null) { GD.PushError("FlightDirector: no Game"); return; }
            _game.FlightRequested += OnFlightRequested;
        }

        public override void _ExitTree()
        {
            if (_game == null || !IsInstanceValid(_game)) return;
            _game.FlightRequested -= OnFlightRequested;
        }

        void OnFlightRequested(AirshipObject airship)
        {
            if (_game == null || _game.CurrentMap == null || _game.Leader == null || !IsInstanceValid(airship)) return;
            DebugLog.Write($"Flight from {_game.CurrentMap.MapName}");
            _game.OpenScreen(FlightScreen.Create(airship));
        }
    }
}
