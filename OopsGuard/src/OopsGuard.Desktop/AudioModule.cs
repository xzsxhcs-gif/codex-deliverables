using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Threading;
using OopsGuard.Desktop.Platform;

namespace OopsGuard.Desktop;

internal sealed class AudioModule(Dispatcher ui, Func<Settings> settings, GuardHost host, string folder) : IGuardModule
{
    public string Name => AudioPolicy.Name;
    private AudioDevices? devices;
    private AudioPolicy? policy;
    private ReconnectPolicy reconnect = new();
    private HeadsetCycle cycle = new();
    private readonly Stopwatch clock = Stopwatch.StartNew();
    private DispatcherTimer? settleTimer;
    private TimeSpan? scheduled;
    private string? snapshotWarning;
    private Guid activation;
    private string? trackedHeadset;
    private bool stopped, refreshQueued;
    private int generation;
    private int pendingOffline;
    private DateTimeOffset? firstOffline;
    private readonly List<AudioChange> diagnostics = [];
    public AudioSnapshot? Latest { get; private set; }
    public IReadOnlyDictionary<string, MuteLease> RecoveryEntries => Journal.Read();
    public int Pending => RecoveryEntries.Count;
    private JsonFile<Dictionary<string, MuteLease>> Journal { get; } =
        new(Path.Combine(folder, "mute-recovery.json"), () => []);
    private JsonFile<HeadsetSnapshot> SnapshotFile { get; } = new(Path.Combine(folder, "headset-snapshot.json"),
        () => throw new FileNotFoundException("本次保护没有可用快照，请在线时重新启用"));
    private AudioDevices Devices => devices ??= new AudioDevices(change =>
    {
        var version = Volatile.Read(ref generation);
        if (ui.HasShutdownStarted) return;
        bool targetOffline = change.WentOffline && change.Id == Volatile.Read(ref trackedHeadset);
        if (targetOffline) Interlocked.Increment(ref pendingOffline);
        ui.BeginInvoke(() =>
        {
            if (targetOffline) Interlocked.Decrement(ref pendingOffline);
            if (version != generation || stopped || !settings().AudioEnabled) return;
            if (change.WentOffline && change.Id == settings().Headset) firstOffline ??= change.At;
            if (change.Kind is not ("property" or "volume") && diagnostics.Count < 64) diagnostics.Add(change);
            if (refreshQueued) return;
            refreshQueued = true;
            ui.BeginInvoke(() =>
            {
                if (version != generation) return;
                refreshQueued = false;
                var edge = firstOffline;
                firstOffline = null;
                if (!stopped && settings().AudioEnabled) host.Dispatch(Name, () => Refresh(edge));
            });
        });
    });

    public void Configure() => Configure(false);
    public void Configure(bool capture)
    {
        var config = settings();
        if (trackedHeadset != config.Headset || activation != config.HeadsetActivation || !config.AudioEnabled)
        {
            Interlocked.Increment(ref generation);
            refreshQueued = false;
            firstOffline = null;
            diagnostics.Clear();
            CancelTimer();
            policy?.Reset();
            reconnect = new();
            cycle = new();
            Volatile.Write(ref trackedHeadset, config.Headset);
            activation = config.HeadsetActivation;
        }
        if (config.AudioEnabled)
        {
            Devices.Listen(true);
            snapshotWarning = null;
            if (!capture)
            {
                try { new HeadsetRecovery(Devices, SnapshotFile).ReadVerified(config); }
                catch { snapshotWarning = "耳机恢复缺少有效快照"; }
            }
            Refresh(null, capture);
            if (config.HeadsetActivation == Guid.Empty)
                host.Event(Name, Health.Warning, "旧版配置无耳机快照；耳机在线时点击“启用所选防护”采集。");
        }
        else
        {
            devices?.Listen(false);
            var count = Pending;
            host.Status(Name, count == 0 ? Health.Off : Health.Warning,
                count == 0 ? "已关闭" : $"已关闭监听，{count} 个端点待确认恢复");
        }
    }

    public AudioSnapshot Discover() => Latest = Devices.Snapshot();
    private void Refresh(DateTimeOffset? edge, bool capture = false)
    {
        var observed = DateTimeOffset.Now;
        var config = settings();
        var snapshot = Discover();
        bool online = snapshot.Outputs.Any(d => d.Id == config.Headset && d.Active);
        policy ??= new(Devices, Journal, host);
        policy.Inspect(config, snapshot, edge.HasValue); // Arm speakers on every arrival, even during settling.
        bool newlyWatched = Devices.Watch(snapshot.Outputs.Where(d => d.Active && config.Speakers.Contains(d.Id)).Select(d => d.Id));
        if (newlyWatched || (edge.HasValue && online)) policy.Inspect(config, snapshot);
        if (capture) ApplySnapshot(config, capture: true);

        var action = cycle.Observe(online, edge.HasValue, clock.Elapsed);
        if (action.Pause) _ = host.DispatchAsync(Name, () => AudioDevices.PauseAsync(edge ?? observed, host));
        Schedule(action.CheckAt);
        if (action.Restore) ApplySnapshot(config, capture: false);
        if (snapshotWarning != null && host.States.TryGetValue(Name, out var current))
            host.Status(Name, Health.Warning, current.Detail + "；" + snapshotWarning);
        foreach (var signal in diagnostics.DistinctBy(signal => (signal.Kind, signal.Id)))
        {
            var id = signal.Id ?? "";
            var key = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(id)))[..10];
            host.Event(Name, Health.Ok, $"设备通知 {signal.At:O} {signal.Kind} 端点 {key} 目标 {id == config.Headset} 快照在线 {online}");
        }
        diagnostics.Clear();
        if (reconnect.Observe(config, snapshot, edge.HasValue))
        {
            DefaultRoute.RestoreMultimedia(config.Headset);
            var actual = Discover().DefaultId;
            host.Event(Name, actual == config.Headset ? Health.Ok : Health.Warning,
                actual == config.Headset ? "已验证默认多媒体输出恢复到耳机" : "切换请求已发出，Windows 尚未确认");
        }
    }

    private void ApplySnapshot(Settings config, bool capture)
    {
        string operation = capture ? "采集" : "恢复";
        try
        {
            var recovery = new HeadsetRecovery(Devices, SnapshotFile);
            if (capture) recovery.Capture(config, DateTimeOffset.Now);
            else recovery.Restore(config);
            var value = SnapshotFile.Read();
            snapshotWarning = null;
            host.Event(Name, Health.Ok, $"耳机快照{operation}成功：{value.Scalar:P1}，静音 {value.Muted}，采集于 {value.CapturedAt:O}");
        }
        catch (Exception error)
        {
            var reason = error switch
            {
                HeadsetIdentityException identity => identity.Message,
                InvalidDataException or InvalidOperationException when !capture => "快照或目标安全校验拒绝恢复",
                System.Runtime.InteropServices.COMException => "端点或设备属性读取失败",
                _ => capture ? "快照读取或保存失败" : "快照读取或恢复写回失败"
            };
            snapshotWarning = $"耳机快照{operation}未完成：{reason}";
            host.Event(Name, Health.Warning, snapshotWarning + "。扬声器保护策略独立运行。");
        }
    }

    private void Schedule(TimeSpan? at)
    {
        if (scheduled == at) return;
        CancelTimer();
        if (at == null) return;
        scheduled = at;
        var remaining = at.Value - clock.Elapsed;
        settleTimer = new(DispatcherPriority.Normal, ui)
        { Interval = remaining > TimeSpan.Zero ? remaining : TimeSpan.FromMilliseconds(1) };
        settleTimer.Tick += OnSettle;
        settleTimer.Start();
    }
    private void OnSettle(object? sender, EventArgs args)
    {
        CancelTimer();
        if (stopped || !settings().AudioEnabled) return;
        // Let already delivered device events take priority over the timer.
        if (!refreshQueued && Volatile.Read(ref pendingOffline) == 0) host.Dispatch(Name, () => Refresh(null));
    }
    private void CancelTimer()
    {
        if (settleTimer != null) { settleTimer.Stop(); settleTimer.Tick -= OnSettle; }
        settleTimer = null;
        scheduled = null;
    }
    public void Restore(bool consent)
    {
        policy ??= new(Devices, Journal, host);
        policy.Restore(consent, settings().AudioEnabled);
        Configure();
    }
    public void Dispose() { stopped = true; CancelTimer(); devices?.Dispose(); }
}
