using System.Threading;
using System.Windows.Threading;
using Windows.Networking.Connectivity;
using OopsGuard.Desktop.Platform;

namespace OopsGuard.Desktop;

internal sealed class TrafficModule : IGuardModule
{
    public string Name => TrafficPolicy.Name;
    private readonly Dispatcher ui;
    private readonly Func<Settings> settings;
    private readonly GuardHost host;
    private readonly DispatcherTimer timer;
    public TrafficPolicy Meter { get; }
    private HotspotLink? active;
    private int generation;
    private bool listening, suspended, busy;
    public TrafficModule(Dispatcher ui, Func<Settings> settings, GuardHost host, string folder)
    {
        this.ui = ui; this.settings = settings; this.host = host;
        Meter = new(new(Path.Combine(folder, "usage.json"), () => []), TimeZoneInfo.Local);
        timer = new(DispatcherPriority.Background, ui) { Interval = TimeSpan.FromSeconds(5) };
        timer.Tick += (_, _) => Tick();
    }

    public void Configure()
    {
        Stop();
        if (!settings().TrafficEnabled)
        {
            host.Status(TrafficPolicy.Name, Health.Off, "已关闭");
            return;
        }
        NetworkInformation.NetworkStatusChanged += NetworkChanged;
        listening = true;
        BeginLookup();
    }

    private void NetworkChanged(object sender)
    {
        // Invalidate in-flight queries even before the dispatch thread runs.
        var version = Interlocked.Increment(ref generation);
        if (!ui.HasShutdownStarted) ui.BeginInvoke(() =>
        {
            if (version == Volatile.Read(ref generation) && listening && !suspended)
                host.Dispatch(TrafficPolicy.Name, BeginLookup);
        });
    }
    private void BeginLookup()
    {
        timer.Stop();
        active = null;
        Meter.Invalidate();
        host.Status(TrafficPolicy.Name, Health.Warning, "正在识别热点");
        var version = Interlocked.Increment(ref generation);
        _ = host.DispatchAsync(TrafficPolicy.Name, () => Lookup(version));
    }

    private async Task Lookup(int version)
    {
        var config = settings();
        HotspotLink? found;
        try { found = await Hotspot.FindAsync(config.Hotspot); }
        catch when (version != Volatile.Read(ref generation)) { return; }
        if (version != Volatile.Read(ref generation)) return;
        if (found == null)
        {
            if (Meter.Connected) host.Event(TrafficPolicy.Name, Health.Ok, "热点会话已结束");
            Meter.Close();
            host.Status(TrafficPolicy.Name, Health.Ok, "等待连接指定热点");
            return;
        }
        var wasConnected = Meter.Connected;
        active = found;
        Collect(found);
        if (!wasConnected) host.Event(TrafficPolicy.Name, Health.Ok, "开始记录指定热点");
        timer.Start();
    }

    private void Tick()
    {
        if (busy || active == null) return;
        var link = active;
        var version = Volatile.Read(ref generation);
        busy = true;
        _ = host.DispatchAsync(TrafficPolicy.Name, async () =>
        {
            try
            {
                // Validate current WLAN before charging an interface delta.
                var live = await link.Profile.NetworkAdapter.GetConnectedProfileAsync();
                if (version != Volatile.Read(ref generation) || active != link) return;
                if (live?.IsWlanConnectionProfile != true ||
                    live.WlanConnectionProfileDetails.GetConnectedSsid() != link.Ssid)
                { Meter.Close(); BeginLookup(); return; }
                Collect(link);
            }
            catch when (version != Volatile.Read(ref generation)) { }
            catch { Meter.Invalidate(); throw; }
            finally { busy = false; }
        });
    }

    private void Collect(HotspotLink link)
    {
        var alerts = Meter.Sample(link.Ssid, link.Interface.Id, Hotspot.Read(link), settings().Limits);
        foreach (var alert in alerts) host.Event(TrafficPolicy.Name, Health.Warning, alert);
        var pending = Meter.Read(link.Ssid)?.Notices.Count(n => !n.Confirmed) ?? 0;
        host.Status(TrafficPolicy.Name, pending == 0 ? Health.Ok : Health.Warning,
            pending == 0 ? "正在记录指定热点" : $"正在记录，{pending} 条提醒待确认");
    }

    public void Confirm()
    {
        Meter.Confirm(settings().Hotspot);
        host.Event(TrafficPolicy.Name, Health.Ok, "用户已确认流量提醒");
        if (active != null) host.Status(TrafficPolicy.Name, Health.Ok, "正在记录指定热点");
    }

    public async Task<string> Applications()
    {
        var link = active;
        var start = link == null ? null : Meter.Read(link.Ssid)?.SessionStart;
        if (link == null || start == null) return "连接指定热点后可查询本次会话。";
        var version = Volatile.Read(ref generation);
        var result = await Hotspot.ApplicationsAsync(link.Profile, start.Value).WaitAsync(TimeSpan.FromSeconds(12));
        return version == Volatile.Read(ref generation) ? result : "网络已切换，请重新查询。";
    }
    public void PowerChanged(bool sleep)
    {
        if (!listening) return;
        suspended = sleep;
        if (sleep)
        {
            Interlocked.Increment(ref generation);
            active = null;
            timer.Stop();
            Meter.Close();
            host.Status(TrafficPolicy.Name, Health.Warning, "系统挂起，已结束采样");
        }
        else BeginLookup();
    }

    private void Stop()
    {
        Interlocked.Increment(ref generation);
        if (listening) NetworkInformation.NetworkStatusChanged -= NetworkChanged;
        listening = suspended = false;
        timer.Stop();
        active = null;
        Meter.Close();
    }
    public void Dispose() => Stop();
}
