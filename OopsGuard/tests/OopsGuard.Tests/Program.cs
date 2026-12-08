using System.Text.Json;
using OopsGuard.Core;

internal static partial class Program
{
    static readonly Settings Config = new() { AudioEnabled = true, Headset = "head", Speakers = ["a", "b"] };
    static AudioSnapshot Scene(bool online = true, string? route = "head") =>
        new([new("head", "Headset", online, "BT"), new("a", "Speaker A", true, ""), new("b", "Speaker B", true, "")], route);
    static readonly DateTimeOffset Start = new(2026, 8, 31, 23, 59, 58, TimeSpan.Zero);
    const long M = TrafficPolicy.MiB;

    static int Main(string[] args)
    {
        if (Environment.GetEnvironmentVariable("OOPSGUARD_TEST_ARGV_LOG") is { Length: > 0 } log)
        {
            File.AppendAllText(log, JsonSerializer.Serialize(args) + Environment.NewLine);
            return args.FirstOrDefault() == Environment.GetEnvironmentVariable("OOPSGUARD_TEST_FAIL_STEP") ? 47 : 0;
        }
        if (args is ["--check-media-api", var assembly]) return CheckMediaReferences(assembly);
        (string name, Action<Fixture> run)[] cases =
        [
            ("Pre-mute before disconnection, preserve existing mute", f =>
            { f.Inspect(); Equal(true, f.Sound.State["a"]); Equal(true, f.Sound.State["b"]); Equal(1, f.Sound.Writes); Equal(false, f.Journal.Read()["a"].WasMuted); }),
            ("Persist recovery before native mutation", f =>
            { f.Sound.BeforeWrite = id => Check(f.Journal.Read().ContainsKey(id)); f.Inspect(); }),
            ("System unmute triggers re-arming", f =>
            { f.Inspect(); f.Sound.State["a"] = false; f.Inspect(); Equal(true, f.Sound.State["a"]); Equal(2, f.Sound.Writes); }),
            ("Disconnect pauses once; reconnect keeps speakers silent", f =>
            { f.Inspect(); Check(f.Inspect(false)); Check(!f.Inspect(false)); Check(!f.Inspect()); Check(f.Sound.State["a"]); }),
            ("Fast disconnect event survives final online snapshot", f =>
            { f.Inspect(); Check(f.Audio.Inspect(Config, Scene(), true)); Check(!f.Inspect()); }),
            ("Starting with headset offline does not pause unrelated sessions", f => Check(!f.Inspect(false))),
            ("Confirmation gates recovery; guard must be disabled", f =>
            { f.Inspect(); Throws<InvalidOperationException>(() => f.Audio.Restore(false, false)); Throws<InvalidOperationException>(() => f.Audio.Restore(true, true)); Check(f.Sound.State["a"]); }),
            ("Crash restart preserves first snapshot and original mute states", f =>
            { f.Inspect(); var again = new AudioPolicy(f.Sound, f.Journal, f.Host); again.Inspect(Config, Scene()); again.Restore(true, false); Check(!f.Sound.State["a"] && f.Sound.State["b"]); Equal(0, f.Journal.Read().Count); }),
            ("Partial restore retains missing device for retry", f =>
            { f.Inspect(); f.Sound.Missing.Add("a"); Throws<IOException>(() => f.Audio.Restore(true, false)); Equal(1, f.Journal.Read().Count); f.Sound.Missing.Clear(); f.Audio.Restore(true, false); Equal(0, f.Journal.Read().Count); }),
            ("One failing speaker does not prevent protecting the next", f =>
            { f.Sound.Missing.Add("a"); f.Sound.State["b"] = false; f.Inspect(); Check(f.Sound.State["b"]); Equal(Health.Warning, f.Host.States[AudioPolicy.Name].Health); }),
            ("Corrupt recovery journal prevents any mute write", f =>
            { File.WriteAllText(f.JournalPath, "{"); f.Inspect(); Equal(0, f.Sound.Writes); Equal("{",File.ReadAllText(f.JournalPath)); }),
            ("Refuse to arm headset as speaker", f =>
            { Throws<InvalidDataException>(() => f.Audio.Inspect(Config with { Speakers = ["head"] }, Scene())); Equal(0, f.Sound.Writes); }),
            ("Route recovery is opt-in and needs a real return", f =>
            { var p = new ReconnectPolicy(); Check(!p.Observe(Config, Scene(), false)); Check(!p.Observe(Config, Scene(false,"a"), false)); Check(!p.Observe(Config, Scene(true,"a"), false)); }),
            ("Restore only previously owned multimedia role", f =>
            { var c = Config with { RestoreHeadsetRoute = true }; var p = new ReconnectPolicy(); p.Observe(c, Scene(), false); p.Observe(c, Scene(false,"a"), false); Check(p.Observe(c, Scene(true,"a"), false)); Check(!p.Observe(c, Scene(true,"a"), false)); }),
            ("Do not reclaim unrelated output", f =>
            { var c = Config with { RestoreHeadsetRoute = true }; var p = new ReconnectPolicy(); p.Observe(c, Scene(), false); p.Observe(c, Scene(false,"a"), false); Check(!p.Observe(c, Scene(true,"hdmi"), false)); }),
            ("First sample is a baseline; sum upload and download once", f =>
            { f.Tick(0, 1000, 2000); f.Tick(5, 1010, 2030); f.Tick(10, 1010, 2030); Equal(40L, f.Usage.SessionBytes); }),
            ("Counter reset never creates a spike", f =>
            { f.Tick(0, 500, 500); f.Tick(5, 5, 1000); f.Tick(10, 20, 1020); Equal(35L, f.Usage.SessionBytes); }),
            ("Network change ignores unobserved bytes", f =>
            { f.Tick(0,0); f.Tick(5,100); f.Traffic.Invalidate(); f.Tick(10,1000); f.Tick(15,1020); Equal(120L, f.Usage.SessionBytes); }),
            ("Reconnect starts new session, calendar totals survive", f =>
            { f.Tick(0,0); f.Tick(5,50); f.Traffic.Close(); f.Tick(10,500); f.Tick(15,540); Equal(40L, f.Usage.SessionBytes); Equal(90L,f.Usage.Days.Values.Sum()); }),
            ("Different SSIDs and adapters have separate baselines", f =>
            { f.Tick(0,0); f.Tick(5,100); f.Tick(10,900,ssid:"guest"); f.Tick(15,930,ssid:"guest"); f.Tick(20,3000,adapter:"wifi2"); f.Tick(25,3009,adapter:"wifi2");
              Equal(30L,f.Traffic.Read("guest")!.SessionBytes); Equal(109L,f.Usage.Days.Values.Sum()); Equal(9L,f.Usage.SessionBytes); }),
            ("Long gaps and reversed clocks do not bill unseen traffic", f =>
            { f.Tick(0,0); f.Tick(61,100); f.Tick(60,300); f.Tick(65,308); Equal(8L,f.Usage.SessionBytes); }),
            ("Local midnight and month boundary conserve bytes", f =>
            { f.Tick(0,0); f.Tick(5,100); Equal(40L, f.Usage.Month(Start.Date)); Equal(60L, f.Usage.Month(Start.AddDays(1).Date)); }),
            ("Threshold warnings persist, acknowledge and deduplicate", f =>
            { f.Tick(5,0); Equal(3,f.Tick(10,M).Count); Equal(0,f.Tick(15,M+1).Count); f.Traffic.Confirm("phone"); Check(f.Usage.Notices.All(x => x.Confirmed)); Equal(3,f.Usage.Notices.Count); }),
            ("Sustained rate requires two intervals and rearms after cooldown", f =>
            { f.Tick(5,0); f.Tick(10,5*M); Check(f.Tick(15,10*M).Any(x=>x.Contains("速率"))); Check(!f.Tick(20,15*M).Any(x=>x.Contains("速率"))); f.Tick(25,15*M); f.Tick(30,20*M); Check(f.Tick(35,25*M).Any(x=>x.Contains("速率"))); }),
            ("Restart never charges offline gap or repeats calendar threshold", f =>
            { f.Tick(5,0); f.Tick(10,M); var next = new TrafficPolicy(f.Book,TimeZoneInfo.Utc);
              next.Sample("phone","wifi",new(Start.AddSeconds(30),90*M,0),new(1,1,1,1)); Equal(M,f.Usage.Days.Values.Sum()); Equal(0L,f.Usage.SessionBytes); }),
            ("Bad limits rejected before sampling", f =>
            { Throws<ArgumentOutOfRangeException>(()=> f.Traffic.Sample("phone","wifi",new(Start,0,0),new(0))); Check(!f.Traffic.Connected); }),
            ("Failed module leaves other module operable", f =>
            { f.Host.Dispatch("audio",()=>throw new IOException("mock")); f.Host.Dispatch("traffic",()=>f.Host.Status("traffic",Health.Ok,"ok")); Equal(Health.Error,f.Host.States["audio"].Health); Equal(Health.Ok,f.Host.States["traffic"].Health); }),
            ("Async handler failure remains isolated", f =>
            { f.Host.DispatchAsync("traffic",()=>Task.FromException(new IOException("mock"))).GetAwaiter().GetResult(); Equal(Health.Error, f.Host.States["traffic"].Health); }),
            ("Atomic storage ignores abandoned temp file", f =>
            { f.Inspect(); File.WriteAllText(f.JournalPath+".tmp","{"); Equal(2,f.Journal.Read().Count); }),
        ];
        cases = [.. cases, .. SnapshotCases(), .. IdentityCases()];
        int failures = 0;
        foreach (var test in cases)
        {
            using var fixture = new Fixture();
            try { test.run(fixture); Console.WriteLine("PASS " + test.name); }
            catch (Exception error) { failures++; Console.Error.WriteLine($"FAIL {test.name}\n{error}"); }
        }
        Console.WriteLine($"{cases.Length-failures}/{cases.Length} passed");
        return failures == 0 ? 0 : 1;
    }
    static void Check(bool value) { if (!value) throw new Exception("Expected true"); }
    static void Equal<T>(T a, T b) { if (!EqualityComparer<T>.Default.Equals(a,b)) throw new Exception($"Expected {a}, got {b}"); }
    static void Throws<T>(Action run) where T:Exception
    { try { run(); } catch (T) { return; } throw new Exception($"Expected {typeof(T).Name}"); }

    sealed class FakeSound : IMuteControl
    {
        public Dictionary<string,bool> State = new() { ["a"]=false, ["b"]=true };
        public HashSet<string> Missing = [];
        public int Writes;
        public Action<string>? BeforeWrite;
        public bool ReadMute(string id) => Missing.Contains(id) ? throw new IOException("Offline") : State[id];
        public void WriteMute(string id,bool value) { BeforeWrite?.Invoke(id); State[id]=value; Writes++; }
    }
    sealed class Fixture : IDisposable
    {
        readonly string path = Directory.CreateTempSubdirectory("OopsGuard-test-").FullName;
        public string JournalPath => Path.Combine(path,"audio.json");
        public readonly FakeSound Sound = new();
        public readonly GuardHost Host = new(_=>{});
        public readonly JsonFile<Dictionary<string,MuteLease>> Journal;
        public readonly JsonFile<Dictionary<string,Usage>> Book;
        public readonly AudioPolicy Audio;
        public readonly TrafficPolicy Traffic;
        public Usage Usage => Traffic.Read("phone")!;
        public Fixture()
        {
            Journal = new(JournalPath,()=>[]); Book = new(Path.Combine(path,"usage.json"),()=>[]);
            Audio = new(Sound,Journal,Host); Traffic = new(Book,TimeZoneInfo.Utc);
        }
        public bool Inspect(bool online=true) => Audio.Inspect(Config,Scene(online,online?"head":"a"));
        public IReadOnlyList<string> Tick(int seconds,long rx,long tx=0,string ssid="phone",string adapter="wifi") =>
            Traffic.Sample(ssid,adapter,new(Start.AddSeconds(seconds),rx,tx), new(1,1,1,1));
        public void Dispose() => Directory.Delete(path,true);
    }
}
