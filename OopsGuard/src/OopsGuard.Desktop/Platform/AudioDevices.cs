using System.Runtime.InteropServices;
using System.Text;
using System.Diagnostics;
using System.Threading;
using NAudio.CoreAudioApi;
using NAudio.CoreAudioApi.Interfaces;
using Windows.Media.Control;

namespace OopsGuard.Desktop.Platform;

internal sealed record AudioChange(string Kind, string? Id = null, bool WentOffline = false)
{
    public DateTimeOffset At { get; } = DateTimeOffset.Now;
}

internal sealed class AudioDevices(Action<AudioChange> notify) : IMMNotificationClient, IMuteControl, IHeadsetLevels, IDisposable
{
    private readonly MMDeviceEnumerator devices = new();
    private readonly Dictionary<string, MMDevice> watched = [];
    private bool listening;

    public void Listen(bool enabled)
    {
        if (listening == enabled) return;
        int result = enabled ? devices.RegisterEndpointNotificationCallback(this)
            : devices.UnregisterEndpointNotificationCallback(this);
        Marshal.ThrowExceptionForHR(result);
        listening = enabled;
        if (!enabled) Watch([]);
    }

    public AudioSnapshot Snapshot()
    {
        var result = new List<Endpoint>();
        foreach (var device in devices.EnumerateAudioEndPoints(DataFlow.Render, DeviceState.All))
        {
            using (device)
            {
                var id = device.ID;
                string name;
                try { name = device.FriendlyName; } catch (COMException) { name = "未命名端点"; }
                result.Add(new(id, name, device.State == DeviceState.Active, DescribeTransport(device) == TransportEvidence.Bluetooth ? "蓝牙" : "输出端点"));
            }
        }
        string? defaultId = null;
        if (devices.HasDefaultAudioEndpoint(DataFlow.Render, Role.Multimedia))
        {
            using var output = devices.GetDefaultAudioEndpoint(DataFlow.Render, Role.Multimedia);
            defaultId = output.ID;
        }
        return new(result, defaultId);
    }

    // Match PnP bus ancestry, never localized names such as "headphones".
    private static object? Property(MMDevice device, PropertyKey key) =>
        device.Properties.Contains(key) ? device.Properties[key].Value : null;

    private static TransportEvidence DescribeTransport(MMDevice device)
    {
        try
        {
            var controller = Property(device, PropertyKeys.PKEY_Device_ControllerDeviceId);
            var instance = Property(device, PropertyKeys.PKEY_Device_InstanceId);
            return HeadsetIdentity.Classify(controller, instance, Ancestors);
        }
        catch (Exception) { return TransportEvidence.Unreadable; }
    }

    private static IEnumerable<string> Ancestors(string instance)
    {
        if (CM_Locate_DevNodeW(out uint node, instance, 0) != 0) yield break;
        for (int depth = 0; depth < 12 && CM_Get_Parent(out uint parent, node, 0) == 0; depth++)
        {
            node = parent;
            var name = new StringBuilder(512);
            if (CM_Get_Device_IDW(node, name, name.Capacity, 0) != 0) yield break;
            yield return name.ToString();
        }
    }
    [DllImport("cfgmgr32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
    private static extern uint CM_Locate_DevNodeW(out uint node, string id, uint flags);
    [DllImport("cfgmgr32.dll", ExactSpelling = true)]
    private static extern uint CM_Get_Parent(out uint parent, uint node, uint flags);
    [DllImport("cfgmgr32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
    private static extern uint CM_Get_Device_IDW(uint node, StringBuilder buffer, int length, uint flags);

    public bool Watch(IEnumerable<string> ids)
    {
        var targets = ids.ToHashSet();
        bool added = false;
        foreach (var id in watched.Keys.Where(id => !targets.Contains(id)).ToArray())
        {
            var device = watched[id];
            watched.Remove(id);
            try { device.AudioEndpointVolume.OnVolumeNotification -= OnVolume; }
            finally { device.Dispose(); }
        }
        foreach (var id in targets.Where(id => !watched.ContainsKey(id)))
        {
            var device = devices.GetDevice(id);
            try { device.AudioEndpointVolume.OnVolumeNotification += OnVolume; watched[id] = device; added = true; }
            catch { device.Dispose(); throw; }
        }
        return added;
    }

    private void OnVolume(AudioVolumeNotificationData data) { if (!data.Muted) notify(new("volume")); }
    public bool ReadMute(string id) { using var d = devices.GetDevice(id); return d.AudioEndpointVolume.Mute; }
    public void WriteMute(string id, bool value) { using var d = devices.GetDevice(id); d.AudioEndpointVolume.Mute = value; }

    private MMDevice OpenHeadset(string id)
    {
        var d = devices.GetDevice(id);
        try
        {
            HeadsetIdentity.Require(id, d.ID, d.DataFlow == DataFlow.Render, d.State == DeviceState.Active,
                DescribeTransport(d), Property(d, PropertyKeys.PKEY_AudioEndpoint_FormFactor));
            return d;
        }
        catch { d.Dispose(); throw; }
    }

    public HeadsetLevel ReadHeadset(string id)
    {
        using var d = OpenHeadset(id);
        var volume = d.AudioEndpointVolume;
        return new(volume.MasterVolumeLevelScalar, volume.Mute);
    }

    public void RestoreHeadset(string id, HeadsetLevel level)
    {
        using var d = OpenHeadset(id);
        var volume = d.AudioEndpointVolume;
        if (level.Muted && !volume.Mute) volume.Mute = true;
        volume.MasterVolumeLevelScalar = level.Scalar;
        // Some endpoints quantize values; never unmute on failed level readback.
        if (Math.Abs(volume.MasterVolumeLevelScalar - level.Scalar) > 0.01f)
            throw new IOException("驱动主音量读回超出 1 个百分点");
        if (!level.Muted && volume.Mute) volume.Mute = false;
        if (volume.Mute != level.Muted) throw new IOException("驱动未确认耳机静音位");
    }

    public void OnDeviceStateChanged(string id, DeviceState state) => notify(new("state/" + state, id, state != DeviceState.Active));
    public void OnDeviceRemoved(string id) => notify(new("removed", id, true));
    public void OnDeviceAdded(string id) => notify(new("added", id));
    public void OnDefaultDeviceChanged(DataFlow flow, Role role, string id)
    { if (flow is DataFlow.Render or DataFlow.All) notify(new("default/" + role, id)); }
    public void OnPropertyValueChanged(string id, PropertyKey key) => notify(new("property", id));
    public void Dispose() { try { Listen(false); } finally { devices.Dispose(); } }

    public static async Task PauseAsync(DateTimeOffset disconnected, GuardHost host)
    {
        var started = DateTimeOffset.Now;
        var clock = Stopwatch.StartNew();
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(8));
        var token = timeout.Token;
        int playing = 0, success = 0, rejected = 0, errors = 0;
        void Log(string text) => host.Event(AudioPolicy.Name, Health.Ok, text);
        Log($"暂停批次发起 {started:O}，断连 {disconnected:O}，应用处理 {(started - disconnected).TotalMilliseconds:F0} ms");
        try
        {
            var manager = await GlobalSystemMediaTransportControlsSessionManager.RequestAsync().AsTask(token);
            foreach (var session in manager.GetSessions())
            {
                string source = "未知来源";
                var sent = DateTimeOffset.Now;
                var apiClock = Stopwatch.StartNew();
                try
                {
                    token.ThrowIfCancellationRequested();
                    source = session.SourceAppUserModelId;
                    if (session.GetPlaybackInfo().PlaybackStatus != GlobalSystemMediaTransportControlsSessionPlaybackStatus.Playing) continue;
                    playing++;
                    sent = DateTimeOffset.Now;
                    Log($"暂停 API 发起 {sent:O}，来源 {source}");
                    apiClock.Restart();
                    bool accepted = await session.TryPauseAsync().AsTask(token);
                    if (accepted) success++; else rejected++;
                    Log($"暂停 API 回执 {DateTimeOffset.Now:O}，来源 {source}，接受 {accepted}，API 耗时 {apiClock.Elapsed.TotalMilliseconds:F0} ms");
                }
                catch (Exception ex)
                {
                    errors++;
                    Log($"暂停 API 异常 {DateTimeOffset.Now:O}，来源 {source}，开始 {sent:O}，耗时 {apiClock.Elapsed.TotalMilliseconds:F0} ms，{ex.GetType().Name}");
                    if (token.IsCancellationRequested) break;
                }
            }
        }
        catch (Exception ex)
        {
            errors++;
            Log($"媒体会话枚举失败 {DateTimeOffset.Now:O}，{ex.GetType().Name}");
        }
        host.Event(AudioPolicy.Name, errors + rejected == 0 ? Health.Ok : Health.Warning,
            $"暂停批次完成 {DateTimeOffset.Now:O}，播放会话 {playing}，成功 {success}，拒绝 {rejected}，异常 {errors}，总耗时 {clock.Elapsed.TotalMilliseconds:F0} ms");
    }
}
