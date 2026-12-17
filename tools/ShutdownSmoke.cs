#nullable enable
using System;
using Godot;

namespace Saganrpg.Tools
{
    /// <summary>Quits with thousands of collected Godot objects still waiting for the .NET finalizer thread, the state
    /// in which Godot's C# shutdown used to race the finalizer thread and abort (exit 132, FATAL in
    /// _instance_binding_free_callback). One run proves little: loop it and check every exit code is 0.</summary>
    public partial class ShutdownSmoke : Node
    {
        public const int Garbage = 50000;

        /// <summary>With <c>-- --late</c> the garbage is made while this scene is being freed, after the Game autoload
        /// has already been freed; without it, before quitting.</summary>
        bool _late;

        public override void _Ready()
        {
            _late = Array.IndexOf(OS.GetCmdlineUserArgs(), "--late") >= 0;
            if (!_late) MakeGarbage();
            GD.Print("VERIFY OK");
            GetTree().Quit(0);
        }

        public override void _Notification(int what)
        {
            if (what == NotificationPredelete && _late) MakeGarbage();
        }

        static void MakeGarbage()
        {
            for (int i = 0; i < Garbage; i++) _ = new RefCounted();
            GC.Collect(); // queues their finalizers; deliberately no WaitForPendingFinalizers
        }
    }
}
