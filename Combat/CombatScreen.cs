#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Core.Combat;
using Saganrpg.World;
using Saganrpg.Core;
using Saganrpg.Core.Ui;
using Saganrpg.Data;
using Saganrpg.Ui;
using Side = Saganrpg.Core.Combat.Side;

namespace Saganrpg.Combat
{
    /// <summary>Master's side-view battle (Encounter.as): enemies on the left, the party on the right, the party
    /// panel at the bottom, and every combat menu as a box of this one screen. Party members pick Attack, Science,
    /// Things or Pass and a target; when every living member has planned, the turn's events play back in order
    /// with master's animations. The screen never closes itself: it reports the outcome through onFinished.</summary>
    public partial class CombatScreen : Screen
    {
        public const string BackgroundPath = "res://assets/gfx/plane-fight-background.png";
        public static readonly Vector2 ScreenSize = new(640, 480);
        public const int EnemyX = 50, PartyX = 640 - 50 - 48;

        public static readonly Rect2I PartyRect = new(10, 345, 620, 128);
        /// <summary>Master drew the party panel white (color 0xffffff), so the blue menus stand out on it.</summary>
        public static readonly Color PartyBoxColor = Colors.White;
        public static readonly Rect2I ActionsRect = new(20, 352, 92, 114);
        public static readonly Rect2I ListRect = new(122, 352, 117, 115);
        public static readonly Rect2I ThingsRect = new(60, 280, 500, 100);

        /// <summary>Party panel: heads start at x 290, one every 105 px (90 head + 15 padding), scaled into 90×90.</summary>
        public const int HeadsX = 290, HeadStep = 105, HeadSize = 90, HeadNudge = 5;
        public static readonly Vector2 HpBarPos = new(9, 90), SpBarPos = new(0, 100);
        public static readonly Color HpColor = new("#ff0000"), SpColor = new("#0000ff");

        /// <summary>The speech-bubble pointer over the chosen target, 5 px above it. Master's selector and pointer
        /// bitmaps were 48×48 (copying 48×96 into them clipped the lower tile), so both draw one 48-px tile.</summary>
        public const int PointerTile = 68, PointerGap = 5;
        public static readonly int[] SelectorTiles = { 350, 351, 352, 353, 354, 355, 337, 336, 335, 334, 333 };
        public const double SelectorFrameSeconds = 0.06;
        public const int SelectorY = 7;
        /// <summary>Selector frames from this one on are drawn behind the member.</summary>
        public const int SelectorBehindFrom = 6;

        const string PartyBox = "party", ActionsBox = "actions", ScienceBox = "science", ThingsBox = "things", TargetsBox = "targets";
        static readonly string[] PopupBoxes = { ActionsBox, ScienceBox, ThingsBox, TargetsBox };

        Battle _battle = null!;
        Action<BattleOutcome> _onFinished = null!;
        readonly Dictionary<Combatant, CombatantView> _views = new();
        readonly List<UiBar> _hpBars = new(), _spBars = new();
        Node2D _stage = null!;
        /// <summary>The party's views, under the stage: moved so the party keeps its distance from the right edge.</summary>
        Node2D _partySide = null!;
        Sprite2D _pointer = null!;
        AnimatedSprite2D _selector = null!;

        /// <summary>The member whose action is being chosen (null in the party box).</summary>
        Combatant? _member;
        Func<Combatant, PlannedAction>? _targetAction;
        Side _targetSide;
        string _targetReturn = ActionsBox;

        public bool Playing { get; private set; }
        /// <summary>True while the combat debug menu is open (debug builds only).</summary>
        public bool DebugOpen => Box(DebugBox).Visible;
        public CombatantView ViewOf(Combatant c) => _views[c];
        /// <summary>Where <paramref name="c"/>'s home is on the screen: the stage's position, plus its side's (the
        /// party side moves to the right edge of a wide view), plus the view's 2012 home.</summary>
        public Vector2 ScreenPosOf(Combatant c)
        {
            var view = _views[c];
            var side = view.GetParent() == _partySide ? _partySide.Position : Vector2.Zero;
            return _stage.Position + side + view.Home;
        }
        public Vector2 PointerPosition => _pointer.Position;
        public bool PointerVisible => _pointer.Visible;
        public bool SelectorVisible => _selector.Visible && _selector.IsInsideTree();
        public UiBar HpBar(int slot) => _hpBars[slot];
        public UiBar SpBar(int slot) => _spBars[slot];

        public static CombatScreen Create(Battle battle, IReadOnlyList<CharacterData> partyData,
            IReadOnlyList<CharacterData> enemyData, Action<BattleOutcome> onFinished)
        {
            var s = new CombatScreen { Name = "CombatScreen", _battle = battle, _onFinished = onFinished };
            s.AddChild(new TextureRect
            {
                Name = "Background",
                Texture = GD.Load<Texture2D>(BackgroundPath),
                Size = ScreenSize,
                ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
                StretchMode = TextureRect.StretchModeEnum.Scale,
                MouseFilter = MouseFilterEnum.Ignore,
            });
            s._stage = new Node2D { Name = "Stage" };
            s.AddChild(s._stage);
            s._partySide = new Node2D { Name = "PartySide" };
            s._stage.AddChild(s._partySide);
            s.PlaceColumn(s._stage, battle.Enemies, enemyData, EnemyX);
            s.PlaceColumn(s._partySide, battle.Party, partyData, PartyX);
            s._selector = new AnimatedSprite2D { Name = "Selector", Centered = false, SpriteFrames = SelectorFrames(), Visible = false };
            s._selector.FrameChanged += s.OrderSelector;
            s._stage.AddChild(s._selector); // moves under the selected member's view (see SyncIndicators)

            var party = s.AddBox(PartyBox, PartyRect, MenuLayout.Free);
            party.FillColor = PartyBoxColor;
            for (int i = 0; i < battle.Party.Count; i++)
            {
                int slot = i;
                party.AddMenuItem(s.MemberItem(battle.Party[i], partyData[i], i), () => s.MemberChosen(slot));
            }
            s.AddBox(ActionsBox, ActionsRect, MenuLayout.Vertical).DefaultCancel = () => s.ToParty(s._member);
            s.AddBox(ScienceBox, ListRect, MenuLayout.Vertical).DefaultCancel = s.ShowActions;
            s.AddBox(ThingsBox, ThingsRect, MenuLayout.Vertical).DefaultCancel = s.ShowActions;
            s.AddBox(TargetsBox, ListRect, MenuLayout.Vertical).DefaultCancel = s.LeaveTargets;
            foreach (var name in PopupBoxes) s.Box(name).Visible = false;

            s._pointer = new Sprite2D
            {
                Name = "TargetPointer",
                Centered = false,
                Texture = UiGraphics.Tile48(PointerTile),
                Visible = false,
            };
            s.AddChild(s._pointer);

            // The debug menu goes last, so it draws over the fighters and the pointer.
            s.AddBox(DebugBox, DebugRect, MenuLayout.Vertical).DefaultCancel = s.CloseDebug;
            s.AddBox(DebugStatsBox, DebugStatsRect, MenuLayout.Vertical);
            s.Box(DebugBox).Visible = false;
            s.Box(DebugStatsBox).Visible = false;
            return s;
        }

        protected override bool FullView => true;

        /// <summary>The background covers the view; enemies stay at the left edge and the party moves to the right edge
        /// (by moving their containers: the views keep their 2012 local positions, so a turn playing through a resize
        /// isn't thrown off); the boxes keep their place in the centred 640x480 frame.</summary>
        protected override void LayOut(Vector2 view)
        {
            if (_stage == null) return; // not built yet: Create builds everything before the screen enters the tree
            var bg = GetNode<TextureRect>("Background");
            float k = Math.Max(view.X / ScreenSize.X, view.Y / ScreenSize.Y);
            bg.Size = ScreenSize * k;
            bg.Position = (view - bg.Size) / 2;
            _stage.Position = new Vector2(0, FrameOffset.Y);
            _partySide.Position = new Vector2(Mathf.Floor(view.X) - ScreenSize.X, 0);
            foreach (var (box, rect) in BoxRects) Box(box).Position = rect.Position + FrameOffset;
            SyncIndicators();
        }

        /// <summary>One side's column under <paramref name="parent"/>: each fighter under the last, the column centred
        /// vertically on the 640x480 stage (a boss too tall for the space above the party panel sits flush against it).</summary>
        void PlaceColumn(Node2D parent, IReadOnlyList<Combatant> side, IReadOnlyList<CharacterData> data, float x)
        {
            int height = data.Take(side.Count).Sum(d => d.Height);
            // Centred, but a boss (it fights alone) that would reach the party panel is lifted to end where the panel starts.
            // Other enemy columns keep their centring, as they always had.
            float y = ScreenSize.Y / 2 - height / 2f;
            if (side.Count == 1 && data[0].Type == "boss") y = Math.Min(y, PartyRect.Position.Y - height);
            for (int i = 0; i < side.Count; i++)
            {
                var view = CombatantView.Create(data[i], CombatSetup.WeaponData(side[i]), side[i]);
                view.Place(new Vector2(x, y));
                parent.AddChild(view);
                _views[side[i]] = view;
                y += data[i].Height;
            }
        }

        /// <summary>A member's head with its HP and SP bars, placed as master's party panel.</summary>
        Control MemberItem(Combatant c, CharacterData data, int index)
        {
            var item = new Control { Name = "Member" + index, MouseFilter = MouseFilterEnum.Ignore };
            var tex = HeadTexture(data);
            var headSize = Vector2.Zero;
            if (tex != null)
            {
                var size = tex.GetSize();
                float k = Math.Min(HeadSize / size.X, HeadSize / size.Y);
                headSize = size * k;
            }
            item.AddChild(new TextureRect
            {
                Name = "Head",
                Texture = tex,
                ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
                StretchMode = TextureRect.StretchModeEnum.Scale,
                Size = headSize,
                MouseFilter = MouseFilterEnum.Ignore,
            });
            var hp = UiBar.Create(HpColor, c.MaxHp, "");
            hp.SetValue(c.Hp, animate: false);
            hp.Position = HpBarPos;
            var sp = UiBar.Create(SpColor, c.MaxMp, "");
            sp.SetValue(c.Mp, animate: false);
            sp.Position = SpBarPos;
            item.AddChild(hp);
            item.AddChild(sp);
            _hpBars.Add(hp);
            _spBars.Add(sp);
            item.Position = new Vector2(HeadsX + HeadStep * index + HeadSize / 2f - headSize.X / 2 + HeadNudge, 0);
            item.Size = new Vector2(Math.Max(headSize.X, HpBarPos.X + UiBar.BarWidth), SpBarPos.Y + UiBar.BarHeight);
            return item;
        }

        /// <summary>The first frame of the combat animation, cropped to its opaque bounds and then to its top HeadY rows.
        /// The uncropped frame if its pixels can't be read.</summary>
        static Texture2D? HeadTexture(CharacterData data)
        {
            var frames = data.Frames;
            if (frames == null || !frames.HasAnimation("combat") || frames.GetFrameCount("combat") == 0) return null;
            var tex = frames.GetFrameTexture("combat", 0);
            var image = tex.GetImage();
            if (image == null || image.IsEmpty()) return tex;
            if (image.IsCompressed()) image.Decompress();
            var used = image.GetUsedRect();
            if (used.Size.X <= 0 || used.Size.Y <= 0) return tex;
            int rows = data.HeadY > 0 ? Math.Min(data.HeadY, used.Size.Y) : used.Size.Y;
            return ImageTexture.CreateFromImage(image.GetRegion(new Rect2I(used.Position, new Vector2I(used.Size.X, rows))));
        }

        static SpriteFrames SelectorFrames()
        {
            var f = new SpriteFrames();
            f.SetAnimationSpeed("default", 1 / SelectorFrameSeconds);
            foreach (var t in SelectorTiles)
                f.AddFrame("default", UiGraphics.Tile48(t));
            return f;
        }

        public override void OnOpened()
        {
            _battle.BeginTurn();
            ToParty();
        }

        // ---------------------------------------------------------------- choosing

        void ToParty() => ToParty(null);

        /// <summary>Back to the party box with <paramref name="select"/> (null: the first living member) selected.
        /// Members who died are disabled.</summary>
        void ToParty(Combatant? select)
        {
            _member = null;
            _targetAction = null;
            var party = Box(PartyBox);
            for (int i = 0; i < _battle.Party.Count; i++) party.SetEnabled(i, !_battle.Party[i].IsDead);
            HidePopups();
            SwitchBox(PartyBox);
            if (select != null) party.Select(_battle.Party.ToList().IndexOf(select));
            SyncIndicators();
        }

        void MemberChosen(int slot)
        {
            var m = _battle.Party[slot];
            if (m.IsDead) return;
            _member = m;
            FillActions(m);
            ShowActions();
        }

        void FillActions(Combatant m)
        {
            var actions = Box(ActionsBox);
            actions.Clear();
            actions.AddMenuText("Attack", () => StartTargets(t => new AttackAction(m, t), Side.Enemy, ActionsBox));
            actions.AddMenuText("Science", ShowScience, enabled: m.Spells.Any(sp => CombatRules.CanCast(m, sp)));
            actions.AddMenuText("Things", ShowThings, enabled: _battle.UsableItems(m).Count > 0);
            actions.AddMenuText("Pass", () => Planned(new PassAction(m)));
        }

        void ShowActions() => ShowPopup(ActionsBox);

        void ShowScience()
        {
            var m = _member!;
            var box = Box(ScienceBox);
            box.Clear();
            foreach (var spell in m.Spells)
                box.AddMenuText(spell.Name, () => StartTargets(t => new SpellAction(m, spell, t), SideFor(spell.Effect), ScienceBox),
                    enabled: CombatRules.CanCast(m, spell));
            ShowPopup(ScienceBox);
        }

        void ShowThings()
        {
            var m = _member!;
            var box = Box(ThingsBox);
            box.Clear();
            foreach (var (item, available) in _battle.UsableItems(m))
                box.AddMenuText(ItemLabels.Inventory(item.Name, available),
                    () => StartTargets(t => new ItemAction(m, item, t), SideFor(item.Effect), ThingsBox));
            ShowPopup(ThingsBox);
        }

        /// <summary>Healing starts on the party side, everything else on the enemies.</summary>
        static Side SideFor(string effect) => effect == "full_heal" ? Side.Party : Side.Enemy;

        void StartTargets(Func<Combatant, PlannedAction> action, Side side, string returnTo)
        {
            _targetAction = action;
            _targetReturn = returnTo;
            ShowTargets(side);
        }

        void ShowTargets(Side side)
        {
            _targetSide = side;
            var box = Box(TargetsBox);
            box.Clear();
            foreach (var c in SideList(side))
                box.AddMenuText(c.Name, () => Planned(_targetAction!(c)), enabled: !c.IsDead);
            ShowPopup(TargetsBox);
        }

        void LeaveTargets()
        {
            _targetAction = null;
            if (_targetReturn == ScienceBox) ShowScience();
            else if (_targetReturn == ThingsBox) ShowThings();
            else ShowActions();
        }

        IReadOnlyList<Combatant> SideList(Side side) => side == Side.Enemy ? _battle.Enemies : _battle.Party;

        /// <summary>Shows the actions box and <paramref name="name"/> (science, things and targets share space, so only
        /// one of them shows) and makes it current.</summary>
        void ShowPopup(string name)
        {
            HidePopups();
            Box(ActionsBox).Visible = true;
            Box(name).Visible = true;
            SwitchBox(name);
            SyncIndicators();
        }

        void HidePopups()
        {
            foreach (var name in PopupBoxes) Box(name).Visible = false;
        }

        protected override bool OnPress(StringName action)
        {
            if (action == "debug_overlay")
            {
                if (DebugKeys.DebugBuild && !Playing && !DebugOpen) OpenDebug();
                return true;
            }
            var box = CurrentBox;
            bool targets = box == Box(TargetsBox), party = box == Box(PartyBox);
            if (!targets && !party) return false;

            Direction dir;
            if (action == "move_up") dir = Direction.Up;
            else if (action == "move_down") dir = Direction.Down;
            else if (action == "move_left") dir = Direction.Left;
            else if (action == "move_right") dir = Direction.Right;
            else return false;

            if (targets && dir is Direction.Left or Direction.Right)
            {
                var side = dir == Direction.Left ? Side.Enemy : Side.Party;
                if (side != _targetSide) ShowTargets(side);
                return true;
            }
            box!.Move(dir);
            SyncIndicators();
            return true;
        }

        /// <summary>After a plan: play the turn once every living member has one, else back to the party box with the
        /// next member still to plan (after this one, wrapping) selected.</summary>
        void Planned(PlannedAction action)
        {
            _battle.Plan(action);
            if (_battle.AllPlanned)
            {
                PlayTurn();
                return;
            }
            var party = _battle.Party;
            int from = party.ToList().IndexOf(action.Source);
            for (int k = 1; k <= party.Count; k++)
            {
                var next = party[(from + k) % party.Count];
                if (!next.IsDead && _battle.PlannedFor(next) == null) { ToParty(next); return; }
            }
            ToParty();
        }

        /// <summary>The target pointer over the selected target (targets box only) and the party selector under the
        /// member being chosen (hidden while a turn plays).</summary>
        void SyncIndicators()
        {
            var box = CurrentBox;
            bool choosing = !Playing && InputEnabled;
            _pointer.Visible = false;
            if (choosing && box == Box(TargetsBox) && box.Count > 0)
            {
                var target = SideList(_targetSide)[box.SelectedIndex];
                if (!target.IsDead)
                {
                    _pointer.Position = ScreenPosOf(target) - new Vector2(0, UiGraphics.Tile48Size + PointerGap);
                    _pointer.Visible = true;
                }
            }

            var member = choosing ? _member ?? SelectedPartyMember() : null;
            if (member == null || member.IsDead)
            {
                _selector.Visible = false;
                _selector.Stop();
                return;
            }
            var view = _views[member];
            if (_selector.GetParent() != view) _selector.Reparent(view, keepGlobalTransform: false);
            _selector.Position = new Vector2(0, SelectorY);
            _selector.Visible = true;
            if (!_selector.IsPlaying()) _selector.Play("default");
            OrderSelector();
        }

        Combatant? SelectedPartyMember()
        {
            var party = Box(PartyBox);
            return CurrentBox == party && party.Count > 0 ? _battle.Party[party.SelectedIndex] : null;
        }

        /// <summary>Master: selector frames 0–5 are in front of the member, 6–10 behind.</summary>
        void OrderSelector()
        {
            var parent = _selector.GetParent();
            if (parent == null) return;
            parent.MoveChild(_selector, _selector.Frame >= SelectorBehindFrom ? 0 : -1);
        }

        // ---------------------------------------------------------------- debug menu

        const string DebugBox = "debug", DebugStatsBox = "debugstats";
        public static readonly Rect2I DebugRect = new(40, 10, 130, 140);
        public static readonly Rect2I DebugStatsRect = new(180, 10, 450, 140);

        /// <summary>Every box with its 2012 rect in the 640x480 frame. Declared after DebugRect and
        /// DebugStatsRect: static fields initialise in order.</summary>
        static readonly (string Box, Rect2I Rect)[] BoxRects =
        {
            (PartyBox, PartyRect), (ActionsBox, ActionsRect), (ScienceBox, ListRect), (ThingsBox, ThingsRect),
            (TargetsBox, ListRect), (DebugBox, DebugRect), (DebugStatsBox, DebugStatsRect),
        };

        /// <summary>The box and selection the debug menu returns to.</summary>
        string _debugReturnBox = PartyBox;
        int _debugReturnIndex;

        void OpenDebug()
        {
            var current = CurrentBox;
            _debugReturnBox = current?.Name ?? PartyBox;
            _debugReturnIndex = current?.SelectedIndex ?? 0;
            Box(DebugBox).Visible = true;
            Box(DebugStatsBox).Visible = true;
            ShowDebugCommands();
        }

        void CloseDebug()
        {
            Box(DebugBox).Visible = false;
            Box(DebugStatsBox).Visible = false;
            // A command may have changed who is alive and what can be afforded: rebuild the popups before going back.
            if (_member != null && _debugReturnBox != PartyBox)
            {
                int actionsIndex = Box(ActionsBox).SelectedIndex;
                FillActions(_member);
                Box(ActionsBox).Select(actionsIndex);
                if (_debugReturnBox == TargetsBox) ShowTargets(_targetSide);
                else if (_debugReturnBox == ScienceBox) ShowScience();
                else if (_debugReturnBox == ThingsBox) ShowThings();
                else ShowActions();
            }
            else SwitchBox(_debugReturnBox);
            CurrentBox!.Select(_debugReturnIndex);
            SyncIndicators();
        }

        void ShowDebugCommands()
        {
            var box = Box(DebugBox);
            box.Clear();
            box.AddMenuText("Win now", () => DebugRun("Win now", () => CombatDebug.Win(_battle)));
            box.AddMenuText("Lose now", () => DebugRun("Lose now", () => CombatDebug.Lose(_battle)));
            box.AddMenuText("Heal party", () => DebugRun("Heal party", () => CombatDebug.HealParty(_battle)));
            box.AddMenuText("Kill enemy", () => ShowDebugEnemies("Kill", e => CombatDebug.Kill(_battle, e)));
            box.AddMenuText("Hurt enemy", () => ShowDebugEnemies("Hurt", CombatDebug.Hurt));
            RefreshDebugStats();
            SwitchBox(DebugBox);
            SyncIndicators();
        }

        /// <summary>The living enemies as a pick list; Z goes back to the commands.</summary>
        void ShowDebugEnemies(string verb, Action<Combatant> act)
        {
            var box = Box(DebugBox);
            box.Clear();
            foreach (var e in _battle.Enemies.Where(e => !e.IsDead))
            {
                var enemy = e;
                box.AddMenuText(enemy.Name, () => DebugRun($"{verb} {enemy.Name}", () => act(enemy)), ShowDebugCommands);
            }
            SwitchBox(DebugBox);
        }

        void RefreshDebugStats()
        {
            var stats = Box(DebugStatsBox);
            stats.Clear();
            stats.AddText(string.Join("\n", CombatDebug.StatsLines(_battle)));
        }

        /// <summary>Runs a debug command, logs it, and brings the fight's views up to date with the new HP: deaths,
        /// revivals, bars and which members can be chosen. A finished battle ends the way a played turn does.</summary>
        void DebugRun(string label, Action command)
        {
            var wasDead = _battle.Party.Concat(_battle.Enemies).Where(c => c.IsDead).ToHashSet();
            command();
            DebugLog.Write("Combat debug: " + label);

            foreach (var c in _battle.Party.Concat(_battle.Enemies))
            {
                bool died = c.IsDead && !wasDead.Contains(c), revived = !c.IsDead && wasDead.Contains(c);
                if (died && c.Side == Side.Enemy) _views[c].ShowDeath(() => { });
                else if (died) _views[c].ShowDead();
                else if (revived) _views[c].PlayFrame("combat");
            }
            SyncBarsToBattle();
            var party = Box(PartyBox);
            for (int i = 0; i < _battle.Party.Count; i++) party.SetEnabled(i, !_battle.Party[i].IsDead);

            if (_battle.Outcome != BattleOutcome.Ongoing)
            {
                Box(DebugBox).Visible = false;
                Box(DebugStatsBox).Visible = false;
                InputEnabled = false;
                SyncIndicators();
                _onFinished(_battle.Outcome);
                return;
            }
            ShowDebugCommands();
        }

        // ---------------------------------------------------------------- playback

        IReadOnlyList<TurnEvent> _events = Array.Empty<TurnEvent>();

        void PlayTurn()
        {
            InputEnabled = false;
            Playing = true;
            _member = null;
            _targetAction = null;
            HidePopups();
            SwitchBox(PartyBox);
            SyncIndicators();
            _events = _battle.ExecuteTurn();
            Pace.CallbackFailed += OnPlaybackFailed;
            PlayEvent(0);
        }

        public override void _ExitTree()
        {
            base._ExitTree();
            Pace.CallbackFailed -= OnPlaybackFailed;
        }

        /// <summary>A callback of the playing turn threw: skip the rest of the playback the way finishing the last event does.</summary>
        void OnPlaybackFailed(Exception e)
        {
            if (Playing) TurnPlayed();
        }

        /// <summary>Raised when an event's playback is done, before the next starts (a test hook).</summary>
        public event Action<TurnEvent>? EventPlayed;

        /// <summary>Plays event <paramref name="i"/>; each event starts the next when its animation is done.</summary>
        void PlayEvent(int i)
        {
            if (i >= _events.Count) { TurnPlayed(); return; }
            try { PlayEventUnchecked(i); }
            catch (Exception e)
            {
                GD.PushError($"CombatScreen: event {i} ({_events.ElementAtOrDefault(i)?.GetType().Name}) threw {e.GetType().Name}: {e.Message}\n{e.StackTrace}");
                if (Playing) TurnPlayed();
            }
        }

        void PlayEventUnchecked(int i)
        {
            var current = _events[i];
            Action next = () =>
            {
                EventPlayed?.Invoke(current);
                PlayEvent(i + 1);
            };
            switch (_events[i])
            {
                case ActionStarted e:
                    _views[e.Source].MoveToAction(next);
                    break;
                case AttackResolved e:
                    _views[e.Source].ShowAttack(() =>
                    {
                        if (e.Result.Hit) _views[e.Target].ShowHit(() => { SetHpBar(e.Target, e.TargetHp); next(); });
                        else next();
                    });
                    break;
                case EffectResolved e:
                    Action done = () =>
                    {
                        SetHpBar(e.Target, e.TargetHp);
                        SetSpBar(e.Source, e.SourceMp);
                        next();
                    };
                    if (e.Change < 0 && !e.Blocked) _views[e.Target].ShowHit(done);
                    else done();
                    break;
                case Died e:
                    if (e.Who.Side == Side.Enemy) _views[e.Who].ShowDeath(next);
                    else { _views[e.Who].ShowDead(); next(); }
                    break;
                case ActionFinished e:
                    _views[e.Source].ReturnToPosition(next);
                    break;
                case FrameChanged e:
                    _views[e.Who].PlayFrame(e.Frame);
                    next();
                    break;
                case ConditionFired e:
                    DebugLog.Write($"Combat: {e.Who.Name}'s condition fired ({e.Rule.Stat} {e.Rule.Comparison} {e.Rule.Value})");
                    next();
                    break;
                default:
                    next();
                    break;
            }
        }

        /// <summary>A party member's HP bar to the value an event carries. Events are resolved before playback, so
        /// the combatant's live Hp is already the end-of-turn value and can't be used here. Bars tween over 1 s in
        /// Normal pace; enemies have no bars.</summary>
        void SetHpBar(Combatant c, int hp) => SetBar(_hpBars, c, hp);

        void SetSpBar(Combatant c, int mp) => SetBar(_spBars, c, mp);

        void SetBar(List<UiBar> bars, Combatant c, int value)
        {
            int i = _battle.Party.ToList().IndexOf(c);
            if (i < 0) return;
            var bar = bars[i];
            if (bar.Value != value) bar.SetValue(value, Pace.Animates);
        }

        /// <summary>Every party bar to the combatant's live value: playback was cut short, so the events that would have set them never ran.</summary>
        void SyncBarsToBattle()
        {
            for (int i = 0; i < _battle.Party.Count; i++)
            {
                var c = _battle.Party[i];
                if (_hpBars[i].Value != c.Hp) _hpBars[i].SetValue(c.Hp, animate: false);
                if (_spBars[i].Value != c.Mp) _spBars[i].SetValue(c.Mp, animate: false);
            }
        }

        void TurnPlayed()
        {
            if (!Playing) return;
            Playing = false;
            Pace.CallbackFailed -= OnPlaybackFailed;
            SyncBarsToBattle();
            _events = Array.Empty<TurnEvent>();
            if (_battle.Outcome == BattleOutcome.Ongoing)
            {
                _battle.BeginTurn();
                InputEnabled = true;
                ToParty();
                return;
            }
            SyncIndicators();
            _onFinished(_battle.Outcome);
        }
    }
}
