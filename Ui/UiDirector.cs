#nullable enable
using System.Collections.Generic;
using Godot;
using Saganrpg.Core.Dialog;
using Saganrpg.Core.Ui;
using Saganrpg.Core.World;
using Saganrpg.Data;
using Saganrpg.World;
using Saganrpg.World.Objects;

namespace Saganrpg.Ui
{
    /// <summary>Turns map interactions into screens: NPC conversations, the shop and treasure boxes
    /// (master's Map.interact / Box), and the menu key into the character screen. Loot state goes to Game
    /// so it survives map changes.</summary>
    public partial class UiDirector : Node
    {
        /// <summary>The conversation every treasure box runs (master's "boxman").</summary>
        [Export] public CharacterData? BoxDialogSource { get; set; }
        /// <summary>The Fly / Rest / Leave conversation at the airship.</summary>
        [Export] public DialogData? AirshipDialog { get; set; }
        [Export] public string MoneyMessage { get; set; } = "You found {0} gift cards!";
        [Export] public string ItemMessage { get; set; } = "You found {0}!";

        Game? _game;

        public override void _Ready()
        {
            _game = Game.Instance;
            if (_game == null) { GD.PushError("UiDirector: no Game"); return; }
            _game.InteractRequested += OnInteract;
            _game.MenuRequested += OnMenu;
        }

        public override void _ExitTree()
        {
            if (_game == null || !IsInstanceValid(_game)) return;
            _game.InteractRequested -= OnInteract;
            _game.MenuRequested -= OnMenu;
        }

        void OnInteract(MapObject target)
        {
            if (_game == null || _game.CurrentScreen != null) return;
            switch (target)
            {
                case NpcSpawn spawn when spawn.ShopItemIds.Count > 0:
                    OpenShop(spawn);
                    break;
                case NpcSpawn spawn when spawn.Character?.Dialog != null:
                    Talk(spawn);
                    break;
                case BoxObject box when !box.Opened:
                    OpenBox(box);
                    break;
                case AirshipObject airship:
                    OpenAirship(airship);
                    break;
                case PickupObject pickup:
                    TakePickup(pickup);
                    break;
                case ConsoleObject console:
                    UseConsole(console);
                    break;
                // an opened box (master's DEAD_BOX) and anything else: nothing
            }
        }

        void OnMenu()
        {
            if (_game == null || _game.CurrentScreen != null) return;
            _game.OpenScreen(CharacterScreen.Create(_game.Party));
        }

        void OpenShop(NpcSpawn spawn)
        {
            var stock = new List<ItemData>();
            foreach (var id in spawn.ShopItemIds)
            {
                var item = ItemCatalog.ById(id);
                if (item != null) stock.Add(item);
                else GD.PushWarning($"{spawn.Name}: shop sells unknown item id {id}");
            }
            _game!.OpenScreen(ShopScreen.Create(stock));
        }

        void Talk(NpcSpawn spawn)
        {
            _game!.OpenScreen(DialogBox.Create(DialogBox.ScriptFrom(spawn.Character!.Dialog!), outcome =>
            {
                if (outcome is not DialogOutcome.Encounter) return;
                DebugLog.Write($"Encounter requested: {spawn.Character.Id}");
                // A handler takes the input lock itself (OpenScreen or LockInput); with none, the dialog's unlock stands.
                _game.EmitSignal(Game.SignalName.EncounterRequested, spawn);
            }));
        }

        void OpenBox(BoxObject box)
        {
            if (BoxDialogSource?.Dialog == null) { GD.PushWarning("UiDirector: BoxDialogSource has no dialog"); return; }
            _game!.OpenScreen(DialogBox.Create(DialogBox.ScriptFrom(BoxDialogSource.Dialog), outcome =>
            {
                if (outcome is DialogOutcome.Action { Name: "loot" }) Loot(box);
            }));
        }

        void OpenAirship(AirshipObject airship)
        {
            if (AirshipDialog == null) { GD.PushWarning("UiDirector: no AirshipDialog"); return; }
            _game!.OpenScreen(DialogBox.Create(DialogBox.ScriptFrom(AirshipDialog), outcome =>
            {
                if (outcome is not DialogOutcome.Action action) return;
                if (action.Name == "rest") _game.Party.RestoreAll();
                else if (action.Name == "fly") _game.EmitSignal(Game.SignalName.FlightRequested, airship);
            }));
        }

        /// <summary>The hidden ATOMIC ENERGY DISC: one more disc, remembered as taken, gone from the map.</summary>
        void TakePickup(PickupObject pickup)
        {
            var game = _game!;
            var map = game.CurrentMap;
            if (map == null) return;
            var key = Game.PickupKey(map.MapName, pickup);
            if (!game.TakenPickups.Add(key)) return;
            game.Party.AddItem(ShipRules.DiscItemId);
            map.RemovePickup(pickup);
            game.OpenScreen(DialogBox.Create(DialogScript.Message(ShipRules.PickupText), _ => { }));
        }

        /// <summary>The star streak while the ship is flying, if it is.</summary>
        public StarStreakTransition? Streak { get; private set; }

        void UseConsole(ConsoleObject console)
        {
            var game = _game!;
            if (!game.ShipPowered)
            {
                if (ShipRules.CanPowerUp(false, game.DiscsHeld)) PowerUp(console);
                else game.OpenScreen(DialogBox.Create(DialogScript.Message(ShipRules.DarkConsoleText(game.DiscsHeld)), _ => { }));
                return;
            }
            game.OpenScreen(ConsoleMenu.Create(game.ShipAt, choice =>
            {
                switch (choice)
                {
                    case ConsoleMenu.Choice.Rest:
                        game.Party.RestoreAll();
                        game.OpenScreen(DialogBox.Create(DialogScript.Message(ShipRules.RestText), _ => { }));
                        break;
                    case ConsoleMenu.Choice.Travel:
                        Travel();
                        break;
                }
            }));
        }

        /// <summary>The power-up scene with input locked: the discs slot in, the bridge lights, then the message.</summary>
        void PowerUp(ConsoleObject console)
        {
            var game = _game!;
            game.LockInput();
            console.PlayPowerUp(
                atLight: () =>
                {
                    game.Party.RemoveItem(ShipRules.DiscItemId, ShipRules.DiscsNeeded);
                    game.ShipPowered = true;
                    game.CurrentMap?.ApplyShipLighting();
                    console.Refresh();
                },
                done: () => game.OpenScreen(DialogBox.Create(DialogScript.Message(ShipRules.PowerUpText), _ => { })));
        }

        /// <summary>Flies the ship to the other place under the star streak (input locked), then says where it touched down.
        /// The party stays on the bridge. Without transitions (headless runs) it is at once.</summary>
        void Travel()
        {
            var game = _game!;
            var to = ShipRules.Other(game.ShipAt);
            game.LockInput();
            void Land() => game.ShipAt = to;
            void Landed() => game.OpenScreen(DialogBox.Create(DialogScript.Message(ShipRules.LandedText(game.ShipAt)), _ => { }));
            if (!game.Transitions) { Land(); Landed(); return; }
            var streak = new StarStreakTransition { Midpoint = Land };
            streak.Finished = () => { Streak = null; Landed(); };
            Streak = streak;
            AddChild(streak);
        }

        void Loot(BoxObject box)
        {
            var game = _game!;
            var map = game.CurrentMap?.MapName ?? "";
            box.SetOpened();
            game.OpenedBoxes.Add(Game.BoxKey(map, box));

            string? message = null;
            switch (LootParser.Parse(box.Contents, box.Quantity, (lo, hi) => GD.RandRange(lo, hi)))
            {
                case Loot.Money money:
                    game.Party.GiftCards += money.Amount;
                    message = string.Format(MoneyMessage, money.Amount);
                    break;
                case Loot.Item item:
                    var data = ItemCatalog.ByName(item.Name);
                    if (data == null) { GD.PushWarning($"{map}/{box.Name}: box names unknown item '{item.Name}'"); break; }
                    game.Party.AddItem(data.Id, item.Quantity);
                    message = string.Format(ItemMessage, ItemLabels.Inventory(data.Name, item.Quantity));
                    break;
                case Loot.Nothing nothing:
                    GD.PushWarning($"{map}/{box.Name}: box gives nothing ({nothing.Reason})");
                    break;
            }
            if (message != null) game.OpenScreen(DialogBox.Create(DialogScript.Message(message), _ => { }));
        }
    }
}
