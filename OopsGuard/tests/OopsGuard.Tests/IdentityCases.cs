using OopsGuard.Core;

internal static partial class Program
{
    // Substitute only property/volume I/O. Use the same classification, guard,
    // on-disk snapshot, reconnect state machine and speaker policy as the app.
    private sealed class PropertyHeadset(object? controller, object? instance) : IHeadsetLevels
    {
        public object? Controller = controller;
        public string Actual = "head";
        public int Writes;
        public HeadsetLevel Level = new(.402f, true);
        private void Verify(string id) => HeadsetIdentity.Require(id, Actual, true, true,
            HeadsetIdentity.Classify(Controller, instance, _ => []), 3u);
        public HeadsetLevel ReadHeadset(string id) { Verify(id); return Level; }
        public void RestoreHeadset(string id, HeadsetLevel level) { Verify(id); Writes++; Level = level; }
    }

    private static IEnumerable<(string, Action<Fixture>)> IdentityCases()
    {
        (string name, object? controller, object? instance, bool allowed)[] rows =
        [
            ("Synthetic controller, missing instance", @"{1}.BTHENUM\DEV_A\1", null, true),
            ("Plain Bluetooth controller", @"BTHENUM\DEV_A\1", null, true),
            ("Mixed-case controller", @"{12}.bThEnUm\DEV_A\1", null, true),
            ("LE controller", @"{1}.BTHLE\DEV_A\1", null, true),
            ("Instance-only Bluetooth", null, @"BTHENUM\DEV_A\1", true),
            ("Intel controller", @"{1}.INTELAUDIO\DEV_A\1", null, false),
            ("Virtual controller", @"{1}.ROOT\MEDIA\1", null, false),
            ("Virtual instance conflicts with Bluetooth", @"BTHENUM\DEV_A\1", @"ROOT\MEDIA\1", false),
            ("Absent metadata", null, null, false),
            ("Empty metadata", "", null, false),
            ("Unexpected property type", 123, null, false),
            ("Malformed wrapper", @"{x}.BTHENUM\DEV_A\1", null, false),
            ("Malformed path", @"BTHENUM\\1", null, false),
            ("Embedded Bluetooth text", @"USB\BTHENUM\1", null, false),
            ("Enumerator prefix collision", @"BTHENUMFAKE\DEV_A\1", null, false)
        ];
        foreach (var row in rows)
            yield return (row.name, fixture =>
            {
                using var s = new Scenario();
                var port = new PropertyHeadset(row.controller, row.instance);
                var recovery = new HeadsetRecovery(port, s.File);
                fixture.Inspect();
                if (row.allowed)
                {
                    recovery.Capture(s.C, Start);
                    Equal(.402f, s.File.Read().Scalar);
                    Check(s.File.Read().Muted);
                    var cycle = new HeadsetCycle();
                    foreach (var (online, ms) in new[] { (true,0), (false,10), (true,100), (true,3100), (true,3200) })
                        if (cycle.Observe(online, false, TimeSpan.FromMilliseconds(ms)).Restore) recovery.Restore(s.C);
                    Equal(1, port.Writes);
                    port.Actual = "replacement";
                    Throws<HeadsetIdentityException>(() => recovery.Restore(s.C));
                    Equal(1, port.Writes);
                }
                else
                {
                    Throws<HeadsetIdentityException>(() => recovery.Capture(s.C, Start));
                    Check(!File.Exists(s.FilePath));
                    s.Capture(); // An already existing valid snapshot cannot override a failed live check.
                    Throws<HeadsetIdentityException>(() => recovery.Restore(s.C));
                    Equal(0, port.Writes);
                }
                Check(fixture.Sound.State["a"] && fixture.Sound.State["b"]);
            });
        yield return ("Live guard rejects form, direction, state and failed property reads", _ =>
        {
            foreach (object? form in new object?[] { null, 1u, 2, "3" })
                Throws<HeadsetIdentityException>(() => HeadsetIdentity.Require("head","head",true,true,TransportEvidence.Bluetooth,form));
            Throws<HeadsetIdentityException>(() => HeadsetIdentity.Require("head","head",false,true,TransportEvidence.Bluetooth,3));
            Throws<HeadsetIdentityException>(() => HeadsetIdentity.Require("head","head",true,false,TransportEvidence.Bluetooth,3));
            Throws<HeadsetIdentityException>(() => HeadsetIdentity.Require("head","head",true,true,TransportEvidence.Unreadable,5));
        });
    }
}
