using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;
using OopsGuard.Core;

internal static partial class Program
{
    private sealed class FakeHeadset : IHeadsetLevels
    {
        public HeadsetLevel Current = new(.299f, false);
        public bool Ready = true;
        public bool FailWrite;
        public readonly List<string> Writes = [];
        public HeadsetLevel ReadHeadset(string id) => Ready && id == "head" ? Current : throw new IOException("not ready");
        public void RestoreHeadset(string id, HeadsetLevel value)
        {
            ReadHeadset(id);
            if (FailWrite) throw new IOException("injected driver failure");
            Writes.Add(id);
            Current = value;
        }
    }

    private sealed class Scenario : IDisposable
    {
        private readonly string dir = Directory.CreateTempSubdirectory("OopsGuard-snapshot-").FullName;
        public string FilePath => Path.Combine(dir, "headset.json");
        public readonly FakeHeadset Port = new();
        public readonly Settings C = Config with { HeadsetActivation = Guid.NewGuid() };
        public readonly JsonFile<HeadsetSnapshot> File;
        public HeadsetRecovery Recovery => new(Port, File);
        public HeadsetCycle Cycle = new();
        public Scenario() => File = new(FilePath, () => throw new FileNotFoundException());
        public void Capture() => Recovery.Capture(C, Start);
        public CycleAction Tick(int ms, bool online, bool edge = false)
        {
            Port.Ready = online;
            var result = Cycle.Observe(online, edge, TimeSpan.FromMilliseconds(ms));
            if (result.Restore) Recovery.Restore(C);
            return result;
        }
        public void Disconnect() { Tick(0,true); Check(Tick(10,false).Pause); }
        public void Return() { Tick(100,true); Tick(3100,true); }
        public void Dispose() => Directory.Delete(dir,true);
    }

    private static (string, Action<Fixture>)[] SnapshotCases()
    {
        (string Name, Action<Scenario,Fixture> Run)[] cases =
        [
            ("Capture scalar, mute, endpoint, activation and timestamp", (s,_) => {
                s.Port.Current = new(.299f,true); s.Capture(); var v=s.File.Read();
                Equal(.299f,v.Scalar); Check(v.Muted); Equal("head",v.EndpointId); Equal(s.C.HeadsetActivation,v.Activation); Equal(Start,v.CapturedAt); }),
            ("Snapshot reload survives a new file reader", (s,_) => {
                s.Capture(); var copy=new JsonFile<HeadsetSnapshot>(s.FilePath,()=>throw new Exception()); Equal(s.File.Read(),copy.Read()); }),
            ("Confirmed reconnect restores 29.9 after 8 and driver 40.2", (s,_) => {
                s.Capture(); s.Port.Current=new(.08f,true); s.Disconnect(); s.Port.Current=new(.402f,true); s.Return();
                Equal(new HeadsetLevel(.299f,false),s.Port.Current); Equal(1,s.Port.Writes.Count); }),
            ("Online volume changes preserve original snapshot bytes", (s,_) => {
                s.Capture(); var original=File.ReadAllText(s.FilePath); s.Tick(0,true); s.Port.Current=new(.08f,false); s.Tick(5000,true);
                Equal(original,File.ReadAllText(s.FilePath)); Equal(0,s.Port.Writes.Count); }),
            ("Repeated active notifications cause exactly one write", (s,_) => {
                s.Capture(); s.Disconnect(); s.Tick(100,true); s.Tick(110,true); s.Tick(3100,true); s.Tick(3120,true); Equal(1,s.Port.Writes.Count); }),
            ("Two independent reconnections each restore the fixed snapshot", (s,_) => {
                s.Capture(); s.Disconnect(); s.Return(); Check(s.Tick(5000,false).Pause); s.Tick(6000,true); s.Tick(9000,true);
                Equal(2,s.Port.Writes.Count); Equal(.299f,s.Port.Current.Scalar); }),
            ("Offline observation and stale timer never write", (s,_) => {
                s.Capture(); s.Disconnect(); s.Tick(100,true); s.Tick(200,false); s.Tick(4200,false); Equal(0,s.Port.Writes.Count); }),
            ("Missing corrupt incomplete and out-of-range snapshots do not write", (s,_) => {
                Throws<FileNotFoundException>(()=>s.Recovery.Restore(s.C));
                foreach(var text in new[]{"{","{}"}) { File.WriteAllText(s.FilePath,text); Throws<System.Text.Json.JsonException>(()=>s.Recovery.Restore(s.C)); }
                s.Capture(); s.File.Write(s.File.Read() with {Scalar=1.01f}); Throws<InvalidDataException>(()=>s.Recovery.Restore(s.C)); Equal(0,s.Port.Writes.Count); }),
            ("Wrong endpoint or stale activation never writes", (s,_) => {
                s.Capture(); Throws<InvalidDataException>(()=>s.Recovery.Restore(s.C with { Headset="virtual" }));
                Throws<InvalidDataException>(()=>s.Recovery.Restore(s.C with {HeadsetActivation=Guid.NewGuid()})); Equal(0,s.Port.Writes.Count); }),
            ("Only selected headset is written and protected speakers remain muted", (s,f) => {
                f.Inspect(); s.Capture(); s.Disconnect(); s.Return(); Equal("head",s.Port.Writes.Single());
                Check(f.Sound.State["a"] && f.Sound.State["b"]); Throws<InvalidOperationException>(()=>s.Recovery.Restore(s.C with {Speakers=["head"]})); }),
            ("Driver error leaves speaker protection and does not retry same cycle", (s,f) => {
                f.Inspect(); s.Capture(); s.Disconnect(); s.Port.FailWrite=true; Throws<IOException>(()=>s.Return());
                s.Port.FailWrite=false; s.Tick(4000,true); Equal(0,s.Port.Writes.Count); Check(f.Sound.State["a"] && f.Sound.State["b"]); }),
            ("Restart online causes no write until a later confirmed reconnection", (s,_) => {
                s.Capture(); s.Cycle=new(); s.Tick(0,true); s.Tick(10000,true); Equal(0,s.Port.Writes.Count);
                s.Tick(11000,false); s.Tick(12000,true); s.Tick(15000,true); Equal(1,s.Port.Writes.Count); }),
            ("Two-second bounce shares pause and defers single restore", (s,_) => {
                s.Capture(); s.Disconnect(); s.Tick(100,true); Check(!s.Tick(2300,false,true).Pause);
                s.Tick(2325,true); s.Tick(3100,true); Equal(0,s.Port.Writes.Count); s.Tick(5325,true); Equal(1,s.Port.Writes.Count); }),
            ("Offline callback without offline snapshot cannot restore", (s,_) => {
                s.Capture(); s.Tick(0,true); Check(s.Tick(100,true,true).Pause); s.Tick(3100,true); Equal(0,s.Port.Writes.Count); }),
            ("Unready endpoint skips capture and write", (s,_) => {
                s.Port.Ready=false; Throws<IOException>(s.Capture); s.Port.Ready=true; s.Capture();
                s.Port.Ready=false; Throws<IOException>(()=>s.Recovery.Restore(s.C)); Equal(0,s.Port.Writes.Count); }),
            ("Offline at process start then stable online restores persisted snapshot", (s,_) => {
                s.Capture(); Check(!s.Tick(0,false).Pause); s.Return(); Equal(1,s.Port.Writes.Count); })
        ];
        return cases.Select(c => (c.Name, (Action<Fixture>)(f => { using var s = new Scenario(); c.Run(s,f); }))).ToArray();
    }

    private static int CheckMediaReferences(string assembly)
    {
        using var stream = File.OpenRead(assembly);
        using var pe = new PEReader(stream);
        var md = pe.GetMetadataReader();
        var methods = md.MemberReferences.Select(h=>md.GetMemberReference(h))
            .Where(m=>m.Parent.Kind==HandleKind.TypeReference &&
                md.GetString(md.GetTypeReference((TypeReferenceHandle)m.Parent).Name)=="GlobalSystemMediaTransportControlsSession")
            .Select(m=>md.GetString(m.Name)).ToHashSet();
        Check(methods.Contains("TryPauseAsync"));
        Check(!methods.Contains("TryPlayAsync") && !methods.Contains("TryTogglePlayPauseAsync"));
        Console.WriteLine("PASS Compiled desktop references GSMTC pause and contains no play/toggle calls");
        return 0;
    }
}
