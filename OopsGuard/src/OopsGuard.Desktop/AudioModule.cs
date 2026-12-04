using System.Windows.Threading;
using OopsGuard.Desktop.Platform;

namespace OopsGuard.Desktop;

internal sealed class AudioModule(Dispatcher ui, Func<Settings> settings, GuardHost host, string folder) : IGuardModule
{
    public string Name => AudioPolicy.Name;
    private AudioDevices? devices;
    private AudioPolicy? policy;
    private ReconnectPolicy reconnect = new();
    private string? trackedHeadset;
    private bool stopped;
    private bool refreshQueued;
    private bool pendingDisconnect;
    public AudioSnapshot? Latest { get; private set; }
    public IReadOnlyDictionary<string, MuteLease> RecoveryEntries => Journal.Read();
    public int Pending => RecoveryEntries.Count;
    private JsonFile<Dictionary<string, MuteLease>> Journal { get; } =
        new(Path.Combine(folder, "mute-recovery.json"), () => []);
    private AudioDevices Devices => devices ??= new AudioDevices(change =>
    {
        if (ui.HasShutdownStarted) return;
        ui.BeginInvoke(() =>
        {
            if (stopped || !settings().AudioEnabled) return;
            pendingDisconnect |= change.WentOffline && change.Id == settings().Headset;
            if (refreshQueued) return;
            refreshQueued = true;
            ui.BeginInvoke(() =>
            {
                refreshQueued = false;
                var edge = pendingDisconnect;
                pendingDisconnect = false;
                if (!stopped && settings().AudioEnabled)
                    host.Dispatch(AudioPolicy.Name, () => Refresh(edge));
            }, DispatcherPriority.Background);
        });
    });

    public void Configure()
    {
        if (trackedHeadset != settings().Headset || !settings().AudioEnabled)
        {
            reconnect = new();
            trackedHeadset = settings().Headset;
        }
        if (settings().AudioEnabled)
        {
            Devices.Listen(true);
            Refresh(false);
        }
        else
        {
            devices?.Listen(false);
            policy?.Reset();
            var count = Pending;
            host.Status(AudioPolicy.Name, count == 0 ? Health.Off : Health.Warning,
                count == 0 ? "已关闭" : $"已关闭监听，{count} 个端点待确认恢复");
        }
    }

    public AudioSnapshot Discover() => Latest = Devices.Snapshot();
    private void Refresh(bool edge)
    {
        var config = settings();
        var snapshot = Discover();
        policy ??= new(Devices, Journal, host);
        var pause = policy.Inspect(config, snapshot, edge);
        if (pause) _ = host.DispatchAsync(AudioPolicy.Name, async () =>
        {
            var message = await AudioDevices.PauseAsync().WaitAsync(TimeSpan.FromSeconds(8));
            host.Event(AudioPolicy.Name, Health.Ok, message);
        });
        // Protect all writable endpoints before subscribing to external changes.
        bool newlyWatched = Devices.Watch(snapshot.Outputs.Where(d => d.Active && config.Speakers.Contains(d.Id)).Select(d => d.Id));
        if (reconnect.Observe(config, snapshot, edge))
        {
            DefaultRoute.RestoreMultimedia(config.Headset);
            var actual = Discover().DefaultId;
            host.Event(AudioPolicy.Name, actual == config.Headset ? Health.Ok : Health.Warning,
                actual == config.Headset ? "已验证默认多媒体输出恢复到耳机" : "切换请求已发出，Windows 尚未确认");
        }
        // Recheck after installing watches to close the initial subscribe gap.
        if (newlyWatched || (edge && snapshot.Outputs.Any(d => d.Id == config.Headset && d.Active)))
            policy.Inspect(config, snapshot);
    }

    public void Restore(bool consent)
    {
        policy ??= new(Devices, Journal, host);
        policy.Restore(consent, settings().AudioEnabled);
        Configure();
    }
    public void Dispose() { stopped = true; devices?.Dispose(); }
}
