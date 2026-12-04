namespace OopsGuard.Core;

public sealed record Endpoint(string Id, string Name, bool Active, string Transport);
public sealed record AudioSnapshot(IReadOnlyList<Endpoint> Outputs, string? DefaultId);
public interface IMuteControl
{
    bool ReadMute(string id);
    void WriteMute(string id, bool value);
}

public sealed record MuteLease(string Name, bool WasMuted);
public sealed class AudioPolicy(IMuteControl output, JsonFile<Dictionary<string, MuteLease>> journal,
    GuardHost host)
{
    public const string Name = "AudioGuard";
    private bool? headsetWasOnline;
    private string? previousRoute;
    private string? previousHeadset;
    public IReadOnlyDictionary<string, MuteLease> Pending => journal.Read();
    public void Reset() { headsetWasOnline = null; previousRoute = null; previousHeadset = null; }

    public bool Inspect(Settings config, AudioSnapshot snapshot, bool disconnectEdge = false)
    {
        if (!config.AudioEnabled) { Reset(); return false; }
        if (config.Headset == "" || config.Speakers.Length == 0 || config.Speakers.Contains(config.Headset))
            throw new InvalidDataException("请选择耳机和至少一个不同的扬声器。");
        if (previousHeadset != config.Headset) { Reset(); previousHeadset = config.Headset; }

        var devices = snapshot.Outputs.ToDictionary(d => d.Id);
        bool online = devices.TryGetValue(config.Headset, out var headset) && headset.Active;
        bool pause = headsetWasOnline == true && (!online || disconnectEdge);
        if (headsetWasOnline != online || pause)
            host.Event(Name, online && !pause ? Health.Ok : Health.Warning,
                (headset?.Name ?? "指定耳机") + (pause ? "断连，已安排暂停媒体" : online ? "已连接" : "离线"));
        headsetWasOnline = online && !disconnectEdge;
        if (snapshot.DefaultId != previousRoute)
        {
            previousRoute = snapshot.DefaultId;
            host.Event(Name, Health.Ok, "默认多媒体输出：" +
                (devices.GetValueOrDefault(previousRoute ?? "")?.Name ?? "无"));
        }

        var failures = new List<string>();
        foreach (var id in config.Speakers.Distinct())
        {
            if (!devices.TryGetValue(id, out var device) || !device.Active)
            {
                failures.Add((device?.Name ?? "已选端点") + "离线");
                continue;
            }
            try { Arm(device); }
            catch (Exception error)
            {
                failures.Add(device.Name + "：" + error.Message);
                host.Event(Name, Health.Error, failures[^1]);
            }
        }
        if (failures.Count > 0) host.Status(Name, Health.Warning, string.Join("；", failures));
        else if (!online) host.Status(Name, Health.Warning, "耳机离线，所选扬声器已静音");
        else if (snapshot.DefaultId != config.Headset) host.Status(Name, Health.Warning,
            "耳机已连接，默认输出尚未切回。可打开 Windows 声音设置选择耳机。");
        else host.Status(Name, Health.Ok, $"耳机为默认输出，{config.Speakers.Length} 个扬声器已静音");
        return pause;
    }

    private void Arm(Endpoint device)
    {
        bool muted = output.ReadMute(device.Id);
        var leases = journal.Read();
        if (!leases.ContainsKey(device.Id))
        {
            leases.Add(device.Id, new(device.Name, muted));
            journal.Write(leases); // Commit original mute bit before touching the endpoint.
            host.Event(Name, Health.Ok, "已登记原静音状态：" + device.Name);
        }
        if (muted) return;
        output.WriteMute(device.Id, true);
        if (!output.ReadMute(device.Id)) throw new IOException("驱动未确认静音");
        host.Event(Name, Health.Ok, "已预静音：" + device.Name);
    }

    // The UI must first disable automatic arming and obtain explicit consent.
    public void Restore(bool confirmed, bool guardEnabled)
    {
        if (!confirmed || guardEnabled) throw new InvalidOperationException("须先关闭守卫并确认恢复。");
        var leases = journal.Read();
        var failures = new List<string>();
        foreach (var (id, lease) in leases.ToArray())
        {
            try
            {
                if (output.ReadMute(id) != lease.WasMuted) output.WriteMute(id, lease.WasMuted);
                if (output.ReadMute(id) != lease.WasMuted) throw new IOException("驱动未确认恢复");
                var remaining = new Dictionary<string, MuteLease>(leases);
                remaining.Remove(id);
                journal.Write(remaining);
                leases = remaining;
                host.Event(Name, Health.Ok, "已恢复原静音状态：" + lease.Name);
            }
            catch (Exception error) { failures.Add(lease.Name + "：" + error.Message); }
        }
        if (failures.Count > 0) throw new IOException("保留待恢复记录：" + string.Join("；", failures));
    }
}
