#nullable enable
using System.Collections.Generic;
using Godot;
using Saganrpg.Core.Dialog;
using Saganrpg.Core.Ui;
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
