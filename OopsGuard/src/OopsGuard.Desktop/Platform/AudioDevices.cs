using System.Runtime.InteropServices;
using System.Text;
using NAudio.CoreAudioApi;
using NAudio.CoreAudioApi.Interfaces;
using Windows.Media.Control;

namespace OopsGuard.Desktop.Platform;

internal sealed record AudioChange(string? Id = null, bool WentOffline = false);

internal sealed class AudioDevices(Action<AudioChange> notify) : IMMNotificationClient, IMuteControl, IDisposable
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
                try { name = device.FriendlyName; } catch (COMException) { name = id; }
                result.Add(new(id, name, device.State == DeviceState.Active, DescribeTransport(device)));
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
    private static string DescribeTransport(MMDevice device)
    {
        try
        {
            foreach (var key in new[] { PropertyKeys.PKEY_Device_ControllerDeviceId, PropertyKeys.PKEY_Device_InstanceId })
            {
                if (!device.Properties.Contains(key) || device.Properties[key].Value is not string instance) continue;
                if (IsBluetooth(instance)) return "蓝牙";
                if (CM_Locate_DevNodeW(out uint node, instance, 0) != 0) continue;
                for (int depth = 0; depth < 12 && CM_Get_Parent(out uint parent, node, 0) == 0; depth++)
                {
                    node = parent;
                    var name = new StringBuilder(512);
                    if (CM_Get_Device_IDW(node, name, name.Capacity, 0) == 0 && IsBluetooth(name.ToString()))
                        return "蓝牙";
                }
            }
        }
        catch (Exception) { /* Optional metadata, endpoint ID remains usable. */ }
        return "输出端点";
    }

    private static bool IsBluetooth(string id) => id.StartsWith("BTH", StringComparison.OrdinalIgnoreCase)
        || id.StartsWith("BLUETOOTH", StringComparison.OrdinalIgnoreCase);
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

    private void OnVolume(AudioVolumeNotificationData data) { if (!data.Muted) notify(new()); }
    public bool ReadMute(string id) { using var d = devices.GetDevice(id); return d.AudioEndpointVolume.Mute; }
    public void WriteMute(string id, bool value) { using var d = devices.GetDevice(id); d.AudioEndpointVolume.Mute = value; }
    public void OnDeviceStateChanged(string id, DeviceState state) => notify(new(id, state != DeviceState.Active));
    public void OnDeviceRemoved(string id) => notify(new(id, true));
    public void OnDeviceAdded(string id) => notify(new(id));
    public void OnDefaultDeviceChanged(DataFlow flow, Role role, string id)
    { if (flow is DataFlow.Render or DataFlow.All) notify(new(id)); }
    public void OnPropertyValueChanged(string id, PropertyKey key) => notify(new(id));
    public void Dispose() { try { Listen(false); } finally { devices.Dispose(); } }

    public static async Task<string> PauseAsync()
    {
        var manager = await GlobalSystemMediaTransportControlsSessionManager.RequestAsync();
        int playing = 0, paused = 0, failed = 0;
        foreach (var session in manager.GetSessions())
        {
            try
            {
                if (session.GetPlaybackInfo().PlaybackStatus != GlobalSystemMediaTransportControlsSessionPlaybackStatus.Playing) continue;
                playing++;
                if (await session.TryPauseAsync()) paused++;
            }
            catch (Exception) { failed++; }
        }
        return $"媒体暂停请求成功 {paused}，检测到播放会话 {playing}，调用异常 {failed}";
    }
}
