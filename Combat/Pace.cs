#nullable enable
using System;
using System.Collections.Generic;
using Godot;

namespace Saganrpg.Combat
{
    /// <summary>Every delay and tween in combat goes through here, so tests can run playback at once (Instant)
    /// or step it by hand (Manual). In both test modes tweens snap to their final values; neither mode touches
    /// SceneTree timers or tween processing.</summary>
    public static class Pace
    {
        public enum Mode { Normal, Instant, Manual }

        public static Mode Current { get; set; } = Mode.Normal;

        /// <summary>True when changes should animate (Normal mode).</summary>
        public static bool Animates => Current == Mode.Normal;

        /// <summary>Raised after a Normal-pace or flushed callback threw (and was logged): whatever chain it belonged to
        /// has stopped, so its owner must recover (CombatScreen ends its turn).</summary>
        public static event Action<Exception>? CallbackFailed;

        static readonly Queue<(Node Owner, Action Then)> Queued = new();

        /// <summary>Runs <paramref name="then"/> after <paramref name="seconds"/>: a scene-tree timer in Normal (skipped if
        /// <paramref name="owner"/> has been freed by then), at once in Instant, queued for <see cref="Flush"/> in Manual.</summary>
        public static void After(Node owner, double seconds, Action then)
        {
            switch (Current)
            {
                case Mode.Instant:
                    then();
                    break;
                case Mode.Manual:
                    Queued.Enqueue((owner, then));
                    break;
                default:
                    var timer = ((SceneTree)Engine.GetMainLoop()).CreateTimer(seconds);
                    timer.Timeout += () => { if (GodotObject.IsInstanceValid(owner)) Invoke(then); };
                    break;
            }
        }

        /// <summary>Runs a deferred callback; one that throws is logged and reported through <see cref="CallbackFailed"/>
        /// instead of escaping into the engine, where it would silently end the chain it belonged to.</summary>
        static void Invoke(Action then)
        {
            try { then(); }
            catch (Exception e)
            {
                GD.PushError($"Pace: a callback threw {e.GetType().Name}: {e.Message}\n{e.StackTrace}");
                CallbackFailed?.Invoke(e);
            }
        }

        /// <summary>Runs the queued callbacks, including ones they queue, in order. True if any ran.</summary>
        public static bool Flush()
        {
            bool any = false;
            while (Queued.Count > 0)
            {
                var (owner, then) = Queued.Dequeue();
                any = true;
                if (GodotObject.IsInstanceValid(owner)) Invoke(then);
            }
            return any;
        }

        /// <summary>Back to Normal, dropping anything still queued (for tests' cleanup).</summary>
        public static void Reset()
        {
            Queued.Clear();
            Current = Mode.Normal;
        }

        /// <summary>Tweens <paramref name="target"/>'s <paramref name="property"/> (an indexed path such as "position:x"
        /// is fine) to <paramref name="to"/>, bound to <paramref name="owner"/>. Outside Normal it is set at once.</summary>
        public static void Tween(Node owner, GodotObject target, NodePath property, Variant to, double seconds,
            Tween.TransitionType trans = Godot.Tween.TransitionType.Linear, Tween.EaseType ease = Godot.Tween.EaseType.InOut,
            double delay = 0)
        {
            if (!Animates || !owner.IsInsideTree())
            {
                target.SetIndexed(property, to);
                return;
            }
            owner.CreateTween().TweenProperty(target, property, to, seconds).SetTrans(trans).SetEase(ease).SetDelay(delay);
        }
    }
}
